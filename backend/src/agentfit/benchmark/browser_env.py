"""The browser the Benchmark suite drives, handed in by the application.

The Benchmark package does not import the site cloner: the application builds this environment
from the browser engine and the host the cloner already uses (Playwright core over the Chrome
or Edge on the PC). A model that runs without that engine (tests, a bare core) gets a clear
"browser is missing" answer instead of a crash.
"""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class BrowserUnavailable(Exception):
    """The browser engine, Node or a browser is missing: the task is skipped, not failed."""


def evaluate(host: Any, expression: str, timeout: float = 60.0) -> Any:
    """Run JS in the page and return its value. The helper sends every result as a JSON string
    (clipped for a model); structured results are parsed back here."""
    raw = host.call("evaluate", {"expression": expression}, timeout=timeout)
    value = raw.get("value") if isinstance(raw, dict) else raw
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


@dataclass
class BrowserEnv:
    # BrowserHost(node, install_dir, log_file=..., cancelled=...) -> host with .start(), .call(), .close(), .kill()
    host_factory: Callable[..., Any] | None = None
    # BrowserInstall-like: .install_dir, .node_command() (raises when missing), .status(), .installed_version()
    install: Any | None = None
    # clone.browser.find_browser: () -> {"name", "executable"} | None
    find_browser: Callable[[], dict[str, str] | None] | None = None
    viewport: tuple[int, int] = (1440, 900)
    extra: dict[str, Any] = field(default_factory=dict)

    def status(self) -> dict[str, Any]:
        """What is on this PC, for the settings panel. Never starts a process."""
        data: dict[str, Any] = {"installed": False, "version": None, "node": None, "browser": None, "ready": False, "detail": None}
        try:
            if self.install is not None:
                data["installed"] = self.install.installed_version() is not None
                data["version"] = self.install.installed_version()
                node = self.install.node()
                data["node"] = {"path": node.get("path"), "version": node.get("version"), "ok": bool(node.get("ok"))}
                if not node.get("ok"):
                    data["detail"] = node.get("detail")
                if hasattr(self.install, "status"):
                    status = self.install.status()
                    data["job"] = status.get("job")
                    if status.get("installed"):
                        data["installed"] = True
        except Exception as exc:
            data["detail"] = str(exc)
        try:
            found = self.find_browser() if self.find_browser else None
            data["browser"] = found
        except Exception as exc:
            data["detail"] = data["detail"] or str(exc)
        data["ready"] = bool(data["installed"] and data["browser"] and (data["node"] or {}).get("ok") and self.host_factory is not None)
        if not data["installed"] and not data["detail"]:
            data["detail"] = "The browser engine is not installed: prepare it on the Clone a site page."
        elif not data["browser"] and not data["detail"]:
            data["detail"] = "Neither Chrome nor Edge was found on this PC."
        return data

    def launch(self, *, visible: bool, cancelled: Callable[[], bool], log_file: Path, width: int | None = None, height: int | None = None) -> Any:
        """Open one browser through the injected host. Raises BrowserUnavailable with a readable reason."""
        if self.host_factory is None or self.install is None:
            raise BrowserUnavailable("The browser engine is not available in this build.")
        found = self.find_browser() if self.find_browser else None
        if found is None:
            raise BrowserUnavailable("Neither Chrome nor Edge was found on this PC.")
        try:
            node = self.install.node_command()
        except Exception as exc:
            raise BrowserUnavailable(str(exc)) from exc
        try:
            host = self.host_factory(node, self.install.install_dir, log_file=log_file, cancelled=cancelled)
            host.start()
        except Exception as exc:
            raise BrowserUnavailable(f"The browser helper did not start: {exc}") from exc
        try:
            host.call("launch", {
                "executable": found["executable"], "width": width or self.viewport[0], "height": height or self.viewport[1],
                "headless": not visible,
            }, timeout=60)
        except Exception as exc:
            with contextlib.suppress(Exception):
                host.kill()
            raise BrowserUnavailable(f"Chrome or Edge could not be opened: {exc}") from exc
        return host
