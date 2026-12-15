"""The agent tasks: a model really drives a browser and a sandboxed file system through tools.

The loop is plain OpenAI-style tool calling: the model asks, the tool runs, its result goes
back to the model. Nothing is executed outside the attempt's folder, the fixture server on
127.0.0.1 and a read-only copy of the fixture database. Every step and, for browser work, a
screenshot is kept so a person can replay where it went wrong. Repeating the same call three
times gets a warning, five times ends the task: a loop is recorded, not waited on.
"""

from __future__ import annotations

import contextlib
import json
import re
import sqlite3
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from agentfit.benchmark import fixtures
from agentfit.benchmark import verdict as v
from agentfit.benchmark.browser_env import BrowserEnv, BrowserUnavailable
from agentfit.benchmark.exec import mentions, strip_think
from agentfit.benchmark.tasks import AGENT_TOOLS_PROMPT, TaskDef


class ToolError(Exception):
    pass


def _schema(name: str, description: str, properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required or []},
        },
    }


BROWSER_SCHEMAS = [
    _schema("browser_navigate", "Open an http or https address in the browser and wait for the page to load.",
            {"url": {"type": "string", "description": "Address to open"}}, ["url"]),
    _schema("browser_snapshot", "Read the page as an accessibility tree (text of the visible controls and content).",
            {"selector": {"type": "string", "description": "Optional CSS selector, default the whole page"}}),
    _schema("browser_click", "Click one element. Give exactly one of selector or text.",
            {"selector": {"type": "string"}, "text": {"type": "string", "description": "Visible text of the element"}}),
    _schema("browser_fill", "Type text into one input field. Give its selector or its visible label, and the value.",
            {"selector": {"type": "string"}, "label": {"type": "string", "description": "Visible label of the field"},
             "value": {"type": "string", "description": "Text to type"}}, ["value"]),
    _schema("browser_evaluate", "Run a JavaScript expression in the page and return its JSON value.",
            {"expression": {"type": "string", "description": "A JS function such as () => document.title, or an expression"}}, ["expression"]),
    _schema("browser_scroll", "Scroll the page or an element into view.",
            {"by": {"type": "number"}, "to": {"type": "number"}, "selector": {"type": "string"}}),
    _schema("browser_wait", "Wait for a selector, a text or a number of milliseconds.",
            {"ms": {"type": "number"}, "selector": {"type": "string"}, "text": {"type": "string"}}),
    _schema("browser_press", "Press a keyboard key such as Enter or Tab.", {"key": {"type": "string"}}, ["key"]),
    _schema("browser_screenshot", "Take a screenshot of the page (saved for the report).", {}),
]
FILE_SCHEMAS = [
    _schema("file_list", "List the files and folders in the working folder.", {"path": {"type": "string", "description": "Relative path, default the root"}}),
    _schema("file_read", "Read a text file from the working folder.", {"path": {"type": "string"}}, ["path"]),
    _schema("file_write", "Write a text file in the working folder (creates missing folders).",
            {"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"]),
]
API_SCHEMAS = [
    _schema("http_get", "Fetch a URL on the local test server and return its HTTP status and body.",
            {"url": {"type": "string"}}, ["url"]),
    _schema("sqlite_query", "Run a read-only SELECT query on the test SQLite database.",
            {"sql": {"type": "string"}}, ["sql"]),
]
BROWSER_TOOLS = {"browser_navigate", "browser_snapshot", "browser_click", "browser_fill", "browser_evaluate",
                 "browser_scroll", "browser_wait", "browser_press", "browser_screenshot"}
FILE_TOOLS = {"file_list", "file_read", "file_write"}
API_TOOLS = {"http_get", "sqlite_query"}


def tools_for(task: dict[str, Any]) -> list[dict[str, Any]]:
    kind = str(task.get("kind") or "")
    if kind == "agent_browser_form":
        return list(BROWSER_SCHEMAS)
    if kind in ("agent_browser", "agent_browser_external"):
        return [*BROWSER_SCHEMAS, *FILE_SCHEMAS]
    if kind == "agent_files":
        return list(FILE_SCHEMAS)
    if kind == "agent_api":
        return [*API_SCHEMAS, *FILE_SCHEMAS]
    return [*BROWSER_SCHEMAS, *FILE_SCHEMAS, *API_SCHEMAS]


