"""Local video studio (MiniMax H3 FL2VA, LTX-2.5), sharing the Images engine and keeping MP4s in app data."""
from __future__ import annotations

import json
import re
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field, model_validator

from agentfit import paths
from agentfit.i18n import tr
from agentfit.imagegen import (
    anyflow,
    eros_max,
    layout_automation,
    liteca,
    ltx25,
    ltx25_layout,
    minimax_h3,
    pi_h3,
    video_finish,
)
from agentfit.imagegen import video_catalog as catalog
from agentfit.imagegen.comfy import ComfyUnavailable, status_message
from agentfit.imagegen.keyframes import default_times, frame_indices
from agentfit.imagegen.video_progress import ProgressStream, VideoProgress
from agentfit.imagegen.video_setup import KeyframeModelSetup, SetupCancelled, VideoModelSetup, asset_path

# How long a running ComfyUI may leave status requests unanswered before the job fails.
ENGINE_SILENCE_LIMIT = 900.0


def _engine_busy(exc: ComfyUnavailable) -> bool:
    """A read timeout means the engine is alive but slow; a refused or failed connection means it is gone."""
    cause = exc.__cause__
    return isinstance(cause, httpx.TimeoutException) and not isinstance(cause, httpx.ConnectTimeout)


class VideoRequest(BaseModel):
    model_key: str = catalog.DEFAULT
    input_mode: Literal["keyframes", "text-to-video", "layout"] = "keyframes"
    image: str = Field(default="", max_length=500)
    images: list[str] = Field(default_factory=list, max_length=9)
    # Seconds on the output timeline, one per picture; empty spreads them from 0 to the end.
    keyframe_times: list[float] = Field(default_factory=list, max_length=9)
    end_image: str = Field(default="", max_length=500)
    prompt: str = Field(min_length=1, max_length=10000)
    negative: str = Field(default="", max_length=10000)
    width: int = Field(default=1344, ge=256, le=1920)
    height: int = Field(default=768, ge=256, le=1920)
    frames: int = Field(default=124, ge=5, le=362)
    duration_seconds: int | None = Field(default=None, ge=5, le=15)
    motion_frames: int | None = Field(default=None, ge=5, le=361)
    fps: int = Field(default=24, ge=8, le=30)
    steps: int = Field(default=20, ge=2, le=60)
    cfg: float = Field(default=1.0, ge=1, le=10)
    seed: int = Field(default=-1, ge=-1, le=2147483647)
    turbo: bool = False
    liteca: bool = False
    # Layout to Render: the grey layout video (a ComfyUI input name), the Look Still is images[0] and the
    # optional extra keyframes are images[1:], each with an explicit output frame index and a strength.
    layout_video: str = Field(default="", max_length=500)
    blend_path: str = Field(default="", max_length=32767)
    auto_references: int = Field(default=0, ge=0, le=3)
    keyframe_frames: list[int] = Field(default_factory=list, max_length=8)
    keyframe_strengths: list[float] = Field(default_factory=list, max_length=8)
    adapter_strength: float = Field(default=1.0, ge=0.0, le=2.0)
    video_strength: float = Field(default=1.0, ge=0.0, le=1.0)

    def seconds(self) -> float:
        return float(self.duration_seconds) if self.duration_seconds is not None else self.frames / self.fps

    def times(self) -> list[float]:
        return list(self.keyframe_times) or default_times(len(self.images), self.seconds())

    def _valid_layout(self, selected: catalog.VideoProfile) -> None:
        if self.images:
            if self.image and self.image != self.images[0]:
                raise ValueError(tr("The first keyframe picture was given twice with different files."))
            self.image = self.images[0]
        elif self.image:
            self.images = [self.image]
        if self.blend_path:
            path = Path(self.blend_path)
            if self.layout_video or not self.auto_references or not path.is_absolute() or path.suffix.lower() != ".blend":
                raise ValueError(tr("Choose an absolute .blend file and enable automatic references."))
        if self.auto_references and (self.images or self.keyframe_frames or self.keyframe_strengths):
            raise ValueError(tr("Choose automatic references or manually uploaded pictures."))
        if not (self.layout_video or self.blend_path) or not (self.image or self.auto_references) or not self.prompt.strip():
            raise ValueError(tr("Layout to Render needs a layout video, a Look Still and a short description of the finished shot."))
        if len(self.images) > selected.max_images:
            raise ValueError(tr("Layout to Render takes the Look Still and at most {count} extra keyframes.").format(
                count=selected.max_images - 1))
        extra = max(0, len(self.images) - 1)
        if len(self.keyframe_frames) != extra or len(self.keyframe_strengths) != extra:
            raise ValueError(tr("Give a frame index and a strength for each extra keyframe."))
        if any(b <= a for a, b in pairwise(self.keyframe_frames)):
            raise ValueError(tr("Keyframe frames must increase."))
        if any(not 0.0 <= s <= 1.0 for s in self.keyframe_strengths):
            raise ValueError(tr("Keyframe strengths go from 0 to 1."))
        if self.keyframe_times or self.end_image or self.negative.strip() or self.motion_frames is not None                 or self.duration_seconds is not None:
            raise ValueError(tr("Layout to Render follows the layout clip: no keyframe times, ending picture, negative prompt, slow motion or Full HD finishing."))
        if "seed" not in self.model_fields_set:
            self.seed = ltx25_layout.SEED

    @model_validator(mode="after")
    def valid(self) -> VideoRequest:
        selected = catalog.profile(self.model_key)
        if "input_mode" not in self.model_fields_set:
            self.input_mode = selected.input_mode
        if self.liteca and (self.model_key != minimax_h3.KEY or self.input_mode != "text-to-video" or self.turbo):
            raise ValueError(tr("LiteCa requires MiniMax H3 FL2VA in Text-to-Video with Turbo off."))
        if not selected.max_images and self.input_mode != "text-to-video":
            raise ValueError(tr("This video model takes text prompts only."))
        # Saved recipes carry every field at its default, so only a value that would change something counts.
        layout_used = bool(self.layout_video or self.blend_path or self.auto_references or self.keyframe_frames or self.keyframe_strengths
                           or self.adapter_strength != 1.0 or self.video_strength != 1.0)
        if (selected.input_mode == "layout") != (self.input_mode == "layout"):
            raise ValueError(tr("LTX 2.5 — Layout to Render takes a layout video and a Look Still, and only that model does."))
        if self.input_mode == "layout":
            self._valid_layout(selected)
        elif layout_used:
            raise ValueError(tr("Layout video, keyframe frames and strengths belong to LTX 2.5 — Layout to Render."))
        elif self.input_mode == "text-to-video":
            if not selected.supports_text_to_video:
                raise ValueError(tr("This video model does not support Text-to-Video in Will It Run."))
            if self.image or self.images or self.keyframe_times or self.end_image:
                raise ValueError(tr("Text-to-Video takes a prompt without keyframe pictures or times."))
            if not self.prompt.strip():
                raise ValueError(tr("Describe the scene to generate a video from text."))
            if self.negative.strip() or self.motion_frames is not None:
                raise ValueError(tr("Text-to-Video uses the model's own negative prompt and motion settings."))
        else:
            if self.images:
                if len(self.images) > selected.max_images:
                    raise ValueError(tr("This video model accepts at most {count} keyframe pictures.").format(count=selected.max_images))
                if self.image and self.image != self.images[0]:
                    raise ValueError(tr("The first keyframe picture was given twice with different files."))
                self.image = self.images[0]
            elif self.image:
                self.images = [self.image]
            if not self.image or not self.prompt.strip():
                raise ValueError(tr("Choose at least one keyframe picture and describe the movement."))
            if self.end_image or self.negative.strip() or self.motion_frames is not None:
                raise ValueError(tr("Keyframe video models take ordered keyframe pictures only, without a separate ending picture, negative prompt or slow motion."))
        if self.turbo and selected.turbo_steps is None:
            raise ValueError(tr("This video model has no Turbo recipe."))
        steps = selected.turbo_steps if self.turbo and selected.turbo_steps else selected.steps
        for name, value in (("fps", selected.fps), ("steps", steps), ("cfg", selected.cfg)):
            if name not in self.model_fields_set:
                setattr(self, name, value)
        if (self.steps, self.cfg, self.fps) != (steps, selected.cfg, selected.fps):
            raise ValueError(tr("This video model uses {steps} steps, CFG {cfg} and {fps} FPS.").format(
                steps=steps, cfg=selected.cfg, fps=selected.fps))
        for name in ("width", "height"):
            if name not in self.model_fields_set:
                setattr(self, name, getattr(selected, name))
        if self.duration_seconds is not None:
            if self.duration_seconds < selected.min_seconds:
                raise ValueError(tr("This video model needs at least {seconds} seconds.").format(seconds=selected.min_seconds))
            self.frames = selected.frames_for(self.duration_seconds)
        elif "frames" not in self.model_fields_set:
            self.frames = selected.frames_for(selected.min_seconds)
        if (self.frames - selected.frame_offset) % selected.frame_stride:
            raise ValueError(tr("Video frames must follow {stride}n+{offset} for this model.").format(
                stride=selected.frame_stride, offset=selected.frame_offset))
        if self.width % selected.size_multiple or self.height % selected.size_multiple:
            raise ValueError(tr("This video model needs dimensions divisible by {multiple}.").format(multiple=selected.size_multiple))
        if selected.key == anyflow.KEY and (
            self.frames != anyflow.FRAMES
            or sorted((self.width, self.height)) != [anyflow.HEIGHT, anyflow.WIDTH]
            or self.duration_seconds not in (None, 5)
        ):
            raise ValueError(tr("AnyFlow uses 81 frames at 832 x 480 or 480 x 832."))
        if max(self.width, self.height) > selected.max_side:
            raise ValueError(tr("This video model generates at most {side} pixels on a side.").format(side=selected.max_side))
        if self.input_mode == "layout":
            if any(not 0 < f < self.frames for f in self.keyframe_frames):
                raise ValueError(tr("Extra keyframes must land inside the clip, after the first frame (1 to {last}).").format(
                    last=self.frames - 1))
            for name in (self.layout_video, *self.images):
                if ".." in name or name.startswith(("/", "\\")) or ":" in name:
                    raise ValueError(tr("Choose a layout video and a Look Still uploaded to the engine."))
            return self
        if self.keyframe_times:
            if len(self.keyframe_times) != len(self.images):
                raise ValueError(tr("Give one time for each keyframe picture."))
            if any(t < 0 or t > self.seconds() for t in self.keyframe_times):
                raise ValueError(tr("Keyframe times must be between 0 and {seconds} seconds.").format(seconds=f"{self.seconds():g}"))
        indices = frame_indices(self.times(), self.seconds(), self.frames)
        if any(b <= a for a, b in pairwise(indices)):
            raise ValueError(tr("Keyframe times must increase and land on different frames."))
        for image in self.images:
            if ".." in image or image.startswith(("/", "\\")) or ":" in image:
                raise ValueError(tr("Choose at least one keyframe picture and describe the movement."))
        return self


