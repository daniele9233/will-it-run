"""Install the optional MiniMax H3 LiteCa binding into the local ComfyUI."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from agentfit.i18n import tr
from agentfit.imagegen.video_setup import KeyframeModelSetup, asset_path
from agentfit.media_runtime import digest_file

NODE = "WillItRunH3LiteCa"
NODE_DIRECTORY = "WillItRun-H3-LiteCa"
REVISION = "1dc8211c685fe6e179313e502573eb12b397dfa5"
ARCHIVE = f"LiteCa-{REVISION}.zip"
ASSET = {
    "filename": ARCHIVE,
    "folder": "source",
    "revision": REVISION,
    "size": 315983,
    "sha256": "bdd53b6fcc1e060c7a998b89bfa667f6488dd91eadf976d193f19760082b8a9b",
    "url": f"https://codeload.github.com/samynhn/LiteCa/zip/{REVISION}",
}


class LiteCaSetup(KeyframeModelSetup):
    def __init__(self, engine: Any, directory: Path) -> None:
        super().__init__(engine, directory, [ASSET], recommended_vram_gb=16,
                         custom_node=(NODE_DIRECTORY, "bundled", ""))

    def environment(self) -> dict[str, Any]:
        install = self.engine.install() if self.engine is not None else None
        ready = bool(getattr(install, "python", None))
        return {"ready": ready, "vram_gb": None, "error": None if ready else tr("ComfyUI was not found on this PC.")}

    def _source_ready(self) -> bool:
        node_dir = self._node_dir()
        if node_dir is None or not super()._source_ready():
            return False
        try:
            archive = node_dir / ARCHIVE
            return archive.stat().st_size == ASSET["size"] and digest_file(archive) == ASSET["sha256"]
        except OSError:
            return False

    def prepare(self) -> None:
        """Keep the existing node available during a retry or update."""

    def publish(self) -> None:
        node_dir = self._node_dir()
        if node_dir is None:
            raise ValueError(tr("ComfyUI was not found on this PC."))
        if self._source_ready():
            return
        node_dir.mkdir(parents=True, exist_ok=True)
        bundled = self._bundled()
        assert bundled is not None
        for source in (asset_path(self.root, ASSET), bundled / "__init__.py"):
            target = node_dir / source.name
            temporary = target.with_suffix(target.suffix + ".partial")
            if temporary.is_symlink():
                raise ValueError("The temporary LiteCa install file is a symbolic link.")
            shutil.copyfile(source, temporary)
            temporary.replace(target)
