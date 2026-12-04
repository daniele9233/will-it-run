"""LTX-2.5 22B IC-LoRA Layout to Render on native ComfyUI nodes.

The adapter turns a grey layout animation (a clay or blocking render from Blender or another 3D tool) into a
finished shot: the layout sets the camera and where objects sit, the Look Still sets palette, light and materials.
It runs on the distilled LTX-2.5 already used by the keyframe profile, so every base file is shared.

The graph follows the published two-stage distilled recipe of the model card:
  stage 1 at half resolution, 8 steps; the x2 latent upsampler; stage 2 at full resolution, 3 steps entering at
  sigma 0.909; CFG 1; euler_ancestral; seed 42 for the published examples.
As in the official ComfyUI graph (LTX-2.5_ICLoRA_Layout_To_Render_Two_Stage_Distilled.json, read on 2026-11-27):
the layout video is an IC-LoRA guide at frame 0 and the Look Still a guide at RoPE position -1 (before the clip), in
both stages (the Python recipe's --stage-2-ic-lora); video only, CFGGuider at CFG 1, seed 42 in both stages.
Extra keyframes are guides at their own frame index in both stages. The negative prompt has no effect at CFG 1, so it
is not offered. The output is silent.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from agentfit.imagegen import ltx25

if TYPE_CHECKING:
    from agentfit.imagegen.video import VideoRequest

KEY = "ltx25-layout-to-render"
FPS = 24
SEED = 42
MAX_KEYFRAMES = 4  # pictures besides the Look Still
SAMPLER = "euler_ancestral"
SIGMAS = ltx25.SIGMAS
REFINE_SIGMAS = "0.909375, 0.725, 0.421875, 0.0"
# Prompting advice of the model card: describe the finished first frame, never the tool or the clay.
TOOL_WORDS = ("clay", "blockout", "blender", "unreal", "viewport", "playblast")
# The Look Still guide at RoPE position -1 needs the official node's reading of a negative index; ComfyUI's core
# LTXVAddGuide counts negatives back from the end. A one-difference subclass ships with the app (data/comfy_nodes).
LOOK_NODE = "WillItRunLTXVReferenceGuide"
CUSTOM_NODE_NAME = "WillItRun-LTX"


def adapter_assets() -> list[dict[str, Any]]:
    return json.loads((Path(__file__).parent / "data" / "ltx25_layout_assets.json").read_text(encoding="utf-8"))


def assets() -> list[dict[str, Any]]:
    return ltx25.assets() + adapter_assets()


def snap_frames(frames: int) -> int:
    """The longest 8k+1 clip that fits in `frames` (the recipe trims a 72-frame layout to 65)."""
    return max(1, (frames - 1) // 8 * 8 + 1)


def workflow(r: VideoRequest, files: dict[str, str], job_id: str) -> dict[str, Any]:
    def node(kind: str, **inputs: Any) -> dict[str, Any]:
        return {"class_type": kind, "inputs": inputs}

    half = (r.width // 2, r.height // 2)
    extra = list(zip(r.images[1:], r.keyframe_frames, r.keyframe_strengths, strict=True))
    graph: dict[str, Any] = {
        "1": node("UNETLoader", unet_name=files["high"], weight_dtype="default"),
        "2": node("LoraLoaderModelOnly", model=["1", 0], lora_name=files["layout_lora"], strength_model=r.adapter_strength),
        "3": node("GetICLoRAParameters", iclora_model=["2", 0]),
        "4": node("CLIPLoader", clip_name=files["encoder"], type="ltxv", device="default"),
        "5": node("VAELoader", vae_name=files["vae"]),
        "7": node("CLIPTextEncode", clip=["4", 0], text=r.prompt.strip()),
        "8": node("CLIPTextEncode", clip=["4", 0], text=""),
        "9": node("LTXVConditioning", positive=["7", 0], negative=["8", 0], frame_rate=float(FPS)),
        "10": node("LoadImage", image=r.image),
        "11": node("LoadVideo", file=r.layout_video),
        "12": node("GetVideoComponents", video=["11", 0]),
        # exactly the first N layout frames: frame i of the output is frame i of the Blender layout
        "13": node("ImageFromBatch", image=["12", 0], batch_index=0, length=r.frames),
        "14": node("EmptyLTXVLatentVideo", width=half[0], height=half[1], length=r.frames, batch_size=1),
        "16": node("KSamplerSelect", sampler_name=SAMPLER),
        "17": node("LatentUpscaleModelLoader", model_name=files["upscaler"]),
    }
    for index, (name, _, _) in enumerate(extra):
        graph[str(100 + index)] = node("LoadImage", image=name)

    def guides(base: int, positive: list[Any], negative: list[Any], latent: list[Any]) -> tuple[list[Any], list[Any], list[Any]]:
        """The layout as IC-LoRA guide at frame 0, the Look Still at RoPE position -1, then the extra keyframes."""
        graph[str(base)] = node("LTXVAddGuide", positive=positive, negative=negative, vae=["5", 0], latent=latent,
                                image=["13", 0], frame_idx=0, strength=r.video_strength, iclora_parameters=["3", 0])
        graph[str(base + 1)] = node(LOOK_NODE, positive=[str(base), 0], negative=[str(base), 1], vae=["5", 0],
                                    latent=[str(base), 2], image=["10", 0], frame_idx=-1, strength=1.0,
                                    iclora_parameters=["3", 0])
        positive, negative, latent = [str(base + 1), 0], [str(base + 1), 1], [str(base + 1), 2]
        for index, (_, frame, strength) in enumerate(extra):
            key = str(base + 2 + index)
            graph[key] = node("LTXVAddGuide", positive=positive, negative=negative, vae=["5", 0], latent=latent,
                              image=[str(100 + index), 0], frame_idx=frame, strength=strength)
            positive, negative, latent = [key, 0], [key, 1], [key, 2]
        return positive, negative, latent

    positive, negative, latent = guides(200, ["9", 0], ["9", 1], ["14", 0])
    graph.update({
        "21": node("CFGGuider", model=["2", 0], positive=positive, negative=negative, cfg=1.0),
        "22": node("RandomNoise", noise_seed=r.seed),
        "23": node("ManualSigmas", sigmas=SIGMAS),
        "24": node("SamplerCustomAdvanced", noise=["22", 0], guider=["21", 0], sampler=["16", 0], sigmas=["23", 0],
                   latent_image=latent),
        "26": node("LTXVCropGuides", positive=positive, negative=negative, latent=["24", 0]),
        "27": node("LTXVLatentUpsampler", samples=["26", 2], upscale_model=["17", 0], vae=["5", 0]),
    })
    positive, negative, latent = guides(300, ["26", 0], ["26", 1], ["27", 0])
    graph.update({
        "31": node("CFGGuider", model=["2", 0], positive=positive, negative=negative, cfg=1.0),
        "32": node("RandomNoise", noise_seed=r.seed),
        "33": node("ManualSigmas", sigmas=REFINE_SIGMAS),
        "34": node("SamplerCustomAdvanced", noise=["32", 0], guider=["31", 0], sampler=["16", 0], sigmas=["33", 0],
                   latent_image=latent),
        "36": node("LTXVCropGuides", positive=positive, negative=negative, latent=["34", 0]),
        "37": node("VAEDecodeTiled", samples=["36", 2], vae=["5", 0], tile_size=512, overlap=64,
                   temporal_size=64, temporal_overlap=16),
        "38": node("CreateVideo", images=["37", 0], fps=float(FPS)),
        "39": node("SaveVideo", video=["38", 0], filename_prefix=f"WillItRun/video/{job_id}", format="mp4"),
    })
    return graph
