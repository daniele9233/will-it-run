"""Run the installed Inkling GGUF through a private llama.cpp server."""

from __future__ import annotations

import atexit
import os
import secrets
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from agentfit import paths
from agentfit.i18n import tr
from agentfit.lmstudio.client import LMStudioClient, LMStudioError
from agentfit.lmstudio.models import InstalledModel, LoadedInstance
from agentfit.runtime import RuntimeUnavailable

KEY = "inkling-2-mini-iq3-s"
CONTEXT = 1_048_576
FILENAME = "Inkling-2-Mini-GSQ-RCO-IQ3_S.gguf"
PROJECTOR = "mmproj-Inkling-2-Mini-BF16.gguf"
DRAFT = "Inkling-2-Mini-DFlash2-Draft-Q8_0.gguf"
REPO = "ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF"
_MODEL_BYTES = 11_425_259_648
_PROJECTOR_BYTES = 641_806_176
_DRAFT_BYTES = 537_695_136
DEFAULT_SERVER_PATHS = (
    Path("D:/Models/llama.cpp/runtime-b13145/llama-server.exe"),
    Path("F:/MODELLILOCALI/Torii-Blender-AB/runtime-b13145/llama-server.exe"),
    Path("F:/MODELLILOCALI/Torii-Blender-AB/runtime-b12977/llama-server.exe"),
    Path("D:/workspace/Torii-Blender-AB/runtime-b12977/llama-server.exe"),
)
DEFAULT_MODEL_ROOTS = (
    Path("D:/Models") / REPO,
    Path("F:/MODELLILOCALI/models") / REPO,
    Path("D:/workspace/models") / REPO,
)


def _full_file(file: Path, size: int) -> bool:
    try:
        return file.is_file() and file.stat().st_size == size
    except OSError:
        return False


def _draft_file(model: Path) -> Path | None:
    candidate = model.parent / DRAFT
    return candidate if _full_file(candidate, _DRAFT_BYTES) else None


class InklingChat:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._proc: subprocess.Popen[bytes] | None = None
        self._http: httpx.Client | None = None
        self._client: LMStudioClient | None = None
        self._context: int | None = None

    def _files(self) -> tuple[Path, Path, Path | None] | None:
        configured_server = os.getenv("WILLITRUN_INKLING_SERVER")
        if configured_server:
            server = Path(configured_server).expanduser()
        else:
            server = next((file for file in (
                paths.local_dir() / "inkling" / "llama-server.exe",
                *DEFAULT_SERVER_PATHS,
                Path(shutil.which("llama-server") or "llama-server.exe"),
            ) if file.is_file()), None)
        if server is None or not server.is_file():
            return None
        configured_models = os.getenv("WILLITRUN_INKLING_MODEL_DIR")
        roots = (Path(configured_models).expanduser(),) if configured_models else (
            *DEFAULT_MODEL_ROOTS,
        )
        for root in roots:
            model, projector = root / FILENAME, root / PROJECTOR
            if _full_file(model, _MODEL_BYTES):
                return server.resolve(), model.resolve(), projector.resolve() if _full_file(projector, _PROJECTOR_BYTES) else None
        return None

    def installed(self) -> InstalledModel | None:
        files = self._files()
        if files is None:
            return None
        loaded = self.is_loaded()
        vision = files[2] is not None
        return InstalledModel(
            model_key=KEY, display_name="Inkling 2 Mini · IQ3_S", filename=FILENAME,
            publisher="ISTA-DASLab", repo=REPO, format="gguf", quant="IQ3_S", size_bytes=_MODEL_BYTES,
            params_string="26.4B-A3.4B", architecture="inkling2_loop", reasoning=True, tool_use=True,
            vision=vision, max_context_length=CONTEXT,
            specialties=["Computer Use", "Tool calling", *(["Vision"] if vision else [])],
            estimated_tokens_per_second=110.0,
            loaded_instances=[LoadedInstance(instance_id=KEY, model_key=KEY, context_length=self._context)] if loaded else [],
        )

    def is_loaded(self) -> bool:
        proc = self._proc
        return proc is not None and proc.poll() is None and self._client is not None

    @staticmethod
    def _command(
        server: Path,
        model: Path,
        projector: Path | None,
        draft: Path | None,
        context: int,
        port: int,
    ) -> list[str]:
        command = [
            str(server), "-m", str(model), "--host", "127.0.0.1", "--port", str(port),
            "--alias", KEY, "-c", str(context), "-np", "1", "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0",
            "-b", "512", "-ub", "128", "-ngl", "99", "--fit", "on", "--no-webui", "--jinja", "--reasoning", "off",
        ]
        if draft is not None:
            command.extend((
                "--spec-type", "draft-dflash2", "-md", str(draft), "-ngld", "99", "--spec-draft-n-max", "6",
            ))
        if projector is not None:
            command.extend(("--mmproj", str(projector), "--no-mmproj-offload"))
        return command

    def load(self, context: int) -> None:
        with self._lock:
            if self.is_loaded() and self._context == context:
                return
            files = self._files()
            if files is None:
                raise RuntimeUnavailable(tr("The local Inkling 2 Mini files or llama.cpp server are missing."))
            self.unload()
            server, model, projector = files
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            base_url = f"http://127.0.0.1:{port}"
            token = secrets.token_urlsafe(32)
            log = paths.logs_dir() / "inkling.log"
            command = self._command(server, model, projector, _draft_file(model), context, port)
            try:
                env = {**os.environ, "LLAMA_API_KEY": token}
                runtime_deps = server.parent.with_name("runtime-b12977")
                if runtime_deps.is_dir():
                    env["PATH"] = str(runtime_deps) + os.pathsep + env.get("PATH", "")
                with log.open("wb") as stream:
                    self._proc = subprocess.Popen(
                        command, cwd=server.parent, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                        env=env,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                self._http = httpx.Client(headers={"Authorization": f"Bearer {token}"}, trust_env=False,
                                          timeout=httpx.Timeout(30, connect=2))
                deadline = time.monotonic() + 120
                while self._proc.poll() is None and time.monotonic() < deadline:
                    try:
                        if self._http.get(f"{base_url}/health", timeout=2).is_success:
                            self._client = LMStudioClient(base_url, client=self._http)
                            self._context = context
                            atexit.register(self.unload)
                            return
                    except httpx.RequestError:
                        pass
                    time.sleep(0.25)
            except OSError as exc:
                self.unload()
                raise RuntimeUnavailable(str(exc)) from exc
            self.unload()
            raise RuntimeUnavailable(tr("Inkling 2 Mini could not start at {n} tokens. See {path}.", n=context, path=log))

    def unload(self) -> None:
        with self._lock:
            atexit.unregister(self.unload)
            if self._http is not None:
                self._http.close()
            if self._proc is not None and self._proc.poll() is None:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
                    self._proc.wait()
            self._proc = self._http = self._client = self._context = None

    def complete(
        self, messages: list[dict[str, Any]], *, on_delta: Callable[[str, str], None] | None = None,
        sampling: dict[str, Any] | None = None, **options: Any,
    ) -> dict[str, Any]:
        with self._lock:
            client = self._client
            if client is None:
                raise RuntimeUnavailable(tr("The local Inkling 2 Mini files or llama.cpp server are missing."))
            if sampling:
                options.update({name: sampling[name] for name in ("seed", "top_p", "top_k", "repeat_penalty") if name in sampling})
            try:
                if on_delta is not None:
                    return client.chat_completions_stream(KEY, messages, on_delta, **options)
                return client.chat_completions(KEY, messages, **options)
            except LMStudioError as exc:
                raise RuntimeUnavailable(str(exc)) from exc
