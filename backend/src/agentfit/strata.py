"""Local Qwen4 Compact chat using the isolated Strata installation."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any

from agentfit.i18n import tr
from agentfit.lmstudio.models import InstalledModel
from agentfit.runtime import RuntimeUnavailable
from agentfit.strata_worker import image_urls

KEY = "qwen4-35b-a3b-strata"
CONTEXT = 524_288
LABEL = "Qwen4 35B-A3B Compact · Strata · 512K"
COMPACT = "Qwen4-35B-A3B-Compact.strata"
PLE = "Qwen4-35B-A3B-PLE-Q4.gguf"
VISION = "Qwen4-35B-A3B-Vision.strata"
VISION_BYTES = 893_190_144


@lru_cache(maxsize=4)
def _engine_has_vision(engine: Path, modified_at: int) -> bool:
    try:
        probe = subprocess.run([str(engine), "--features"], capture_output=True, text=True, timeout=3,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True)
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


def is_ple_table(model: InstalledModel) -> bool:
    return model.model_key == KEY or is_ple_key(model.model_key) or (model.filename or "").casefold() == PLE.casefold()


def is_ple_key(key: str) -> bool:
    key = key.casefold()
    return "qwen4-35b-a3b-ple" in key


class StrataChat:
    def __init__(self) -> None:
        self._gpu = threading.Lock()

    def _files(self) -> tuple[Path, Path, Path, Path] | None:
        configured = os.environ.get("WILLITRUN_STRATA_DIR")
        if not configured and sys.platform != "win32":
            return None
        root = Path(configured or "D:/workspace/Qwen4-Strata-512K").resolve()
        python = root / "control/python/python.exe"
        engine = root / "runtime/strata-q4-lite.exe"
        model = root / COMPACT
        ple = root / PLE
        if not ple.is_file():
            ple = Path("D:/Models/strata-engine/Qwen4-35B-A3B-Strata") / PLE
        tokenizer = root / "tokenizer"
        try:
            if (
                python.is_file() and engine.is_file()
                and model.stat().st_size == 11_489_329_152 and ple.stat().st_size == 11_520_226_288
                and all((tokenizer / name).is_file()
                        for name in ("vocab.json", "merges.txt", "tokenizer.json", "token_type.json", "chat_template.jinja"))
            ):
                return python, engine, model, ple
        except OSError:
            pass
        return None

    def installed(self) -> InstalledModel | None:
        files = self._files()
        if files is None:
            return None
        return InstalledModel(model_key=KEY, display_name=LABEL, filename=COMPACT, format="strata", tool_use=True,
                              vision=_vision_file(files[1], files[2].parent) is not None,
                              size_bytes=files[2].stat().st_size, max_context_length=CONTEXT)

    def complete(
        self, messages: list[dict[str, Any]], *,
        max_tokens: int = 16_384, temperature: float | None = 0.2,
        context_length: int = CONTEXT, auto_context: bool = False,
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
        vision = None
        if image_urls(messages):
            vision = _vision_file(files[1], files[2].parent)
            if vision is None:
                raise RuntimeUnavailable(tr("The local Strata image reader is unavailable."))
        while not self._gpu.acquire(timeout=0.25):
            if check_cancelled:
                check_cancelled()
        try:
            if check_cancelled:
                check_cancelled()
            return self._generate(
                files, messages, {"max_tokens": max_tokens, "temperature": temperature,
                                  "context": context_length, "auto_context": auto_context, "tools": tools,
                                  "sampling": sampling, "vision": str(vision) if vision else None},
                on_delta, on_context, check_cancelled,
            )
        finally:
            self._gpu.release()

    @staticmethod
    def _generate(files, messages, options, on_delta, on_context, check_cancelled) -> dict[str, Any]:
        python, engine, model, ple = files
        with tempfile.TemporaryDirectory(prefix="wir-strata-") as directory:
            state = Path(directory)
            (state / "request.json").write_text(json.dumps({"messages": messages, **options}), encoding="utf-8")
            worker = Path(__file__).with_name("strata_worker.py")
            log = state / "worker.log"
            with log.open("wb") as errors, subprocess.Popen(
                [str(python), "-I", "-B", str(worker), str(state), str(engine), str(model), str(ple)],
                cwd=state, stdout=subprocess.PIPE, stderr=errors, encoding="utf-8",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ) as process:
                result = None
                try:
                    for line in process.stdout:
                        if check_cancelled:
                            check_cancelled()
                        event = json.loads(line)
                        if "delta" in event and on_delta:
                            on_delta("content", event["delta"])
                        if "context_length" in event and on_context:
                            on_context(event["context_length"], event["prompt_tokens"])
                        if "error" in event:
                            if event["error"] == "context":
                                raise RuntimeUnavailable(tr(
                                    "The Qwen4 prompt leaves no room for an answer in the {limit}-token context."
                                ).format(limit=f"{options['context']:,}"))
                            raise RuntimeUnavailable(event["error"])
                        if "result" in event:
                            result = event["result"]
                finally:
                    if process.poll() is None:
                        (state / "cancel").touch()
                        try:
                            process.wait(timeout=8)
                        except subprocess.TimeoutExpired:
                            process.kill()
                if process.wait() or result is None:
                    detail = log.read_text(encoding="utf-8", errors="replace").strip()
                    raise RuntimeUnavailable(detail[-1000:] or tr("Qwen4 Strata did not return an answer."))
                return result
