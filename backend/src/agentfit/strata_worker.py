"""Run with Strata's Python so its tokenizer dependencies stay outside the core.

In persistent mode (``--serve``), one worker loads the tokenizer once and keeps a
resident ``strata-q4-lite --serve`` process alive across consecutive requests and
tool rounds. That avoids cold-reloading ~22 GiB of weights and PLE tables on every
tool call, reuses the KV cache prefix, cancels promptly with ``STOP``, and releases
VRAM/RAM cleanly on idle timeout or shutdown.
"""

from __future__ import annotations

import base64
import binascii
import contextlib
import ctypes
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

IMAGE_LIMIT = 5 * 1024 * 1024
IMAGE_FORMATS = {"image/png": ("png", b"\x89PNG\r\n\x1a\n"), "image/jpeg": ("jpg", b"\xff\xd8\xff")}
DEFAULT_IDLE_SECONDS = 600.0
DEFAULT_KV_CACHE = "int8"
KV_CACHES = ("int8", "q4_0")
DFLASH2_MODEL = Path("dflash2") / "qwen4-35b-a3b-dflash2.q4_0-selq4.pack"
DFLASH2_VOCAB = Path("dflash2") / "draft_vocab.bin"
DFLASH2_MODEL_BYTES = 222_655_488
DFLASH2_VOCAB_BYTES = 425_196
DFLASH2_SPEC = 3
DFLASH2_CONF = 0.5
MIN_DFLASH2_ENGINE = (0, 1, 77)
DFLASH2_MAX_CONTEXT = 16_384
DFLASH2_KV_CACHE = "q4_0"
DEFAULT_VRAM_RESERVE_MIB = 2048
MIN_RAM_RESERVE_MIB = 2048
RAM_RESERVE_WORK_FRACTION = 0.20
RAM_RESERVE_RETRY_FRACTION = 0.40
LOW_RAM_BUDGET_MIB = 128
READY_TIMEOUT_SECONDS = 180.0
STOP_DRAIN_SECONDS = 5.0
QUIT_WAIT_SECONDS = 15.0

_RETRYABLE_START_ERROR = re.compile(
    r"stage buffer|resource already mapped|pinning .+ failed|could not pin|out of memory",
    re.IGNORECASE,
)
_FATAL_RUNTIME_ERROR = re.compile(
    r"illegal memory access|cuda|out of memory|forward:|device-side assert",
    re.IGNORECASE,
)
_UNKNOWN_OPTION_ERROR = re.compile(r"unknown option\s+(--[a-z0-9-]+)", re.IGNORECASE)


