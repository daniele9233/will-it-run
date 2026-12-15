"""Blender 5.3: the model writes bpy, the PC runs it, the code checks the scene it built and
renders it from three angles so a person can judge the geometry.

It normally runs in background; when the person turns on Live watch the runner opens a visible
Blender window that closes itself as soon as the driver has written the result. The script
starts from an empty factory scene. While the model's code runs, the obvious ways out of
Blender are refused (starting programs, opening sockets, writing outside the attempt folder);
it is a guard against mistakes, not a sandbox. The render pass never saves its helper camera
or lights into the scene the model built: the .blend is written before them.
"""

from __future__ import annotations

import contextlib
import json
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agentfit.benchmark import verdict as v
from agentfit.benchmark.exec import NO_WINDOW, kill_tree
from agentfit.benchmark.tasks import TaskDef

DRIVER = r'''
import bpy, sys, json, os, traceback, time, math

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
script_path, out_dir, result_path, work_dir = argv[:4]
out_dir = os.path.abspath(out_dir)
work_dir = os.path.realpath(os.path.abspath(work_dir))

def vec(v):
    return [round(float(x), 6) for x in v]

def collect():
    from mathutils import Vector
    objects, materials = [], []
    total_v = total_p = 0
    mins = [1e30, 1e30, 1e30]
    maxs = [-1e30, -1e30, -1e30]
    for obj in bpy.data.objects:
        entry = {"name": obj.name, "type": obj.type, "hide_render": bool(obj.hide_render),
                 "location": vec(obj.location), "dimensions": vec(obj.dimensions)}
        if obj.type == "MESH":
            mesh = obj.data
            entry["verts"] = len(mesh.vertices)
            entry["polys"] = len(mesh.polygons)
            entry["smooth_polygons"] = sum(1 for p in mesh.polygons if p.use_smooth)
            total_v += entry["verts"]
            total_p += entry["polys"]
            mods = []
            for m in obj.modifiers:
                item = {"type": m.type, "name": m.name}
                if m.type == "BEVEL":
                    item["width"] = round(float(m.width), 6)
                    item["limit_method"] = str(m.limit_method)
                    item["angle_limit"] = round(float(math.degrees(m.angle_limit)), 3)
                if m.type == "NODES" and m.node_group is not None:
                    item["node_group"] = m.node_group.name
                mods.append(item)
            entry["modifiers"] = mods
            try:
                for corner in obj.bound_box:
                    w = obj.matrix_world @ Vector(corner)
                    for i in range(3):
                        mins[i] = min(mins[i], w[i])
                        maxs[i] = max(maxs[i], w[i])
            except Exception:
                pass
        objects.append(entry)
    for mat in bpy.data.materials:
        node_types, node_names = [], []
        if mat.use_nodes and mat.node_tree is not None:
            node_types = [n.bl_idname for n in mat.node_tree.nodes]
            node_names = [n.name for n in mat.node_tree.nodes]
        materials.append({"name": mat.name, "use_nodes": bool(mat.use_nodes), "node_types": node_types,
                          "node_names": node_names, "node_count": len(node_types), "users": int(mat.users)})
    scene = bpy.context.scene
    world = None
    if scene.world is not None:
        world = {"name": scene.world.name, "use_nodes": bool(scene.world.use_nodes)}
    bbox = None
    if mins[0] < 1e29:
        bbox = {"min": mins, "max": maxs, "size": [round(maxs[i] - mins[i], 6) for i in range(3)]}
    return {
        "objects": objects, "object_count": len(objects),
        "mesh_count": sum(1 for o in objects if o["type"] == "MESH"),
        "total_vertices": total_v, "total_polygons": total_p,
        "cameras": [o["name"] for o in objects if o["type"] == "CAMERA"],
        "lights": [o["name"] for o in objects if o["type"] == "LIGHT"],
        "materials": materials, "material_count": len(materials), "world": world, "bbox": bbox,
        "blender": bpy.app.version_string, "engine": scene.render.engine,
        "unit_scale": float(scene.unit_settings.scale_length),
    }

BLOCKED_EVENTS = {"subprocess.Popen", "os.system", "os.spawn", "os.exec", "os.startfile", "socket.connect",
                  "socket.bind", "socket.getaddrinfo", "socket.gethostbyname"}
PATH_EVENTS = {"os.remove", "os.rmdir", "os.mkdir", "os.rename", "os.replace", "os.symlink", "os.link",
               "os.chmod", "os.chown", "os.utime"}

def _allowed(path):
    """True when the path, with symlinks resolved, stays inside the attempt folder."""
    if not isinstance(path, (str, bytes, os.PathLike)):
        return True
    try:
        resolved = os.path.realpath(os.path.abspath(os.fsdecode(path)))
    except Exception:
        return False
    return resolved == work_dir or resolved.startswith(work_dir + os.sep)

def audit(event, args):
    if not state["active"]:
        return
    if event in BLOCKED_EVENTS:
        raise PermissionError("Blocked during the benchmark: " + event)
    if event in PATH_EVENTS:
        if not all(_allowed(arg) for arg in args[:2]):
            raise PermissionError("Blocked during the benchmark: changing a path outside the attempt folder")
    if event == "open":
        path, mode, flags = args[0], args[1], args[2]
        if isinstance(path, (str, bytes, os.PathLike)):
            try:
                resolved = os.path.realpath(os.path.abspath(os.fsdecode(path)))
            except Exception:
                resolved = ""
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)))
            if writing and resolved and not (resolved == work_dir or resolved.startswith(work_dir + os.sep)):
                raise PermissionError("Blocked during the benchmark: writing outside the attempt folder")

state = {"active": False}
sys.addaudithook(audit)
result = {"ok": False, "error": None, "traceback": None, "stats": None, "renders": [], "render_notes": [],
          "seconds": 0.0, "saved_blend": None}
started = time.time()

try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
except Exception as exc:
    result["error"] = "Could not reset to an empty scene: " + str(exc)
else:
    source = open(script_path, "r", encoding="utf-8").read()
    state["active"] = True
    try:
        exec(compile(source, "model_script.py", "exec"), {"__name__": "__main__", "__file__": script_path})
        result["ok"] = True
    except BaseException as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc(limit=8)
    finally:
        state["active"] = False

    try:
        result["stats"] = collect()
    except Exception as exc:
        result["stats_error"] = str(exc)
        result["stats"] = {"object_count": 0, "mesh_count": 0, "total_vertices": 0, "total_polygons": 0, "objects": [],
                           "cameras": [], "lights": [], "materials": [], "material_count": 0, "bbox": None}

    blend = os.path.join(out_dir, "scene.blend")
    try:
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        result["saved_blend"] = blend
    except Exception as exc:
        result["render_notes"].append("Could not save the .blend: " + str(exc))

    # -- renders: helper camera and lights are added after the file was saved ----------------------
    scene = bpy.context.scene
    try:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 12
        try:
            scene.cycles.use_denoising = False
        except Exception:
            pass
        scene.render.resolution_x = 800
        scene.render.resolution_y = 600
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.film_transparent = False
    except Exception as exc:
        result["render_notes"].append("Could not configure the renderer: " + str(exc))

    from mathutils import Vector

    meshes = [o for o in scene.objects if o.type == "MESH"]
    stats = result["stats"]
    bbox = stats.get("bbox")
    if bbox:
        lo, hi = Vector(bbox["min"]), Vector(bbox["max"])
        center = (lo + hi) / 2
        size = max((hi - lo).length, 0.01)
    else:
        center = Vector((0, 0, 0))
        size = 1.0
    if not any(o.type == "LIGHT" for o in scene.objects):
        try:
            light_data = bpy.data.lights.new("__bench_sun", type="SUN")
            light_data.energy = 3.0
            light = bpy.data.objects.new("__bench_sun", light_data)
            light.rotation_euler = (0.9, 0.2, 0.6)
            scene.collection.objects.link(light)
            area_data = bpy.data.lights.new("__bench_fill", type="AREA")
            area_data.energy = 300.0
            area_data.size = size * 3
            area = bpy.data.objects.new("__bench_fill", area_data)
            area.location = center + Vector((size * 1.5, -size * 2.0, size * 2.0))
            area.rotation_euler = (0.8, 0.2, 0.8)
            scene.collection.objects.link(area)
            result["render_notes"].append("No light in the scene: two neutral lights were added for the render only.")
        except Exception as exc:
            result["render_notes"].append("Could not add helper lights: " + str(exc))
    if scene.world is None:
        try:
            scene.world = bpy.data.worlds.new("__bench_world")
        except Exception:
            pass

    def make_camera(name, location, target, ortho=None):
        data = bpy.data.cameras.new(name)
        obj = bpy.data.objects.new(name, data)
        obj.location = location
        scene.collection.objects.link(obj)
        direction = (Vector(target) - Vector(location)).normalized()
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        if ortho is not None:
            data.type = "ORTHO"
            data.ortho_scale = ortho
        else:
            data.lens = 50
        data.clip_end = max(size * 100, 1000)
        return obj

    user_camera = scene.camera if scene.camera is not None and scene.camera.type == "CAMERA" else None
    if user_camera is None:
        user_camera = make_camera("__bench_perspective", center + Vector((1, -1, 0.65)).normalized() * size * 2.6, center)
        result["render_notes"].append("No camera in the scene: the benchmark framed it for the perspective render only.")

    original_camera = scene.camera
    original_world = scene.world

    def render(path):
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        if not os.path.isfile(path):
            raise RuntimeError("Blender wrote no image")
        entry = {"name": os.path.basename(path), "path": path}
        result["renders"].append(entry)

    scene.camera = user_camera
    try:
        render(os.path.join(out_dir, "perspective.png"))
    except Exception as exc:
        result["render_notes"].append("Perspective render failed: " + str(exc))

    try:
        top = make_camera("__bench_top", center + Vector((0, 0, size * 3)), center,
                          ortho=max(size * 1.4, 0.01))
        scene.camera = top
        render(os.path.join(out_dir, "top.png"))
    except Exception as exc:
        result["render_notes"].append("Top render failed: " + str(exc))

    try:
        wire = bpy.data.materials.new("__bench_wireframe")
        wire.use_nodes = True
        nt = wire.node_tree
        for node in list(nt.nodes):
            nt.nodes.remove(node)
        wire_node = nt.nodes.new("ShaderNodeWireframe")
        wire_node.use_pixel_size = True
        wire_node.inputs["Size"].default_value = 1.2
        emission = nt.nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        emission.inputs["Strength"].default_value = 1.0
        output = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(wire_node.outputs["Fac"], emission.inputs["Strength"])
        nt.links.new(emission.outputs["Emission"], output.inputs["Surface"])
        saved_materials = {}
        for obj in meshes:
            saved_materials[obj.name] = [slot.material for slot in obj.material_slots]
            obj.data.materials.clear()
            obj.data.materials.append(wire)
        if original_world is None:
            dark = bpy.data.worlds.new("__bench_dark")
            dark.use_nodes = True
            dark.node_tree.nodes["Background"].inputs["Color"].default_value = (0.005, 0.005, 0.005, 1)
            scene.world = dark
        else:
            scene.world = original_world
        scene.view_settings.view_transform = "Standard"
        scene.camera = user_camera
        render(os.path.join(out_dir, "wireframe.png"))
        for obj in meshes:
            for slot, mat in zip(obj.material_slots, saved_materials.get(obj.name, [])):
                slot.material = mat
    except Exception as exc:
        result["render_notes"].append("Wireframe render failed: " + str(exc))
    try:
        scene.camera = original_camera
    except Exception:
        pass

result["seconds"] = round(time.time() - started, 2)
try:
    with open(result_path, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, default=str)
except Exception:
    pass
print("BENCHMARK_BLENDER_RESULT " + result_path)
if not bpy.app.background:
    # Live watch: the visible window closes itself once the driver has saved the result.
    try:
        def _bench_quit():
            try:
                bpy.ops.wm.quit_blender()
            except Exception:
                os._exit(0)
            return None
        bpy.app.timers.register(_bench_quit, first_interval=0.2)
    except Exception:
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            pass
'''

