"""Local Qwen4 Compact chat using the isolated Strata installation.

Keeps one persistent ``strata_worker.py --serve`` process alive across turns and
tool rounds so ``strata-q4-lite.exe`` loads the model and PLE table once, reuses
the KV cache prefix, cancels promptly with ``STOP``, and releases GPU/RAM cleanly
on unload, idle timeout, or app shutdown.
"""

from __future__ import annotations

import atexit
import contextlib
import ctypes
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import weakref
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any

from agentfit.i18n import tr
from agentfit.lmstudio.models import InstalledModel
from agentfit.runtime import RuntimeUnavailable
from agentfit.strata_worker import DEFAULT_IDLE_SECONDS, image_urls

KEY = "qwen4-35b-a3b-strata"
CONTEXT = 524_288
LABEL = "Qwen4 35B-A3B Compact · Strata"
COMPACT = "Qwen4-35B-A3B-Compact.strata"
PLE = "Qwen4-35B-A3B-PLE-Q4.gguf"
VISION = "Qwen4-35B-A3B-Vision.strata"
VISION_BYTES = 893_190_144
COMPACT_BYTES = 11_489_329_152
PLE_BYTES = 11_520_226_288
DEFAULT_ROOTS = (
    Path("D:/Models/Qwen4-Strata-512K"),
    Path("F:/MODELLILOCALI/Qwen4-Strata-512K"),
    Path("D:/workspace/Qwen4-Strata-512K"),
)
DEFAULT_PLE_ROOTS = (
    Path("D:/Models/strata-engine/Qwen4-35B-A3B-Strata"),
    Path("F:/MODELLILOCALI/strata-engine/Qwen4-35B-A3B-Strata"),
)
# LM Studio/Bionic refuses to index a models folder with more than 7000 entries, so the
# Python control environments and engines live in a sibling runtime folder on a clean
# install. Older layouts that kept them beside the model remain supported.
DEFAULT_RUNTIME_ROOTS = (
    Path("D:/Models-Runtime/Qwen4-Strata-512K"),
    Path("F:/MODELLILOCALI-Runtime/Qwen4-Strata-512K"),
)
RUNTIME_PAIRS = (
    ("runtime-0.1.79", "control-0.1.80"),
    ("runtime-0.1.77", "control-0.1.77"),
    ("runtime", "control"),
)
WORKER_READY_TIMEOUT = 60.0
CANCEL_ACK_TIMEOUT = 6.0
SHUTDOWN_WAIT_TIMEOUT = 15.0


@lru_cache(maxsize=4)
def _engine_has_vision(engine: Path, modified_at: int) -> bool:
    try:
        probe = subprocess.run(
            [str(engine), "--features"],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=True,
        )
        return "vision=1" in probe.stdout.split()
    except (OSError, subprocess.SubprocessError):
        return False


def _vision_file(engine: Path, root: Path) -> Path | None:
    vision = root / VISION
    try:
        if vision.stat().st_size == VISION_BYTES and _engine_has_vision(engine, engine.stat().st_mtime_ns):
            return vision
    except OSError:
        pass
    return None


def safe_context(usable_vram_gb: float | None) -> int:
    """The largest Strata window this PC was measured to survive.

    Strata allocates its KV cache itself: the model gateway cannot lower it the way it
    does for an LM Studio model. On a 16 GB card a 512K window filled the driver's
    shared memory, raised a Windows watchdog (LiveKernelEvent 141) and rebooted the PC.
    Stay at 128K up to 18 GB of usable VRAM; larger cards may go higher.
    """
    if usable_vram_gb is None or usable_vram_gb <= 0:
        return 131_072
    if usable_vram_gb < 12:
        return 32_768
    if usable_vram_gb < 18:
        return 131_072
    if usable_vram_gb < 28:
        return 262_144
    return CONTEXT


def is_ple_table(model: InstalledModel) -> bool:
    return model.model_key == KEY or is_ple_key(model.model_key) or (model.filename or "").casefold() == PLE.casefold()


