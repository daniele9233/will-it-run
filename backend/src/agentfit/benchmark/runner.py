"""Running a Benchmark session: models one at a time, every selected task in turn, each test
saved as soon as it finishes.

A session drives real things: it runs model-written bpy in Blender 5.3, lets an agent click in
a browser it can watch, opens generated pages in Chromium and screenshots them, and checks
what a vision model read in a picture whose exact content is known. It can be paused between
tests, stopped at any moment (the running process is killed), and resumed after a restart:
only the tests without a result are asked again. One technical failure is recorded on its
task and never stops the session.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import re
import shutil
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agentfit import paths
from agentfit.benchmark import agents as agent_runner
from agentfit.benchmark import blender as blender_runner
from agentfit.benchmark import design as design_runner
from agentfit.benchmark import fixtures
from agentfit.benchmark import verdict as v
from agentfit.benchmark import vision as vision_runner
from agentfit.benchmark.browser_env import BrowserEnv, BrowserUnavailable
from agentfit.benchmark.exec import ffmpeg_exe, file_ext_for, inside, node_exe, safe_name, strip_think
from agentfit.benchmark.report import build_report
from agentfit.benchmark.store import BenchmarkStore, new_session_id
from agentfit.benchmark.tasks import ALL_TASKS, SUITE_ID, SUITE_VERSION, task_catalog, task_for
from agentfit.blender import executable_version, find_executable
from agentfit.cloud.providers import is_cloud, label_of, parse_key
from agentfit.db import utcnow
from agentfit.events import EventBus
from agentfit.i18n import tr
from agentfit.inkling import KEY as INKLING_KEY
from agentfit.logging_setup import get_logger, log_event
from agentfit.qwen4_fast import KEY as QWEN4_FAST_KEY
from agentfit.strata import KEY as STRATA_KEY
from agentfit.workflows.dsl import LoadingPolicy, ModelSlot

log = get_logger("benchmark")

DEFAULT_CONTEXT = 32768
MAX_MODELS = 8
CUSTOM_LIMIT = 5
CUSTOM_BYTES = 40 * 1024 * 1024
# Text a model writes is sent to the screen at most this often.
DELTA_INTERVAL = 0.12
SESSION_ID = re.compile(r"^bench_[0-9a-f]{12}$")
NATIVE_KEYS = frozenset({STRATA_KEY, QWEN4_FAST_KEY, INKLING_KEY})

Emit = Callable[[str, dict[str, Any]], None]


class BenchmarkError(Exception):
    def __init__(self, message: str, code: str = "invalid", status: int = 400, **extra: Any) -> None:
        super().__init__(message)
        self.code = code
        self.status = status
        self.extra = extra


class _Stopped(Exception):
    pass


class _Paused(Exception):
    pass


class _TimedOut(Exception):
    pass


class CustomTask(BaseModel):
    title: str = ""
    prompt: str = ""
    expected: str = ""
    filename: str = ""
    mime: str = ""
    data_b64: str = ""


class RunRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    models: list[str] = Field(min_length=1, max_length=MAX_MODELS)
    tasks: list[str] | None = None
    custom_tasks: list[CustomTask] = Field(default_factory=list, max_length=CUSTOM_LIMIT)
    seed: int = 42
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=128, le=32768)
    context: int | None = Field(default=None, ge=2048, le=262144)
    timeout_scale: float = Field(default=1.0, ge=0.25, le=4.0)
    live: bool = False
    title: str = ""
    confirm_unload: bool = False
    confirm_cloud: bool = False

    @field_validator("models")
    @classmethod
    def _distinct(cls, value: list[str]) -> list[str]:
        cleaned = [m.strip() for m in value if m and m.strip()]
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("the same model is listed twice")
        if not cleaned:
            raise ValueError("choose at least one model")
        return cleaned


@dataclass
class _Control:
    cancel: threading.Event = field(default_factory=threading.Event)
    pause: threading.Event = field(default_factory=threading.Event)
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _killers: dict[int, Callable[[], None]] = field(default_factory=dict)
    _next: int = 0

    def register(self, killer: Callable[[], None]) -> int:
        with self._lock:
            self._next += 1
            self._killers[self._next] = killer
            return self._next

    def unregister(self, token: int) -> None:
        with self._lock:
            self._killers.pop(token, None)

    def kill_all(self) -> None:
        with self._lock:
            killers = list(self._killers.values())
        for killer in killers:
            with contextlib.suppress(Exception):
                killer()

    def stop_requested(self) -> bool:
        return self.cancel.is_set() or self.pause.is_set()

    def check(self) -> None:
        if self.cancel.is_set():
            raise _Stopped()
        if self.pause.is_set():
            raise _Paused()


@dataclass
class _Active:
    session_id: str
    control: _Control = field(default_factory=_Control)
    thread: threading.Thread | None = None


class _Caller:
    """One task's conversation with the model: streaming, token counts, speed and the hard
    deadline. Every call of the task goes through it."""

    def __init__(self, service: BenchmarkService, active: _Active, *, session_id: str, model: str, task: str,
                 lease: Any, settings: dict[str, Any], deadline: float) -> None:
        self.service = service
        self.active = active
        self.session_id = session_id
        self.model = model
        self.task = task
        self.lease = lease
        self.settings = settings
        self.deadline = deadline
        self.input_tokens = 0
        self.output_tokens = 0
        self.reasoning_tokens = 0
        self.gen_seconds = 0.0
        self.gen_tokens = 0
        self.first_ttft: float | None = None
        self._last_flush = 0.0
        self._buffer = ""

    def _check_time(self) -> None:
        self.active.control.check()
        if time.monotonic() > self.deadline:
            raise _TimedOut()

    def _flush(self, force: bool = False) -> None:
        now = time.monotonic()
        if self._buffer and (force or now - self._last_flush >= DELTA_INTERVAL):
            self._last_flush = now
            text, self._buffer = self._buffer, ""
            self.service._publish("benchmark.delta", {
                "session_id": self.session_id, "model": self.model, "task": self.task, "text": text,
            }, keep=False)

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
                 max_tokens: int | None = None) -> dict[str, Any]:
        self._check_time()
        started = time.perf_counter()
        first: list[float] = []

        def on_delta(_kind: str, text: str) -> None:
            self._check_time()
            if first and self.first_ttft is None:
                self.first_ttft = first[0] - started
            if not first:
                first.append(time.perf_counter())
            self._buffer += text
            self._flush()

        def stopped() -> None:
            self._check_time()

        kwargs: dict[str, Any] = {
            "tools": tools, "temperature": float(self.settings["temperature"]),
            "max_tokens": int(max_tokens or self.settings["max_tokens"]),
            "on_delta": on_delta,
            "sampling": {"seed": int(self.settings["seed"]) + self.input_tokens + self.output_tokens,
                         "top_p": None, "top_k": None, "repeat_penalty": None},
        }
        if self.model in (STRATA_KEY, QWEN4_FAST_KEY):
            kwargs["context_length"] = self.lease.context_length
            kwargs["check_cancelled"] = stopped
        try:
            response = self.service.runtime.complete(self.lease.instance_id, messages, **kwargs)
        finally:
            self._flush(force=True)
        ended = time.perf_counter()
        self._check_time()
        usage = response.get("usage") or {}
        prompt_tokens = usage.get("prompt_tokens")
        completion_tokens = usage.get("completion_tokens")
        if isinstance(prompt_tokens, (int, float)):
            self.input_tokens += int(prompt_tokens)
        if isinstance(completion_tokens, (int, float)):
            self.output_tokens += int(completion_tokens)
        detail = usage.get("completion_tokens_details") or {}
        if isinstance(detail.get("reasoning_tokens"), (int, float)):
            self.reasoning_tokens += int(detail["reasoning_tokens"])
        generating = max(0.0, ended - (first[0] if first else started))
        if generating > 0 and isinstance(completion_tokens, (int, float)):
            self.gen_seconds += generating
            self.gen_tokens += int(completion_tokens)
        if ended > self.deadline:
            raise _TimedOut()
        return response

    def log(self) -> dict[str, Any]:
        return {
            "input_tokens": self.input_tokens, "output_tokens": self.output_tokens,
            "reasoning_tokens": self.reasoning_tokens,
            "tps": round(self.gen_tokens / self.gen_seconds, 2) if self.gen_seconds > 0 and self.gen_tokens else None,
            "ttft_s": round(self.first_ttft, 3) if self.first_ttft is not None else None,
        }


def _message_text(response: dict[str, Any]) -> str:
    choice = (response.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    content = message.get("content") or ""
    if isinstance(content, list):
        content = "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return strip_think(str(content))


def _rel(root: Path, path: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


class BenchmarkService:
    def __init__(
        self,
        store: BenchmarkStore,
        runtime: Any | Callable[[], Any],
        bus: EventBus,
        *,
        installed: Callable[[], list[Any]],
        gateway: Callable[[dict[str, ModelSlot], Emit], Any],
        browser_env: BrowserEnv,
        environment: Callable[[], dict[str, Any]] | None = None,
        workdir: Path | None = None,
        other_busy: Callable[[], str | None] | None = None,
        find_blender: Callable[[], Path | None] | None = None,
    ) -> None:
        self.store = store
        self._runtime_source: Callable[[], Any] = runtime if callable(runtime) and not hasattr(runtime, "complete") else (lambda: runtime)
        self.bus = bus
        self._installed = installed
        self._gateway = gateway
        self.browser_env = browser_env
        self._environment = environment or (lambda: {})
        self._root = Path(workdir) if workdir else paths.local_dir() / "benchmark"
        self._other_busy = other_busy or (lambda: None)
        self._find_blender = find_blender or find_executable
        self._lock = threading.RLock()
        self._active: dict[str, _Active] = {}
        self.store.interrupt_running()

    @property
    def runtime(self) -> Any:
        return self._runtime_source()

    @property
    def _local(self) -> Any:
        return getattr(self.runtime, "local", self.runtime)

    def busy(self) -> str | None:
        with self._lock:
            for session_id, active in self._active.items():
                if active.thread is not None and active.thread.is_alive():
                    return session_id
        return None

    def other_busy(self) -> str | None:
        """A run of another engine (the Arena or a workflow) that is working now."""
        try:
            return self._other_busy()
        except Exception:
            return None

    def join(self, session_id: str, timeout: float | None = None) -> None:
        with self._lock:
            active = self._active.get(session_id)
        if active is not None and active.thread is not None:
            active.thread.join(timeout)

    def _publish(self, topic: str, payload: dict[str, Any], *, keep: bool = True) -> None:
        self.bus.publish(topic, payload, keep=keep)

    # -- settings and detection ------------------------------------------------
    def settings(self) -> dict[str, Any]:
        stored = self.db_settings()
        configured = stored.get("blender_path") or ""
        path: Path | None = None
        source = "none"
        if configured:
            candidate = Path(configured).expanduser()
            if candidate.is_file():
                path, source = candidate, "configured"
            else:
                return {"blender_path": configured, "blender_found": None, "blender_version": None, "blender_ok": False,
                        "blender_expected": "5.3", "blender_source": "configured", "blender_error": "not a file"}
        else:
            candidate = self._find_blender()
            if candidate is not None and candidate.is_file():
                path, source = candidate, "detected"
        version = executable_version(path) if path is not None else None
        return {
            "blender_path": str(path) if path else "", "blender_found": str(path) if path else None,
            "blender_version": version, "blender_ok": bool(path and _is_blender_53(version)),
            "blender_expected": "5.3", "blender_source": source,
            "blender_configured": configured,
        }

    def db_settings(self) -> dict[str, Any]:
        return self.store.db.kv_get("benchmark", "settings") or {}

    def save_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        stored = self.db_settings()
        if "blender_path" in patch:
            raw = str(patch.get("blender_path") or "").strip()
            if raw:
                candidate = Path(raw).expanduser()
                if not candidate.is_file():
                    raise BenchmarkError(tr("Blender executable not found at {path}.", path=raw), code="bad_blender_path")
                version = executable_version(candidate)
                if not version:
                    raise BenchmarkError(tr("The version of that Blender could not be read: {path}", path=raw), code="bad_blender_path")
                if not _is_blender_53(version):
                    raise BenchmarkError(tr("This is Blender {version}. The Blender tasks of the Benchmark suite are written for Blender 5.3.", version=version),
                                         code="wrong_blender_version")
                stored["blender_path"] = str(candidate.resolve())
            else:
                stored.pop("blender_path", None)
            self.store.db.kv_set("benchmark", "settings", stored)
        return self.settings()

    def tools_snapshot(self) -> dict[str, Any]:
        b = self.settings()
        browser = self.browser_env.status()
        return {
            "blender": {"path": b.get("blender_found"), "version": b.get("blender_version"), "ok": bool(b.get("blender_ok"))},
            "browser": {"ready": bool(browser.get("ready")), "installed": bool(browser.get("installed")),
                        "version": browser.get("version"), "detail": browser.get("detail"), "node": browser.get("node"),
                        "browser": browser.get("browser")},
            "ffmpeg": ffmpeg_exe(), "node": node_exe(), "python": sys.executable,
        }

    def overview(self) -> dict[str, Any]:
        return {
            "suite": {"id": SUITE_ID, "version": SUITE_VERSION},
            "areas": list(("blender", "agent", "vision", "design")),
            "tasks": task_catalog(),
            "tools": self.tools_snapshot(),
            "settings": self.settings(),
            "browser": self.browser_env.status(),
            "busy": self.busy(), "other_busy": self.other_busy(),
            "defaults": {"seed": 42, "temperature": 0.0, "max_tokens": 4096, "context": DEFAULT_CONTEXT, "timeout_scale": 1.0, "live": False},
            "limits": {"models": MAX_MODELS, "custom_tasks": CUSTOM_LIMIT, "custom_bytes": CUSTOM_BYTES},
        }

    # -- planning and starting -------------------------------------------------
    def _installed_by_key(self) -> dict[str, Any]:
        try:
            return {m.model_key: m for m in self._installed()}
        except Exception:
            return {}

    def _plan(self, request: RunRequest) -> dict[str, Any]:
        catalog = {t["key"] for t in task_catalog()}
        if request.tasks is None:
            selected = [t.key for t in ALL_TASKS if t.default]
        else:
            unknown = [k for k in request.tasks if k not in catalog]
            if unknown:
                raise BenchmarkError(tr("Unknown tasks: {names}.", names=", ".join(unknown)))
            selected = list(dict.fromkeys(request.tasks))
        if not selected and not request.custom_tasks:
            raise BenchmarkError(tr("Choose at least one task."))
        choices = self._installed_by_key()
        models: list[dict[str, Any]] = []
        for key in request.models:
            if is_cloud(key):
                try:
                    provider, _ = parse_key(key)
                except ValueError as exc:
                    raise BenchmarkError(str(exc)) from exc
                models.append({"model_key": key, "label": label_of(key), "cloud": True, "vision": bool(provider.vision),
                               "tool_use": True, "info": {"provider": provider.id}})
                continue
            row = choices.get(key)
            if row is None:
                raise BenchmarkError(tr("{model} is not installed. Choose a model from the list.", model=key), code="unknown_model", status=409)
            models.append({
                "model_key": key, "label": row.display_name or key, "cloud": False, "vision": bool(row.vision),
                "tool_use": bool(row.tool_use),
                "info": {"params": row.params_string, "quant": row.quant, "size_bytes": row.size_bytes,
                         "architecture": row.architecture, "reasoning": bool(getattr(row, "reasoning", False)),
                         "max_context": row.max_context_length},
            })
        wanted = request.context or DEFAULT_CONTEXT
        context = max(wanted, 2 * request.max_tokens)
        local_ceilings = [int(m["info"]["max_context"]) for m in models
                          if not m["cloud"] and m["info"].get("max_context")]
        if local_ceilings:
            # The same window is asked of every model: use the smallest the selected
            # local models can hold rather than failing the larger one at load time.
            context = min(context, min(local_ceilings))
        context = -(-context // 1024) * 1024
        if local_ceilings:
            context = min(context, min(local_ceilings))
        settings = {
            "temperature": request.temperature, "seed": request.seed, "max_tokens": request.max_tokens, "context": context,
            "timeout_scale": request.timeout_scale, "live": request.live, "suite": {"id": SUITE_ID, "version": SUITE_VERSION},
            "cloud_sampling": "provider default" if any(m["cloud"] for m in models) else None,
        }
        return {"models": models, "tasks": selected, "settings": settings, "context": context}

    def _loaded_to_unload(self, keys: list[str], confirm: bool) -> list[dict[str, Any]]:
        needs_lmstudio = any(key not in NATIVE_KEYS for key in keys)
        if not keys:
            return []
        if not self._local.is_available() and (not needs_lmstudio or not self._local.ensure_server()):
            if not needs_lmstudio:
                return []
            raise BenchmarkError(tr("LM Studio's local server is not running and could not be started."), code="offline", status=503)
        loaded = [{"instance_id": i.instance_id, "model_key": i.model_key} for i in self.runtime.list_loaded()]
        if loaded and not confirm:
            raise BenchmarkError(tr("LM Studio already holds models. To measure one model at a time they have to be unloaded."),
                                 code="needs_unload", status=409, loaded=loaded)
        return loaded

    def _task_rows(self, request: RunRequest, selected: list[str], folder: Path, session_id: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for key in selected:
            task = task_for(key)
            if task is None:
                continue
            data = task.to_dict()
            rows.append({**data, "key": task.key})
        uploads = folder / "uploads"
        for index, custom in enumerate(request.custom_tasks, start=1):
            if not custom.data_b64.strip():
                raise BenchmarkError(tr("Custom task {n} has no file.", n=index))
            try:
                payload = base64.b64decode(custom.data_b64, validate=True)
            except Exception as exc:
                raise BenchmarkError(tr("Custom task {n}: the file could not be decoded.", n=index)) from exc
            if len(payload) > CUSTOM_BYTES:
                raise BenchmarkError(tr("Custom task {n} is larger than {mb} MB.", n=index, mb=CUSTOM_BYTES // (1024 * 1024)))
            mime = (custom.mime or "").lower()
            filename = custom.filename or f"input-{index}"
            ext = file_ext_for(mime, filename)
            uploads.mkdir(parents=True, exist_ok=True)
            target = uploads / f"{index:02d}-{safe_name(Path(filename).stem, 30)}{ext}"
            target.write_bytes(payload)
            is_video = mime.startswith("video/") or ext in (".mp4", ".webm", ".mov", ".mkv")
            kind = "vision_upload_video" if is_video else "vision_upload_image"
            expected = custom.expected.strip()
            key = f"custom_{index}"
            spec: dict[str, Any] = {
                "expected": expected, "manual": not expected, "check": "custom", "mime": mime,
                "filename": filename, "inputs": [] if is_video else [{"name": filename, "path": _rel(folder, target), "kind": "image"}],
            }
            if is_video:
                spec["video"] = _rel(folder, target)
            prompt = custom.prompt.strip() or "Describe what is shown and point out anything important or wrong. Answer precisely."
            rows.append({
                "key": key, "area": "vision", "kind": kind, "title": custom.title.strip() or filename, "hint": "Custom input",
                "prompt": prompt, "timeout_s": 180, "needs": ["vision"], "spec": spec, "default": True,
            })
        return rows

    def start(self, request: RunRequest) -> str:
        with self._lock:
            running = self.busy() or self.other_busy()
            if running:
                raise BenchmarkError(tr("Another run is working: stop it, or wait for it to finish."), code="busy", status=409, run=running)
            plan = self._plan(request)
            cloud = [m["model_key"] for m in plan["models"] if m["cloud"]]
            if cloud and not request.confirm_cloud:
                raise BenchmarkError(tr("Cloud models send the task content to their provider and are paid by the answer."),
                                     code="needs_cloud", status=409, cloud=cloud)
            local_keys = [m["model_key"] for m in plan["models"] if not m["cloud"]]
            loaded = self._loaded_to_unload(local_keys, request.confirm_unload)
            session_id = new_session_id()
            folder = self._root / session_id
            folder.mkdir(parents=True, exist_ok=True)
            try:
                task_rows = self._task_rows(request, plan["tasks"], folder, session_id)
                if not task_rows:
                    raise BenchmarkError(tr("Choose at least one task."))
                environment = {**self._environment(), "tools": self.tools_snapshot(),
                               "suite": {"id": SUITE_ID, "version": SUITE_VERSION}, "folder": str(folder)}
                title = request.title.strip() or self._default_title(plan["models"])
                self.store.create_session(
                    session_id, title=title, settings=plan["settings"], environment=environment,
                    total=len(task_rows) * len(plan["models"]),
                )
                for position, model in enumerate(plan["models"]):
                    self.store.add_model(session_id, model, position)
                for position, task in enumerate(task_rows):
                    self.store.add_task(session_id, position, task)
            except Exception:
                shutil.rmtree(folder, ignore_errors=True)
                raise
            self._launch(session_id, unload_first=bool(loaded))
        log_event(log, "benchmark session started", session=session_id, models=len(plan["models"]), tasks=len(task_rows))
        return session_id

    @staticmethod
    def _default_title(models: list[dict[str, Any]]) -> str:
        names = [m["label"] for m in models]
        return " · ".join(names[:3]) + (f" +{len(names) - 3}" if len(names) > 3 else "")

    def _launch(self, session_id: str, *, unload_first: bool) -> None:
        active = _Active(session_id)
        active.thread = threading.Thread(target=self._work, args=(active, unload_first), daemon=True, name=f"benchmark-{session_id}")
        self._active[session_id] = active
        self.store.update_session(session_id, status="running", started_at=self.store.get_session(session_id)["started_at"] or utcnow(),
                                  finished_at=None, note="")
        self._publish("benchmark.session", {"session_id": session_id, "status": "running"})
        active.thread.start()

    def stop(self, session_id: str) -> bool:
        with self._lock:
            active = self._active.get(session_id)
        if active is not None and active.thread is not None and active.thread.is_alive():
            active.control.cancel.set()
            active.control.kill_all()
            self.store.update_session(session_id, status="stopping", note="stopping")
            self._publish("benchmark.session", {"session_id": session_id, "status": "stopping"})
            return True
        return False

    def pause(self, session_id: str) -> bool:
        with self._lock:
            active = self._active.get(session_id)
        if active is not None and active.thread is not None and active.thread.is_alive():
            active.control.pause.set()
            # Blender has no cancellation callback: stop its process so Pause does not
            # wait for a long render that will be discarded anyway.
            active.control.kill_all()
            self.store.update_session(session_id, status="pausing", note="pausing: the current test stops and is rerun on resume")
            self._publish("benchmark.session", {"session_id": session_id, "status": "pausing"})
            return True
        return False

    def resume(self, session_id: str, *, confirm_unload: bool = False) -> None:
        with self._lock:
            session = self.store.get_session(session_id)
            if session is None:
                raise BenchmarkError(tr("This session does not exist."), code="missing", status=404)
            if self.busy() or self.other_busy():
                raise BenchmarkError(tr("Another run is working: stop it, or wait for it to finish."), code="busy", status=409,
                                     run=self.busy() or self.other_busy())
            if session["status"] in ("queued", "running", "pausing", "stopping"):
                raise BenchmarkError(tr("This session is still working."), code="state", status=409)
            if self.store.count_results(session_id) >= int(session["total"]) and not self._errors(session_id):
                raise BenchmarkError(tr("Every test has a result: there is nothing left to run."), code="complete", status=409)
            models = self.store.models(session_id)
            local = [m["model_key"] for m in models if not m["cloud"]]
            loaded = self._loaded_to_unload(local, confirm_unload)
            self.store.clear_errors(session_id)
            for model in models:
                if model["status"] in ("failed", "paused", "stopped", "running"):
                    self.store.update_model(session_id, model["model_key"], status="pending", error=None, finished_at=None)
            self._launch(session_id, unload_first=bool(loaded))

    def _errors(self, session_id: str) -> int:
        return sum(1 for r in self.store.results(session_id) if r.get("status") == "error")

    def delete(self, session_id: str) -> bool:
        with self._lock:
            active = self._active.get(session_id)
            if active is not None and active.thread is not None and active.thread.is_alive():
                raise BenchmarkError(tr("This session is working: stop it first."), code="busy", status=409)
            self._active.pop(session_id, None)
            existed = self.store.delete_session(session_id)
        if existed:
            shutil.rmtree(self._root / session_id, ignore_errors=True)
        return existed

    def shutdown(self) -> None:
        """Kill whatever a closing app left running (browser, Blender, code child)."""
        with self._lock:
            actives = list(self._active.values())
        for active in actives:
            active.control.cancel.set()
            active.control.kill_all()
        for active in actives:
            if active.thread is not None and active.thread.is_alive():
                active.thread.join(timeout=5.0)

    def report(self, session_id: str) -> dict[str, Any] | None:
        report = build_report(self.store, session_id)
        if report is None:
            return None
        report["busy"] = self.busy() or self.other_busy()
        report["session"]["active"] = bool(self.busy() == session_id)
        report["browser"] = self.browser_env.status()
        return report

    def session_file(self, session_id: str, raw_path: str) -> Path | None:
        """A file of a session's folder (artifacts, screenshots, uploads), never outside it."""
        if SESSION_ID.fullmatch(session_id) is None or self.store.get_session(session_id) is None:
            return None
        try:
            base = inside(self._root, session_id)
        except ValueError:
            return None
        if not base.is_dir():
            return None
        try:
            target = inside(base, raw_path)
        except ValueError:
            return None
        return target if target.is_file() else None

    # -- the work ----------------------------------------------------------------
    def _work(self, active: _Active, unload_first: bool) -> None:
        session_id = active.session_id
        session = self.store.get_session(session_id)
        assert session is not None
        settings = session["settings"] or {}
        tasks = self.store.tasks(session_id)
        models = self.store.models(session_id)
        folder = self._root / session_id
        control = active.control
        tools = self.tools_snapshot()
        manager: Any = None
        fixture: fixtures.FixtureServer | None = None
        status, note = "done", ""
        try:
            # Assets: the screenshots the vision and dashboard tasks share, made once for every model.
            has_assets = any(vision_runner._needs_assets(t) for t in tasks) or any(t.get("kind") == "vision_upload_video" for t in tasks)
            if has_assets:
                try:
                    vision_runner.prepare_assets(
                        tasks, folder, self.browser_env, cancelled=control.stop_requested,
                        on_spec=lambda key, spec: self.store.update_task_spec(session_id, key, spec),
                        on_host=lambda host: control.register(host.kill),
                    )
                except BrowserUnavailable as exc:
                    for task in tasks:
                        if vision_runner._needs_assets(task):
                            spec = dict(task.get("spec") or {})
                            spec["asset_error"] = f"browser_missing: {exc}"
                            task["spec"] = spec
                            self.store.update_task_spec(session_id, task["key"], spec)
                control.check()
                tasks = self.store.tasks(session_id)

            needs_fixture = any(t.get("kind") in ("agent_browser", "agent_browser_form", "agent_api") for t in tasks)
            fixture_url = ""
            if needs_fixture:
                fixture = fixtures.FixtureServer().start()
                fixture_url = fixture.url
            slots = {
                f"m{position}": ModelSlot(label=m["label"], model_key=m["model_key"], context_length=int(settings["context"]),
                                          loading_policy=LoadingPolicy.UNLOAD_AFTER_USE)
                for position, m in enumerate(models)
            }
            manager = self._gateway(slots, lambda topic, payload: self._publish("benchmark.model", {"session_id": session_id, **payload}))
            if unload_first:
                self._unload_foreign(session_id)
            for position, model in enumerate(models):
                control.check()
                done = {key for key in self._result_keys(session_id, model["model_key"])}
                if all(t["key"] in done for t in tasks):
                    self.store.update_model(session_id, model["model_key"], status="done", finished_at=model.get("finished_at") or utcnow())
                    continue
                try:
                    self._run_model(active, session, model, f"m{position}", tasks, settings, manager, folder, fixture_url, tools, control)
                except (_Stopped, _Paused):
                    self.store.update_model(session_id, model["model_key"], status="paused" if control.pause.is_set() else "stopped",
                                            finished_at=None)
                    raise
            models = self.store.models(session_id)
            done_all = self.store.count_results(session_id) >= int(session["total"])
            if control.cancel.is_set():
                status = "done" if done_all else "stopped"
            elif control.pause.is_set():
                status = "done" if done_all else "paused"
            else:
                states = [m["status"] for m in models]
                status = "failed" if states and all(s == "failed" for s in states) else "done"
        except _Stopped:
            status = "stopped"
        except _Paused:
            status = "paused"
        except Exception as exc:
            log.exception("benchmark session crashed")
            status, note = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            if fixture is not None:
                fixture.stop()
            if manager is not None:
                with contextlib.suppress(Exception):
                    manager.close()
            finished = status in ("done", "failed")
            self.store.update_session(
                session_id, status=status, finished_at=utcnow() if finished else None, note=note,
                done=self.store.count_results(session_id),
            )
            self._publish("benchmark.session", {"session_id": session_id, "status": status, "note": note})
            if status == "done":
                self._notify(tr("Benchmark complete"), tr("{n} tests are in the report.", n=self.store.count_results(session_id)))
            elif status == "failed":
                self._notify(tr("The Benchmark session failed"), note[:160])
            log_event(log, "benchmark session ended", session=session_id, status=status)

    def _notify(self, title: str, body: str) -> None:
        self.bus.publish("notify", {"title": title, "body": body})

    def _unload_foreign(self, session_id: str) -> None:
        for instance in self.runtime.list_loaded():
            with contextlib.suppress(Exception):
                self.runtime.unload(instance.instance_id)
                self._publish("benchmark.model", {"session_id": session_id, "topic": "model.switch", "phase": "unloaded",
                                                  "model": instance.model_key})

    def _result_keys(self, session_id: str, model_key: str) -> set[str]:
        return {r["task_key"] for r in self.store.results(session_id, model_key=model_key)}

    def _needs(self, task: dict[str, Any]) -> set[str]:
        key = str(task.get("key") or "")
        definition = task_for(key)
        if definition is not None:
            return set(definition.needs)
        return {"vision"} if key.startswith("custom_") else set()

    def _skip_reason(self, task: dict[str, Any], model: dict[str, Any], tools: dict[str, Any]) -> tuple[str, str] | None:
        needs = self._needs(task)
        spec = task.get("spec") or {}
        if "vision" in needs and not model.get("vision"):
            return "model_cannot_see", "This model cannot see pictures."
        if ("agent" in needs or "tools" in needs) and not model.get("tool_use"):
            return "model_has_no_tools", "This model is not marked as supporting tool calls."
        if "blender" in needs and not (tools.get("blender") or {}).get("ok"):
            return "blender_missing", "Blender was not found. Set its executable in the Benchmark settings."
        if "browser" in needs and not (tools.get("browser") or {}).get("ready"):
            return "browser_missing", str((tools.get("browser") or {}).get("detail") or "The browser engine is not ready.")
        if "node" in needs and not tools.get("node"):
            return "node_missing", "Node.js was not found."
        error = str(spec.get("asset_error") or "")
        if error == "ffmpeg_not_found":
            return "ffmpeg_not_found", "FFmpeg is needed to sample the frames of a video."
        if spec.get("asset_error"):
            return "asset_missing", str(spec.get("asset_error"))[:300]
        return None

    def _run_model(self, active: _Active, session: dict[str, Any], model: dict[str, Any], slot: str, tasks: list[dict[str, Any]],
                   settings: dict[str, Any], manager: Any, folder: Path, fixture_url: str, tools: dict[str, Any],
                   control: _Control) -> None:
        session_id, key = session["id"], model["model_key"]
        done = self._result_keys(session_id, key)
        pending = [t for t in tasks if t["key"] not in done]
        if not pending:
            self.store.update_model(session_id, key, status="done", finished_at=utcnow())
            return
        self.store.update_model(session_id, key, status="running", started_at=utcnow(), error=None)
        self._publish("benchmark.model", {"session_id": session_id, "topic": "benchmark.model", "phase": "start", "model": key})
        waited = time.perf_counter()
        try:
            lease = manager.acquire(slot)
        except Exception as exc:
            message = str(exc)
            log.warning("benchmark: could not load %s: %s", key, message)
            self.store.update_model(session_id, key, status="failed", finished_at=utcnow(), error=message[:600])
            self._publish("benchmark.model", {"session_id": session_id, "topic": "benchmark.model", "phase": "failed",
                                              "model": key, "message": message})
            return
        self.store.update_model(session_id, key, context_granted=lease.context_length, load_seconds=round(time.perf_counter() - waited, 2))
        try:
            for task in pending:
                control.check()
                skip = self._skip_reason(task, model, tools)
                if skip is not None:
                    result = self._skip_result(task, *skip)
                else:
                    self._publish("benchmark.task", {"session_id": session_id, "model": key, "task": task["key"], "phase": "start",
                                                     "title": task["title"]})
                    result = self._run_task(active, session, model, task, lease, settings, folder, fixture_url, tools)
                control.check()
                self._save_result(session_id, key, task, result)
                self._publish("benchmark.task", {
                    "session_id": session_id, "model": key, "task": task["key"], "phase": "done", "status": result["status"],
                    "auto_score": result.get("auto_score"), "done": self.store.count_results(session_id), "total": session["total"],
                })
            self.store.update_model(session_id, key, status="done", finished_at=utcnow())
        finally:
            with contextlib.suppress(Exception):
                manager.release(slot)

    def _save_result(self, session_id: str, model_key: str, task: dict[str, Any], result: dict[str, Any]) -> None:
        self.store.save_result(session_id, model_key, task["key"], result)
        self.store.update_session(session_id, done=self.store.count_results(session_id))

    def _skip_result(self, task: dict[str, Any], reason: str, detail: str) -> dict[str, Any]:
        verdict = v.skipped(reason, method="not run", detail=detail)
        return {"status": verdict["status"], "score": None, "auto_score": None, "verdict": verdict, "answer": "",
                "artifacts": {}, "log": {}, "duration_s": 0.0, "error": None}

    def _run_task(self, active: _Active, session: dict[str, Any], model: dict[str, Any], task: dict[str, Any], lease: Any,
                  settings: dict[str, Any], folder: Path, fixture_url: str, tools: dict[str, Any]) -> dict[str, Any]:
        session_id, model_key, task_key = session["id"], model["model_key"], task["key"]
        kind = task["kind"]
        workdir = folder / "models" / f"{safe_name(model_key, 28)}-{hashlib.sha1(model_key.encode('utf-8')).hexdigest()[:8]}" / task_key
        # A retried task starts clean: an interrupted attempt must not leave files
        # (network.conf.bak, change.json, answer.json, renders, result.json) that the
        # next attempt could be credited for.
        if workdir.exists():
            shutil.rmtree(workdir, ignore_errors=True)
        workdir.mkdir(parents=True, exist_ok=True)
        timeout = float(task.get("timeout_s") or 180) * float(settings.get("timeout_scale") or 1.0)
        started = time.perf_counter()
        deadline = time.monotonic() + timeout
        caller = _Caller(self, active, session_id=session_id, model=model_key, task=task_key, lease=lease, settings=settings,
                         deadline=deadline)
        control = active.control
        spec = dict(task.get("spec") or {})

        def skip(reason: str, detail: str) -> dict[str, Any]:
            return self._skip_result(task, reason, detail)

        def timed_out(partial: dict[str, Any] | None = None) -> dict[str, Any]:
            detail = f"The task did not finish within {int(timeout)} s."
            verdict = v.failure("timeout", method=task["kind"], detail=detail, checks=[v.check("finished", False, "timeout")])
            artifacts = partial or {}
            return {"status": "failed", "score": 0.0, "auto_score": 0.0, "verdict": verdict, "answer": "",
                    "artifacts": artifacts, "log": {**caller.log(), "timed_out": True}, "duration_s": round(time.perf_counter() - started, 2),
                    "error": None}

        try:
            if kind in ("blender_script", "blender_material", "blender_scene", "blender_edit"):
                response = caller.complete([{"role": "user", "content": task["prompt"]}])
                answer = _message_text(response)
                code = blender_runner_code(answer)
                executable = str((tools.get("blender") or {}).get("path") or "")
                holder: list[int] = []
                remaining = max(10.0, deadline - time.monotonic())
                outcome = blender_runner.run(
                    task_def(task), code, workdir, executable, remaining,
                    on_process=lambda process: _register_process(control, process, holder),
                    on_close=lambda process: _forget_process(control, holder),
                    visible=bool(settings.get("live")),
                )
                verdict = blender_runner.judge(task_def(task), outcome)
                if tools.get("blender", {}).get("version"):
                    verdict["method"] = f"Blender {tools['blender']['version']}"
                artifacts = {
                    "script": code[:200000], "renders": [], "blend": None,
                    "stdout": (outcome.get("stdout") or "")[-3000:], "stderr": (outcome.get("stderr") or "")[-3000:],
                    "render_notes": (outcome.get("result") or {}).get("render_notes") or [],
                    "stats": verdict.get("stats"),
                }
                for name in ("perspective.png", "wireframe.png", "top.png"):
                    target = workdir / name
                    if target.is_file():
                        artifacts["renders"].append({"name": name.replace(".png", ""), "path": _rel(folder, target)})
                blend = workdir / "scene.blend"
                if blend.is_file():
                    artifacts["blend"] = _rel(folder, blend)
                return self._finish(started, verdict, answer, artifacts, caller, code=code)

            if kind in ("agent_browser", "agent_browser_external", "agent_browser_form", "agent_files", "agent_api"):
                workspace = workdir / "workspace"
                agent_runner.prepare_workspace(kind, workspace)
                if kind == "agent_browser":
                    spec["url"] = f"{fixture_url}/shop"
                elif kind == "agent_browser_form":
                    spec["url"] = f"{fixture_url}/support"
                elif kind == "agent_api":
                    spec["url"] = fixture_url
                prompt = task["prompt"].replace("{url}", str(spec.get("url") or ""))
                messages = agent_runner.build_messages(task, spec, prompt, workspace=workspace)
                database = workspace / "data" / "shop.db" if kind == "agent_api" else None
                toolbox = agent_runner.ToolBox(
                    workspace=workspace, workdir=workdir, session_dir=folder, browser_env=self.browser_env,
                    visible=bool(settings.get("live")), fixture_url=fixture_url, database_path=database,
                    cancelled=control.stop_requested, on_host=lambda host: control.register(host.kill),
                )
                toolbox.configure(agent_runner.tools_for(task))
                steps_record: list[dict[str, Any]] = []

                def on_step(step: dict[str, Any]) -> None:
                    steps_record.append(step)
                    payload = {"session_id": session_id, "model": model_key, "task": task_key, **step}
                    payload.setdefault("phase", "tool")
                    self._publish("benchmark.step", payload)

                def check_stop() -> None:
                    control.check()
                    if time.monotonic() > deadline:
                        raise _TimedOut()

                try:
                    run_result = agent_runner.run_loop(
                        messages, toolbox, caller.complete, max_steps=int(spec.get("max_steps") or 12),
                        check_stop=check_stop, on_step=on_step,
                    )
                except _TimedOut:
                    # Keep a screenshot of the state at the time limit so the person can see where it got stuck.
                    shot = toolbox.screenshot("timeout_state", timeout=8.0)
                    if shot:
                        timeout_step = {
                            "round": len(steps_record) + 1, "phase": "timeout", "tool": "timeout",
                            "result": "The task reached its time limit. This screenshot was taken at the moment it was stopped.",
                            "screenshot": shot,
                        }
                        steps_record.append(timeout_step)
                        payload = {"session_id": session_id, "model": model_key, "task": task_key, **timeout_step}
                        self._publish("benchmark.step", payload)
                    partial = self._agent_artifacts(run_result=None, steps=steps_record, spec=spec, workdir=workdir, folder=folder,
                                                    prompt=prompt, answer="", messages=messages, completed=False)
                    toolbox.close()
                    return timed_out(partial)
                finally:
                    toolbox.close()
                verdict = agent_runner.judge(task_def(task), spec, answer=run_result["answer"], workspace=workspace,
                                             steps=run_result["steps"], completed=run_result["completed"])
                artifacts = self._agent_artifacts(run_result=run_result, steps=run_result["steps"], spec=spec, workdir=workdir,
                                                  folder=folder, prompt=prompt, answer=run_result["answer"], messages=run_result["messages"],
                                                  completed=run_result["completed"])
                return self._finish(started, verdict, run_result["answer"], artifacts, caller)

            if kind in ("design_html", "design_html_from_image", "design_html_interactive"):
                if kind == "design_html_from_image":
                    messages = vision_runner.build_messages(task, spec, folder)
                else:
                    messages = [{"role": "user", "content": task["prompt"]}]
                response = caller.complete(messages)
                answer = _message_text(response)
                html = design_runner.html_from_reply(answer)
                if "<" not in html or len(html.strip()) < 40:
                    verdict = v.failure("no_html", method="headless browser", detail="The reply held no HTML document.",
                                        checks=[v.check("html_document", False, "no HTML found")])
                    return self._finish(started, verdict, answer, {"html": html[:4000]}, caller)
                outcome = design_runner.render_html(
                    html, workdir, folder, self.browser_env, cancelled=control.stop_requested,
                    on_host=lambda host: control.register(host.kill),
                    check_widget=(kind == "design_html_interactive"),
                    deadline=deadline,
                )
                control.check()
                if outcome.get("browser_missing"):
                    return skip("browser_missing", str(outcome.get("error") or ""))
                if time.monotonic() > deadline:
                    return timed_out({
                        "html": html[:600000], "screenshots": outcome.get("screenshots") or {},
                        "console": (outcome.get("console") or [])[:100], "external": outcome.get("external") or [],
                        "error": outcome.get("error"),
                    })
                verdict = design_runner.judge_html(task_def(task), outcome)
                artifacts = {
                    "html": html[:600000], "screenshots": outcome.get("screenshots") or {}, "console": (outcome.get("console") or [])[:100],
                    "external": outcome.get("external") or [], "widget": outcome.get("widget"),
                    "dom": {"title": (outcome.get("dom") or {}).get("title"), "text": ((outcome.get("dom") or {}).get("text") or "")[:6000],
                            "buttons": (outcome.get("dom") or {}).get("buttons"), "headings": (outcome.get("dom") or {}).get("headings")},
                    "mobile": outcome.get("mobile"), "error": outcome.get("error"),
                }
                return self._finish(started, verdict, answer, artifacts, caller)

            if kind in ("code_python", "code_js"):
                response = caller.complete([{"role": "user", "content": task["prompt"]}])
                answer = _message_text(response)
                remaining = max(10.0, deadline - time.monotonic())
                outcome = design_runner.run_code_task(task_def(task), answer, workdir, cancelled=control.stop_requested,
                                                      timeout=remaining)
                control.check()
                return self._finish(started, outcome["verdict"], answer, outcome["artifacts"], caller)

            if kind in ("vision_image", "vision_frames", "vision_upload_image", "vision_upload_video"):
                messages = vision_runner.build_messages(task, spec, folder)
                response = caller.complete(messages, max_tokens=min(int(settings["max_tokens"]), 2048))
                answer = _message_text(response)
                verdict = vision_runner.judge(task_def(task), spec, answer)
                artifacts = {"inputs": spec.get("inputs") or [], "parsed": verdict.get("extracted"), "expected": verdict.get("expected"),
                             "boxes": verdict.get("boxes") or []}
                return self._finish(started, verdict, answer, artifacts, caller)

            verdict = v.failure("unknown_kind", method=task["kind"], detail=f"The task kind {kind} is not known.")
            return self._finish(started, verdict, "", {}, caller)
        except (_Stopped, _Paused):
            raise
        except _TimedOut:
            return timed_out()
        except BrowserUnavailable as exc:
            return skip("browser_missing", str(exc))
        except Exception as exc:
            log.exception("benchmark task crashed")
            detail = f"{type(exc).__name__}: {exc}"
            verdict = v.failure("error", method=task["kind"], detail=detail[:1000], status="error")
            return {"status": "error", "score": None, "auto_score": None, "verdict": verdict, "answer": "",
                    "artifacts": {}, "log": caller.log(), "duration_s": round(time.perf_counter() - started, 2), "error": detail[:1000]}

    def _finish(self, started: float, verdict: dict[str, Any], answer: str, artifacts: dict[str, Any], caller: _Caller,
                **extra: Any) -> dict[str, Any]:
        status = str(verdict.get("status") or "failed")
        score = verdict.get("score")
        result = {
            "status": status, "score": score, "auto_score": score, "verdict": verdict, "answer": answer,
            "artifacts": artifacts, "log": caller.log(), "duration_s": round(time.perf_counter() - started, 2),
            "error": verdict.get("detail") if status == "error" else None,
        }
        return result

    def _agent_artifacts(self, *, run_result: dict[str, Any] | None, steps: list[dict[str, Any]], spec: dict[str, Any],
                         workdir: Path, folder: Path, prompt: str, answer: str, messages: list[dict[str, Any]], completed: bool) -> dict[str, Any]:
        log_file = workdir / "agent_log.json"
        with contextlib.suppress(OSError):
            log_file.write_text(json.dumps({"prompt": prompt, "answer": answer, "steps": steps, "messages": messages},
                                           ensure_ascii=False, default=str), encoding="utf-8")
        return {
            "steps": steps, "final": answer, "completed": completed, "prompt": prompt,
            "rounds": int(run_result.get("rounds") or 0) if run_result else len({s.get("round") for s in steps}),
            "usage": run_result.get("usage") if run_result else None,
            "log_file": _rel(folder, log_file) if log_file.is_file() else None,
        }


