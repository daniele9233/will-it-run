"""Optional, isolated AnyFlow 2.0 runtime for the official Wan2.1 text-to-video adapter."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from agentfit.i18n import tr
from agentfit.imagegen.video_setup import SetupCancelled, VideoModelSetup
from agentfit.media_runtime import (
    FLAGS,
    checked_snapshot,
    isolated_python,
    private_env,
    run_logged,
    snapshot_present,
    source_checkout,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from agentfit.imagegen.video import VideoRequest

KEY = "anyflow2-wan21"
WIDTH, HEIGHT, FPS, FRAMES, STEPS = 832, 480, 16, 81, 4
SOURCE = "NVlabs/AnyFlow"
BASE = "Wan-AI/Wan2.1-T2V-14B-Diffusers"
ADAPTER_REPO = "guyuchao/AnyFlow2-LoRA-Collections"
ADAPTER = "Wan2.1-T2V-14B/AnyFlow2-Wan2.1-T2V-14B-4step.pt"
WORKER = Path(__file__).with_name("anyflow_worker.py")
DEPS = (
    "diffusers==0.42.1", "transformers==5.14.1", "peft==0.20.0",
    "accelerate==1.10.0", "einops==0.8.1", "sentencepiece", "ftfy", "numpy<2",
    "av", "imageio[ffmpeg]", "omegaconf==2.3.0", "protobuf",
)


class AnyFlowSetup(VideoModelSetup):
    def __init__(self, directory: Path) -> None:
        super().__init__(None, directory, [])
        self.base = directory / "wan21"
        self.adapter = directory / "adapter"
        self.source = directory / "source" / "AnyFlow2.0"
        self.python = directory / "env" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.marker = directory / "runtime.json"
        self.log = directory / "setup.log"

    def environment(self) -> dict[str, Any]:
        ready = bool((self.python.is_file() or shutil.which("uv")
                      or (Path.home() / ".local/bin/uv.exe").is_file()) and shutil.which("git"))
        return {"ready": ready, "vram_gb": None,
                "error": None if ready else tr("AnyFlow setup requires local Git and uv.")}

    def status(self) -> dict[str, Any]:
        state = super().status()
        return {**state, "weights_ready": snapshot_present(self.base) and snapshot_present(self.adapter)
                and (self.adapter / ADAPTER).is_file(),
                "source_ready": self.marker.is_file() and self.python.is_file() and (self.source / "demo.py").is_file(),
                "recommended_vram_gb": 16}

    def _report(self, label: str, received: int = 0, total: int = 0) -> None:
        self._check_cancel()
        with self.lock:
            self.job.update(file=label, received=received, total=total,
                            percent=min(99, 100 * received // total) if total else 0)

    def _run(self) -> None:
        try:
            if not self.environment()["ready"]:
                raise ValueError(tr("AnyFlow setup requires local Git and uv."))
            self._report(BASE)
            checked_snapshot(BASE, self.base, progress=self._report)
            self._report(ADAPTER_REPO)
            checked_snapshot(ADAPTER_REPO, self.adapter, select=lambda name: name == ADAPTER, progress=self._report)
            if not self.status()["source_ready"]:
                self._report(tr("Preparing the isolated AnyFlow runtime."))
                revision = source_checkout(SOURCE, self.source.parent, self.root, self.log)
                self._check_cancel()
                python = isolated_python(self.root, self.log)
                self._check_cancel()
                pip = [str(python), "-m", "pip", "install"]
                run_logged([*pip, "torch==2.8.0", "torchvision==0.23.0", "torchaudio==2.8.0",
                            "--index-url", "https://download.pytorch.org/whl/cu128"],
                           self.root, self.log, timeout=3600)
                self._check_cancel()
                run_logged([*pip, *DEPS], self.root, self.log, timeout=3600)
                self._check_cancel()
                run_logged([str(python), str(WORKER), str(self.source)], self.root, self.log, offline=True, timeout=180)
                self._check_cancel()
                self.marker.write_text(json.dumps({"revision": revision}), encoding="utf-8")
            with self.lock:
                self.job.update(status="done", percent=100, file="")
        except SetupCancelled:
            with self.lock:
                self.job.update(status="cancelled", error=None)
        except Exception as exc:
            with self.lock:
                self.job.update(status="failed", error=str(exc))

    def render(self, request: VideoRequest, output: Path, cancelled: Callable[[], bool]) -> None:
        inputs = output.with_suffix(".request.json")
        inputs.write_text(json.dumps({"prompt": request.prompt, "seed": request.seed, "width": request.width,
                                      "height": request.height}), encoding="utf-8")
        log = self.root / "generation.log"
        deadline = time.monotonic() + 7200
        with log.open("wb") as stream, subprocess.Popen(
            [str(self.python), str(WORKER), str(self.source), str(self.base), str(self.adapter / ADAPTER),
             str(inputs), str(output)],
            cwd=self.root, env=private_env(self.root, offline=True), creationflags=FLAGS,
            stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
        ) as process:
            try:
                while process.poll() is None:
                    if cancelled():
                        raise SetupCancelled
                    if time.monotonic() >= deadline:
                        raise ValueError(tr("Video generation timed out after two hours."))
                    time.sleep(0.5)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
        if process.returncode or not output.is_file() or not output.stat().st_size:
            raise ValueError(tr("AnyFlow did not produce a video. See {path}.", path=log))