VIEW_FILES = ("perspective.png", "wireframe.png", "top.png")


def _scene_checks(task: TaskDef, stats: dict[str, Any], renders: list[str]) -> list[dict[str, Any]]:
    """The checks that scene sanity can make. Geometry quality stays with the person's eyes."""
    wanted = task.spec.get("checks") or {}
    objects = stats.get("objects") or []
    meshes = [o for o in objects if o.get("type") == "MESH"]
    checks = [
        v.check("scene_not_empty", bool(stats.get("object_count")), f"{stats.get('object_count', 0)} objects"),
        v.check("mesh_objects", len(meshes) >= int(wanted.get("min_objects", 1)), f"{len(meshes)} mesh objects"),
        v.check("vertices", int(stats.get("total_vertices") or 0) >= int(wanted.get("min_vertices", 1)),
                f"{stats.get('total_vertices', 0)} vertices"),
        v.check("camera", len(stats.get("cameras") or []) >= int(wanted.get("min_cameras", 0)),
                f"{len(stats.get('cameras') or [])} cameras"),
        v.check("lights", len(stats.get("lights") or []) >= int(wanted.get("min_lights", 0)),
                f"{len(stats.get('lights') or [])} lights"),
    ]
    if "min_materials" in wanted:
        checks.append(v.check("materials", int(stats.get("material_count") or 0) >= int(wanted["min_materials"]),
                              f"{stats.get('material_count', 0)} materials"))
    if "min_nodes" in wanted:
        best = max((int(m.get("node_count") or 0) for m in (stats.get("materials") or [])), default=0)
        checks.append(v.check("node_tree", best >= int(wanted["min_nodes"]), f"largest node tree: {best} nodes"))
    if "min_extent" in wanted:
        size = (stats.get("bbox") or {}).get("size") or [0, 0, 0]
        extent = max(size) if size else 0
        checks.append(v.check("size", extent >= float(wanted["min_extent"]), f"largest extent: {extent:.4f}"))
    required = task.spec.get("required_node_types") or []
    if required:
        found = {t for m in (stats.get("materials") or []) for t in (m.get("node_types") or [])}
        missing = [t for t in required if t not in found]
        checks.append(v.check("principled_bsdf", not missing, "missing: " + ", ".join(missing) if missing else "Principled BSDF present"))
    masks = task.spec.get("mask_node_types") or []
    if masks:
        found = {t for m in (stats.get("materials") or []) for t in (m.get("node_types") or [])}
        checks.append(v.check("procedural_mask", any(t in found for t in masks),
                              "Ambient Occlusion or Pointiness node: " + ("found" if any(t in found for t in masks) else "missing")))
    if task.spec.get("expect_bevel_width") is not None:
        width = float(task.spec["expect_bevel_width"])
        bevels = [m for o in meshes for m in (o.get("modifiers") or []) if m.get("type") == "BEVEL"]
        close = [m for m in bevels if abs(float(m.get("width", -1)) - width) <= max(0.001, width * 0.05)]
        checks.append(v.check("bevel_modifier", bool(close),
                              f"{len(bevels)} bevel modifier(s), width {', '.join(str(m.get('width')) for m in bevels) or 'none'}"))
    if task.spec.get("expect_smooth"):
        smooth = sum(int(o.get("smooth_polygons") or 0) for o in meshes)
        smooth_mod = [m for o in meshes for m in (o.get("modifiers") or []) if m.get("type") == "NODES"
                      and "Smooth by Angle" in str(m.get("node_group") or "")]
        checks.append(v.check("smooth_shading", smooth > 0 or bool(smooth_mod),
                              f"{smooth} smooth polygons" + (", Smooth by Angle modifier" if smooth_mod else "")))
    checks.append(v.check("renders", all(name in renders for name in task.spec.get("views") or ()),
                          f"rendered: {', '.join(renders) or 'none'}"))
    return checks


