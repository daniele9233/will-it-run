"""Local Qwen4-35B-A3B chat through the qwen4_fast engine.

The engine is a native C++/CUDA CUDA program; ``tools/serve.py`` from the same
checkout wraps it in an OpenAI-compatible HTTP API.  This service starts that
server on a free loopback port, keeps it warm between turns, streams the answer
back to the workflow, and stops the server (and its engine child) on unload or
application shutdown.

The model is installed outside the repository, by default in
``D:/Models/qwen4_fast``; the folder can be moved with
``WILLITRUN_QWEN4_FAST_DIR``.
"""

from __future__ import annotations

import atexit
import contextlib
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import weakref
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from agentfit.i18n import tr
from agentfit.lmstudio.models import InstalledModel
from agentfit.runtime import RuntimeUnavailable

KEY = "qwen4-35b-a3b-fast"
LABEL = "Qwen4 35B-A3B Fast - qwen4_fast - 128K"
# 128K fits by keeping 93.7% of the experts in VRAM and 0.7 GB in pinned RAM, with
# the patched prefill (pf_chunk=16). A longer window would push too many experts out.
CONTEXT = 131_072
MODEL_ID = "qwen4-35b-a3b"
DEFAULT_ROOT = "D:/Models/qwen4_fast"
DEFAULT_ROOTS = (
    Path(DEFAULT_ROOT),
    Path("F:/MODELLILOCALI/qwen4_fast"),
)
MODEL_BYTES = 15_040_642_368
PLE_BYTES = 11_520_258_240
DFLASH_BYTES = 421_546_496
START_SECONDS = 300.0
DEFAULT_IDLE_SECONDS = 600.0
SHUTDOWN_WAIT_SECONDS = 15.0


def is_native_weights(model: InstalledModel) -> bool:
    """Whether an LM Studio entry is this engine's own split file.

    LM Studio indexes ``models/iq3_xxs/Qwen4-35B-A3B-ngram-IQ4_NL.gguf`` as a model,
    but it is the second split of a file only the native engine can open: choosing it
    in Chat fails with "illegal split file idx". The engine's own entry replaces it.
    """
    name = f"{model.filename or ''} {model.relative_path or ''}".casefold()
    return "qwen4-35b-a3b-ngram" in name


def _roots() -> tuple[Path, ...]:
    configured = os.environ.get("WILLITRUN_QWEN4_FAST_DIR")
    if configured:
        return (Path(configured).expanduser().resolve(),)
    return tuple(root.expanduser().resolve() for root in DEFAULT_ROOTS)


def _configured_idle_seconds() -> float:
    raw = os.environ.get("WILLITRUN_QWEN4_FAST_IDLE_SECONDS")
    if not raw:
        return DEFAULT_IDLE_SECONDS
    try:
        return max(0.0, float(raw))
    except ValueError:
        return DEFAULT_IDLE_SECONDS


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _has_images(messages: list[dict[str, Any]]) -> bool:
    for message in messages:
        content = message.get("content")
        if isinstance(content, list) and any(
            isinstance(part, dict) and part.get("type") == "image_url" for part in content
        ):
            return True
    return False


def _close_weak(ref: weakref.ReferenceType[Qwen4FastChat]) -> None:
    instance = ref()
    if instance is not None:
        instance.close()


