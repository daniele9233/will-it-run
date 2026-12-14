"""Explicit local video profiles; the selected quantizations never change silently."""
from __future__ import annotations

from dataclasses import dataclass

from agentfit.i18n import tr
from agentfit.imagegen import anyflow, eros_max, ltx25, ltx25_layout, minimax_h3, pi_h3

DEFAULT = minimax_h3.KEY
STUDIO_MODELS = (DEFAULT,)


@dataclass(frozen=True)
class VideoProfile:
    key: str
    name: str
    family: str
    fps: int
    steps: int
    size_multiple: int
    width: int
    height: int
    frame_stride: int
    frame_offset: int
    max_images: int
    cfg: float = 1.0
    input_mode: str = "keyframes"
    supports_text_to_video: bool = False
    min_seconds: int = 5
    turbo_steps: int | None = None
    recommended_vram_gb: int = 24
    max_side: int = 1408  # the generation sizes each profile was tested at; Layout to Render publishes 1920x1088

    def frames_for(self, seconds: int) -> int:
        count = seconds * self.fps
        return count + (self.frame_offset - count) % self.frame_stride

    def requirements(self) -> list[tuple[str, str, str]]:
        if self.key == anyflow.KEY:
            return []
        module = {"minimax-h3": minimax_h3, "pi-h3": pi_h3, "eros-max": eros_max, "ltx25": ltx25,
                  "ltx25-layout": ltx25_layout}[self.family]
        return [(a["role"], a["filename"], a["folder"]) for a in module.assets()]


PROFILES = (
    VideoProfile(minimax_h3.KEY, "MiniMax H3 FL2VA · INT8", "minimax-h3", fps=minimax_h3.FPS,
                 steps=minimax_h3.STEPS, turbo_steps=minimax_h3.TURBO_STEPS, size_multiple=32,
                 width=1344, height=768, frame_stride=17, frame_offset=5, max_images=minimax_h3.MAX_IMAGES,
                 supports_text_to_video=True),
    VideoProfile(pi_h3.KEY, "pi-H3 DWD · MiniMax H3 · INT8", "pi-h3", fps=pi_h3.FPS,
                 steps=pi_h3.STEPS, turbo_steps=pi_h3.TURBO_STEPS, size_multiple=32,
                 width=1344, height=768, frame_stride=17, frame_offset=5, max_images=pi_h3.MAX_IMAGES,
                 supports_text_to_video=True),
    VideoProfile(eros_max.KEY, "10Eros-Max v1.0 · MiniMax H3 · INT8", "eros-max", fps=eros_max.FPS,
                 steps=eros_max.STEPS, size_multiple=32, width=960, height=544, frame_stride=17,
                 frame_offset=5, max_images=eros_max.MAX_IMAGES, supports_text_to_video=True),
    VideoProfile(ltx25.KEY, "LTX-2.5 · two-stage · INT8", "ltx25", fps=ltx25.FPS, steps=8,
                 size_multiple=64, width=1280, height=704, frame_stride=8, frame_offset=1,
                 max_images=ltx25.MAX_IMAGES, supports_text_to_video=True),
    VideoProfile(anyflow.KEY, "AnyFlow 2.0 · Wan2.1 14B · BF16", "anyflow2", fps=anyflow.FPS,
                 steps=anyflow.STEPS, size_multiple=16, width=anyflow.WIDTH, height=anyflow.HEIGHT,
                 frame_stride=4, frame_offset=1, max_images=0, input_mode="text-to-video",
                 supports_text_to_video=True, recommended_vram_gb=16),
    # Video-to-video: a grey layout animation plus a Look Still; the base files are the LTX-2.5 ones above.
    VideoProfile(ltx25_layout.KEY, "LTX 2.5 — Layout to Render · INT8", "ltx25-layout", fps=ltx25_layout.FPS, steps=8,
                 size_multiple=64, width=1024, height=576, frame_stride=8, frame_offset=1,
                 max_images=1 + ltx25_layout.MAX_KEYFRAMES, input_mode="layout", min_seconds=3, max_side=1920,
                 recommended_vram_gb=16),
)
# Folder of each family under D:\Models\video. pi-H3 and 10Eros-Max share the MiniMax H3 folder (encoder and VAEs);
# Layout to Render shares the LTX-2.5 folder and adds only its adapter under loras/.
FOLDERS = {"minimax-h3": "minimaxh3", "pi-h3": "minimaxh3", "eros-max": "minimaxh3", "ltx25": "ltx25",
           "ltx25-layout": "ltx25"}


def profile(key: str) -> VideoProfile:
    for item in PROFILES:
        if item.key == key:
            return item
    raise ValueError(tr("Unknown video model: {key}.").format(key=key))


def assets() -> list[dict]:
    """Pinned URLs, byte lengths and SHA-256, verified against the publishers' Hub trees."""
    seen: set[tuple[str, str]] = set()
    result: list[dict] = []
    for item in minimax_h3.assets() + pi_h3.assets() + eros_max.assets() + ltx25.assets() + ltx25_layout.assets():
        key = (item["folder"], item["filename"])
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result
