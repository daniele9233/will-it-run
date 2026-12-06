"""MCP tools for the Blender scene owned by one Will It Run chat."""

from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp import Client
from mcp.server.mcpserver import MCPServer

from agentfit.blender import find_executable

SCENE_NAME = "Scene.blend"
SCENE_INFO = "blender_scene_info"
EXECUTE = "blender_execute"
_SESSION_LOCK = threading.Lock()

INSPECT = """
import json
import bpy

scene = bpy.context.scene
print(json.dumps({
    'name': scene.name,
    'object_count': len(scene.objects),
    'objects': [{'name': item.name, 'type': item.type, 'location': [round(x, 3) for x in item.location]}
                for item in list(scene.objects)[:80]],
    'camera': scene.camera.name if scene.camera else None,
    'frames': [scene.frame_start, scene.frame_end],
    'fps': scene.render.fps / scene.render.fps_base,
}, ensure_ascii=False))
"""


class BlenderError(Exception):
    pass


def scene_path(workspace: Path) -> Path:
    root = workspace.resolve()
    project = root / SCENE_NAME
    if project.resolve() != project:
        raise BlenderError("The Blender scene points outside its managed file.")
    return project


def _arguments(app: Path) -> list[str]:
    return [str(app), "--factory-startup", "--disable-autoexec", "--offline-mode"]


def open_scene(app: Path, project: Path) -> None:
    subprocess.Popen([*_arguments(app), str(project)], cwd=project.parent, close_fds=True)


async def _run(app: Path, project: Path, code: str | None, cancelled: Callable[[], bool], timeout: float) -> str:
    with tempfile.TemporaryDirectory(prefix=".blender-", dir=project.parent) as temp:
        scratch = Path(temp)
        script = scratch / "job.py"
        output = scratch / "blender.log"
        staged = scratch / SCENE_NAME
        if code is None:
            script.write_text(INSPECT, encoding="utf-8")
        else:
            compile(code, "<Blender tool>", "exec")
            # Keep the model's variables out of the save routine. Commit the new file only after Blender succeeds.
            script.write_text(
                f"exec(compile({code!r}, '<Blender tool>', 'exec'), {{'__name__': '__main__'}})\n"
                "import bpy\n"
                f"bpy.ops.wm.save_as_mainfile(filepath={str(staged)!r}, copy=True, relative_remap=False)\n",
                encoding="utf-8",
            )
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
        if code is None:
            return details
        if not staged.is_file():
            raise BlenderError("Blender returned without saving a scene.")
        staged.replace(project)
        return f"Saved {SCENE_NAME}.\n{details}"


def call(workspace: Path, name: str, arguments: dict[str, Any], cancelled: Callable[[], bool], timeout: float) -> str:
    app = find_executable()
    if app is None:
        raise BlenderError("Blender could not be found on this PC.")
    project = scene_path(workspace)
    server = MCPServer("willitrun-blender")

    @server.tool(name=SCENE_INFO)
    async def inspect_scene() -> str:
        """Inspect the Blender scene of this conversation."""
        return await _run(app, project, None, cancelled, timeout)

    @server.tool(name=EXECUTE)
    async def execute(code: str) -> str:
        """Execute Blender Python and save the scene of this conversation."""
        if not code.strip():
            raise BlenderError("Supply Blender Python code.")
        return await _run(app, project, code, cancelled, timeout)

    async def request() -> str:
        async with Client(server, read_timeout_seconds=timeout + 10) as client:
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