class Qwen4FastChat:
    """One resident qwen4_fast server, started on first use and reused across turns."""

    def __init__(self, *, idle_seconds: float | None = None) -> None:
        self._lock = threading.Lock()
        self._gpu = threading.Lock()
        self._proc: subprocess.Popen[Any] | None = None
        self._client: httpx.Client | None = None
        self._port: int | None = None
        self._state: Path | None = None
        self._log_path: Path | None = None
        self._log_handle: Any = None
        # The --max-seq the running engine was started with, or None when stopped.
        self._max_seq: int | None = None
        self._idle_seconds = idle_seconds
        self._idle_timer: threading.Timer | None = None
        atexit.register(_close_weak, weakref.ref(self))

    # -- files -------------------------------------------------------------
    def _files(self) -> dict[str, Path] | None:
        for root in _roots():
            source = root / "src"
            python = root / ".venv" / "Scripts" / "python.exe"
            serve = source / "tools" / "serve.py"
            engine = source / "qwen4_fast_iq.exe"
            models = root / "models"
            model = models / "iq3_xxs" / "qwen4_iq.q4iq"
            ple = models / "iq3_xxs" / "Qwen4-35B-A3B-ngram-IQ4_NL.gguf"
            dflash = models / "iq3_xxs" / "dflash2_q4.q4iq"
            tokenizer = models / "tokenizer-compat"
            try:
                if not (
                    python.is_file()
                    and serve.is_file()
                    and engine.is_file()
                    and model.stat().st_size == MODEL_BYTES
                    and ple.stat().st_size == PLE_BYTES
                    and dflash.stat().st_size == DFLASH_BYTES
                    and all(
                        (tokenizer / name).is_file()
                        for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja")
                    )
                ):
                    continue
            except OSError:
                continue
            return {
                "root": root,
                "source": source,
                "python": python,
                "serve": serve,
                "engine": engine,
                "models": models,
                "model": model,
                "ple": ple,
                "dflash": dflash,
                "tokenizer": tokenizer,
            }
        return None

    def installed(self) -> InstalledModel | None:
        files = self._files()
        if files is None:
            return None
        return InstalledModel(
            model_key=KEY,
            display_name=LABEL,
            filename="qwen4_iq.q4iq",
            publisher="chenwainuo",
            repo="chenwainuo/Qwen4-35B-A3B-qwen4_fast",
            format="q4iq",
            quant="IQ3_XXS",
            size_bytes=MODEL_BYTES + PLE_BYTES + DFLASH_BYTES,
            params_string="35B-A3B",
            architecture="qwen4_moe",
            tool_use=True,
            reasoning=True,
            max_context_length=CONTEXT,
            specialties=["Fast", "Tool calling"],
            estimated_tokens_per_second=90.6,
        )

    # -- process -----------------------------------------------------------
    def is_loaded(self) -> bool:
        proc = self._proc
        return proc is not None and proc.poll() is None

    def _read_log_tail(self, limit: int = 2400) -> str:
        path = self._log_path
        if path is None:
            return ""
        try:
            text = path.read_text(encoding="utf-8", errors="replace").strip()
            return text[-limit:]
        except OSError:
            return ""

    @staticmethod
    def _kill(proc: subprocess.Popen[Any] | None) -> None:
        if proc is None or proc.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
        else:
            with contextlib.suppress(OSError):
                proc.terminate()
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            proc.wait(timeout=SHUTDOWN_WAIT_SECONDS)

    def _stop_locked(self) -> None:
        proc = self._proc
        client = self._client
        log = self._log_handle
        state = self._state
        self._proc = None
        self._client = None
        self._port = None
        self._state = None
        self._log_path = None
        self._log_handle = None
        self._max_seq = None
        if client is not None:
            with contextlib.suppress(OSError):
                client.close()
        self._kill(proc)
        if log is not None:
            with contextlib.suppress(OSError):
                log.close()
        if state is not None:
            shutil.rmtree(state, ignore_errors=True)

    def unload(self) -> None:
        """Stop the HTTP server and its engine child, releasing VRAM and RAM."""
        with self._lock:
            timer = self._idle_timer
            self._idle_timer = None
            if timer is not None:
                timer.cancel()
            self._stop_locked()

    close = unload

    def _touch(self) -> None:
        idle = _configured_idle_seconds() if self._idle_seconds is None else self._idle_seconds
        with self._lock:
            if self._idle_timer is not None:
                self._idle_timer.cancel()
                self._idle_timer = None
            if idle > 0 and self._proc is not None and self._proc.poll() is None:
                timer = threading.Timer(idle, self._idle_expired)
                timer.daemon = True
                self._idle_timer = timer
                timer.start()

    def _idle_expired(self) -> None:
        if self._gpu.acquire(blocking=False):
            try:
                self.unload()
            finally:
                self._gpu.release()

    def _start(self, context: int = CONTEXT) -> None:
        window = max(4096, min(int(context or CONTEXT), CONTEXT))
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                if (self._max_seq or 0) >= window:
                    return
                # A smaller engine cannot grow into the new window: reload it once.
                self._stop_locked()
            else:
                self._stop_locked()
            files = self._files()
            if files is None:
                raise RuntimeUnavailable(tr("The local qwen4_fast files are missing."))
            state = Path(tempfile.mkdtemp(prefix="wir-qwen4fast-"))
            log_path = state / "serve.log"
            log_handle = log_path.open("wb")
            port = _free_port()
            effort = os.environ.get("WILLITRUN_QWEN4_FAST_EFFORT", "off").strip() or "off"
            command = [
                str(files["python"]),
                "-I",
                "-B",
                str(files["serve"]),
                "--models-dir",
                str(files["models"]),
                "--track",
                "iq3_xxs",
                "--kv",
                "int8",
                "--max-seq",
                str(window),
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--mode",
                "hybrid",
                "--reasoning-effort",
                effort,
            ]
            env = os.environ.copy()
            env["HF_HUB_DISABLE_TELEMETRY"] = "1"
            env["DO_NOT_TRACK"] = "1"
            env["PYTHONUNBUFFERED"] = "1"
            env["PYTHONNOUSERSITE"] = "1"
            try:
                proc = subprocess.Popen(
                    command,
                    cwd=files["source"],
                    stdin=subprocess.DEVNULL,
                    stdout=log_handle,
                    stderr=subprocess.STDOUT,
                    env=env,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError as exc:
                log_handle.close()
                shutil.rmtree(state, ignore_errors=True)
                raise RuntimeUnavailable(str(exc)) from exc
            self._proc = proc
            self._port = port
            self._max_seq = window
            self._state = state
            self._log_path = log_path
            self._log_handle = log_handle
            deadline = time.monotonic() + float(
                os.environ.get("WILLITRUN_QWEN4_FAST_START_SECONDS", START_SECONDS)
            )
            while True:
                if proc.poll() is not None:
                    detail = self._read_log_tail()
                    self._stop_locked()
                    raise RuntimeUnavailable(detail or tr("qwen4_fast did not finish starting in time."))
                try:
                    response = httpx.get(f"http://127.0.0.1:{port}/health", timeout=2.0, trust_env=False)
                    if response.status_code == 200:
                        payload = response.json()
                        if "qwen4" in str(payload.get("model", "")).casefold() or "iq3" in str(
                            payload.get("backend", "")
                        ).casefold():
                            self._client = httpx.Client(
                                timeout=httpx.Timeout(connect=10.0, read=None, write=60.0, pool=10.0),
                                trust_env=False,
                            )
                            return
                except (httpx.HTTPError, ValueError):
                    pass
                if time.monotonic() >= deadline:
                    detail = self._read_log_tail()
                    self._stop_locked()
                    raise RuntimeUnavailable(detail or tr("qwen4_fast did not finish starting in time."))
                time.sleep(0.5)

    def _ensure_started(self, context: int = CONTEXT) -> None:
        if (self._proc is None or self._proc.poll() is not None
                or (self._max_seq is not None and self._max_seq < context)):
            self._start(context)

    # -- requests ----------------------------------------------------------
    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 4096,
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
        del auto_context, on_context, response_format, sampling
        if _has_images(messages):
            raise RuntimeUnavailable(tr("qwen4_fast is available for text chat."))
        context_length = int(context_length or CONTEXT)
        if not 0 < context_length <= CONTEXT:
            raise RuntimeUnavailable(tr("The requested context exceeds this model's maximum."))
        while not self._gpu.acquire(timeout=0.25):
            if check_cancelled:
                check_cancelled()
        try:
            if check_cancelled:
                check_cancelled()
            self._ensure_started(context_length)
            assert self._client is not None and self._port is not None
            payload: dict[str, Any] = {
                "model": MODEL_ID,
                "messages": messages,
                "max_tokens": int(max_tokens or 4096),
                "stream": on_delta is not None,
                "stream_options": {"include_usage": True},
            }
            if temperature is not None:
                payload["temperature"] = float(temperature)
            if tools:
                payload["tools"] = tools
            url = f"http://127.0.0.1:{self._port}/v1/chat/completions"
            if on_delta is None:
                return self._post(url, payload)
            return self._stream(url, payload, on_delta, check_cancelled)
        finally:
            self._gpu.release()
            if self.is_loaded():
                self._touch()

    def _post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        assert self._client is not None
        try:
            response = self._client.post(url, json=payload)
            if response.status_code >= 400:
                body = response.text[:1200]
                raise RuntimeUnavailable(body or f"qwen4_fast returned HTTP {response.status_code}.")
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise RuntimeUnavailable(str(exc)) from exc
        if isinstance(data, dict) and data.get("error"):
            raise RuntimeUnavailable(str(data["error"]))
        return data

    def _stream(
        self,
        url: str,
        payload: dict[str, Any],
        on_delta: Callable[[str, str], None],
        check_cancelled: Callable[[], None] | None,
    ) -> dict[str, Any]:
        assert self._client is not None
        started = time.perf_counter()
        first: float | None = None
        content: list[str] = []
        reasoning: list[str] = []
        usage: dict[str, Any] = {}
        calls: dict[int, dict[str, Any]] = {}
        finish_reason: str | None = None
        try:
            with self._client.stream("POST", url, json=payload) as response:
                if response.status_code >= 400:
                    body = response.read().decode("utf-8", errors="replace")[:1200]
                    raise RuntimeUnavailable(body or f"qwen4_fast returned HTTP {response.status_code}.")
                for line in response.iter_lines():
                    if check_cancelled:
                        check_cancelled()
                    if not line:
                        continue
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    try:
                        event = json.loads(raw)
                    except ValueError:
                        continue
                    if isinstance(event, dict) and event.get("error"):
                        raise RuntimeUnavailable(str(event["error"]))
                    if isinstance(event.get("usage"), dict):
                        usage = event["usage"]
                    choices = event.get("choices") or []
                    if not choices:
                        continue
                    choice = choices[0]
                    delta = choice.get("delta") or {}
                    if delta.get("reasoning_content"):
                        if first is None:
                            first = time.perf_counter()
                        piece = str(delta["reasoning_content"])
                        reasoning.append(piece)
                        on_delta("reasoning", piece)
                    if delta.get("content"):
                        if first is None:
                            first = time.perf_counter()
                        piece = str(delta["content"])
                        content.append(piece)
                        on_delta("content", piece)
                    for call in delta.get("tool_calls") or []:
                        # A turn that only calls tools has no text to show, but it is still
                        # generating: a token count keeps live tok/s moving in Chat.
                        if first is None:
                            first = time.perf_counter()
                        index = int(call.get("index") or 0)
                        slot = calls.setdefault(
                            index,
                            {"id": call.get("id"), "type": call.get("type") or "function",
                             "function": {"name": "", "arguments": ""}},
                        )
                        if call.get("id"):
                            slot["id"] = call["id"]
                        function = call.get("function") or {}
                        if function.get("name"):
                            slot["function"]["name"] = str(function["name"])
                        if function.get("arguments"):
                            piece = str(function["arguments"])
                            slot["function"]["arguments"] += piece
                            on_delta("tokens", str(max(1, len(piece) // 4)))
                    if choice.get("finish_reason"):
                        finish_reason = str(choice["finish_reason"])
        except BaseException:
            if check_cancelled is not None:
                try:
                    check_cancelled()
                except BaseException:
                    # The server has no cancel endpoint: stop it and reload on the next turn.
                    self.unload()
                    raise
            else:
                # A broken stream (including Stop raised by on_delta) must not leave the
                # engine generating into a closed socket; stop it and reload next turn.
                self.unload()
            raise
        text = "".join(content)
        thought = "".join(reasoning)
        tool_calls = [calls[index] for index in sorted(calls) if calls[index]["function"]["name"]]
        if not text and not thought and not tool_calls:
            raise RuntimeUnavailable(tr("qwen4_fast did not return an answer."))
        message: dict[str, Any] = {"role": "assistant", "content": text}
        if thought:
            message["reasoning_content"] = thought
        if tool_calls:
            message["tool_calls"] = tool_calls
        if not finish_reason:
            finish_reason = "tool_calls" if tool_calls else "stop"
        completion = int(usage.get("completion_tokens") or 0)
        end = time.perf_counter()
        decode = None
        if first is not None and completion > 1:
            elapsed = max(0.001, end - first)
            decode = round((completion - 1) / elapsed, 1)
        return {
            "choices": [{"message": message, "finish_reason": finish_reason}],
            "usage": usage,
            "timings": {
                "time_to_first_token_seconds": round(first - started, 3) if first is not None else None,
                "decode_tokens_per_second": decode,
            },
        }
