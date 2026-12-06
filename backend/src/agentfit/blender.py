"""The local Blender executable shared by chat and Layout to Render."""

import os
import shutil
from pathlib import Path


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
