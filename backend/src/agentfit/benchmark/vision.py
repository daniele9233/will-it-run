"""Vision tasks: screenshots, charts, dense tables and frame sequences with a known truth.

The inputs are made here from HTML (so the exact answer is known and the picture is a real
screenshot), or uploaded by the person with an optional expected answer. A model without
vision is skipped, not failed. Coordinates a model gives are checked against the box the page
gave, and returned with the verdict so the interface can draw both over the picture.
"""

from __future__ import annotations

import base64
import contextlib
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agentfit.benchmark import fixtures
from agentfit.benchmark import verdict as v
from agentfit.benchmark.browser_env import BrowserEnv, evaluate
from agentfit.benchmark.exec import ffmpeg_exe, json_from_reply, mentions, run_process
from agentfit.benchmark.tasks import TaskDef

IMAGE_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def data_url(path: Path) -> str:
    mime = IMAGE_MIME.get(path.suffix.lower(), "image/png")
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{payload}"


def rel(session_dir: Path, path: Path) -> str:
    try:
        return str(path.resolve().relative_to(session_dir.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def _asset_name(task: dict[str, Any]) -> str | None:
    spec = task.get("spec") or {}
    if task.get("key") == "design_dashboard" or spec.get("reference") == "dashboard":
        return "dashboard"
    if task.get("kind") in ("vision_image", "vision_frames") and spec.get("asset"):
        return str(spec["asset"])
    return None


def _needs_assets(task: dict[str, Any]) -> bool:
    return _asset_name(task) is not None


def prepare_assets(tasks: list[dict[str, Any]], session_dir: Path, browser_env: BrowserEnv, *,
                   cancelled: Callable[[], bool], on_spec: Callable[[str, dict[str, Any]], None],
                   on_host: Callable[[Any], None] | None = None) -> None:
    """Make every browser screenshot the selected tasks need, once for the whole session.
    Raises BrowserUnavailable when the browser itself is missing: the caller marks those tasks
    skipped with that reason. A single asset that fails marks only its task."""
    relevant = [t for t in tasks if _needs_assets(t)]
    for task in tasks:
        if task.get("kind") == "vision_upload_video":
            if cancelled():
                break
            _prepare_custom_video(task, session_dir, on_spec, cancelled)
    if not relevant:
        return
    host = browser_env.launch(visible=False, cancelled=cancelled, log_file=session_dir / "browser-assets.log",
                              width=1440, height=900)
    if on_host is not None:
        on_host(host)
    try:
        for task in relevant:
            name = _asset_name(task)
            if name is None:
                continue
            spec = dict(task.get("spec") or {})
            existing = [i for i in (spec.get("inputs") or []) if i.get("path")]
            if existing and all((session_dir / str(i["path"])).is_file() for i in existing):
                continue
            if cancelled():
                break
            try:
                shared = session_dir / "shared" / task["key"]
                shared.mkdir(parents=True, exist_ok=True)
                if name == "dashboard":
                    _make_dashboard(host, shared, spec, session_dir)
                elif name == "ui_grounding":
                    _make_ui_grounding(host, shared, spec, session_dir)
                elif name == "dense_table":
                    _make_simple(host, shared, "invoice", fixtures.invoice_html(), 1000, 1250, True, "invoice.png", session_dir, spec)
                    spec["expected"] = {**fixtures.INVOICE_EXPECTED}
                    spec["inputs"] = [{"name": "Invoice", "path": spec.pop("image"), "kind": "image"}]
                elif name == "chart":
                    _make_simple(host, shared, "chart", fixtures.chart_html(), 1000, 560, True, "chart.png", session_dir, spec)
                    spec["expected"] = {**fixtures.CHART_EXPECTED}
                    spec["inputs"] = [{"name": "Chart", "path": spec.pop("image"), "kind": "image"}]
                elif name == "count":
                    _make_simple(host, shared, "shapes", fixtures.count_html(), 900, 520, False, "shapes.png", session_dir, spec)
                    spec["expected"] = {"count": fixtures.COUNT_EXPECTED}
                    spec["inputs"] = [{"name": "Shapes", "path": spec.pop("image"), "kind": "image"}]
                elif name == "visual_defects":
                    _make_simple(host, shared, "defects", fixtures.DEFECT_HTML, 1000, 700, False, "defects.png",
                                 session_dir, spec)
                    spec["inputs"] = [{"name": "Product page before release", "path": spec.pop("image"), "kind": "image"}]
                elif name == "frames":
                    _make_frames(host, shared, spec, session_dir)
                spec.pop("asset_error", None)
            except Exception as exc:
                if cancelled():
                    break
                spec["asset_error"] = f"{type(exc).__name__}: {exc}"[:400]
            task["spec"] = spec
            on_spec(task["key"], spec)
    finally:
        with contextlib.suppress(Exception):
            host.close()


def _make_dashboard(host: Any, shared: Path, spec: dict[str, Any], session_dir: Path) -> None:
    page = shared / "reference.html"
    page.write_text(fixtures.dashboard_html(), encoding="utf-8")
    host.call("resize", {"width": 1440, "height": 900}, timeout=30)
    host.call("navigate", {"url": page.resolve().as_uri(), "timeout": 30000, "settle": 500}, timeout=60)
    shot = shared / "reference.png"
    host.call("screenshot", {"path": str(shot), "fullPage": True}, timeout=60)
    spec["inputs"] = [{"name": "Reference dashboard", "path": rel(session_dir, shot), "kind": "image"}]


def _make_simple(host: Any, shared: Path, stem: str, html: str, width: int, height: int, full: bool,
                 image_name: str, session_dir: Path, spec: dict[str, Any]) -> None:
    page = shared / f"{stem}.html"
    page.write_text(html, encoding="utf-8")
    host.call("resize", {"width": width, "height": height}, timeout=30)
    host.call("navigate", {"url": page.resolve().as_uri(), "timeout": 30000, "settle": 500}, timeout=60)
    shot = shared / image_name
    host.call("screenshot", {"path": str(shot), "fullPage": full}, timeout=60)
    spec["image"] = rel(session_dir, shot)


def _make_ui_grounding(host: Any, shared: Path, spec: dict[str, Any], session_dir: Path) -> None:
    page = shared / "console.html"
    page.write_text(fixtures.UI_GROUNDING_HTML, encoding="utf-8")
    host.call("resize", {"width": 1440, "height": 900}, timeout=30)
    host.call("navigate", {"url": page.resolve().as_uri(), "timeout": 30000, "settle": 500}, timeout=60)
    rect = evaluate(host, (
        "() => { const e = document.querySelector('[data-target=\"" + fixtures.UI_GROUNDING_TARGET + "\"]');"
        " const r = e.getBoundingClientRect(); return {x:r.x, y:r.y, width:r.width, height:r.height,"
        " viewport_width: window.innerWidth, viewport_height: window.innerHeight}; }"
    ), timeout=30) or {}
    shot = shared / "console.png"
    host.call("screenshot", {"path": str(shot), "fullPage": False}, timeout=60)
    spec["image"] = rel(session_dir, shot)
    spec["width"] = int(rect.get("viewport_width") or 1440)
    spec["height"] = int(rect.get("viewport_height") or 900)
    spec["expected"] = {
        "box": [round(float(rect.get("x", 0)), 1), round(float(rect.get("y", 0)), 1),
                round(float(rect.get("width", 0)), 1), round(float(rect.get("height", 0)), 1)],
        "status": fixtures.UI_GROUNDING_STATUS,
    }
    spec["inputs"] = [{"name": "Inventory console", "path": spec["image"], "kind": "image"}]


def _make_frames(host: Any, shared: Path, spec: dict[str, Any], session_dir: Path) -> None:
    inputs = []
    for second in range(6):
        page = shared / f"frames_{second}.html"
        page.write_text(fixtures.frames_html(second), encoding="utf-8")
        host.call("resize", {"width": 900, "height": 520}, timeout=30)
        host.call("navigate", {"url": page.resolve().as_uri(), "timeout": 30000, "settle": 300}, timeout=60)
        shot = shared / f"frames_{second}.png"
        host.call("screenshot", {"path": str(shot), "fullPage": False}, timeout=60)
        inputs.append({"name": f"Frame t = {second} s", "path": rel(session_dir, shot), "kind": "image", "second": second})
    spec["inputs"] = inputs
    spec["expected"] = {"second": fixtures.FRAMES_EXPECTED}


def _prepare_custom_video(task: dict[str, Any], session_dir: Path, on_spec: Callable[[str, dict[str, Any]], None],
                          cancelled: Callable[[], bool]) -> None:
    spec = dict(task.get("spec") or {})
    video_raw = str(spec.get("video") or "")
    if not video_raw:
        return
    video = session_dir / video_raw
    ffmpeg = ffmpeg_exe()
    if not ffmpeg:
        spec["asset_error"] = "ffmpeg_not_found"
        on_spec(task["key"], spec)
        return
    frames_dir = session_dir / "shared" / task["key"]
    frames_dir.mkdir(parents=True, exist_ok=True)
    duration = _duration(ffmpeg, video, cancelled) or 6.0
    count = 6
    inputs = []
    try:
        for index in range(count):
            if cancelled():
                return
            second = round(duration * (index + 0.5) / count, 2)
            out = frames_dir / f"frame_{index:02d}.jpg"
            result = run_process(
                [ffmpeg, "-y", "-ss", f"{second:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(out)],
                timeout=30, cancelled=cancelled,
            )
            if cancelled():
                return
            if out.is_file() and out.stat().st_size > 0:
                inputs.append({"name": f"Frame at t = {second:.1f} s", "path": rel(session_dir, out), "kind": "image", "second": second})
        if inputs:
            spec["inputs"] = inputs
            spec["duration"] = duration
        else:
            spec["asset_error"] = "video_frames_missing"
            spec["ffmpeg_error"] = (result.get("stderr") or "")[-400:]
    except Exception as exc:
        spec["asset_error"] = f"ffmpeg_failed: {exc}"[:300]
    task["spec"] = spec
    on_spec(task["key"], spec)


def _duration(ffmpeg: str, video: Path, cancelled: Callable[[], bool]) -> float | None:
    try:
        result = run_process([ffmpeg, "-i", str(video)], timeout=15, cancelled=cancelled)
    except Exception:
        return None
    text = (result.get("stderr") or "") + (result.get("stdout") or "")
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    if not match:
        return None
    return int(match.group(1)) * 3600 + int(match.group(2)) * 60 + float(match.group(3))


def build_messages(task: dict[str, Any], spec: dict[str, Any], session_dir: Path) -> list[dict[str, Any]]:
    """The user message with the pictures, in the order a model should see them."""
    prompt = str(task.get("prompt") or "")
    parts: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    frames = []
    if task.get("kind") == "vision_frames" or task.get("kind") == "vision_upload_video":
        frames = list(spec.get("inputs") or [])
    elif spec.get("reference") == "dashboard" or task.get("key") == "design_dashboard" or task.get("kind") in ("vision_image", "vision_upload_image"):
        frames = [i for i in (spec.get("inputs") or []) if i.get("path")]
    if not frames and spec.get("image"):
        frames = [{"name": "Image", "path": spec["image"], "kind": "image"}]
    for item in frames:
        path = session_dir / str(item.get("path") or "")
        if not path.is_file():
            continue
        label = str(item.get("name") or "Image")
        if item.get("second") is not None:
            parts.append({"type": "text", "text": f"\n{label}:"})
        parts.append({"type": "image_url", "image_url": {"url": data_url(path)}})
    return [{"role": "user", "content": parts}]


def _iou(a: list[float], b: list[float]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x1, y1 = max(ax, bx), max(ay, by)
    x2, y2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0


def _box(value: Any) -> list[float] | None:
    if isinstance(value, dict):
        value = [value.get("x"), value.get("y"), value.get("width", value.get("w")), value.get("height", value.get("h"))]
    if isinstance(value, list) and len(value) >= 4:
        try:
            return [float(v) for v in value[:4]]
        except (TypeError, ValueError):
            return None
    return None


def _integers(text: str) -> list[int]:
    return [int(x) for x in re.findall(r"(?<![\d.])\d+(?![\d.])", text or "")]


def judge(task: TaskDef, spec: dict[str, Any], answer: str) -> dict[str, Any]:
    """Check a vision answer against the truth the fixture knows. Returns the verdict."""
    kind = str(spec.get("check") or "custom")
    parsed: Any = None
    expected: Any = None
    boxes: list[dict[str, Any]] = []
    if kind == "custom" or spec.get("manual"):
        if str(spec.get("expected") or "").strip():
            expected = spec["expected"]
            ok = mentions(answer, expected)
            return v.from_checks([v.check("expected_answer", ok, f"expected: {expected}")], method="vision",
                                 expected=expected, extracted=answer[:400])
        return v.manual("needs_review", method="vision")
    if kind == "ui_grounding":
        expected = spec.get("expected") or {}
        data = json_from_reply(answer) or {}
        parsed = data
        box = _box(data.get("box") if isinstance(data, dict) else None)
        want = _box(expected.get("box"))
        score = _iou(box, want) if box and want else 0.0
        status_ok = isinstance(data, dict) and mentions(str(data.get("status") or ""), str(expected.get("status") or ""))
        if box:
            boxes.append({"label": "model", "box": box})
        if want:
            boxes.append({"label": "expected", "box": want})
        checks = [
            v.check("box", score >= 0.5, f"IoU {score:.2f}"),
            v.check("status_text", bool(status_ok), f"read: {str(data.get('status') if isinstance(data, dict) else '')[:120]}"),
        ]
        verdict = v.from_checks(checks, method="vision", expected=expected, extracted=parsed)
        verdict["iou"] = round(score, 3)
        verdict["boxes"] = boxes
        return verdict
    if kind == "dense_table":
        expected = spec.get("expected") or {}
        data = json_from_reply(answer) or {}
        parsed = data
        checks = [
            v.check("invoice_total", mentions(str(data.get("invoice_total") or "") if isinstance(data, dict) else answer,
                                              str(expected.get("invoice_total") or "")), f"expected: {expected.get('invoice_total')}"),
            v.check("row_amount", mentions(str(data.get("row_amount") or "") if isinstance(data, dict) else answer,
                                           str(expected.get("row_amount") or "")), f"expected: {expected.get('row_amount')}"),
        ]
        return v.from_checks(checks, method="vision", expected=expected, extracted=parsed)
    if kind == "chart":
        expected = spec.get("expected") or {}
        data = json_from_reply(answer) or {}
        parsed = data
        month = str(data.get("highest_month") or "") if isinstance(data, dict) else answer
        total = str(data.get("highest_total") or "") if isinstance(data, dict) else answer
        checks = [
            v.check("highest_month", mentions(month, str(expected.get("highest_month") or "")), f"expected: {expected.get('highest_month')}"),
            v.check("highest_total", mentions(total, str(expected.get("highest_total") or "")), f"expected: {expected.get('highest_total')}"),
        ]
        return v.from_checks(checks, method="vision", expected=expected, extracted=parsed)
    if kind == "count":
        expected = spec.get("expected") or {}
        want = int(expected.get("count") or 0)
        numbers = _integers(answer)
        parsed = numbers
        ok = want in numbers
        return v.from_checks([v.check("count", ok, f"expected {want}, read {numbers[:6]}")], method="vision",
                             expected=expected, extracted=parsed)
    if kind == "frames":
        expected = spec.get("expected") or {}
        want = int(expected.get("second") or 0)
        numbers = _integers(answer)
        parsed = numbers
        ok = want in numbers
        return v.from_checks([v.check("second", ok, f"expected {want}, read {numbers[:6]}")], method="vision",
                             expected=expected, extracted=parsed)
    return v.manual("needs_review", method="vision")


def skipped_reason(task: dict[str, Any], spec: dict[str, Any]) -> str | None:
    error = str(spec.get("asset_error") or "")
    if error == "ffmpeg_not_found":
        return "ffmpeg_not_found"
    if error:
        return "asset_missing"
    return None
