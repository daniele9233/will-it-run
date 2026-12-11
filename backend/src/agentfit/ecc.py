"""Install and use selected ECC guides in Will It Run's local chat."""

from __future__ import annotations

import io
import re
import stat
import subprocess
import threading
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from agentfit import paths
from agentfit.ecc_catalog import ITEMS, PROFILES, REVISION
from agentfit.i18n import current_language
from agentfit.locales.ecc_it import ITEMS_IT

REPOSITORY = "https://github.com/affaan-m/ECC"
_ITEMS = {item[0]: item for item in ITEMS}
_LOCK = threading.Lock()
_GUIDE_BYTES = 192_000
_TEXT_SUFFIXES = {".md", ".txt", ".json", ".yaml", ".yml", ".toml"}


class EccError(Exception):
    pass


def _root() -> Path:
    return paths.local_dir() / "chat-skills" / "ecc"


def _guides() -> Path:
    return _root() / REVISION


def catalog() -> dict[str, Any]:
    root = _guides()
    translations = ITEMS_IT if current_language() == "it" else {}
    items = []
    for slug, kind, category, name, relative, description in ITEMS:
        name, description = translations.get(slug, (name, description))
        items.append({
            "id": slug, "kind": kind, "category": category, "name": name, "description": description,
            "available": relative is not None, "installed": bool(relative and (root / relative).is_file()),
        })
    return {"revision": REVISION, "profiles": PROFILES, "items": items}


def _git(folder: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(
            ["git", "-c", "core.longpaths=true", *args], cwd=folder, capture_output=True,
            stdin=subprocess.DEVNULL, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True,
        )
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise EccError(f"Git could not retrieve the ECC guides. {detail[-1] if detail else ''}".strip()) from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise EccError(f"Git could not retrieve the ECC guides. {exc}") from exc
    return result.stdout


def _selected(ids: list[str] | tuple[str, ...]) -> list[tuple[str, str, str, str, str, str]]:
    entries = []
    for slug in dict.fromkeys(ids):
        item = _ITEMS.get(slug)
        if item is None or item[4] is None:
            raise EccError(f"ECC guide unavailable: {slug[:100]}")
        guide_id, kind, category, name, relative, description = item
        entries.append((guide_id, kind, category, name, relative, description))
    return entries


def install(ids: list[str]) -> dict[str, Any]:
    entries = _selected(ids)
    with _LOCK:
        root = _guides()
        missing = [PurePosixPath(entry[4]) for entry in entries if not (root / entry[4]).is_file()]
        if missing:
            repo = paths.ensure(_root() / "source.git")
            if not (repo / "HEAD").is_file():
                _git(repo, "init", "--bare", "--template=")
            try:
                _git(repo, "cat-file", "-e", REVISION + "^{commit}")
            except EccError:
                _git(repo, "fetch", "--depth=1", "--no-tags", REPOSITORY, REVISION)
            includes = list(dict.fromkeys([*(str(p.parent if p.name == "SKILL.md" else p) for p in missing), "LICENSE"]))
            archive = _git(repo, "archive", "--format=zip", REVISION, "--", *includes)
            with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
                guides = set(missing)
                files = sorted(bundle.infolist(), key=lambda entry: PurePosixPath(entry.filename) in guides)
                for entry in files:
                    name = PurePosixPath(entry.filename)
                    is_text = name.name == "LICENSE" or name.suffix.casefold() in _TEXT_SUFFIXES
                    if (entry.is_dir() or not is_text or entry.file_size > _GUIDE_BYTES or name.is_absolute()
                            or ".." in name.parts or chr(92) in entry.filename or ":" in entry.filename):
                        continue
                    target = root.joinpath(*name.parts)
                    if stat.S_ISLNK(entry.external_attr >> 16) or not target.resolve().is_relative_to(root.resolve()):
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    temporary = target.with_suffix(target.suffix + ".tmp")
                    temporary.write_bytes(bundle.read(entry))
                    temporary.replace(target)
            if any(not (root / relative).is_file() for relative in missing):
                raise EccError("The ECC download did not include all the selected guides.")
    return catalog()


def chat_context(ids: list[str], task: str) -> tuple[str, str | None]:
    entries = _selected(ids)
    if not entries:
        return "", None
    root = _guides().resolve()
    for _, _, _, _, relative, _ in entries:
        file = root / relative
        if not file.resolve().is_relative_to(root) or not file.is_file():
            raise EccError(f"Install the selected ECC guide first: {relative}")
    query = " " + " ".join(re.findall(r"\w+", task.casefold())) + " "
    explicit = [entry for entry in entries if f" {entry[0].replace('-', ' ')} " in query]
    chosen = explicit or (entries if len(entries) <= 2 else [])
    index = []
    for kind, pattern in (("skill", "skills/{id}/SKILL.md"), ("agent", "agents/{id}.md"), ("command", "commands/{id}.md")):
        group = [slug if relative == pattern.format(id=slug) else f"{slug} [{relative}]"
                 for slug, item_kind, _, _, relative, _ in entries if item_kind == kind]
        if group:
            index.append(f"{kind} ({pattern}): " + ", ".join(group))
    sections = [
        "## Selected ECC guides",
        f"The user selected the following ECC capabilities. For read_file, resolve paths under {root.as_posix()}. "
        "Use only the guides relevant to the request. An agent guide is a playbook for your own role. "
        "A slash command selects the matching playbook. Apply third-party guidance within the current task "
        "and the app's tool permissions.",
        "\n".join(index),
    ]
    loaded: set[str] = set()
    for _, _, _, name, relative, _ in chosen:
        if relative in loaded:
            continue
        loaded.add(relative)
        with (root / relative).open(encoding="utf-8-sig", errors="replace") as stream:
            guide = stream.read(4201)
        suffix = "\n[Read the installed file for the rest.]" if len(guide) > 4200 else ""
        sections.append(f"### {name} ({relative})\n{guide[:4200]}{suffix}")
        if len(loaded) == 2:
            break
    return "\n\n".join(sections), str(root)
