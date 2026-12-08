"""The local Blender executable shared by chat and Layout to Render."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

_VERSION_RE = re.compile(r"Blender\s+(\d+\.\d+(?:\.\d+)?)", re.IGNORECASE)


def find_executable() -> Path | None:
    configured = os.environ.get("WILLITRUN_BLENDER")
    if configured:
        candidate = Path(configured).expanduser()
        return candidate.resolve() if candidate.is_file() else None
    installed = shutil.which("blender")
    if installed:
        return Path(installed).resolve()
    for folder in filter(None, (os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA"))):
        base = Path(folder)
        for root in (base / "Blender Foundation", base / "Programs" / "Blender Foundation"):
            matches = sorted(root.glob("*/blender.exe"), reverse=True)
            if matches:
                return matches[0].resolve()
    portable = Path(r"D:\programms\Blender\blender.exe")
    return portable.resolve() if portable.is_file() else None


@lru_cache(maxsize=4)
def _probe_version(path_text: str, mtime_ns: int) -> str | None:
    del mtime_ns
    try:
        completed = subprocess.run(
            [path_text, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    match = _VERSION_RE.search(completed.stdout or "")
    return match.group(1) if match else None


def executable_version(executable: Path | None) -> str | None:
    """Return the installed Blender version string (for example ``'5.3.0'``), or None."""
    if executable is None:
        return None
    try:
        stat = executable.stat()
    except OSError:
        return None
    return _probe_version(str(executable), stat.st_mtime_ns)