class ToolBox:
    def __init__(self, *, workspace: Path, workdir: Path, session_dir: Path, browser_env: BrowserEnv, visible: bool,
                 fixture_url: str, database_path: Path | None, cancelled: Callable[[], bool],
                 on_host: Callable[[Any], None] | None = None) -> None:
        self.workspace = workspace.resolve()
        self.workdir = workdir.resolve()
        self.session_dir = session_dir.resolve()
        self.browser_env = browser_env
        self.visible = visible
        self.fixture_url = fixture_url.rstrip("/")
        self.database_path = database_path
        self.cancelled = cancelled
        self.on_host = on_host
        self.host: Any | None = None
        self._shots = 0
        self._browser_touched = False
        self._schemas: list[dict[str, Any]] = []

    def close(self) -> None:
        if self.host is not None:
            with contextlib.suppress(Exception):
                self.host.close()
            self.host = None

    def _ensure_browser(self) -> Any:
        if self.host is not None:
            return self.host
        try:
            self.host = self.browser_env.launch(
                visible=self.visible, cancelled=self.cancelled, log_file=self.workdir / "browser.log",
                width=1440, height=900,
            )
        except BrowserUnavailable as exc:
            raise ToolError(f"The browser is not available: {exc}") from exc
        if self.on_host is not None:
            self.on_host(self.host)
        return self.host

    def _path(self, raw: Any) -> Path:
        name = str(raw or "").replace("\\", "/").strip().lstrip("/") or "."
        try:
            base = self.workspace
            target = (base / name).resolve()
            if target != base and base not in target.parents:
                raise ToolError("Path is outside the working folder.")
            return target
        except ValueError as exc:
            raise ToolError("Path is outside the working folder.") from exc

    def screenshot(self, label: str, timeout: float = 30.0) -> str | None:
        try:
            host = self._ensure_browser()
            folder = self.workdir / "screenshots"
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / f"{label}.png"
            host.call("screenshot", {"path": str(target), "fullPage": False}, timeout=timeout)
            self._shots += 1
            return self._rel(target)
        except Exception:
            return None

    def _rel(self, path: Path) -> str:
        try:
            return str(path.resolve().relative_to(self.session_dir)).replace("\\", "/")
        except ValueError:
            return str(path)

    def schemas(self) -> list[dict[str, Any]]:
        return self._schemas

    def configure(self, schemas: list[dict[str, Any]]) -> None:
        self._schemas = schemas

    def call(self, name: str, args: dict[str, Any]) -> str:
        allowed = {str(s.get("function", {}).get("name") or "") for s in self._schemas}
        if name not in allowed:
            raise ToolError(
                f"Tool '{name}' is not offered for this task. Available: {', '.join(sorted(allowed)) or 'none'}."
            )
        if name in BROWSER_TOOLS:
            return self._browser(name, args)
        if name in FILE_TOOLS:
            return self._file(name, args)
        if name in API_TOOLS:
            return self._api(name, args)
        raise ToolError(f"Unknown tool '{name}'. Available: {', '.join(sorted(allowed)) or 'none'}.")

    # -- file tools -------------------------------------------------------------
    def _file(self, name: str, args: dict[str, Any]) -> str:
        if name == "file_list":
            target = self._path(args.get("path"))
            if not target.is_dir():
                raise ToolError(f"Folder not found: {args.get('path')}")
            entries = []
            for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:250]:
                entries.append(child.name + ("/" if child.is_dir() else "") + ("" if child.is_dir() else f" ({child.stat().st_size} bytes)"))
            return "\n".join(entries) or "(empty folder)"
        if name == "file_read":
            target = self._path(args.get("path"))
            if not target.is_file():
                raise ToolError(f"File not found: {args.get('path')}")
            data = target.read_bytes()
            if b"\x00" in data:
                raise ToolError(f"{args.get('path')} is a binary file")
            text = data.decode("utf-8", "replace")
            cut = len(text) > 20000
            return text[:20000] + (f"\n... [cut: {len(text) - 20000} more characters]" if cut else "")
        if name == "file_write":
            target = self._path(args.get("path"))
            content = str(args.get("content") if args.get("content") is not None else "")
            if len(content) > 200000:
                raise ToolError("The content is too large (200,000 characters at most).")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return f"Wrote {args.get('path')} ({len(content)} characters)."
        raise ToolError(f"Unknown file tool {name}")

    # -- API tools --------------------------------------------------------------
    def _api(self, name: str, args: dict[str, Any]) -> str:
        if name == "http_get":
            url = str(args.get("url") or "").strip()
            if not self._is_fixture_url(url):
                raise ToolError("http_get only opens the local test server.")
            request = urllib.request.Request(url, headers={"Accept": "application/json, text/html"})
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    body = response.read(120000).decode("utf-8", "replace")
                    return f"HTTP {response.status}\n{body[:20000]}"
            except urllib.error.HTTPError as exc:
                body = exc.read(120000).decode("utf-8", "replace")
                return f"HTTP {exc.code}\n{body[:20000]}"
            except Exception as exc:
                raise ToolError(f"The request failed: {exc}") from exc
        if name == "sqlite_query":
            sql = str(args.get("sql") or "").strip()
            if not re.match(r"^\s*(select|with)\b", sql, flags=re.IGNORECASE):
                raise ToolError("Only SELECT queries are allowed (the database is opened read-only).")
            if ";" in sql.rstrip(";") or "attach" in sql.casefold() or "pragma" in sql.casefold():
                raise ToolError("Give one SELECT statement, without attaching databases or changing pragmas.")
            if self.database_path is None or not self.database_path.is_file():
                raise ToolError("The test database is not available.")
            try:
                connection = sqlite3.connect(f"file:{self.database_path}?mode=ro", uri=True)
                try:
                    cursor = connection.execute(sql)
                    rows = cursor.fetchmany(250)
                    columns = [d[0] for d in (cursor.description or [])]
                finally:
                    connection.close()
            except sqlite3.Error as exc:
                raise ToolError(f"SQL error: {exc}") from exc
            return json.dumps({"columns": columns, "rows": rows}, ensure_ascii=False)[:20000]
        raise ToolError(f"Unknown API tool {name}")

    def _is_fixture_url(self, url: str) -> bool:
        """Only the session's test server: no other local port, no userinfo trick."""
        try:
            fixture = urlparse(self.fixture_url)
            parsed = urlparse(url)
        except ValueError:
            return False
        if parsed.scheme != fixture.scheme or not fixture.netloc:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        return parsed.netloc == fixture.netloc

    # -- browser tools ----------------------------------------------------------
    def _browser(self, name: str, args: dict[str, Any]) -> str:
        host = self._ensure_browser()
        self._browser_touched = True
        if name == "browser_navigate":
            url = str(args.get("url") or "").strip()
            if not re.match(r"^https?://", url, flags=re.IGNORECASE):
                raise ToolError("Only http and https addresses can be opened.")
            result = host.call("navigate", {"url": url, "timeout": 30000, "settle": 600}, timeout=50)
            status = result.get("status")
            text = f"Opened {result.get('url')} (HTTP {status}). Title: {result.get('title')!r}. Viewport {result.get('width')} px wide."
            if isinstance(status, int) and status >= 400:
                text += " The server answered with an error page, not the site content."
            return text
        if name == "browser_snapshot":
            return str(host.call("snapshot", {"selector": str(args.get("selector") or "")}, timeout=30).get("text") or "")[:20000]
        if name == "browser_click":
            payload = {"selector": str(args.get("selector") or ""), "text": str(args.get("text") or "")}
            if not payload["selector"] and not payload["text"]:
                raise ToolError("Give a selector or the visible text of the element to click.")
            result = host.call("click", payload, timeout=20)
            return f"Clicked. Page is now {result.get('url')}."
        if name == "browser_fill":
            selector = str(args.get("selector") or "")
            label = str(args.get("label") or "")
            value = str(args.get("value") or "")
            if not selector and not label:
                raise ToolError("Give the selector or the visible label of the field.")
            payload: dict[str, Any] = {"value": value}
            if selector:
                payload["selector"] = selector
            else:
                payload["text"] = label
            host.call("fill", payload, timeout=20)
            return "Typed into the field."
        if name == "browser_evaluate":
            expression = str(args.get("expression") or "").strip()
            if not expression:
                raise ToolError("Give an expression to run in the page.")
            result = host.call("evaluate", {"expression": expression}, timeout=40)
            value = result.get("value")
            return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)[:20000]
        if name == "browser_scroll":
            payload = {k: args[k] for k in ("by", "to", "selector") if k in args}
            result = host.call("scroll", payload, timeout=20)
            return json.dumps(result, ensure_ascii=False)
        if name == "browser_wait":
            payload = {k: args[k] for k in ("ms", "selector", "text") if k in args}
            if not payload:
                raise ToolError("Give ms, selector or text to wait for.")
            host.call("wait", payload, timeout=40)
            return "Waited."
        if name == "browser_press":
            key = str(args.get("key") or "").strip()
            if not key or len(key) > 30:
                raise ToolError("Give a key such as Enter or Tab.")
            host.call("press", {"key": key}, timeout=20)
            return f"Pressed {key}."
        if name == "browser_screenshot":
            path = self.screenshot(f"manual_{self._shots + 1}")
            return f"Saved screenshot {path}." if path else "The screenshot could not be saved."
        raise ToolError(f"Unknown browser tool {name}")


