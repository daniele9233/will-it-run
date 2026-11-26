"""pi-H3 (Lakonik) 2- and 4-step DWD workflows on MiniMax H3 FL2VA via ComfyUI-piFlow.

Shares the MiniMax H3 FL2VA INT8 base weights, text encoder and VAEs already stored in
``D:\\Models\\video\\minimaxh3`` and adds only the pinned DWD adapters. DWD (Decoding Without a
Decoder) predicts video pixels directly at the last sampling step, skipping the video VAE decoder
while keeping synchronized audio via VAEDecodeAudio.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from agentfit.i18n import tr
from agentfit.imagegen import minimax_h3
from agentfit.imagegen.keyframes import frame_indices

if TYPE_CHECKING:
    from agentfit.imagegen.video import VideoRequest

KEY = "pi-h3-dwd"
MAX_IMAGES = minimax_h3.MAX_IMAGES
FPS = minimax_h3.FPS
STEPS = 4
TURBO_STEPS = 2
SAMPLER = "euler"
MAX_RAW_T_4STEP = 0.96
MAX_RAW_T_2STEP = 0.93
FINAL_STEP_SIZE_SCALE = 0.6
SHIFT_VIDEO = 12.0
SHIFT_AUDIO = 3.0

CUSTOM_NODE_NAME = "ComfyUI-piFlow"
CUSTOM_NODE_REPO = "https://github.com/Lakonik/ComfyUI-piFlow.git"
CUSTOM_NODE_REV = "e0ca46f7a7dcd080d8ab1d759719e8bc046617f0"


def adapter_assets() -> list[dict[str, Any]]:
    return json.loads((Path(__file__).parent / "data" / "pi_h3_assets.json").read_text(encoding="utf-8"))


def assets() -> list[dict[str, Any]]:
    base = [a for a in minimax_h3.assets() if a["role"] != "turbo"]
    return base + adapter_assets()


def workflow(r: VideoRequest, files: dict[str, str], job_id: str) -> dict[str, Any]:
    """Condition empty MiniMax H3 AV latents and sample with pi-H3 DWD (4 steps or 2-step Turbo)."""
    def node(kind: str, **inputs: Any) -> dict[str, Any]:
        return {"class_type": kind, "inputs": inputs}

    images = list(r.images) or ([r.image] if r.image else [])
    if r.input_mode == "keyframes" and not 1 <= len(images) <= MAX_IMAGES:
        raise ValueError(tr("MiniMax H3 uses between 1 and {count} keyframe pictures.").format(count=MAX_IMAGES))
    indices = frame_indices(r.times(), r.seconds(), r.frames)
    adapter_role = "adapter_2step" if r.turbo else "adapter_4step"
    max_raw_t = MAX_RAW_T_2STEP if r.turbo else MAX_RAW_T_4STEP

    graph: dict[str, Any] = {
        "1": node("UNETLoader", unet_name=files["high"], weight_dtype="default"),
        "2": node("CLIPLoader", clip_name=files["encoder"], type="minimax", device="default"),
        "3": node("VAELoader", vae_name=files["vae"]),
        "4": node("VAELoader", vae_name=files["audio_vae"]),
        "5": node("Load LakonLab Adapter", model=["1", 0], adapter_name=files[adapter_role], adapter_strength=1.0),
        "7": node("MiniMaxH3SigmaShift", model=["5", 0], shift_video=SHIFT_VIDEO, shift_audio=SHIFT_AUDIO),
    }
    conditioning = node("MiniMaxH3ImageToVideo", clip=["2", 0], vae=["3", 0],
                        prompt=minimax_h3.structured_prompt(r.prompt, indices, r.frames),
                        width=r.width, height=r.height, length=r.frames)
    guides: list[tuple[str, int]] = []
    for index, (name, frame) in enumerate(zip(images, indices, strict=True)):
        load = str(100 + index)
        graph[load] = node("LoadImage", image=name)
        if frame == 0 and "first_frame" not in conditioning["inputs"]:
            conditioning["inputs"]["first_frame"] = [load, 0]
        elif frame == r.frames - 1 and "last_frame" not in conditioning["inputs"]:
            conditioning["inputs"]["last_frame"] = [load, 0]
        else:
            guides.append((load, frame))
    graph["6"] = conditioning
    positive: list[Any] = ["6", 0]
    for index, (load, frame) in enumerate(guides):
        guide = str(200 + index)
        graph[guide] = node("MiniMaxH3AddGuide", positive=positive, latent=["6", 1], frame_idx=frame,
                            vae=["3", 0], image=[load, 0])
        positive = [guide, 0]
    graph.update({
        "8": node("RandomNoise", noise_seed=r.seed),
        "9": node("KSamplerSelect", sampler_name=SAMPLER),
        "10": node("pi-Flow Scheduler", model=["7", 0], steps=r.steps, min_raw_t=0.0,
                   max_raw_t=max_raw_t, final_step_size_scale=FINAL_STEP_SIZE_SCALE),
        "12": node("BasicGuider", model=["7", 0], conditioning=positive),
        "11": node("SamplerCustomAdvanced", noise=["8", 0], guider=["12", 0], sampler=["9", 0],
                   sigmas=["10", 0], latent_image=["6", 1]),
        "13": node("DWD Decode", samples=["11", 0]),
        "14": node("VAEDecodeAudio", samples=["11", 0], vae=["4", 0]),
        "15": node("CreateVideo", images=["13", 0], audio=["14", 0], fps=FPS),
        "16": node("SaveVideo", video=["15", 0], filename_prefix=f"WillItRun/video/{job_id}", format="mp4"),
    })
    return graph
