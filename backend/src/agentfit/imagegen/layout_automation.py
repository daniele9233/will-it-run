"""Prepare Blender layouts and generate image guides in the local ComfyUI queue."""
from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agentfit.i18n import tr
from agentfit.imagegen import templates, video_finish
from agentfit.imagegen.comfy import produced_images
from agentfit.imagegen.service import GenerationRequest, ImageStudio

REFERENCE_MODELS = ("qwen-image-2.1-int8", "qwen-image-2.1-uc")
REFERENCE_TEMPLATE = "qwen_image_edit"

# Only Will It Run's script is executed. The project is opened with autoexec disabled.
BLENDER_EXPORT = """
import bpy, sys
args = sys.argv[sys.argv.index('--') + 1:]
width, height, count = map(int, args[:3])
scene = bpy.context.scene
if not scene.camera:
    raise RuntimeError('The active scene has no camera')
if scene.frame_end - scene.frame_start + 1 < count:
    raise RuntimeError(f'The scene needs at least {count} frames')
render = scene.render
if abs((render.resolution_x * render.pixel_aspect_x /
        (render.resolution_y * render.pixel_aspect_y)) / (width / height) - 1) > 0.02:
    raise RuntimeError('Choose an output with the same aspect ratio as the Blender scene')
if abs(render.fps / render.fps_base - 24) > 0.01:
    raise RuntimeError('Set the Blender scene to 24 FPS to preserve the animation timing')
scene.frame_end = scene.frame_start + count - 1
scene.frame_step = 1
render.engine = 'BLENDER_WORKBENCH'
render.resolution_x, render.resolution_y = width, height
render.resolution_percentage = 100
render.pixel_aspect_x = render.pixel_aspect_y = 1
render.use_border = False
render.use_file_extension = True
render.film_transparent = False
render.image_settings.file_format = 'PNG'
render.filepath = args[3]
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = False
scene.camera.data.dof.use_dof = False
bpy.ops.render.render(animation=True)
"""


def reference_frames(frames: int, count: int) -> list[int]:
    """Keep the Look Still at zero and spread the other guides over the actual output."""
    return [0] if count == 1 else [i * (frames - 1) // (count - 1) for i in range(count)]


def blender_layout(source: Path, width: int, height: int, frames: int, directory: Path,
                   cancelled: Callable[[], bool]) -> Path:
    app = (os.environ.get("WILLITRUN_BLENDER") or shutil.which("blender")
           or next((str(path) for path in (Path(r"D:\programms\Blender\blender.exe"),
                                          *Path(r"C:\Program Files\Blender Foundation").glob("*/blender.exe"))
                    if path.is_file()), None))
    if not app:
        raise ValueError(tr("Blender was not found. Open Blender and export a blockout MP4, or set WILLITRUN_BLENDER."))
    ffmpeg = video_finish.tools().get("ffmpeg")
    if not ffmpeg:
        raise ValueError(tr("Reading a layout video needs local FFmpeg and FFprobe."))
    prefix = directory / "layout-"
    video_finish._run([app, "--background", "--factory-startup", "--disable-autoexec", "--offline-mode",
                       str(source), "--python-exit-code", "1", "--python-expr", BLENDER_EXPORT,
                       "--", str(width), str(height), str(frames), str(prefix)], cancelled, directory)
    images = sorted(directory.glob("layout-*.png"))
    if len(images) != frames:
        raise ValueError(tr("Blender did not render all requested layout frames."))
    # Blender names images after the scene's starting frame, which can be negative.
    images.sort(key=lambda path: int(path.stem.removeprefix("layout-")))
    for index, image in enumerate(images):
        image.rename(directory / f"frame-{index:04d}.png")
    target = directory / "layout.mp4"
    video_finish._run([ffmpeg, "-v", "error", "-nostdin", "-framerate", "24", "-i",
                       str(directory / "frame-%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                       str(target)], cancelled, directory)
    return target


def generate_references(images: ImageStudio, layout_name: str, indices: list[int], prompt: str, seed: int,
                        run_graph: Callable[[dict[str, Any], int], dict[str, Any]],
                        cancelled: Callable[[], bool]) -> tuple[list[str], str]:
    """Edit each exact layout frame, using the first photo as a style guide for later frames."""
    ffmpeg = video_finish.tools().get("ffmpeg")
    if not ffmpeg:
        raise ValueError(tr("Reading a layout video needs local FFmpeg and FFprobe."))
    client = images.client
    names: list[str] = []
    problems = []
    for model_key in REFERENCE_MODELS:
        check = images.check(model_key, REFERENCE_TEMPLATE, GenerationRequest(model_key, image="layout.png"))
        if check["ready"]:
            profile = images.find_model(model_key)
            break
        problems.extend(check["problems"])
    else:
        raise ValueError(tr("Automatic references need a ready Qwen-Image 2.1 model in Images.") + " "
                         + " ".join(dict.fromkeys(problems)))
    template = templates.by_key(REFERENCE_TEMPLATE)
    subfolder, _, filename = layout_name.rpartition("/")
    style = ("Turn the first input frame into a photorealistic live-action photograph. Preserve exactly its camera, "
             "framing, perspective, object placement and silhouettes. Change surface materials and lighting only. ")
    with tempfile.TemporaryDirectory(prefix="layout-references-") as scratch:
        directory = Path(scratch)
        source = directory / "layout.mp4"
        source.write_bytes(client.view(filename, subfolder, "input"))
        selection = "+".join(f"eq(n\\,{index})" for index in indices)
        video_finish._run([ffmpeg, "-v", "error", "-nostdin", "-i", str(source), "-map", "0:v:0",
                           "-vf", f"select={selection}", "-fps_mode", "vfr", "-frames:v", str(len(indices)),
                           str(directory / "anchor-%02d.png")], cancelled, directory)
        for i, index in enumerate(indices):
            if cancelled():
                raise video_finish.VideoCancelled
            frame = directory / f"anchor-{i + 1:02d}.png"
            if not frame.is_file():
                raise ValueError(tr("Could not extract layout frame {frame}.").format(frame=index))
            uploaded = client.upload(frame.read_bytes(), f"{Path(scratch).name}-{index}.png")
            instruction = style + prompt
            if names:
                instruction += " Use <image2> only for the photographic style, materials and lighting."
            request = GenerationRequest(model_key, template_key=REFERENCE_TEMPLATE, prompt=instruction,
                                        image=uploaded, images=names[:1], resolution=768, seed=seed)
            graph = images.graph_for(profile, template, request)
            # Keep uniquely named results in ComfyUI output and register a copy as an LTX input.
            for node in graph.values():
                if node["class_type"] == "SaveImage":
                    node["inputs"]["filename_prefix"] = f"WillItRun/{Path(scratch).name}-{index}"
            result = produced_images(run_graph(graph, i))[0:1]
            if not result:
                raise ValueError(tr("The image model did not return a reference for frame {frame}.").format(frame=index))
            photo = result[0]
            data = client.view(photo["filename"], photo["subfolder"], photo["type"])
            names.append(client.upload(data, f"{Path(scratch).name}-photo-{index}.png"))
    client.free_memory()
    return names, model_key