def judge(task: TaskDef, outcome: dict[str, Any]) -> dict[str, Any]:
    """Turn what the Blender run wrote into a verdict."""
    method = "blender"
    data = outcome.get("result") or {}
    stats = data.get("stats") or {}
    if outcome.get("timed_out"):
        return v.failure("blender_timeout", method=method, detail=f"The script did not finish within {outcome.get('timeout')} s.",
                         checks=[v.check("script_finished", False, "timeout")])
    if data.get("ok") is not True:
        detail = data.get("error") or outcome.get("stderr") or outcome.get("error") or "Blender did not run the script."
        return v.failure("blender_script_error", method=method, detail=str(detail)[:1200],
                         checks=[v.check("script_ran", False, str(detail)[:300])])
    renders = [Path(r["path"]).stem for r in (data.get("renders") or []) if r.get("path")]
    checks = [v.check("script_ran", True, "no Python error"), *_scene_checks(task, stats, renders)]
    verdict = v.from_checks(checks, method=method)
    verdict["stats"] = {
        "objects": stats.get("object_count"), "meshes": stats.get("mesh_count"), "vertices": stats.get("total_vertices"),
        "polygons": stats.get("total_polygons"), "cameras": len(stats.get("cameras") or []),
        "lights": len(stats.get("lights") or []), "materials": stats.get("material_count"),
        "bbox": stats.get("bbox"), "blender": stats.get("blender"),
    }
    return verdict