def engine_version(engine: Path) -> tuple[int, ...]:
    """The version written next to the engine executable, when its build declares one."""
    try:
        build = json.loads((engine.parent / "BUILD.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    parts: list[int] = []
    for piece in str(build.get("version") or "").split("."):
        digits = re.match(r"\d+", piece)
        if digits is None:
            break
        parts.append(int(digits.group()))
    return tuple(parts)


def dflash2_files(engine: Path, model: Path) -> tuple[Path, Path] | None:
    """The verified DFlash2 pack and vocabulary, for an engine that can load them."""
    if engine_version(engine) < MIN_DFLASH2_ENGINE:
        return None
    pack = model.parent / DFLASH2_MODEL
    vocab = model.parent / DFLASH2_VOCAB
    try:
        if pack.stat().st_size != DFLASH2_MODEL_BYTES or vocab.stat().st_size != DFLASH2_VOCAB_BYTES:
            return None
    except OSError:
        return None
    return pack, vocab


def _kv_cache_override() -> str | None:
    value = os.environ.get("WILLITRUN_STRATA_KV", "").strip().lower()
    return value if value in KV_CACHES else None


def decode_image(url: str) -> tuple[str, bytes]:
    header, _, encoded = url.partition(",")
    image_format = IMAGE_FORMATS.get(header.removeprefix("data:").removesuffix(";base64"))
    if (
        image_format is None
        or not header.startswith("data:")
        or not header.endswith(";base64")
        or len(encoded) > 4 * ((IMAGE_LIMIT + 2) // 3)
    ):
        raise ValueError("Invalid image data URL")
    extension, signature = image_format
    try:
        data = base64.b64decode(encoded, validate=True)
    except binascii.Error as exc:
        raise ValueError("Invalid image data URL") from exc
    if len(data) > IMAGE_LIMIT or not data.startswith(signature):
        raise ValueError("Invalid image data URL")
    return extension, data


def image_urls(messages: list[dict[str, Any]]) -> list[str]:
    return [
        part["image_url"]["url"]
        for message in messages
        if isinstance(message.get("content"), list)
        for part in message["content"]
        if part.get("type") == "image_url"
    ]


def emit(**event: Any) -> None:
    print(json.dumps(event, ensure_ascii=True), flush=True)


def choose_context(limit: int, required: int, automatic: bool, current: int | None = None) -> int:
    if not automatic:
        return limit
    if current is not None and required <= current <= limit:
        return current
    return next((window for window in (32_768, 65_536, 131_072, 262_144) if required <= window < limit), limit)


def generation_options(request: dict[str, Any]) -> str:
    sampling = request.get("sampling") or {}
    temperature = request.get("temperature") or 0
    if temperature <= 0:
        return ""
    options = [f"temperature={float(temperature)}"]
    if sampling.get("top_p") is not None:
        options.append(f"top_p={float(sampling['top_p'])}")
    if sampling.get("top_k") is not None:
        options.append(f"top_k={min(64, int(sampling['top_k']))}")
    if sampling.get("repeat_penalty") not in (None, 1):
        options.append(f"penalty_repeat={float(sampling['repeat_penalty'])}")
    if sampling.get("seed") is not None:
        options.append(f"seed={int(sampling['seed']) % 2**32}")
    return " " + " ".join(options)


def total_ram_mib() -> int | None:
    """Total physical system RAM in MiB, or None if unavailable."""
    if os.name == "nt":
        class _MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = _MemoryStatusEx()
        status.dwLength = ctypes.sizeof(_MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.ullTotalPhys // (1024 * 1024))
        return None
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and page_size > 0:
            return int((pages * page_size) // (1024 * 1024))
    except (AttributeError, OSError, ValueError):
        pass
    return None


def startup_memory_profiles(ram_mib: int | None = None) -> list[list[str]]:
    """Ordered RAM-allocation flag sets for strata-q4-lite startup.

    Profile 0 keeps 20% of host RAM free for Windows and sibling tools (matching
    Strata's own work profile) while leaving the PLE table locked in RAM at full
    speed. If WDDM pinned-memory or commit pressure still causes ``cudaMallocHost``
    to fail (``stage buffer: resource already mapped`` or ``pinning ... failed``),
    subsequent profiles increase the RAM reserve and finally cap the RAM budget so
    the engine can still boot cleanly without crashing the chat turn.
    """
    detected = total_ram_mib() if ram_mib is None else ram_mib
    if detected and detected > 0:
        work_reserve = max(MIN_RAM_RESERVE_MIB, round(detected * RAM_RESERVE_WORK_FRACTION))
        high_reserve = max(work_reserve + 2048, round(detected * RAM_RESERVE_RETRY_FRACTION))
        return [
            ["--ram-reserve-mib", str(work_reserve)],
            ["--ram-reserve-mib", str(high_reserve)],
            ["--ram-budget-mib", str(LOW_RAM_BUDGET_MIB)],
        ]
    return [
        ["--ram-reserve-mib", str(MIN_RAM_RESERVE_MIB)],
        ["--ram-budget-mib", str(LOW_RAM_BUDGET_MIB)],
    ]


def is_retryable_startup_error(stderr_text: str, returncode: int | None) -> bool:
    """Whether a pre-READY engine failure is a transient WDDM/pinned-RAM start error."""
    if _RETRYABLE_START_ERROR.search(stderr_text or ""):
        return True
    return not (stderr_text or "").strip() and returncode not in (0, None)


class _WinJob:
    """Windows Job Object with KILL_ON_JOB_CLOSE so children never outlive the worker."""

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

    def assign(self, process: subprocess.Popen[Any]) -> None:
        if not self._handle:
            return
        handle = getattr(process, "_handle", None)
        if handle:
            with contextlib.suppress(OSError):
                self._k32.AssignProcessToJobObject(self._handle, int(handle))


def load_tokenizer(root: Path):
    control = Path(sys.executable).resolve().parent.parent
    if not ((control / "serve").is_dir() and (control / "tools" / "strata_tokenizer.py").is_file()):
        control = root / "control"
    sys.path[:0] = [str(control), str(control / "tools")]
    from serve.frontend import ChatTemplate
    from strata_tokenizer import Tokenizer

    folder = root / "tokenizer"
    vocab = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
    tokens = [""] * len(vocab)
    for token, index in vocab.items():
        tokens[index] = token
    config = json.loads((folder / "tokenizer.json").read_text(encoding="utf-8"))
    tokenizer = Tokenizer(
        tokens,
        (folder / "merges.txt").read_text(encoding="utf-8").split("\n"),
        json.loads((folder / "token_type.json").read_text(encoding="utf-8")),
        config["pre"],
        config.get("special_ids"),
        normalizer=config.get("normalizer"),
    )
    return tokenizer, ChatTemplate(folder / "chat_template.jinja")


def _normalize_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized = []
    for message in messages:
        copied = dict(message)
        if copied.get("tool_calls"):
            calls = []
            for call in copied["tool_calls"]:
                call_copy = dict(call)
                function = dict(call_copy.get("function") or {})
                raw_args = function.get("arguments")
                if isinstance(raw_args, str):
                    try:
                        parsed = json.loads(raw_args) if raw_args.strip() else {}
                    except ValueError:
                        parsed = {}
                    function["arguments"] = parsed if isinstance(parsed, dict) else {}
                call_copy["function"] = function
                calls.append(call_copy)
            copied["tool_calls"] = calls
        normalized.append(copied)
    return normalized


class ResidentEngine:
    """Manages one resident ``strata-q4-lite --serve`` process."""

    def __init__(
        self,
        state: Path,
        engine: Path,
        model: Path,
        ple: Path,
        *,
        job: _WinJob | None = None,
        ram_mib: int | None = None,
    ) -> None:
        self.state = state
        self.engine = engine
        self.model = model
        self.ple = ple
        self._job = job or _WinJob()
        self._ram_mib = ram_mib
        self.kv_override = _kv_cache_override()
        self.draft_model, self.draft_vocab = dflash2_files(engine, model) or (None, None)
        self.process: subprocess.Popen[str] | None = None
        self.lines: queue.Queue[str | None] | None = None
        self.context: int | None = None
        self.vision: str | None = None
        self.can_stop: bool = False
        self.log_path = state / "strata-engine.log"
        self._log_file = None
        self._lock = threading.Lock()
        self._unsupported_flags: set[str] = set()

    def is_alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def matches(self, context: int, vision: str | None) -> bool:
        if not self.is_alive() or self.context != context:
            return False
        return not (vision and self.vision != vision)

    def send_stop(self) -> bool:
        """Ask the resident engine to stop the active generation cleanly."""
        with self._lock:
            proc = self.process
            if proc is None or proc.poll() is not None or proc.stdin is None or not self.can_stop:
                return False
            try:
                proc.stdin.write("STOP\n")
                proc.stdin.flush()
                return True
            except OSError:
                return False

    def stop(self, *, force: bool = False) -> None:
        """Gracefully STOP + QUIT the resident engine (or kill it if forced/stuck)."""
        with self._lock:
            proc = self.process
            log_file = self._log_file
            self.process = None
            self.lines = None
            self.context = None
            self.vision = None
            self.can_stop = False
            self._log_file = None
        if proc is not None:
            try:
                if proc.poll() is None:
                    if not force and proc.stdin is not None:
                        try:
                            proc.stdin.write("STOP\nQUIT\n")
                            proc.stdin.flush()
                            proc.stdin.close()
                            proc.wait(timeout=QUIT_WAIT_SECONDS)
                        except (OSError, ValueError, subprocess.TimeoutExpired):
                            proc.kill()
                            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                                proc.wait(timeout=5)
                    else:
                        proc.kill()
                        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                            proc.wait(timeout=5)
            finally:
                for stream in (proc.stdin, proc.stdout):
                    if stream is not None:
                        with contextlib.suppress(OSError):
                            stream.close()
        if log_file is not None:
            with contextlib.suppress(OSError):
                log_file.close()

    def _read_log_tail(self, limit: int = 1600) -> str:
        try:
            text = self.log_path.read_text(encoding="utf-8", errors="replace").strip()
            return text[-limit:]
        except OSError:
            return ""

    def _build_args(self, context: int, vision: str | None, memory_flags: list[str]) -> list[str]:
        dflash2 = (
            self.draft_model is not None
            and self.draft_vocab is not None
            and context <= DFLASH2_MAX_CONTEXT
        )
        kv_cache = self.kv_override or (DFLASH2_KV_CACHE if dflash2 else DEFAULT_KV_CACHE)
        args = [
            str(self.engine),
            "--serve",
            "--model",
            str(self.model),
            "--ple-gguf",
            str(self.ple),
            "--max-ctx",
            str(context),
            "--kv",
            kv_cache,
            "--vram-reserve",
            str(DEFAULT_VRAM_RESERVE_MIB),
        ]
        i = 0
        while i < len(memory_flags):
            flag = memory_flags[i]
            if flag in self._unsupported_flags:
                i += 2 if i + 1 < len(memory_flags) and not memory_flags[i + 1].startswith("--") else 1
                continue
            args.append(flag)
            if i + 1 < len(memory_flags) and not memory_flags[i + 1].startswith("--"):
                args.append(memory_flags[i + 1])
                i += 2
            else:
                i += 1
        if dflash2:
            args += [
                "--draft",
                "dflash2",
                "--draft-model",
                str(self.draft_model),
                "--draft-fallback",
                "none",
                "--draft-tap",
                "block-input",
                "--mtp-draft-vocab",
                str(self.draft_vocab),
                "--spec",
                str(DFLASH2_SPEC),
                "--draft-conf",
                str(DFLASH2_CONF),
            ]
        if vision:
            args += ["--vision", vision, "--vision-device", "cpu"]
        return args

    def ensure_started(
        self,
        context: int,
        vision: str | None,
        *,
        cancel_event: threading.Event,
        on_tick: Any = None,
    ) -> bool:
        """Ensure the resident engine is ready with ``context`` and optional ``vision``.

        Returns False if cancelled while starting.
        """
        if self.matches(context, vision):
            return True
        if self.is_alive():
            self.stop()

        profiles = startup_memory_profiles(self._ram_mib)
        last_error = ""
        attempt_index = 0
        while attempt_index < len(profiles):
            if cancel_event.is_set():
                return False
            memory_flags = profiles[attempt_index]
            args = self._build_args(context, vision, memory_flags)
            log_file = self.log_path.open("wb")
            try:
                proc = subprocess.Popen(
                    args,
                    cwd=self.model.parent,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=log_file,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    env=dict(os.environ, HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1"),
                )
            except OSError:
                log_file.close()
                raise
            self._job.assign(proc)
            line_queue: queue.Queue[str | None] = queue.Queue()

            def _pump(stdout=proc.stdout, target=line_queue) -> None:
                try:
                    if stdout is not None:
                        for raw in stdout:
                            target.put(raw)
                finally:
                    target.put(None)

            threading.Thread(target=_pump, daemon=True).start()
            with self._lock:
                self.process = proc
                self.lines = line_queue
                self._log_file = log_file

            ready = False
            can_stop = False
            deadline = time.monotonic() + READY_TIMEOUT_SECONDS
            while True:
                if cancel_event.is_set():
                    self.stop(force=True)
                    return False
                if time.monotonic() >= deadline:
                    self.stop(force=True)
                    raise RuntimeError("Qwen4 Strata timed out while loading.")
                try:
                    line = line_queue.get(timeout=0.25)
                except queue.Empty:
                    if on_tick is not None:
                        on_tick()
                    continue
                if line is None:
                    break
                if line.startswith("READY "):
                    fields = line.split()
                    if len(fields) < 2 or int(fields[1]) != context:
                        self.stop(force=True)
                        raise RuntimeError(f"Unexpected Strata context: {line.strip()}")
                    can_stop = "stop" in fields[2:]
                    ready = True
                    break
                if line.startswith("ERR "):
                    self.stop(force=True)
                    raise RuntimeError(line.strip())

            if ready:
                with self._lock:
                    self.context = context
                    self.vision = vision
                    self.can_stop = can_stop
                return True

            rc = proc.wait(timeout=5) if proc.poll() is None else proc.returncode
            self.stop(force=True)
            detail = self._read_log_tail()
            last_error = detail or f"Qwen4 Strata exited before ready (code {rc})."
            unknown = _UNKNOWN_OPTION_ERROR.search(detail)
            if unknown and unknown.group(1) not in self._unsupported_flags:
                self._unsupported_flags.add(unknown.group(1))
                continue
            if attempt_index + 1 < len(profiles) and is_retryable_startup_error(detail, rc):
                wait_s = 1.5 * (attempt_index + 1)
                waited = 0.0
                while waited < wait_s:
                    if cancel_event.is_set():
                        return False
                    time.sleep(0.25)
                    waited += 0.25
                    if on_tick is not None:
                        on_tick()
                attempt_index += 1
                continue
            raise RuntimeError(last_error)

        raise RuntimeError(last_error or "Qwen4 Strata failed to start.")


def _run_generation(
    engine: ResidentEngine,
    request: dict[str, Any],
    tokenizer: Any,
    template: Any,
    parser_factory: Any,
    encode_path: Any,
    *,
    req_id: str,
    cancel_event: threading.Event,
    default_vision: str | None,
) -> None:
    tools = request.get("tools")
    messages = _normalize_messages(request["messages"])
    rendered = template.render(messages, tools=tools, reasoning_effort="off")
    parser = (
        parser_factory(thinking=False, tools=[tool["function"] for tool in tools], declared_only=True)
        if tools
        else None
    )
    prompt = tokenizer.encode(rendered, parse_special=True)
    current_ctx = engine.context if engine.is_alive() else None
    context = choose_context(
        int(request["context"]),
        len(prompt) + int(request["max_tokens"]),
        bool(request.get("auto_context", False)),
        current=current_ctx,
    )
    budget = min(int(request["max_tokens"]), context - len(prompt))
    if budget <= 0:
        emit(type="error", id=req_id, error="context")
        return

    emit(type="context", id=req_id, context_length=context, prompt_tokens=len(prompt))
    options = generation_options(request)
    images = image_urls(messages)
    requested_vision = request.get("vision") or default_vision
    if images and not requested_vision:
        emit(type="error", id=req_id, error="The local Strata image reader is unavailable.")
        return

    temp_images: Path | None = None
    try:
        if images:
            temp_images = Path(tempfile.mkdtemp(prefix="wir-img-", dir=engine.state))
            for index, url in enumerate(images):
                extension, data = decode_image(url)
                image_path = temp_images / f"image-{index}.{extension}"
                image_path.write_bytes(data)
                options += f" image={encode_path(image_path)}"

        started = engine.ensure_started(
            context,
            requested_vision,
            cancel_event=cancel_event,
            on_tick=lambda: emit(type="tick", id=req_id),
        )
        if not started:
            emit(type="cancelled", id=req_id)
            return

        proc = engine.process
        lines = engine.lines
        if proc is None or proc.stdin is None or lines is None:
            raise RuntimeError("Qwen4 Strata is not ready.")

        command = f"GEN {budget}{options} " + ",".join(map(str, prompt)) + "\n"
        try:
            proc.stdin.write(command)
            proc.stdin.flush()
        except OSError as exc:
            engine.stop(force=True)
            raise RuntimeError(f"Could not write to Qwen4 Strata: {exc}") from exc

        tokens: list[int] = []
        shown = ""
        content: list[str] = []
        calls: list[dict[str, Any]] = []
        prompt_count = len(prompt)
        stop_sent = False
        cancel_deadline: float | None = None

        def publish(events: Any) -> bool:
            """Forward content deltas; return whether any text was shown."""
            shown_text = False
            for event in events:
                if event.kind == "content" and event.text:
                    content.append(event.text)
                    emit(type="delta", id=req_id, delta=event.text)
                    shown_text = True
                elif event.kind == "tool_call" and event.call:
                    call = event.call
                    calls.append(
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.name,
                                "arguments": json.dumps(call.arguments, ensure_ascii=False),
                            },
                        }
                    )
            return shown_text

        while True:
            if cancel_event.is_set() and not stop_sent:
                stop_sent = True
                cancel_deadline = time.monotonic() + STOP_DRAIN_SECONDS
                if not engine.send_stop():
                    engine.stop(force=True)
                    emit(type="cancelled", id=req_id)
                    return

            if stop_sent and cancel_deadline is not None and time.monotonic() >= cancel_deadline:
                engine.stop(force=True)
                emit(type="cancelled", id=req_id)
                return

            try:
                line = lines.get(timeout=0.25)
            except queue.Empty:
                emit(type="tick", id=req_id)
                continue

            if line is None:
                detail = engine._read_log_tail()
                engine.stop(force=True)
                if cancel_event.is_set():
                    emit(type="cancelled", id=req_id)
                else:
                    emit(type="error", id=req_id, error=detail or "Qwen4 Strata exited unexpectedly.")
                return

            if line.startswith("ERR "):
                err_text = line.strip()
                if _FATAL_RUNTIME_ERROR.search(err_text):
                    # A CUDA fault poisons the engine process; tear it down immediately so retries start clean.
                    engine.stop(force=True)
                if cancel_event.is_set():
                    emit(type="cancelled", id=req_id)
                else:
                    emit(type="error", id=req_id, error=err_text)
                return

            if line.startswith("PP "):
                fields = line.split()
                if images and len(fields) >= 3 and fields[2].isdigit() and int(fields[2]) > prompt_count:
                    prompt_count = int(fields[2])
                    emit(type="context", id=req_id, context_length=context, prompt_tokens=prompt_count)
                else:
                    emit(type="tick", id=req_id)
                continue

            if line.startswith("T "):
                if cancel_event.is_set():
                    continue
                tokens.append(int(line.split()[1]))
                text = tokenizer.decode(tokens).removesuffix("<|im_end|>")
                if not text.endswith("\ufffd") and text.startswith(shown):
                    if text != shown:
                        delta = text[len(shown):]
                        if parser is None:
                            emit(type="delta", id=req_id, delta=delta)
                        elif not publish(parser.feed(delta)):
                            # Tool-call JSON is not shown as text, but those tokens are
                            # still generated: keep the live tok/s moving.
                            emit(type="delta", id=req_id, delta="")
                    shown = text
                continue

            if line.startswith("DONE "):
                if cancel_event.is_set():
                    emit(type="cancelled", id=req_id)
                    return
                answer = tokenizer.decode(tokens).removesuffix("<|im_end|>")
                fields = line.split()
                reason = "stop" if len(fields) > 5 and fields[5] == "stop" else "length"
                message: dict[str, Any] = {"content": answer}
                if parser is not None:
                    if answer.startswith(shown) and answer != shown:
                        publish(parser.feed(answer[len(shown):]))
                    publish(parser.finish(reason))
                    message["content"] = "".join(content)
                    if calls and reason == "stop":
                        message["tool_calls"] = calls
                        reason = "tool_calls"
                result = {
                    "choices": [{"message": message, "finish_reason": reason}],
                    "usage": {"prompt_tokens": prompt_count, "completion_tokens": len(tokens)},
                }
                emit(type="result", id=req_id, result=result)
                return
    finally:
        if temp_images is not None:
            shutil.rmtree(temp_images, ignore_errors=True)


def serve_loop(
    state: Path,
    engine_path: Path,
    model_path: Path,
    ple_path: Path,
    *,
    default_vision: str | None = None,
    idle_seconds: float = DEFAULT_IDLE_SECONDS,
) -> None:
    tokenizer, template = load_tokenizer(model_path.parent)
    from serve.frontend import parser_for_template
    from serve.ling32_kind import encode_path

    parser_factory = parser_for_template(template.source)
    resident = ResidentEngine(state, engine_path, model_path, ple_path)
    commands: queue.Queue[dict[str, Any] | None] = queue.Queue()
    active_lock = threading.Lock()
    active_request_id: list[str | None] = [None]
    active_cancel = threading.Event()
    shutdown_event = threading.Event()

    def _stdin_reader() -> None:
        try:
            for raw in sys.stdin:
                text = raw.strip()
                if not text:
                    continue
                try:
                    msg = json.loads(text)
                except ValueError:
                    continue
                cmd = msg.get("cmd")
                if cmd == "cancel":
                    with active_lock:
                        if msg.get("id") is None or msg.get("id") == active_request_id[0]:
                            active_cancel.set()
                            resident.send_stop()
                    continue
                if cmd == "shutdown":
                    shutdown_event.set()
                    active_cancel.set()
                    resident.send_stop()
                    commands.put(None)
                    return
                commands.put(msg)
        finally:
            shutdown_event.set()
            active_cancel.set()
            resident.send_stop()
            commands.put(None)

    threading.Thread(target=_stdin_reader, daemon=True).start()
    emit(type="ready")

    last_used = time.monotonic()
    try:
        while not shutdown_event.is_set():
            try:
                msg = commands.get(timeout=1.0)
            except queue.Empty:
                if idle_seconds > 0 and resident.is_alive() and (time.monotonic() - last_used) >= idle_seconds:
                    resident.stop()
                continue
            if msg is None:
                break
            cmd = msg.get("cmd")
            if cmd == "unload":
                resident.stop()
                emit(type="unloaded", id=msg.get("id"))
                continue
            if cmd != "generate":
                continue
            req_id = str(msg.get("id") or "")
            with active_lock:
                active_request_id[0] = req_id
                active_cancel.clear()
            try:
                _run_generation(
                    resident,
                    msg,
                    tokenizer,
                    template,
                    parser_factory,
                    encode_path,
                    req_id=req_id,
                    cancel_event=active_cancel,
                    default_vision=default_vision,
                )
            except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as exc:
                emit(type="error", id=req_id, error=str(exc))
            finally:
                with active_lock:
                    active_request_id[0] = None
                    active_cancel.clear()
                last_used = time.monotonic()
    finally:
        resident.stop()


def main(argv: list[str] | None = None) -> None:
    for stream in (sys.stdin, sys.stdout):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            with contextlib.suppress(OSError, ValueError):
                reconfigure(encoding="utf-8", errors="replace")
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--serve":
        args = args[1:]
        vision: str | None = None
        idle_seconds = DEFAULT_IDLE_SECONDS
        positional: list[str] = []
        i = 0
        while i < len(args):
            if args[i] == "--vision" and i + 1 < len(args):
                vision = args[i + 1] or None
                i += 2
            elif args[i] == "--idle-seconds" and i + 1 < len(args):
                idle_seconds = float(args[i + 1])
                i += 2
            else:
                positional.append(args[i])
                i += 1
        state, engine, model, ple = map(Path, positional[:4])
        serve_loop(state, engine, model, ple, default_vision=vision, idle_seconds=idle_seconds)
        return

    # Legacy one-shot invocation kept compatible for external scripts/probes.
    state, engine, model, ple = map(Path, args[:4])
    request = json.loads((state / "request.json").read_text(encoding="utf-8"))
    tokenizer, template = load_tokenizer(model.parent)
    from serve.frontend import parser_for_template
    from serve.ling32_kind import encode_path

    resident = ResidentEngine(state, engine, model, ple)
    cancel_event = threading.Event()

    def _watch_cancel() -> None:
        while not cancel_event.is_set():
            if (state / "cancel").exists():
                cancel_event.set()
                resident.send_stop()
                return
            time.sleep(0.1)

    watcher = threading.Thread(target=_watch_cancel, daemon=True)
    watcher.start()
    try:
        _run_generation(
            resident,
            request,
            tokenizer,
            template,
            parser_for_template(template.source),
            encode_path,
            req_id="oneshot",
            cancel_event=cancel_event,
            default_vision=request.get("vision"),
        )
    finally:
        cancel_event.set()
        resident.stop()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
        emit(type="error", error=str(error))