def is_ple_key(key: str) -> bool:
    key = key.casefold()
    return "qwen4-35b-a3b-ple" in key


def _configured_idle_seconds() -> float:
    raw = os.environ.get("WILLITRUN_STRATA_IDLE_SECONDS")
    if not raw:
        return DEFAULT_IDLE_SECONDS
    try:
        return max(0.0, float(raw))
    except ValueError:
        return DEFAULT_IDLE_SECONDS


def _roots() -> tuple[Path, ...]:
    configured = os.environ.get("WILLITRUN_STRATA_DIR")
    if configured:
        return (Path(configured).expanduser().resolve(),)
    if sys.platform != "win32":
        return ()
    return tuple(root.expanduser().resolve() for root in DEFAULT_ROOTS)


def _runtime_bases(root: Path) -> tuple[Path, ...]:
    configured = os.environ.get("WILLITRUN_STRATA_RUNTIME_DIR")
    if configured:
        return (Path(configured).expanduser().resolve(),)
    seen: list[Path] = []
    for base in (root, *DEFAULT_RUNTIME_ROOTS):
        resolved = base.expanduser().resolve()
        if resolved not in seen:
            seen.append(resolved)
    return tuple(seen)


class _WorkerJob:
    """Windows Job Object with KILL_ON_JOB_CLOSE so the worker never outlives the core."""

    def __init__(self) -> None:
        self._handle = None
        if os.name != "nt":
            return
        try:
            from ctypes import wintypes

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)

            class _IoCounters(ctypes.Structure):
                _fields_ = [(n, ctypes.c_ulonglong) for n in (
                    "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                    "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
                )]

            class _BasicLimits(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_longlong),
                    ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD),
                ]

            class _ExtendedLimits(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", _BasicLimits),
                    ("IoInfo", _IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            k32.CreateJobObjectW.restype = wintypes.HANDLE
            k32.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
            k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD)
            k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
            k32.CloseHandle.argtypes = (wintypes.HANDLE,)
            job = k32.CreateJobObjectW(None, None)
            if not job:
                return
            info = _ExtendedLimits()
            info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
                k32.CloseHandle(job)
                return
            self._k32 = k32
            self._handle = job
        except OSError:
            self._handle = None

    def assign(self, process: Any) -> None:
        if not self._handle:
            return
        handle = getattr(process, "_handle", None)
        if handle:
            with contextlib.suppress(OSError):
                self._k32.AssignProcessToJobObject(self._handle, int(handle))

    def close(self) -> None:
        if self._handle:
            with contextlib.suppress(OSError):
                self._k32.CloseHandle(self._handle)
            self._handle = None


class _WorkerSession:
    """One live persistent ``strata_worker.py --serve`` process and its event pump."""

    def __init__(
        self,
        process: Any,
        state_dir: Path,
        log_path: Path,
        log_handle: Any,
        key: tuple[Path, Path, Path, Path, str | None],
        job: _WorkerJob | None,
    ) -> None:
        self.process = process
        self.state_dir = state_dir
        self.log_path = log_path
        self._log_handle = log_handle
        self.key = key
        self._job = job
        self.events: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self._io_lock = threading.Lock()
        self._reader = threading.Thread(target=self._pump, daemon=True, name="strata-worker-read")
        self._reader.start()

    def _pump(self) -> None:
        stdout = self.process.stdout
        try:
            if stdout is not None:
                for raw in stdout:
                    line = raw.strip()
                    if not line:
                        continue
                    try:
                        self.events.put(json.loads(line))
                    except ValueError:
                        continue
        finally:
            self.events.put(None)

    def is_alive(self) -> bool:
        return self.process.poll() is None

    def send(self, payload: dict[str, Any]) -> None:
        line = json.dumps(payload, ensure_ascii=True) + "\n"
        with self._io_lock:
            stdin = self.process.stdin
            if stdin is None:
                raise OSError("Worker stdin is closed")
            stdin.write(line)
            stdin.flush()

    def read_log_tail(self, limit: int = 1200) -> str:
        try:
            text = self.log_path.read_text(encoding="utf-8", errors="replace").strip()
            return text[-limit:]
        except OSError:
            return ""

    def close(self, *, force: bool = False) -> None:
        try:
            if self.process.poll() is None:
                if not force:
                    try:
                        self.send({"cmd": "shutdown"})
                        with self._io_lock:
                            if self.process.stdin is not None:
                                self.process.stdin.close()
                        self.process.wait(timeout=SHUTDOWN_WAIT_TIMEOUT)
                    except (OSError, ValueError, subprocess.TimeoutExpired):
                        self.process.kill()
                        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                            self.process.wait(timeout=5)
                else:
                    self.process.kill()
                    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                        self.process.wait(timeout=5)
        finally:
            for stream in (self.process.stdin, self.process.stdout):
                if stream is not None:
                    with contextlib.suppress(OSError):
                        stream.close()
            if self._log_handle is not None:
                with contextlib.suppress(OSError):
                    self._log_handle.close()
                self._log_handle = None
            if self._job is not None:
                self._job.close()
                self._job = None
            shutil.rmtree(self.state_dir, ignore_errors=True)


def _close_weak(ref: weakref.ReferenceType[StrataChat]) -> None:
    instance = ref()
    if instance is not None:
        instance.close()


class StrataChat:
    def __init__(self, *, idle_seconds: float | None = None) -> None:
        self._gpu = threading.Lock()
        self._worker_lock = threading.Lock()
        self._worker: _WorkerSession | None = None
        self._idle_seconds = idle_seconds
        atexit.register(_close_weak, weakref.ref(self))

    def _files(self) -> tuple[Path, Path, Path, Path] | None:
        for root in _roots():
            model = root / COMPACT
            tokenizer = root / "tokenizer"
            try:
                if model.stat().st_size != COMPACT_BYTES or not all(
                    (tokenizer / name).is_file()
                    for name in ("vocab.json", "merges.txt", "tokenizer.json", "token_type.json", "chat_template.jinja")
                ):
                    continue
            except OSError:
                continue
            bases = _runtime_bases(root)
            for runtime_name, control_name in RUNTIME_PAIRS:
                python = next(
                    (base / control_name / "python" / "python.exe"
                     for base in bases
                     if (base / control_name / "python" / "python.exe").is_file()),
                    None,
                )
                engine = next(
                    (base / runtime_name / "strata-q4-lite.exe"
                     for base in bases
                     if (base / runtime_name / "strata-q4-lite.exe").is_file()),
                    None,
                )
                if python is None or engine is None:
                    continue
                for ple_root in (root, *DEFAULT_PLE_ROOTS):
                    ple = ple_root / PLE
                    try:
                        if ple.is_file() and ple.stat().st_size == PLE_BYTES:
                            return python, engine, model, ple
                    except OSError:
                        continue
        return None

    def installed(self) -> InstalledModel | None:
        files = self._files()
        if files is None:
            return None
        vision = _vision_file(files[1], files[2].parent) is not None
        return InstalledModel(
            model_key=KEY,
            display_name=LABEL,
            filename=COMPACT,
            format="strata",
            tool_use=True,
            vision=vision,
            size_bytes=files[2].stat().st_size,
            max_context_length=CONTEXT,
            specialties=["Blender", "Tool calling", *(["Vision"] if vision else [])],
            estimated_tokens_per_second=155.0,
        )

    def is_loaded(self) -> bool:
        with self._worker_lock:
            return self._worker is not None and self._worker.is_alive()

    def unload(self) -> None:
        """Stop the resident Strata worker and release its GPU/RAM allocations."""
        self.close()

    def close(self) -> None:
        """Shut down the resident worker cleanly (safe to call multiple times)."""
        with self._worker_lock:
            worker = self._worker
            self._worker = None
        if worker is not None:
            worker.close()

    def _spawn_worker(
        self,
        files: tuple[Path, Path, Path, Path],
        default_vision: str | None,
    ) -> _WorkerSession:
        python, engine, model, ple = files
        state = Path(tempfile.mkdtemp(prefix="wir-strata-"))
        log_path = state / "worker.log"
        worker_script = Path(__file__).with_name("strata_worker.py")
        idle = _configured_idle_seconds() if self._idle_seconds is None else self._idle_seconds
        cmd = [
            str(python),
            "-I",
            "-B",
            str(worker_script),
            "--serve",
            str(state),
            str(engine),
            str(model),
            str(ple),
            "--idle-seconds",
            str(idle),
        ]
        if default_vision:
            cmd += ["--vision", default_vision]
        log_handle = log_path.open("wb")
        job = _WorkerJob()
        try:
            process = subprocess.Popen(
                cmd,
                cwd=state,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=log_handle,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError:
            log_handle.close()
            job.close()
            shutil.rmtree(state, ignore_errors=True)
            raise
        job.assign(process)
        return _WorkerSession(process, state, log_path, log_handle, (*files, default_vision), job)

    def _ensure_worker(
        self,
        files: tuple[Path, Path, Path, Path],
        default_vision: str | None,
        check_cancelled: Callable[[], None] | None,
    ) -> _WorkerSession:
        key = (*files, default_vision)
        old: _WorkerSession | None = None
        with self._worker_lock:
            if self._worker is not None and self._worker.is_alive() and self._worker.key == key:
                return self._worker
            old = self._worker
            self._worker = None
        if old is not None:
            old.close()

        session = self._spawn_worker(files, default_vision)
        deadline = time.monotonic() + WORKER_READY_TIMEOUT
        try:
            while True:
                if check_cancelled:
                    check_cancelled()
                if time.monotonic() >= deadline:
                    raise RuntimeUnavailable(tr("Qwen4 Strata did not finish starting in time."))
                try:
                    event = session.events.get(timeout=0.25)
                except queue.Empty:
                    if not session.is_alive():
                        detail = session.read_log_tail()
                        raise RuntimeUnavailable(detail or tr("Qwen4 Strata did not return an answer.")) from None
                    continue
                if event is None:
                    detail = session.read_log_tail()
                    raise RuntimeUnavailable(detail or tr("Qwen4 Strata did not return an answer."))
                if event.get("type") == "ready":
                    break
                if event.get("type") == "error" or "error" in event:
                    raise RuntimeUnavailable(str(event.get("error") or tr("Qwen4 Strata did not return an answer.")))
        except BaseException:
            session.close(force=True)
            raise

        with self._worker_lock:
            self._worker = session
        return session

    def _discard_worker(self, session: _WorkerSession, *, force: bool = False) -> None:
        with self._worker_lock:
            if self._worker is session:
                self._worker = None
        session.close(force=force)

    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 16_384,
        temperature: float | None = 0.2,
        context_length: int = CONTEXT,
        auto_context: bool = False,
        on_delta: Callable[[str, str], None] | None = None,
        on_context: Callable[[int, int], None] | None = None,
        check_cancelled: Callable[[], None] | None = None,
        tools: list[dict[str, Any]] | None = None,
        response_format: dict[str, Any] | None = None,
        sampling: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if response_format:
            raise RuntimeUnavailable(tr("Qwen4 Strata is available for text chat."))
        if not 0 < context_length <= CONTEXT:
            raise RuntimeUnavailable(tr("The requested context exceeds this model's maximum."))
        files = self._files()
        if files is None:
            raise RuntimeUnavailable(tr("The local Qwen4 Strata files are missing."))
        available_vision = _vision_file(files[1], files[2].parent)
        has_images = bool(image_urls(messages))
        if has_images and available_vision is None:
            raise RuntimeUnavailable(tr("The local Strata image reader is unavailable."))
        default_vision = str(available_vision) if available_vision is not None else None
        options = {
            "max_tokens": max_tokens,
            "temperature": temperature,
            "context": context_length,
            "auto_context": auto_context,
            "tools": tools,
            "sampling": sampling,
            "vision": default_vision if has_images else None,
        }

        while not self._gpu.acquire(timeout=0.25):
            if check_cancelled:
                check_cancelled()
        try:
            if check_cancelled:
                check_cancelled()
            return self._generate_with_recovery(files, default_vision, messages, options, on_delta, on_context, check_cancelled)
        finally:
            self._gpu.release()

    def _generate_with_recovery(
        self,
        files: tuple[Path, Path, Path, Path],
        default_vision: str | None,
        messages: list[dict[str, Any]],
        options: dict[str, Any],
        on_delta: Callable[[str, str], None] | None,
        on_context: Callable[[int, int], None] | None,
        check_cancelled: Callable[[], None] | None,
    ) -> dict[str, Any]:
        for attempt in range(2):
            reused = self.is_loaded()
            session = self._ensure_worker(files, default_vision, check_cancelled)
            emitted_delta = False
            req_id = uuid.uuid4().hex[:12]
            try:
                session.send({"cmd": "generate", "id": req_id, "messages": messages, **options})
            except OSError as exc:
                self._discard_worker(session, force=True)
                if reused and attempt == 0:
                    continue
                raise RuntimeUnavailable(str(exc)) from exc

            try:
                while True:
                    if check_cancelled:
                        check_cancelled()
                    try:
                        event = session.events.get(timeout=0.25)
                    except queue.Empty:
                        if not session.is_alive():
                            detail = session.read_log_tail()
                            self._discard_worker(session, force=True)
                            if reused and not emitted_delta and attempt == 0:
                                break
                            raise RuntimeUnavailable(detail or tr("Qwen4 Strata did not return an answer.")) from None
                        continue

                    if event is None:
                        detail = session.read_log_tail()
                        self._discard_worker(session, force=True)
                        if reused and not emitted_delta and attempt == 0:
                            break
                        raise RuntimeUnavailable(detail or tr("Qwen4 Strata did not return an answer."))

                    event_id = event.get("id")
                    if event_id is not None and event_id != req_id:
                        continue

                    kind = event.get("type")
                    if kind == "delta" or "delta" in event:
                        emitted_delta = True
                        if on_delta:
                            on_delta("content", event["delta"])
                        continue
                    if kind == "context" or "context_length" in event:
                        if on_context:
                            on_context(event["context_length"], event["prompt_tokens"])
                        continue
                    if kind == "tick" or event.get("tick"):
                        continue
                    if kind == "error" or "error" in event:
                        err = str(event.get("error") or "")
                        if err == "context":
                            raise RuntimeUnavailable(
                                tr("The Qwen4 prompt leaves no room for an answer in the {limit}-token context.").format(
                                    limit=f"{options['context']:,}"
                                )
                            )
                        raise RuntimeUnavailable(err or tr("Qwen4 Strata did not return an answer."))
                    if kind == "cancelled":
                        if check_cancelled:
                            check_cancelled()
                        raise RuntimeUnavailable(tr("Qwen4 Strata generation was cancelled."))
                    if kind == "result" or "result" in event:
                        return event["result"]
            except RuntimeUnavailable:
                raise
            except BaseException:
                self._cancel_active(session, req_id)
                raise

        raise RuntimeUnavailable(tr("Qwen4 Strata did not return an answer."))

    def _cancel_active(self, session: _WorkerSession, req_id: str) -> None:
        try:
            session.send({"cmd": "cancel", "id": req_id})
        except OSError:
            self._discard_worker(session, force=True)
            return
        deadline = time.monotonic() + CANCEL_ACK_TIMEOUT
        while time.monotonic() < deadline:
            remaining = max(0.05, min(0.25, deadline - time.monotonic()))
            try:
                event = session.events.get(timeout=remaining)
            except queue.Empty:
                if not session.is_alive():
                    self._discard_worker(session, force=True)
                    return
                continue
            if event is None:
                self._discard_worker(session, force=True)
                return
            if event.get("id") not in (None, req_id):
                continue
            if event.get("type") in ("cancelled", "result", "error") or any(k in event for k in ("result", "error")):
                return
        self._discard_worker(session, force=True)