def build_messages(task: dict[str, Any], spec: dict[str, Any], prompt: str, *, workspace: Path, extra: str = "") -> list[dict[str, Any]]:
    system = (
        AGENT_TOOLS_PROMPT
        + f"\n\nWorking folder: {workspace}. Paths given to file tools are relative to it."
        + "\nThe browser opens on the local test site when a task names one. Available tools: use only the tools offered."
    )
    user = prompt.replace("{url}", str(spec.get("url") or "")).strip()
    if extra:
        user += "\n\n" + extra
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _strip_tool_arguments(raw: Any) -> tuple[dict[str, Any] | None, str, str]:
    """(parsed, string for the message, error text)."""
    if isinstance(raw, dict):
        return raw, json.dumps(raw, ensure_ascii=False), ""
    text = str(raw if raw is not None else "{}").strip() or "{}"
    try:
        value = json.loads(text)
    except ValueError as exc:
        return None, text, f"invalid JSON arguments ({exc})"
    if not isinstance(value, dict):
        return None, text, "arguments must be a JSON object"
    return value, text, ""


def _signature(name: str, args: Any) -> str:
    try:
        return name + ":" + json.dumps(args, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        return name + ":" + str(args)


def run_loop(messages: list[dict[str, Any]], toolbox: ToolBox, complete: Callable[[list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]],
             *, max_steps: int, check_stop: Callable[[], None], on_step: Callable[[dict[str, Any]], None],
             save_step_screenshot: bool = True) -> dict[str, Any]:
    """The OpenAI-style tool loop. ``complete(messages, tools)`` returns the server's response
    (streaming and stop checks are the caller's). Steps are reported as they happen."""
    tools = toolbox.schemas()
    steps: list[dict[str, Any]] = []
    usage = {"input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}
    final = ""
    completed = False
    repeated = 0
    last_signature = ""
    rounds = 0
    for round_no in range(1, max_steps + 1):
        check_stop()
        rounds = round_no
        response = complete(messages, tools)
        choice = (response.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        counts = response.get("usage") or {}
        for key, source in (("input_tokens", "prompt_tokens"), ("output_tokens", "completion_tokens")):
            value = counts.get(source)
            if isinstance(value, (int, float)):
                usage[key] += int(value)
        detail = counts.get("completion_tokens_details") or {}
        if isinstance(detail.get("reasoning_tokens"), (int, float)):
            usage["reasoning_tokens"] += int(detail["reasoning_tokens"])
        raw_content = message.get("content") or ""
        if isinstance(raw_content, list):
            raw_content = "".join(str(part.get("text", "")) for part in raw_content if isinstance(part, dict))
        tool_calls = list(message.get("tool_calls") or [])
        content = strip_think(str(raw_content))
        if not tool_calls:
            final = content
            completed = True
            steps.append({"round": round_no, "phase": "final", "text": content[:4000]})
            on_step({"round": round_no, "phase": "final", "text": content[:4000]})
            break
        parsed_calls = []
        for index, call in enumerate(tool_calls):
            function = call.get("function") or {}
            name = str(function.get("name") or "")
            parsed, text_args, arg_error = _strip_tool_arguments(function.get("arguments"))
            call_id = str(call.get("id") or f"call_{round_no}_{index}")
            parsed_calls.append((call_id, name, parsed, text_args, arg_error))
        # The assistant message comes before the tool results it asked for (OpenAI message order).
        messages.append({"role": "assistant", "content": content, "tool_calls": [
            {"id": call_id, "type": "function", "function": {"name": name, "arguments": text_args}}
            for call_id, name, _parsed, text_args, _error in parsed_calls
        ]})
        for index, (call_id, name, parsed, text_args, arg_error) in enumerate(parsed_calls):
            error = arg_error
            result = ""
            signature = _signature(name, parsed if parsed is not None else text_args)
            repeated = repeated + 1 if signature == last_signature else 0
            last_signature = signature
            if arg_error:
                result = "ERROR: " + arg_error + ". Fix the JSON arguments and try again."
            else:
                try:
                    result = toolbox.call(name, parsed or {})
                except Exception as exc:
                    check_stop()
                    result = "ERROR: " + str(exc)
                    error = str(exc)
            step = {"round": round_no, "tool": name, "arguments": (parsed if parsed is not None else text_args),
                    "result": result[:8000], "error": error, "call_id": call_id}
            if name in BROWSER_TOOLS:
                shot = toolbox.screenshot(f"step_{round_no:02d}_{index}")
                if shot:
                    step["screenshot"] = shot
            steps.append(step)
            on_step(step)
            messages.append({"role": "tool", "tool_call_id": call_id, "name": name, "content": step["result"]})
        if repeated >= 4:
            messages.append({"role": "user", "content": (
                "You have called the same tool with the same arguments five times in a row. That loop will not reach the goal. "
                "Change your strategy now: use a different tool or different arguments, or finish with the best answer you have."
            )})
            final = content
            break
        elif repeated >= 2:
            messages.append({"role": "user", "content": (
                "You repeated the same tool call with the same arguments. If it failed, try a different approach instead of repeating it."
            )})
    return {"answer": final, "steps": steps, "messages": messages, "completed": completed, "rounds": rounds, "usage": usage}


# -- fixtures around one attempt --------------------------------------------------------------

def prepare_workspace(kind: str, workspace: Path) -> None:
    workspace.mkdir(parents=True, exist_ok=True)
    if kind == "agent_files":
        fixtures.write_dns_fixture(workspace)
    elif kind == "agent_api":
        fixtures.write_api_database(workspace)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def judge(task: TaskDef, spec: dict[str, Any], *, answer: str, workspace: Path, steps: list[dict[str, Any]],
          completed: bool) -> dict[str, Any]:
    kind = task.kind
    method = "tool agent"
    if not completed:
        checks = [v.check("finished", False, f"stopped after {len(steps)} steps without a final answer")]
        return v.failure("agent_did_not_finish", method=method, detail="The agent did not finish within its step budget.",
                         checks=checks)
    if kind == "agent_browser_external" or spec.get("manual"):
        return v.manual("needs_review", method=method)
    browser_used = any(str(s.get("tool") or "").startswith("browser_") for s in steps)
    if kind == "agent_browser":
        expected = spec.get("expected") or {}
        checks = [
            v.check("used_browser", browser_used, "browser tools used" if browser_used else "no browser call"),
            v.check("sku", mentions(answer, str(expected.get("sku") or "")), f"expected {expected.get('sku')}"),
            v.check("product_name", mentions(answer, str(expected.get("name") or "")), f"expected {expected.get('name')}"),
        ]
        return v.from_checks(checks, method=method)
    if kind == "agent_files":
        conf = workspace / "network.conf"
        text = conf.read_text(encoding="utf-8", errors="replace") if conf.is_file() else ""
        backup = workspace / "network.conf.bak"
        change = _read_json(workspace / "change.json")
        primary = bool(re.search(r"^\s*dns_primary\s*=\s*1\.1\.1\.1\s*$", text, flags=re.IGNORECASE | re.MULTILINE))
        secondary = bool(re.search(r"^\s*dns_secondary\s*=\s*1\.0\.0\.1\s*$", text, flags=re.IGNORECASE | re.MULTILINE))
        old_gone = "8.8.8.8" not in text and "8.8.4.4" not in text
        backup_ok = backup.is_file() and backup.read_text(encoding="utf-8", errors="replace") == fixtures.NETWORK_CONF
        change_ok = (
            isinstance(change, dict)
            and str(change.get("primary") or "") == "1.1.1.1" and str(change.get("secondary") or "") == "1.0.0.1"
            and str(change.get("backup") or "") == "network.conf.bak"
        )
        kept = all((workspace / name).is_file() for name in ("README.txt", "notes.md", "logs/old.log"))
        checks = [
            v.check("primary_dns", primary, "dns_primary=1.1.1.1"),
            v.check("secondary_dns", secondary and old_gone, "dns_secondary=1.0.0.1, old values gone"),
            v.check("backup", backup_ok, "network.conf.bak holds the original file"),
            v.check("change_json", change_ok, f"change.json: {json.dumps(change)[:200] if change else 'missing or invalid'}"),
            v.check("other_files_kept", kept, "README.txt, notes.md, logs/old.log still there"),
        ]
        return v.from_checks(checks, method=method)
    if kind == "agent_browser_form":
        expected = spec.get("expected") or {}
        fills: list[dict[str, Any]] = []
        for step in steps:
            if step.get("tool") != "browser_fill":
                continue
            args = step.get("arguments")
            if isinstance(args, dict):
                fills.append(args)
            elif isinstance(args, str):
                parsed, _, _ = _strip_tool_arguments(args)
                if parsed is not None:
                    fills.append(parsed)
        checks = [v.check("used_browser", browser_used, "browser tools used" if browser_used else "no browser call")]
        for field in expected.get("fields") or []:
            want = str(field.get("value") or "")
            found = any(
                mentions(str(fill.get("value") or ""), want)
                and (bool(fill.get("label")) or bool(fill.get("selector")))
                for fill in fills
            )
            checks.append(v.check("filled:" + str(field.get("name") or ""), found, f"expected {want}"))
        checks.append(v.check("ticket", mentions(answer, str(expected.get("ticket") or "")),
                              f"expected {expected.get('ticket')}"))
        return v.from_checks(checks, method=method)
    if kind == "agent_api":
        expected = fixtures.API_EXPECTED
        report = _read_json(workspace / "answer.json")
        checks = []
        if not isinstance(report, dict):
            checks.append(v.check("answer_json", False, "answer.json missing or not valid JSON"))
        else:
            checks.append(v.check("answer_json", True, "answer.json is valid JSON"))
            for field, want in expected.items():
                got = report.get(field)
                try:
                    ok = got is not None and abs(float(got) - float(want)) < 0.001
                except (TypeError, ValueError):
                    ok = False
                checks.append(v.check(field, ok, f"expected {want}, got {got!r}"))
            checks.append(v.check("api_tool_used", any(s.get("tool") == "http_get" for s in steps),
                                  "http_get called" if any(s.get("tool") == "http_get" for s in steps) else "http_get never called"))
        return v.from_checks(checks, method=method)
    return v.manual("needs_review", method=method)
