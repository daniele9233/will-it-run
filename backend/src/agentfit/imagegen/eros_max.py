"""10Eros-Max v1.0 (TenStrip), a community finetune of MiniMax H3, on native ComfyUI nodes.

The checkpoint is the 8-step Turbo "hybrid" in the native INT8 ConvRot format: the Turbo fusion is
baked in, so there is no Turbo LoRA and no Turbo toggle. It reuses the MiniMax H3 text encoder and
VAEs already stored in ``D:\\Models\\video\\minimaxh3`` and adds only the one transformer file.
Conditioning is the same as MiniMax H3 FL2VA (first/last pictures plus pinned guides), and the
author's starting recipe for the 8stepTurbo files is applied: video/audio sigma shift 12/3, 8 steps,
Euler with the simple scheduler, dense attention, CFG 1.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from agentfit.imagegen import minimax_h3

if TYPE_CHECKING:
    from agentfit.imagegen.video import VideoRequest

KEY = "eros-max-h3"
MAX_IMAGES = minimax_h3.MAX_IMAGES
FPS = minimax_h3.FPS
STEPS = 8
SAMPLER = "euler"
SCHEDULER = "simple"
SHIFT_VIDEO = 12.0
SHIFT_AUDIO = 3.0


def transformer_assets() -> list[dict[str, Any]]:
    return json.loads((Path(__file__).parent / "data" / "eros_max_assets.json").read_text(encoding="utf-8"))


def assets() -> list[dict[str, Any]]:
    """Shared MiniMax H3 encoder and VAEs, with 10Eros-Max in place of the FL2VA transformer and Turbo LoRA."""
    shared = [a for a in minimax_h3.assets() if a["role"] not in ("high", "turbo")]
    return shared + transformer_assets()


def workflow(r: VideoRequest, files: dict[str, str], job_id: str) -> dict[str, Any]:
    """Condition empty MiniMax H3 AV latents on text and keyframes and sample the 8-step Turbo checkpoint."""
    def node(kind: str, **inputs: Any) -> dict[str, Any]:
        return {"class_type": kind, "inputs": inputs}

    graph: dict[str, Any] = {
        "1": node("UNETLoader", unet_name=files["high"], weight_dtype="default"),
        "2": node("CLIPLoader", clip_name=files["encoder"], type="minimax", device="default"),
        "3": node("VAELoader", vae_name=files["vae"]),
        "4": node("VAELoader", vae_name=files["audio_vae"]),
        "7": node("MiniMaxH3SigmaShift", model=["1", 0], shift_video=SHIFT_VIDEO, shift_audio=SHIFT_AUDIO),
    }
    positive = minimax_h3.add_conditioning(graph, r)
    graph.update({
        "8": node("RandomNoise", noise_seed=r.seed),
        "9": node("KSamplerSelect", sampler_name=SAMPLER),
        "10": node("BasicScheduler", model=["7", 0], scheduler=SCHEDULER, steps=r.steps, denoise=1.0),
        "12": node("BasicGuider", model=["7", 0], conditioning=positive),
        "11": node("SamplerCustomAdvanced", noise=["8", 0], guider=["12", 0], sampler=["9", 0],
                   sigmas=["10", 0], latent_image=["6", 1]),
        "13": node("VAEDecode", samples=["11", 0], vae=["3", 0]),
        "14": node("VAEDecodeAudio", samples=["11", 0], vae=["4", 0]),
        "15": node("CreateVideo", images=["13", 0], audio=["14", 0], fps=FPS),
        "16": node("SaveVideo", video=["15", 0], filename_prefix=f"WillItRun/video/{job_id}", format="mp4"),
    })
    return graph