def _register_process(control: _Control, process: Any, holder: list[int]) -> None:
    def killer() -> None:
        from agentfit.benchmark.exec import kill_tree

        kill_tree(process)

    holder.append(control.register(killer))


def _forget_process(control: _Control, holder: list[int]) -> None:
    if holder:
        control.unregister(holder[0])


def task_def(task: dict[str, Any]):
    """The TaskDef the executors expect, from the row stored in the session."""
    definition = task_for(str(task.get("key") or ""))
    if definition is not None:
        return definition
    from agentfit.benchmark.tasks import TaskDef

    area = str(task.get("area") or "vision")
    spec = task.get("spec") or {}
    return TaskDef(key=str(task["key"]), area=area, kind=str(task["kind"]), title=str(task.get("title") or ""), hint="",
                   prompt=str(task.get("prompt") or ""), timeout_s=int(task.get("timeout_s") or 180),
                   needs=("vision",), spec=spec)


def _is_blender_53(version: str | None) -> bool:
    """``5.3`` or ``5.3.x``; a future 5.30 is not 5.3."""
    return bool(version and (version == "5.3" or version.startswith("5.3.")))


def blender_runner_code(answer: str) -> str:
    from agentfit.benchmark.exec import code_from_reply

    code = code_from_reply(answer, ("python", "py"))
    return code.strip() + "\n"