def run(task: TaskDef, script: str, workdir: Path, executable: str, timeout: float,
        on_process: Callable[[Any], None] | None = None, on_close: Callable[[Any], None] | None = None,
        *, visible: bool = False) -> dict[str, Any]:
    """Run one script in Blender (background, or a visible window with Live watch).
    Returns the outcome dict ``judge`` takes."""
    workdir.mkdir(parents=True, exist_ok=True)
    script_path = workdir / "model_script.py"
    driver_path = workdir / "driver.py"
    # The result lives outside the folder the model script may write to: a script that
    # writes a fake result.json and exits early cannot be credited for a scene it did
    # not build (the audit hook blocks writes outside workdir).
    result_path = workdir.parent / f".{workdir.name}.result.json"
    for stale in (result_path, workdir / "result.json", workdir / "scene.blend",
                  *(workdir / name for name in VIEW_FILES)):
        with contextlib.suppress(OSError):
            stale.unlink()
    script_path.write_text(script, encoding="utf-8")
    driver_path.write_text(DRIVER, encoding="utf-8")
    argv = [executable, *([] if visible else ["--background"]), "--factory-startup", "--python", str(driver_path), "--",
            str(script_path), str(workdir), str(result_path), str(workdir)]
    started = time.monotonic()
    process = subprocess.Popen(argv, cwd=str(workdir), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               encoding="utf-8", errors="replace", creationflags=0 if visible else NO_WINDOW)
    if on_process is not None:
        on_process(process)
    timed_out = False
    try:
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_tree(process)
            stdout, stderr = process.communicate(timeout=10)
    finally:
        if on_close is not None:
            on_close(process)
    result: dict[str, Any] = {}
    if result_path.is_file():
        try:
            result = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            result = {}
    # A render counts only when the driver's file really exists and is not empty.
    kept = []
    for item in result.get("renders") or []:
        try:
            render_path = Path(str(item.get("path") or ""))
            if render_path.name in VIEW_FILES and render_path.is_file() and render_path.stat().st_size > 0:
                kept.append(item)
        except (OSError, TypeError, ValueError):
            continue
    if "renders" in result:
        result["renders"] = kept
    return {
        "result": result, "timed_out": timed_out, "timeout": int(timeout), "code": process.returncode,
        "stdout": (stdout or "")[-4000:], "stderr": (stderr or "")[-4000:], "seconds": round(time.monotonic() - started, 2),
    }
