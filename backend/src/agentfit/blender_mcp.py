"""MCP tools for the Blender scene owned by one Will It Run chat."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp import Client
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError as MCPToolError

from agentfit import paths
from agentfit.blender import executable_version, find_executable

SCENE_NAME = "Scene.blend"
SCENE_INFO = "blender_scene_info"
EXECUTE = "blender_execute"
EXECUTE_MIN_TIMEOUT = 180.0
_SESSION_LOCK = threading.Lock()
_JSON_MARKER = "__WIR_SCENE_JSON__:"
_FENCE_RE = re.compile(r"^\s*```(?:python|py)?\s*\r?\n(.*?)\r?\n```\s*$", re.DOTALL | re.IGNORECASE)

_HELPERS = """
import bpy
from math import cos, radians, sin
from mathutils import Vector


def wir_material(name, rgb, roughness=.45, metallic=0, transmission=0, emission=0):
    color = (*rgb, 1)
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    for channel, value in {
        "Base Color": color, "Roughness": roughness, "Metallic": metallic,
        "Transmission Weight": transmission, "Emission Color": color, "Emission Strength": emission,
    }.items():
        shader.inputs[channel].default_value = value
    return material


def _wir_object(name, data, location):
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    return obj


def wir_box(name, location, size, material=None, bevel=.015):
    a, b, c = (value / 2 for value in size)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(
        [(-a,-b,-c), (a,-b,-c), (a,b,-c), (-a,b,-c), (-a,-b,c), (a,-b,c), (a,b,c), (-a,b,c)],
        [], [(3,2,1,0), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7), (4,5,6,7)],
    )
    mesh.update()
    obj = _wir_object(name, mesh, location)
    if material:
        mesh.materials.append(material)
    if bevel > 0:
        mod = obj.modifiers.new("Edge radius", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return obj


def wir_cylinder(name, location, radius, depth, material=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=depth, location=location)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    mod = obj.modifiers.new("Edge radius", "BEVEL")
    mod.width = min(radius, depth) * .075
    mod.segments = 3
    obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return obj


def wir_tube(name, points, radius, material=None):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, position in zip(spline.points, points):
        point.co = (*position, 1)
    if material:
        curve.materials.append(material)
    return _wir_object(name, curve, (0, 0, 0))


def wir_light(name, location, target, power, size, color=(1,1,1)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.size, light.color = power, size, color
    obj = _wir_object(name, light, location)
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj


def wir_world(rgb, strength=.35):
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Scene environment")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (*rgb, 1)
    background.inputs["Strength"].default_value = strength


def wir_camera(name, poses, lens=35):
    scene = bpy.context.scene
    camera = _wir_object(name, bpy.data.cameras.new(name), (0, 0, 0))
    camera.data.lens = lens
    camera.rotation_mode = "QUATERNION"
    scene.camera = camera
    for frame, position, target in poses:
        camera.location = position
        camera.rotation_quaternion = (Vector(target) - camera.location).to_track_quat("-Z", "Y")
        if len(poses) > 1:
            camera.keyframe_insert(data_path="location", frame=frame)
            camera.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    scene.frame_set(poses[0][0])
    return camera


def wir_orbit(name, target, radius, height, start_angle, end_angle, start_frame, end_frame, lens=35):
    steps = max(1, min(24, end_frame - start_frame))
    poses = []
    for index in range(steps + 1):
        t = index / steps
        angle = radians(start_angle + t * (end_angle - start_angle))
        position = (target[0] + radius * cos(angle), target[1] + radius * sin(angle), target[2] + height)
        poses.append((round(start_frame + t * (end_frame - start_frame)), position, target))
    return wir_camera(name, poses, lens)


def wir_assembly_motion(obj, offset, start_frame, end_frame):
    final_position = obj.location.copy()
    obj.location = final_position + Vector(offset)
    obj.keyframe_insert(data_path="location", frame=start_frame)
    obj.location = final_position
    obj.keyframe_insert(data_path="location", frame=end_frame)
"""

_SUMMARY_BODY = """
import json
import bpy

scene = bpy.context.scene
payload = {
    'blender_version': bpy.app.version_string,
    'name': scene.name,
    'render_engine': scene.render.engine,
    'object_count': len(scene.objects),
    'objects': [
        {
            'name': item.name,
            'type': item.type,
            'location': [round(float(x), 3) for x in item.location],
            'dimensions': [round(float(x), 3) for x in item.dimensions],
        }
        for item in list(scene.objects)[:80]
    ],
    'collections': [col.name for col in list(bpy.data.collections)[:40]],
    'materials': [mat.name for mat in list(bpy.data.materials)[:60]],
    'camera': scene.camera.name if scene.camera else None,
    'world': scene.world.name if scene.world else None,
    'frames': [int(scene.frame_start), int(scene.frame_end)],
    'fps': round(scene.render.fps / scene.render.fps_base, 3),
}
print('__WIR_SCENE_JSON__:' + json.dumps(payload, ensure_ascii=False))
"""

_PREVIEW_BODY = """
import bpy
import json
import numpy as np
from mathutils import Vector

scene = bpy.context.scene
if not scene.camera:
    raise RuntimeError("The scene needs an active render camera.")
animated = any(item.animation_data for group in (
    bpy.data.objects, bpy.data.cameras, bpy.data.lights, bpy.data.materials, bpy.data.node_groups,
) for item in group) or any(
    item.node_tree and item.node_tree.animation_data
    for group in (bpy.data.worlds, bpy.data.materials) for item in group
)
start, end = scene.frame_start, scene.frame_end
frames = sorted({start, (start + end) // 2, end}) if animated and start < end else [scene.frame_current]
settings = scene.render
settings.use_compositing = False
settings.use_sequencer = False
settings.resolution_percentage = 100
scale = min(1, 352 / max(settings.resolution_x, settings.resolution_y))
settings.resolution_x = max(16, round(settings.resolution_x * scale))
settings.resolution_y = max(16, round(settings.resolution_y * scale))
settings.threads_mode = "FIXED"
settings.threads = 6
settings.engine = "CYCLES"
settings.image_settings.file_format = "PNG"
settings.image_settings.color_mode = "RGB"
settings.image_settings.color_depth = "8"
scene.cycles.device = "CPU"
scene.cycles.samples = 8
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 5
cuts = []
panels = []
for frame in frames:
    scene.frame_set(frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    camera = scene.camera.evaluated_get(depsgraph)
    position = camera.matrix_world.translation
    direction = camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    hit, surface, _, _, obj, _ = scene.ray_cast(depsgraph, position, direction)
    cuts.append({"frame": frame, "camera": camera.name,
                 "location": [round(float(value), 3) for value in position],
                 "center_hit": {"name": obj.name, "distance": round((surface - position).length, 3)} if hit else None})
    settings.filepath = str(scratch / f"frame-{frame}.png")
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(settings.filepath, check_existing=False)
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    panel = pixels.reshape(height, width, 4)
    cuts[-1]["mean_rgb"] = [round(float(value), 3) for value in panel[:, :, :3].mean(axis=(0, 1))]
    panels.append(panel)
    bpy.data.images.remove(image)
if len(panels) == 1:
    (scratch / f"frame-{frames[0]}.png").replace(target)
else:
    panel_width, panel_height = width, height
    horizontal = panel_height >= panel_width
    axis = 1 if horizontal else 0
    if not horizontal:
        panels.reverse()  # Image buffers start at the bottom of the canvas.
    shape = (panel_height, 3, 4) if horizontal else (3, panel_width, 4)
    separator = np.full(shape, .12, dtype=np.float32)
    separator[:, :, 3] = 1
    canvas = np.concatenate([panel for index, frame in enumerate(panels)
                             for panel in ((separator, frame) if index else (frame,))], axis=axis)
    height, width, _ = canvas.shape
    strip = bpy.data.images.new("Will It Run Camera Preview", width, height, alpha=False)
    strip.pixels.foreach_set(np.ascontiguousarray(canvas).reshape(-1))
    strip.file_format = "PNG"
    strip.filepath_raw = str(target)
    strip.save()
print("__WIR_SCENE_JSON__:" + json.dumps({
    "views": cuts, "layout": "horizontal" if len(panels) > 1 and horizontal else "vertical",
    "fps": round(settings.fps / settings.fps_base, 3),
    "duration": round((end - start + 1) * settings.fps_base / settings.fps, 3) if animated else None,
}))
"""


class BlenderError(Exception):
    pass


def status() -> dict[str, Any]:
    """Return local Blender MCP availability and detected executable metadata."""
    executable = find_executable()
    if executable is None:
        return {"available": False, "status": "missing", "path": None, "version": None}
    return {
        "available": True,
        "status": "ready",
        "path": str(executable),
        "version": executable_version(executable),
    }


def scene_path(workspace: Path) -> Path:
    root = workspace.resolve()
    project = root / SCENE_NAME
    if project.resolve() != project:
        raise BlenderError("The Blender scene points outside its managed file.")
    return project


def preview_path(run_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12}", run_id):
        raise BlenderError("Invalid Blender preview identifier.")
    root = (paths.cache_dir() / "blender").resolve()
    target = root / f"{run_id}.png"
    if target.resolve() != target:
        raise BlenderError("The Blender preview points outside its managed file.")
    return target


def _arguments(app: Path) -> list[str]:
    return [str(app), "--factory-startup", "--disable-autoexec", "--offline-mode"]


def open_scene(app: Path, project: Path) -> None:
    subprocess.Popen([*_arguments(app), str(project)], cwd=project.parent, close_fds=True)


def _strip_code_fence(code: str) -> str:
    match = _FENCE_RE.match(code)
    return match.group(1) if match else code


def _extract_scene_json(details: str) -> dict[str, Any] | None:
    for line in reversed(details.splitlines()):
        if line.startswith(_JSON_MARKER):
            raw = line[len(_JSON_MARKER):].strip()
            with contextlib.suppress(ValueError):
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed
    return None


def _replace_with_retry(staged: Path, project: Path) -> None:
    last_error: OSError | None = None
    for attempt in range(4):
        try:
            staged.replace(project)
            return
        except OSError as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(0.2 * (attempt + 1))
    raise BlenderError(
        f"Could not save {project.name} into {project.parent} (file may be locked by another program): {last_error}"
    )


async def _invoke(
    app: Path, project: Path, script: Path, output: Path, cancelled: Callable[[], bool], timeout: float,
) -> str:
    command = [*_arguments(app), "--background"]
    if project.is_file():
        command.append(str(project))
    else:
        command.extend(["--python-expr", "import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)"])
    command.extend(["--python-exit-code", "1", "--python", str(script)])
    with output.open("wb") as log:
        process = subprocess.Popen(
            command, cwd=project.parent, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )
        deadline = asyncio.get_running_loop().time() + timeout
        try:
            while process.poll() is None:
                if cancelled():
                    raise BlenderError("Blender was stopped.")
                if asyncio.get_running_loop().time() >= deadline:
                    raise BlenderError("The Blender operation timed out.")
                await asyncio.sleep(0.1)
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
    if cancelled():
        raise BlenderError("Blender was stopped.")
    with output.open("rb") as log:
        log.seek(max(0, output.stat().st_size - 10_000))
        details = log.read().decode("utf-8", errors="replace").strip()
    if process.returncode:
        raise BlenderError(details or f"Blender exited with code {process.returncode}.")
    return details


async def _run(
    app: Path, project: Path, code: str | None, cancelled: Callable[[], bool], timeout: float, *, helpers: bool = False,
) -> str:
    project.parent.mkdir(parents=True, exist_ok=True)
    effective_timeout = max(timeout, EXECUTE_MIN_TIMEOUT) if code is not None else timeout
    with tempfile.TemporaryDirectory(prefix=".blender-", dir=project.parent) as temp:
        scratch = Path(temp)
        script = scratch / "job.py"
        output = scratch / "blender.log"
        staged = scratch / SCENE_NAME
        if code is None:
            script.write_text(_SUMMARY_BODY, encoding="utf-8")
        else:
            cleaned = _strip_code_fence(code)
            try:
                compile(cleaned, "blender_script.py", "exec")
            except SyntaxError as exc:
                raise BlenderError(f"Syntax error in Blender Python (line {exc.lineno}): {exc.msg}") from exc
            user_script = scratch / "blender_script.py"
            helper_script = scratch / "helpers.py"
            if helpers:
                helper_script.write_text(_HELPERS, encoding="utf-8")
            user_script.write_text(cleaned, encoding="utf-8")
            # Execute the separate file so tracebacks point to the exact failing line instead of dumping the whole script.
            script.write_text(
                "import pathlib, sys, traceback\n"
                f"_target = pathlib.Path({str(user_script)!r})\n"
                "_namespace = {'__name__': '__main__'}\n"
                f"_helpers = pathlib.Path({str(helper_script)!r})\n"
                "try:\n"
                "    if _helpers.is_file():\n"
                "        exec(compile(_helpers.read_text(encoding='utf-8'), str(_helpers), 'exec'), _namespace)\n"
                "    exec(compile(_target.read_text(encoding='utf-8'), str(_target), 'exec'), _namespace)\n"
                "except BaseException as _exc:\n"
                "    _tb = _exc.__traceback__\n"
                "    if _tb is not None and _tb.tb_next is not None:\n"
                "        _tb = _tb.tb_next\n"
                "    traceback.print_exception(type(_exc), _exc, _tb, file=sys.stderr)\n"
                "    sys.exit(1)\n"
                "import bpy\n"
                f"bpy.ops.wm.save_as_mainfile(filepath={str(staged)!r}, copy=True, relative_remap=False)\n"
                + _SUMMARY_BODY,
                encoding="utf-8",
            )
        details = await _invoke(app, project, script, output, cancelled, effective_timeout)

        summary = _extract_scene_json(details)
        if code is None:
            if summary is not None:
                summary["scene_file"] = str(project)
                summary["scene_exists"] = project.is_file()
                if project.is_file():
                    with contextlib.suppress(OSError):
                        summary["scene_bytes"] = project.stat().st_size
                return json.dumps(summary, ensure_ascii=False)
            return details

        if not staged.is_file():
            raise BlenderError("Blender returned without saving a scene.")
        _replace_with_retry(staged, project)
        clean_lines = [line for line in details.splitlines() if not line.startswith(_JSON_MARKER)]
        clean_tail = "\n".join(clean_lines[-25:]).strip()
        header = f"Saved {SCENE_NAME} ({project.stat().st_size:,} bytes) in {project.parent}."
        parts = [header]
        if summary is not None:
            parts.append("Scene summary: " + json.dumps(summary, ensure_ascii=False))
        if clean_tail:
            parts.append(clean_tail)
        return "\n".join(parts)


def render_preview(workspace: Path, run_id: str, cancelled: Callable[[], bool]) -> tuple[bytes, dict[str, Any]]:
    """Render the saved scene in a fresh Blender process without changing the .blend."""
    app = find_executable()
    project = scene_path(workspace)
    if app is None or not project.is_file():
        raise BlenderError("A saved Blender project is required for a preview.")
    destination = preview_path(run_id)
    destination.parent.mkdir(parents=True, exist_ok=True)
    while not _SESSION_LOCK.acquire(timeout=0.2):
        if cancelled():
            raise BlenderError("Blender was stopped.")
    try:
        with tempfile.TemporaryDirectory(prefix="render-", dir=destination.parent) as temp:
            scratch = Path(temp)
            script, target = scratch / "preview.py", scratch / "preview.png"
            script.write_text(
                f"from pathlib import Path\nscratch = Path({str(scratch)!r})\ntarget = Path({str(target)!r})\n"
                + _PREVIEW_BODY, encoding="utf-8",
            )
            details = asyncio.run(_invoke(app, project, script, scratch / "blender.log", cancelled, 90))
            summary = _extract_scene_json(details)
            if not summary or not target.is_file() or target.stat().st_size > 5 * 1024 * 1024:
                raise BlenderError("Blender did not produce a usable camera preview.")
            image = target.read_bytes()
            if not image.startswith(b"\x89PNG\r\n\x1a\n"):
                raise BlenderError("Blender did not produce a PNG camera preview.")
            _replace_with_retry(target, destination)
            return image, summary
    finally:
        _SESSION_LOCK.release()


def call(
    workspace: Path, name: str, arguments: dict[str, Any], cancelled: Callable[[], bool], timeout: float, *, helpers: bool = False,
) -> str:
    app = find_executable()
    if app is None:
        raise BlenderError("Blender could not be found on this PC.")
    project = scene_path(workspace)
    server = MCPServer("willitrun-blender")

    @server.tool(name=SCENE_INFO)
    async def inspect_scene() -> str:
        """Inspect the Blender scene of this conversation."""
        try:
            return await _run(app, project, None, cancelled, timeout)
        except BlenderError as exc:
            raise MCPToolError(str(exc)) from exc

    @server.tool(name=EXECUTE)
    async def execute(code: str) -> str:
        """Execute Blender Python and save the scene of this conversation."""
        if not code.strip():
            raise MCPToolError("Supply Blender Python code.")
        try:
            return await _run(app, project, code, cancelled, timeout, helpers=helpers)
        except BlenderError as exc:
            raise MCPToolError(str(exc)) from exc

    async def request() -> str:
        async with Client(server, read_timeout_seconds=max(timeout, EXECUTE_MIN_TIMEOUT) + 10) as client:
            result = await client.call_tool(name, arguments)
        content = "\n".join(block.text for block in result.content if block.type == "text")
        if result.is_error:
            raise BlenderError(content or "The Blender MCP tool failed.")
        return content

    while not _SESSION_LOCK.acquire(timeout=0.2):
        if cancelled():
            raise BlenderError("Blender was stopped.")
    try:
        if cancelled():
            raise BlenderError("Blender was stopped.")
        return asyncio.run(request())
    finally:
        _SESSION_LOCK.release()