def workflow(r: VideoRequest, files: dict[str, str], job_id: str) -> dict[str, Any]:
    """The family's own generation graph."""
    family = catalog.profile(r.model_key).family
    if family == "ltx25-layout":
        return ltx25_layout.workflow(r, files, job_id)
    if family == "minimax-h3":
        return minimax_h3.workflow(r, files, job_id)
    if family == "pi-h3":
        return pi_h3.workflow(r, files, job_id)
    if family == "eros-max":
        return eros_max.workflow(r, files, job_id)
    if family == "ltx25":
        return ltx25.workflow(r, files, job_id)
    raise ValueError(tr("AnyFlow runs in its own local runtime."))


def check_request(selected: catalog.VideoProfile) -> VideoRequest:
    """A representative request of the profile, to list the node classes its graph needs."""
    if selected.input_mode == "layout":
        return VideoRequest(model_key=selected.key, input_mode="layout", layout_video="layout.mp4",
                            images=["look.png", "middle.png"], keyframe_frames=[32], keyframe_strengths=[0.8],
                            prompt="check")
    return VideoRequest(model_key=selected.key, images=["first.png", "middle.png", "last.png"], prompt="check",
                        turbo=selected.turbo_steps is not None)


class VideoStudio:
    def __init__(self, images: Any, *, directory: Path | None = None, models_dir: Path | None = None,
                 model_keys: tuple[str, ...] | None = None) -> None:
        self.images = images
        self.directory = directory or paths.local_dir() / "videos"
        self.models_dir = models_dir or Path(r"D:\Models")
        self.profiles = catalog.PROFILES if model_keys is None else tuple(catalog.profile(key) for key in model_keys)
        engine = getattr(images, "engine", None)
        custom_nodes = {"pi-h3": (pi_h3.CUSTOM_NODE_NAME, pi_h3.CUSTOM_NODE_REPO, pi_h3.CUSTOM_NODE_REV),
                        "ltx25-layout": (ltx25_layout.CUSTOM_NODE_NAME, "bundled", "")}
        self.setups = {
            p.family: KeyframeModelSetup(engine, self.models_dir / "video" / catalog.FOLDERS[p.family],
                                         [a for a in catalog.assets() if (a["role"], a["filename"], a["folder"]) in p.requirements()],
                                         recommended_vram_gb=p.recommended_vram_gb,
                                         custom_node=custom_nodes.get(p.family))
            for p in self.profiles if p.key != anyflow.KEY}
        self.anyflow = anyflow.AnyFlowSetup(self.models_dir / "video" / "anyflow2")
        self.liteca = liteca.LiteCaSetup(engine, self.models_dir / "video" / "liteca")
        self.lock = threading.RLock()
        self.jobs: dict[str, dict[str, Any]] = {}
        # Layout videos handed to the engine this session, with what ffprobe measured in them.
        self.layouts: dict[str, dict[str, Any]] = {}

    def add_layout(self, data: bytes, filename: str) -> dict[str, Any]:
        """Measure a layout video and hand it to the engine; the answer says what the model will use of it."""
        tools = video_finish.tools()
        if not tools.get("ffprobe"):
            raise ValueError(tr("Reading a layout video needs local FFmpeg and FFprobe."))
        with tempfile.TemporaryDirectory(prefix="layout-") as scratch:
            source = Path(scratch) / "layout.mp4"
            source.write_bytes(data)
            info = video_finish.probe(source)
        if not info["frames"] or not info["width"]:
            raise ValueError(tr("This file has no readable video stream."))
        name = self.images.client.upload(data, f"layout-{uuid.uuid4().hex[:12]}-{Path(filename).name[-60:]}")
        usable = ltx25_layout.snap_frames(info["frames"])
        row = {**info, "name": name, "usable_frames": usable, "trimmed_frames": info["frames"] - usable,
               "fps_ok": info["fps"] is not None and abs(info["fps"] - ltx25_layout.FPS) < 0.01,
               "size_ok": info["width"] % 64 == 0 and info["height"] % 64 == 0}
        with self.lock:
            self.layouts[name] = row
        return row

    def _check_layout(self, request: VideoRequest) -> None:
        with self.lock:
            layout = self.layouts.get(request.layout_video)
        if layout is None:
            raise ValueError(tr("Upload the layout video again: the engine was given it in an earlier session."))
        if not layout["fps_ok"]:
            raise ValueError(tr("The layout video runs at {fps} FPS; Layout to Render needs a 24 FPS layout.").format(
                fps=f"{layout['fps']:g}" if layout["fps"] else "?"))
        if request.frames > layout["frames"]:
            raise ValueError(tr("The layout video has {frames} frames; choose at most {usable}.").format(
                frames=layout["frames"], usable=layout["usable_frames"]))
        source, target = layout["width"] / layout["height"], request.width / request.height
        if abs(source - target) / target > 0.02:
            raise ValueError(tr("{width}x{height} would stretch the {lw}x{lh} layout: keep its shape.").format(
                width=request.width, height=request.height, lw=layout["width"], lh=layout["height"]))

    def setup(self, key: str) -> VideoModelSetup:
        self.require_model(key)
        if key == anyflow.KEY:
            return self.anyflow
        return self.setups[catalog.profile(key).family]

    def require_model(self, key: str) -> None:
        if all(profile.key != key for profile in self.profiles):
            raise ValueError(tr("Unknown video model: {key}.").format(key=key))

    def status(self) -> dict[str, Any]:
        client = self.images.client
        available = client.available()
        folders = sorted({folder for p in self.profiles for _, _, folder in p.requirements()})
        listed = client.all_models(folders) if available else {}
        objects = client.object_info() if available else {}
        models = []
        for selected in self.profiles:
            setup = self.setup(selected.key)
            state = setup.status()
            assets = {a["filename"]: a for a in setup.assets}
            files = {}
            rows = []
            for role, name, folder in selected.requirements():
                names = listed.get(folder) or []
                found = next((n for n in names if n.replace("\\", "/").split("/")[-1] == name), None)
                source = asset_path(setup.root, assets[name])
                present = source.is_file()
                valid_size = not present or source.stat().st_size == assets[name]["size"]
                if found and valid_size:
                    files[role] = found
                rows.append({"role": role, "name": name, "visible": found is not None and valid_size,
                             "source_present": present, "size_valid": valid_size,
                             "gated": bool(assets[name].get("gated")),
                             "page": f"https://huggingface.co/{assets[name]['repo']}" if assets[name].get("gated") else None})
            isolated = selected.key == anyflow.KEY
            missing = []
            if not isolated:
                graph = workflow(check_request(selected), {role: name for role, name, _ in selected.requirements()}, "check")
                classes = {n["class_type"] for n in graph.values()}
                missing = sorted(classes - objects.keys()) if available else []
            runtime_ready = state["weights_ready"] and state["source_ready"] and state["environment"]["ready"]
            models.append({"key": selected.key, "name": selected.name,
                           "ready": (isolated or available) and len(files) == len(selected.requirements()) and not missing
                           and runtime_ready,
                           "components": rows, "files": files, "missing_nodes": missing, "setup": state,
                           "input_mode": selected.input_mode, "supports_text_to_video": selected.supports_text_to_video,
                           "max_images": selected.max_images,
                           "size_multiple": selected.size_multiple, "frame_stride": selected.frame_stride,
                           "frame_offset": selected.frame_offset, "min_seconds": selected.min_seconds,
                           "turbo_steps": selected.turbo_steps,
                           "defaults": {"fps": selected.fps, "steps": selected.steps, "cfg": selected.cfg,
                                        "width": selected.width, "height": selected.height}})
        with self.lock:
            jobs = [dict(j) for j in reversed(list(self.jobs.values()))]
        finishing = video_finish.tools()
        liteca_setup = self.liteca.status()
        return {"available": available, "models": models, "jobs": jobs,
                "liteca": {"ready": liteca_setup["source_ready"] and liteca.NODE in objects, "setup": liteca_setup},
                "finishing": {"ready": all(finishing.values()), "tools": finishing,
                              "width": 1920, "height": 1080, "fps": 30, "min_seconds": 5, "max_seconds": 15}}

    def generate(self, request: VideoRequest) -> dict[str, Any]:
        self.require_model(request.model_key)
        status = self.status()
        selected = next(m for m in status["models"] if m["key"] == request.model_key)
        if not selected["ready"]:
            if request.model_key == anyflow.KEY:
                raise ValueError(tr("Complete AnyFlow setup before generating."))
            raise ValueError(tr("The video engine is not ready. Check the components and start the engine."))
        if request.liteca and not status["liteca"]["ready"]:
            raise ValueError(tr("Set up LiteCa and restart ComfyUI before generating with it."))
        if request.duration_seconds is not None and not status["finishing"]["ready"]:
            raise ValueError(tr("Full HD video needs local FFmpeg and FFprobe."))
        if request.blend_path and not Path(request.blend_path).is_file():
            raise ValueError(tr("The Blender project could not be found."))
        if request.input_mode == "layout" and not request.blend_path:
            self._check_layout(request)
        request = request.model_copy(update={"seed": uuid.uuid4().int & 0x7fffffff if request.seed < 0 else request.seed})
        with self.lock:
            if any(j["status"] in ("queued", "running") for j in self.jobs.values()):
                raise ValueError(tr("A video is already being generated."))
            job = {"id": uuid.uuid4().hex, "status": "queued", "request": request.model_dump(),
                   "created_at": time.time(), "elapsed": 0, "error": None, "cancel": False,
                   "model_key": request.model_key, "model_name": selected["name"], "stage": "queued",
                   "percent": 0, "step": None, "total": None}
            self.jobs[job["id"]] = job
            if len(self.jobs) > 40:
                del self.jobs[next(iter(self.jobs))]
            result = dict(job)
        threading.Thread(target=self._run, args=(job, request, selected["files"]), daemon=True).start()
        return result

    def _cancel_prompt(self, client: Any, prompt_id: str) -> None:
        # Do not interrupt an image (or a job queued from another app).
        client._request("POST", "/queue", json_body={"delete": [prompt_id]})
        queue = client._json(client._request("GET", "/queue"))
        if any(item[1] == prompt_id for item in queue.get("queue_running", [])):
            client.interrupt()

    def _wait_prompt(self, client: Any, prompt_id: str, started: float, cancelled: Callable[[], bool],
                     progress: Callable[[], None]) -> dict[str, Any]:
        silent_since = None
        while True:
            if cancelled() or time.monotonic() - started > 7200:
                self._cancel_prompt(client, prompt_id)
                if cancelled():
                    raise video_finish.VideoCancelled
                raise ValueError(tr("Video generation timed out after two hours."))
            progress()
            try:
                entry = client.history(prompt_id)
                silent_since = None
            except ComfyUnavailable as exc:
                if not _engine_busy(exc):
                    raise
                silent_since = silent_since or time.monotonic()
                if time.monotonic() - silent_since >= ENGINE_SILENCE_LIMIT:
                    raise
                entry = None
            if entry:
                if error := status_message(entry):
                    raise ValueError(error)
                return entry
            time.sleep(1)

    def _run(self, job: dict[str, Any], request: VideoRequest, files: dict[str, str]) -> None:
        client = self.images.client
        started = time.monotonic()
        stream: ProgressStream | None = None

        def cancelled() -> bool:
            with self.lock:
                job["elapsed"] = round(time.monotonic() - started, 1)
                return bool(job["cancel"])

        def stage(value: str) -> None:
            with self.lock:
                job.update(stage=value, percent={"finishing": 90, "verifying": 97}[value], step=None, total=None)

        def run_reference(graph: dict[str, Any], index: int) -> dict[str, Any]:
            with self.lock:
                job.update(stage="references", percent=None, step=index + 1, total=request.auto_references)
            if cancelled():
                raise video_finish.VideoCancelled
            return self._wait_prompt(client, client.queue(graph), started, cancelled, lambda: None)

        reference_model = None
        try:
            if request.blend_path:
                with self.lock:
                    job.update(status="running", stage="blender")
                # Use the video workspace rather than the Windows sandbox temp path,
                # whose braces Blender interprets as output filename variables.
                with tempfile.TemporaryDirectory(prefix="blender-layout-", dir=paths.ensure(self.directory)) as scratch:
                    layout = layout_automation.blender_layout(
                        Path(request.blend_path), request.width, request.height, request.frames, Path(scratch), cancelled)
                    if cancelled():
                        raise video_finish.VideoCancelled
                    info = self.add_layout(layout.read_bytes(), layout.name)
                request = request.model_copy(update={"blend_path": "", "layout_video": info["name"]})
                self._check_layout(request)
            if request.auto_references:
                with self.lock:
                    job.update(status="running", stage="references")
                indices = layout_automation.reference_frames(request.frames, request.auto_references)
                names, reference_model = layout_automation.generate_references(
                    self.images, request.layout_video, indices, request.prompt, request.seed, run_reference, cancelled)
                request = request.model_copy(update={"images": names, "image": names[0],
                                                     "keyframe_frames": indices[1:], "auto_references": 0,
                                                     "keyframe_strengths": [0.85] * (len(names) - 1)})
            folder = paths.ensure(self.directory)
            with tempfile.TemporaryDirectory(prefix=f"{job['id']}-", dir=folder) as scratch:
                source = Path(scratch) / "native.mp4"
                if request.model_key == anyflow.KEY:
                    with self.lock:
                        job.update(status="running", stage="generation", percent=None)
                    self.anyflow.render(request, source, cancelled)
                else:
                    stream = ProgressStream(client)
                    source.write_bytes(self._comfy_video(job, request, files, stream, started, cancelled))
                output = source
                final = None
                if request.duration_seconds is not None:
                    output = Path(scratch) / "final.mp4"
                    final = video_finish.finish(source, output, seconds=request.duration_seconds,
                                                source_frames=request.frames, cancelled=cancelled, stage=stage,
                                                audio_fps=request.fps)
                if request.input_mode == "layout":
                    runtime = {"layout": self.layouts.get(request.layout_video),
                               "keyframe_frames": [0, *request.keyframe_frames],
                               "keyframe_strengths": [1.0, *request.keyframe_strengths],
                               "frame_mapping": "output frame i = layout frame i (the first N frames)",
                               "audio": "none"}
                    if reference_model:
                        runtime.update(reference_model=reference_model, reference_images=request.images)
                else:
                    runtime = {"keyframe_times": request.times(),
                               "keyframe_frames": frame_indices(request.times(), request.seconds(), request.frames)}
                metadata = {"id": job["id"], "request": request.model_dump(), "created_at": job["created_at"],
                            "elapsed": round(time.monotonic() - started, 1), "model": job["model_name"],
                            "output": final,
                            "runtime": runtime,
                            "timing": {"native_motion_seconds": request.frames / request.fps,
                                       "export_seconds": request.duration_seconds,
                                       "mode": "continuous"}}
                pending = Path(scratch) / "recipe.json"
                pending.write_text(json.dumps(metadata, ensure_ascii=False), encoding="utf-8")
                with self.lock:
                    if cancelled():
                        raise video_finish.VideoCancelled
                    target = folder / f"{job['id']}.mp4"
                    output.replace(target)
                    try:
                        pending.replace(folder / f"{job['id']}.json")
                    except OSError:
                        target.unlink(missing_ok=True)
                        raise
                    job.update(status="done", stage="done", percent=100, step=None, total=None, elapsed=metadata["elapsed"])
        except (video_finish.VideoCancelled, SetupCancelled):
            with self.lock:
                job["status"] = "cancelled"
        except Exception as exc:
            with self.lock:
                job.update(status="failed", error=str(exc))
        finally:
            if stream is not None:
                stream.close()
            with self.lock:
                job["elapsed"] = round(time.monotonic() - started, 1)
            self.images.bus.publish("video.update", {"id": job["id"]})

    def _comfy_video(self, job: dict[str, Any], request: VideoRequest, files: dict[str, str],
                     stream: ProgressStream, started: float, cancelled: Callable[[], bool]) -> bytes:
        client = self.images.client
        graph = workflow(request, files, job["id"])
        save_id = next((key for key, node in graph.items() if node["class_type"] == "SaveVideo"), "16")
        progress = VideoProgress(graph)
        prompt_id = client.queue(graph)
        progress.prompt_id = prompt_id
        with self.lock:
            job.update(status="running", stage="generation", percent=None, step=None, total=None)

        def poll_progress() -> None:
            for event in stream.poll():
                update = progress.event(event)
                if update:
                    with self.lock:
                        job.update(update)

        entry = self._wait_prompt(client, prompt_id, started, cancelled, poll_progress)
        outputs = entry.get("outputs", {}).get(save_id, {})
        videos = outputs.get("images", []) + outputs.get("videos", [])
        video = next((v for v in videos if str(v.get("filename", "")).lower().endswith(".mp4")), None)
        if not video:
            raise ValueError(tr("The engine finished without producing an MP4 video."))
        stream.close()
        with self.lock:
            job.update(stage="saving", percent=89, step=None, total=None)
        return client.view(video["filename"], video.get("subfolder", ""), video.get("type", "output"))

    def cancel(self, job_id: str) -> dict[str, Any]:
        with self.lock:
            job = self.jobs[job_id]
            if job["status"] in ("queued", "running"):
                job["cancel"] = True
            return dict(job)

    def file(self, video_id: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}", video_id):
            raise KeyError(video_id)
        path = self.directory / f"{video_id}.mp4"
        if not path.is_file():
            raise KeyError(video_id)
        return path

    def gallery(self) -> list[dict[str, Any]]:
        rows = []
        for path in self.directory.glob("*.json"):
            try:
                row = json.loads(path.read_text(encoding="utf-8"))
                self.file(row["id"])
                rows.append(row)
            except (OSError, ValueError, KeyError):
                continue
        return sorted(rows, key=lambda row: row["created_at"], reverse=True)
