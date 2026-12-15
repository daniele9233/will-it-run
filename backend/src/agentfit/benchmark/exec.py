"""Small helpers the Benchmark suite needs: processes with a hard timeout, code out of a reply,
JSON out of a reply, tools found on the PC and paths that stay where they should.

None of this is a security boundary, like the Arena's sandbox: a model's code runs with the
rights of the person who started the session. The Blender driver blocks the obvious ways out
of bpy (no subprocess, no sockets) while the model's script runs; everything else is kept in
its own folder.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import psutil

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_THINK = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)
_THINK_OPEN = re.compile(r"<think>.*", re.IGNORECASE | re.DOTALL)
_FENCE = re.compile(r"```([A-Za-z0-9_+.-]*)[ \t]*\r?\n(.*?)```", re.DOTALL)


class Stopped(Exception):
    """The person stopped the session, or paused it: what is in flight is thrown away."""


def strip_think(text: str) -> str:
    """The answer without the reasoning some local models print inline."""
    cleaned = _THINK.sub("", text or "")
    return _THINK_OPEN.sub("", cleaned).strip()


def fenced(text: str, langs: tuple[str, ...] = ()) -> list[str]:
    """The fenced blocks of a reply, in order. Named blocks of the wanted languages first; a
    block with no language counts when no named one matched."""
    named: list[tuple[str, str]] = [(m.group(1).lower(), m.group(2)) for m in _FENCE.finditer(text or "")]
    wanted = {lang.lower() for lang in langs}
    picked = [body for lang, body in named if lang in wanted]
    if picked:
        return picked
    plain = [body for lang, body in named if not lang]
    if plain:
        return plain
    return [body for lang, body in named]


def code_from_reply(text: str, langs: tuple[str, ...] = ("python", "py")) -> str:
    """A program out of a model's reply: the fenced blocks when there are any, otherwise the
    text from the first import of the language (or all of it)."""
    cleaned = strip_think(text)
    blocks = fenced(cleaned, langs)
    if blocks:
        return "\n\n".join(b.rstrip() for b in blocks).strip() + "\n"
    markers = ("import bpy", "from bpy", "```") if "python" in langs else ("<!DOCTYPE", "<html", "```")
    lower = cleaned.lower()
    starts = [lower.find(marker.lower()) for marker in markers if lower.find(marker.lower()) >= 0]
    if starts and min(starts) > 0:
        cleaned = cleaned[min(starts):]
    return cleaned.strip() + "\n"


def html_from_reply(text: str) -> str:
    """An HTML document out of a reply: a fenced html block, or from <!DOCTYPE/<html to the end."""
    cleaned = strip_think(text)
    for block in fenced(cleaned, ("html", "htm")):
        if "<" in block:
            return block.strip()
    lower = cleaned.lower()
    for marker in ("<!doctype html", "<html"):
        start = lower.find(marker)
        if start >= 0:
            return cleaned[start:].strip()
    return cleaned.strip()


def json_from_reply(text: str) -> Any | None:
    """The first JSON object or list in a reply, inside a fence or not. None when there is none."""
    cleaned = strip_think(text)
    blocks = fenced(cleaned, ("json", "js", "javascript"))
    candidates = [*blocks, cleaned]
    decoder = json.JSONDecoder()
    for candidate in candidates:
        stripped = candidate.strip()
        for start, char in enumerate(stripped):
            if char not in "{[":
                continue
            try:
                value, _ = decoder.raw_decode(stripped[start:])
            except ValueError:
                continue
            if isinstance(value, (dict, list)):
                return value
    return None


def norm(text: str) -> str:
    """Case, spacing and quotes set aside: for comparing what a model wrote with what was expected."""
    return re.sub(r"\s+", " ", (text or "").replace("\u2019", "'").replace("\u2018", "'")).strip().casefold()


def mentions(text: str, expected: str) -> bool:
    """The expected value is in the text, however the model spaced or capitalised it."""
    want = norm(expected)
    have = norm(text)
    if not want:
        return False
    if want in have:
        return True
    # Numbers written with a thousands separator ("1,240.50" against "1240.50").
    def digits_only(value: str) -> str:
        return re.sub(r"[^0-9a-z]", "", value.casefold())

    return digits_only(want) in digits_only(have)


def file_ext_for(mime: str, name: str) -> str:
    suffix = Path(name or "").suffix.lower()
    if suffix and re.fullmatch(r"\.[a-z0-9]{1,5}", suffix):
        return suffix
    return {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/webp": ".webp",
        "video/mp4": ".mp4",
        "video/webm": ".webm",
        "video/quicktime": ".mov",
    }.get((mime or "").lower(), ".bin")


def safe_name(text: str, limit: int = 40) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("._-")
    return (cleaned or "model")[:limit]


def inside(root: Path, target: Path | str) -> Path:
    """Resolve ``target`` under ``root``; raise ValueError when it would leave it."""
    base = Path(root).resolve()
    path = (base / target).resolve()
    if path != base and base not in path.parents:
        raise ValueError("path is outside the allowed folder")
    return path


def kill_tree(process: subprocess.Popen[str]) -> None:
    """Stop a process and everything it started (Blender's helper renders, Chrome's children)."""
    try:
        parent = psutil.Process(process.pid)
        children = parent.children(recursive=True)
        for child in children:
            with contextlib.suppress(psutil.Error):
                child.kill()
        with contextlib.suppress(psutil.Error):
            parent.kill()
    except psutil.Error:
        with contextlib.suppress(OSError):
            process.kill()
    with contextlib.suppress(Exception):
        process.wait(timeout=5)


def run_process(
    argv: list[str],
    *,
    cwd: Path | str | None = None,
    timeout: float = 120.0,
    env: dict[str, str] | None = None,
    input_text: str | None = None,
    on_spawn: Any | None = None,
    on_close: Any | None = None,
    cancelled: Any | None = None,
) -> dict[str, Any]:
    """Run a program, wait at most ``timeout`` seconds, kill its whole tree after that.
    Returns exit code, output, how long it took and whether it was killed or stopped."""
    started = time.monotonic()
    merged = {**os.environ, **(env or {})}
    process = subprocess.Popen(
        argv, cwd=str(cwd) if cwd else None, stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=merged,
        creationflags=NO_WINDOW,
    )
    if on_spawn is not None:
        with contextlib.suppress(Exception):
            on_spawn(process)
    timed_out = False
    stopped = False
    try:
        if cancelled is not None and input_text is None:
            # Poll so Stop/Pause can kill a running test immediately, while keeping
            # communicate()'s own handling of the output pipes.
            deadline = time.monotonic() + timeout
            while True:
                if cancelled():
                    stopped = True
                    kill_tree(process)
                    out, err = process.communicate(timeout=10)
                    break
                left = deadline - time.monotonic()
                if left <= 0:
                    timed_out = True
                    kill_tree(process)
                    out, err = process.communicate(timeout=10)
                    break
                try:
                    out, err = process.communicate(timeout=min(0.2, left))
                    break
                except subprocess.TimeoutExpired:
                    continue
        else:
            try:
                out, err = process.communicate(input=input_text, timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                kill_tree(process)
                out, err = process.communicate(timeout=10)
    finally:
        if on_close is not None:
            with contextlib.suppress(Exception):
                on_close(process)
    return {
        "code": process.returncode,
        "stdout": out or "",
        "stderr": err or "",
        "timed_out": timed_out,
        "stopped": stopped,
        "seconds": round(time.monotonic() - started, 2),
    }


def which(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    if os.name == "nt" and not name.lower().endswith((".exe", ".cmd", ".bat")):
        found = shutil.which(name + ".exe")
        if found:
            return found
    return None


def ffmpeg_exe() -> str | None:
    for env_name in ("WILLITRUN_FFMPEG", "FFMPEG"):
        value = os.environ.get(env_name)
        if value and Path(value).is_file():
            return value
    return which("ffmpeg")


def node_exe() -> str | None:
    return which("node")


def command_version(argv: list[str], timeout: float = 10.0) -> str | None:
    try:
        result = run_process(argv, timeout=timeout)
    except OSError:
        return None
    first = next((line.strip() for line in (result["stdout"] or result["stderr"]).splitlines() if line.strip()), "")
    return first or None


def run_python(source: str, *, cwd: Path, timeout: float, env: dict[str, str] | None = None,
               cancelled: Any | None = None) -> dict[str, Any]:
    """A Python program in its own file, under this interpreter (the suite's own, not the model's)."""
    target = Path(cwd) / f"_bench_{uuid.uuid4().hex[:8]}.py"
    target.write_text(source, encoding="utf-8")
    try:
        return run_process([sys.executable, "-X", "utf8", str(target)], cwd=cwd, timeout=timeout, env=env,
                           cancelled=cancelled)
    finally:
        with contextlib.suppress(OSError):
            target.unlink()


def run_node(source: str, *, cwd: Path, timeout: float, env: dict[str, str] | None = None,
             cancelled: Any | None = None) -> dict[str, Any]:
    node = node_exe()
    if node is None:
        raise FileNotFoundError("Node.js was not found")
    target = Path(cwd) / f"_bench_{uuid.uuid4().hex[:8]}.js"
    target.write_text(source, encoding="utf-8")
    try:
        return run_process([node, str(target)], cwd=cwd, timeout=timeout, env=env, cancelled=cancelled)
    finally:
        with contextlib.suppress(OSError):
            target.unlink()
