"""Design and code tasks: generated HTML is opened in a real browser at desktop and mobile
widths, checked and photographed; generated code is run against hidden tests in a separate
process. The person's vote is what judges beauty; the code only says what it can prove.
"""

from __future__ import annotations

import contextlib
import json
import re
import secrets
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agentfit.benchmark import verdict as v
from agentfit.benchmark.browser_env import BrowserEnv, BrowserUnavailable, evaluate
from agentfit.benchmark.exec import (
    code_from_reply,
    fenced,
    run_node,
    run_python,
    strip_think,
)
from agentfit.benchmark.exec import html_from_reply as _html_from_reply
from agentfit.benchmark.tasks import TaskDef


def html_from_reply(text: str) -> str:
    """An HTML document out of a model reply (fenced block, or from <!DOCTYPE/<html)."""
    return _html_from_reply(text)


DOM_CHECK_JS = """() => {
  const text = (document.body ? document.body.innerText : "") || "";
  const buttons = document.querySelectorAll("button,[role=button],a[href],input[type=submit],input[type=button]").length;
  const headings = document.querySelectorAll("h1,h2,h3").length;
  const overflow = (document.documentElement.scrollWidth || 0) > (window.innerWidth + 1);
  const viewport = !!document.querySelector('meta[name="viewport"]');
  return { title: document.title, text: text.slice(0, 12000), buttons, headings, overflow, viewport,
           width: window.innerWidth, scrollWidth: document.documentElement.scrollWidth };
}"""

WIDGET_JS = """() => {
  const seats = document.querySelector("#seats");
  const cycle = document.querySelector("#cycle");
  const total = document.querySelector("#total");
  if (!seats || !cycle || !total) return { missing: true };
  const read = () => (total.textContent || "").replace(/\\s+/g, " ").trim();
  const out = { missing: false, initial: read() };
  seats.value = "12";
  seats.dispatchEvent(new Event("input", { bubbles: true }));
  seats.dispatchEvent(new Event("change", { bubbles: true }));
  out.after_seats = read();
  cycle.click();
  out.after_cycle = read();
  cycle.click();
  out.after_cycle_again = read();
  return out;
}"""


def _rel(session_dir: Path, path: Path) -> str:
    try:
        return str(path.resolve().relative_to(session_dir.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def _number(text: str) -> float | None:
    """The first amount in text: currency signs, spaces and thousands separators ignored."""
    match = re.search(r"-?\d[\d.,\s]*", text or "")
    if match is None:
        return None
    raw = match.group(0).strip().replace(" ", "")
    if "," in raw and "." in raw:
        raw = raw.replace(",", "")
    elif "," in raw:
        parts = raw.split(",")
        raw = raw.replace(",", ".") if len(parts) == 2 and len(parts[1]) == 2 else raw.replace(",", "")
    try:
        return float(raw)
    except ValueError:
        return None


def _money_ok(text: str, expected: str) -> bool:
    got, want = _number(text), _number(expected)
    return got is not None and want is not None and abs(got - want) < 0.005


def _browser_checks(task: TaskDef, dom: dict[str, Any], mobile: dict[str, Any], console: list[dict[str, Any]],
                    external: list[str], widget: dict[str, Any] | None) -> list[dict[str, Any]]:
    wanted = task.spec.get("checks") or {}
    checks: list[dict[str, Any]] = []
    text = str(dom.get("text") or "")
    title = str(dom.get("title") or "")
    required = wanted.get("required_text") or []
    if required:
        missing = [word for word in required if word.casefold() not in text.casefold() and word.casefold() not in title.casefold()]
        checks.append(v.check("required_text", not missing, "missing: " + ", ".join(missing) if missing else "all required text present"))
    if "min_buttons" in wanted:
        checks.append(v.check("buttons", int(dom.get("buttons") or 0) >= int(wanted["min_buttons"]),
                              f"{dom.get('buttons', 0)} interactive elements"))
    if "min_headings" in wanted:
        checks.append(v.check("headings", int(dom.get("headings") or 0) >= int(wanted["min_headings"]),
                              f"{dom.get('headings', 0)} headings"))
    if wanted.get("responsive", True):
        checks.append(v.check("viewport", bool(dom.get("viewport")), "meta viewport present" if dom.get("viewport") else "meta viewport missing"))
        checks.append(v.check("responsive_layout", not dom.get("overflow") and not mobile.get("overflow"),
                              f"desktop overflow={bool(dom.get('overflow'))}, mobile overflow={bool(mobile.get('overflow'))}"))
    if wanted.get("no_console_errors", True):
        errors = [m for m in console if str(m.get("type")) in ("error", "pageerror")]
        checks.append(v.check("console_clean", not errors,
                              "; ".join(str(m.get("text"))[:120] for m in errors[:3]) if errors else "no console errors"))
    if wanted.get("no_external_requests"):
        checks.append(v.check("self_contained", not external, "; ".join(external[:3]) if external else "no external requests"))
    if wanted.get("interactive") and widget is not None:
        expected = task.spec.get("expected") or {}
        checks.append(v.check("widget_present", not widget.get("missing"), "ids seats/cycle/total"))
        if not widget.get("missing"):
            checks.append(v.check("default_total", _money_ok(str(widget.get("initial")), str(expected.get("initial", "50"))),
                                  f"initial: {widget.get('initial')}"))
            checks.append(v.check("slider_updates", _money_ok(str(widget.get("after_seats")), str(expected.get("seats_12", "120"))),
                                  f"12 seats: {widget.get('after_seats')}"))
            checks.append(v.check("toggle_yearly", _money_ok(str(widget.get("after_cycle")), str(expected.get("yearly", "1152"))),
                                  f"yearly at 12 seats: {widget.get('after_cycle')}"))
            checks.append(v.check("toggle_monthly", _money_ok(str(widget.get("after_cycle_again")), str(expected.get("monthly_again", "120"))),
                                  f"back to monthly: {widget.get('after_cycle_again')}"))
    return checks


def judge_html(task: TaskDef, outcome: dict[str, Any]) -> dict[str, Any]:
    method = "Chromium via Playwright" if outcome.get("browser") else "headless browser"
    if outcome.get("error") and not outcome.get("dom"):
        return v.failure(outcome.get("reason") or "browser_failed", method=method, detail=str(outcome.get("error"))[:800])
    checks = _browser_checks(task, outcome.get("dom") or {}, outcome.get("mobile") or {}, outcome.get("console") or [],
                             outcome.get("external") or [], outcome.get("widget"))
    verdict = v.from_checks(checks, method=method)
    return verdict


def render_html(html: str, workdir: Path, session_dir: Path, browser_env: BrowserEnv, *,
                cancelled: Callable[[], bool], on_host: Callable[[Any], None] | None = None,
                check_widget: bool = False, screenshots_prefix: str = "",
                deadline: float | None = None) -> dict[str, Any]:
    """Open the HTML in a browser, check it at 1440x900 and at 390x844, save the screenshots.
    Returns the outcome dict (paths are relative to ``session_dir``)."""
    workdir.mkdir(parents=True, exist_ok=True)
    page = workdir / "index.html"
    page.write_text(html, encoding="utf-8")
    shots = workdir / "screenshots"
    shots.mkdir(exist_ok=True)
    host = None

    def limit(default: float) -> float:
        if deadline is None:
            return default
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("The task time limit was reached.")
        return max(1.0, min(default, left))

    def diagnostics(http: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
        console = (http.call("console", {}, timeout=limit(30)) or {}).get("messages") or []
        network = http.call("network", {"limit": 400}, timeout=limit(30)) or {}
        # Failed requests never reach the response listener; the resource timing
        # entries still name them, so an external font/image that did not load counts.
        resources = evaluate(http, "() => performance.getEntriesByType('resource').map(r => r.name)",
                             timeout=limit(20)) or []
        return list(console), list(network.get("requests") or []), [str(url) for url in resources if url]

    try:
        host = browser_env.launch(visible=False, cancelled=cancelled, log_file=workdir / "browser.log",
                                  width=1440, height=900)
        if on_host is not None:
            on_host(host)
        host.call("navigate", {"url": page.resolve().as_uri(), "timeout": int(limit(30) * 1000), "settle": 700},
                  timeout=limit(60))
        dom = evaluate(host, DOM_CHECK_JS, timeout=limit(40)) or {}
        widget = None
        if check_widget:
            widget = evaluate(host, WIDGET_JS, timeout=limit(40)) or {}
        desktop_path = shots / f"{screenshots_prefix}desktop.png"
        host.call("screenshot", {"path": str(desktop_path), "fullPage": True}, timeout=limit(60))
        desktop_console, desktop_requests, desktop_resources = diagnostics(host)
        host.call("resize", {"width": 390, "height": 844}, timeout=limit(30))
        host.call("navigate", {"url": page.resolve().as_uri(), "timeout": int(limit(30) * 1000), "settle": 600},
                  timeout=limit(60))
        mobile = evaluate(host, DOM_CHECK_JS, timeout=limit(40)) or {}
        mobile_path = shots / f"{screenshots_prefix}mobile.png"
        host.call("screenshot", {"path": str(mobile_path), "fullPage": True}, timeout=limit(60))
        mobile_console, mobile_requests, mobile_resources = diagnostics(host)
        # The helper clears its console and request list on every navigation: keep both
        # viewports so a desktop-only error or external request cannot disappear.
        console = [*desktop_console, *mobile_console]
        requests = [*desktop_requests, *mobile_requests]
        resources = [*desktop_resources, *mobile_resources]
        external = []
        seen_external: set[str] = set()
        urls = [str(item.get("url") or "") for item in requests] + resources
        for url in urls:
            if url and url not in seen_external and not url.startswith(("file:", "data:", "blob:")):
                seen_external.add(url)
                external.append(url)
        return {
            "dom": dom, "mobile": mobile, "widget": widget, "console": console, "external": external[:20],
            "screenshots": {"desktop": _rel(session_dir, desktop_path), "mobile": _rel(session_dir, mobile_path)},
            "width": dom.get("width"), "height": dom.get("height"),
            "browser": True,
        }
    except BrowserUnavailable as exc:
        return {"browser_missing": True, "error": str(exc)}
    except Exception as exc:
        return {"error": str(exc), "dom": None}
    finally:
        if host is not None:
            with contextlib.suppress(Exception):
                host.close()


# -- code tasks ------------------------------------------------------------------------------

# The model's code runs in a child process and only receives calls and returns values.
# The tests and their expected answers live here, in the parent: a reply that prints a
# fake result marker, exits early or replaces json/console cannot make a check pass.

_PYTHON_CHILD = r'''
import json, os, sys
_NONCE = os.environ.pop("BENCHMARK_NONCE", "")
_OUT = sys.__stdout__
_DUMPS = json.dumps
_JOB = json.loads(__JOB__)
def _emit(payload):
    try:
        _OUT.write("BENCHMARK_CHILD " + _NONCE + " " + _DUMPS(payload, ensure_ascii=True, default=str) + "\n")
        _OUT.flush()
    except Exception:
        pass
try:
    sys.argv = ["submission.py"]
    _namespace = {"__name__": "__submission__", "__file__": "submission.py"}
    exec(compile(_JOB["code"], "submission.py", "exec"), _namespace)
    _fn = _namespace.get("summarize_log")
    if not callable(_fn):
        raise TypeError("summarize_log was not defined")
    _results = {}
    for _call in _JOB["calls"]:
        try:
            _results[_call["id"]] = {"ok": True, "value": _fn(list(_call["lines"]))}
        except BaseException as _exc:
            _results[_call["id"]] = {"ok": False, "error": f"{type(_exc).__name__}: {_exc}"[:300]}
    _emit({"results": _results})
except BaseException as _exc:
    _emit({"error": f"{type(_exc).__name__}: {_exc}"[:800]})
'''

_JS_CHILD = r'''
const __nonce = process.env.BENCHMARK_NONCE || "";
delete process.env.BENCHMARK_NONCE;
const __out = process.stdout.write.bind(process.stdout);
const __stringify = JSON.stringify;
const __job = __JOB__;
const __vm = require("node:vm");
const __context = __vm.createContext({});
__vm.runInContext(
  "globalThis.console = { log: function(){}, warn: function(){}, error: function(){}, info: function(){} };",
  __context, { timeout: 1000 },
);
process.argv = [process.argv[0], "submission.js"];
const __results = {};
let __error = null;
try {
  __vm.runInContext(__job.code, __context, { filename: "submission.js", timeout: 5000 });
  const __fn = __vm.runInContext(
    "typeof groupOrders === 'function' ? groupOrders : undefined", __context, { timeout: 1000 },
  );
  if (typeof __fn !== "function") throw new TypeError("groupOrders was not defined");
  for (const __call of __job.calls) {
    const __before = __stringify(__call.args);
    try {
      __context.__args = __call.args;
      __context.__fn = __fn;
      const __value = __vm.runInContext("__fn.apply(null, __args)", __context, { timeout: 5000 });
      __results[__call.id] = { ok: true, value: __value, mutated: __stringify(__call.args) !== __before };
    } catch (__e) {
      __results[__call.id] = { ok: false, error: String(__e && __e.message ? __e.message : __e).slice(0, 300) };
    }
  }
} catch (__e) {
  __error = String(__e && __e.stack ? __e.stack : __e).slice(0, 800);
}
__out("BENCHMARK_CHILD " + __nonce + " " + __stringify(__error ? { error: __error } : { results: __results }) + "\n");
'''

PYTHON_LINES = [
    "2026-01-02 03:04:05 INFO api started",
    "2026-01-02 03:04:06 WARN api slow request took 2.5s",
    "2026-01-02 03:05:00 ERROR db connection refused",
    "not a log line",
    "2026-13-02 03:05:01 ERROR invalid month",
    "2026-01-02 24:00:00 ERROR invalid hour",
    "2026-01-02 03:06:00 DEBUG trace detail here",
    "2026-01-02 03:07:00 CRITICAL disk full on C:",
    "2026-01-02 03:08:00 UNKNOWN level ignored",
    "2026-01-02 03:09:00 ERROR missing",
]
PYTHON_SECOND = ["2026-02-01 10:00:00 INFO ok", "2026-02-01 10:00:05 ERROR first error here"]
PYTHON_CALLS = [
    {"id": "empty", "lines": []},
    {"id": "main", "lines": PYTHON_LINES},
    {"id": "second", "lines": PYTHON_SECOND},
    {"id": "one_info", "lines": ["2026-02-01 10:00:00 INFO ok"]},
]
PYTHON_EMPTY = {"total": 0, "by_level": {}, "first_error": None, "last_ts": None}
PYTHON_COUNTS = {"INFO": 1, "WARN": 1, "ERROR": 1, "DEBUG": 1, "CRITICAL": 1}

JS_ORDERS = [
    {"id": 8, "customer": "A", "status": "paid", "total": 19.99},
    {"id": 3, "customer": "B", "status": "open", "total": 5.1},
    {"id": 10, "customer": "C", "status": "paid", "total": 0.02},
    {"id": 12, "customer": "C", "status": "cancelled", "total": 99},
    {"id": 5, "customer": "D", "status": "open"},
    {"id": 1, "customer": "E", "status": "paid", "total": 0.006},
]
JS_CALLS = [
    {"id": "empty", "args": [[]]},
    {"id": "orders", "args": [JS_ORDERS]},
    {"id": "rounds", "args": [[{"id": 2, "status": "paid", "total": 0.004}, {"id": 1, "status": "paid", "total": 0.006}]]},
]
JS_EMPTY = {"paid": {"count": 0, "total": 0, "ids": []}, "open": {"count": 0, "total": 0, "ids": []}}
JS_PAID = {"count": 3, "total": 20.02, "ids": [1, 8, 10]}
JS_OPEN = {"count": 2, "total": 5.1, "ids": [3, 5]}


def _entry(results: Any, call_id: str) -> tuple[Any, str]:
    entry = results.get(call_id) if isinstance(results, dict) else None
    if not isinstance(entry, dict):
        return None, "no result"
    if not entry.get("ok"):
        return None, str(entry.get("error") or "failed")
    return entry.get("value"), ""


def _field(value: Any, key: str) -> Any:
    return value.get(key) if isinstance(value, dict) else None


def _shown(value: Any, error: str = "") -> str:
    return error if error else repr(value)[:240]


def _python_checks(results: Any) -> list[dict[str, Any]]:
    empty, empty_err = _entry(results, "empty")
    main, main_err = _entry(results, "main")
    second, second_err = _entry(results, "second")
    one, one_err = _entry(results, "one_info")
    return [
        v.check("empty_input", empty == PYTHON_EMPTY, _shown(empty, empty_err)),
        v.check("total_valid", _field(main, "total") == 5, _shown(_field(main, "total"), main_err)),
        v.check("counts", _field(main, "by_level") == PYTHON_COUNTS, _shown(_field(main, "by_level"), main_err)),
        v.check("first_error", _field(main, "first_error") == "connection refused",
                _shown(_field(main, "first_error"), main_err)),
        v.check("last_ts", _field(main, "last_ts") == "2026-01-02 03:07:00", _shown(_field(main, "last_ts"), main_err)),
        v.check("first_error_second_list", _field(second, "first_error") == "error here",
                _shown(_field(second, "first_error"), second_err)),
        v.check("last_ts_second_list", _field(second, "last_ts") == "2026-02-01 10:00:05",
                _shown(_field(second, "last_ts"), second_err)),
        v.check("no_error_none", not one_err and isinstance(one, dict) and "first_error" in one and one["first_error"] is None,
                _shown(_field(one, "first_error"), one_err)),
    ]


def _js_checks(results: Any) -> list[dict[str, Any]]:
    empty, empty_err = _entry(results, "empty")
    orders, orders_err = _entry(results, "orders")
    rounds, rounds_err = _entry(results, "rounds")
    keys = sorted(orders.keys()) if isinstance(orders, dict) else None
    rounds_paid = _field(_field(rounds, "paid"), "total")
    rounds_ok = isinstance(rounds_paid, (int, float)) and not isinstance(rounds_paid, bool) and abs(rounds_paid - 0.01) < 1e-9
    entry = results.get("orders") if isinstance(results, dict) else None
    mutated = entry.get("mutated") if isinstance(entry, dict) else None
    return [
        v.check("empty", empty == JS_EMPTY, _shown(empty, empty_err)),
        v.check("paid", _field(orders, "paid") == JS_PAID, _shown(_field(orders, "paid"), orders_err)),
        v.check("open", _field(orders, "open") == JS_OPEN, _shown(_field(orders, "open"), orders_err)),
        v.check("ignores_other_statuses", keys == ["open", "paid"], _shown(keys, orders_err)),
        v.check("does_not_mutate", mutated is False,
                "input unchanged" if mutated is False else ("the input was changed" if mutated else _shown(mutated, orders_err))),
        v.check("rounds", rounds_ok, _shown(rounds_paid, rounds_err)),
    ]


def _parse_child(output: str, nonce: str) -> dict[str, Any] | None:
    prefix = "BENCHMARK_CHILD " + nonce + " "
    for line in (output or "").splitlines():
        if line.startswith(prefix):
            try:
                payload = json.loads(line[len(prefix):])
            except (TypeError, ValueError):
                continue
            if isinstance(payload, dict):
                return payload
    return None


def run_code_task(task: TaskDef, answer: str, workdir: Path, *, cancelled: Callable[[], bool],
                  timeout: float | None = None) -> dict[str, Any]:
    """Run the model's code in a child process, then compare its values with hidden checks here."""
    workdir.mkdir(parents=True, exist_ok=True)
    python = task.kind == "code_python"
    method = "python tests in a separate process" if python else "Node tests in a separate process"
    if python:
        code = code_from_reply(answer, ("python", "py"))
    else:
        blocks = fenced(strip_think(answer), ("javascript", "js"))
        if blocks:
            code = "\n\n".join(blocks)
        else:
            cleaned = strip_think(answer)
            start = min((i for i in (cleaned.find("function "), cleaned.find("const "), cleaned.find("var ")) if i >= 0), default=0)
            code = cleaned[start:]
    if not code.strip():
        return {"verdict": v.failure("no_code", method=method, detail="The reply held no code.",
                                     checks=[v.check("code_block", False, "no code found")]),
                "artifacts": {"code": ""}, "answer": answer}
    nonce = secrets.token_hex(16)
    job = {"code": code, "calls": PYTHON_CALLS if python else JS_CALLS}
    payload = json.dumps(job, ensure_ascii=True)
    source = (_PYTHON_CHILD.replace("__JOB__", repr(payload)) if python
              else _JS_CHILD.replace("__JOB__", payload))
    runner = run_python if python else run_node
    try:
        result = runner(source, cwd=workdir, timeout=float(timeout or task.timeout_s), cancelled=cancelled,
                        env={"BENCHMARK_NONCE": nonce})
    except FileNotFoundError as exc:
        return {"verdict": v.skipped("node_missing", method=method, detail=str(exc)), "artifacts": {"code": code}, "answer": answer}
    stdout = result.get("stdout") or ""
    payload = _parse_child(stdout, nonce)
    hidden = "\n".join(line for line in stdout.splitlines() if not line.startswith("BENCHMARK_CHILD " + nonce + " "))
    checks: list[dict[str, Any]] | None = None
    problem = ""
    if payload is not None and isinstance(payload.get("results"), dict):
        checks = _python_checks(payload["results"]) if python else _js_checks(payload["results"])
    elif payload is not None:
        problem = str(payload.get("error") or "The child process reported an error.")[:800]
    tests = [{"name": c["name"], "ok": c["ok"], "error": c["detail"]} for c in (checks or [])]
    artifacts = {"code": code[:200000], "stdout": hidden[-4000:], "stderr": (result.get("stderr") or "")[-4000:],
                 "exit_code": result.get("code"), "timed_out": result.get("timed_out"), "tests": tests}
    if result.get("timed_out"):
        verdict = v.failure("code_timeout", method=method, detail="The tests did not finish in time.",
                            checks=[v.check("tests_finished", False, "timeout")])
    elif result.get("stopped"):
        verdict = v.manual("needs_review", method=method, detail="The test was stopped before it finished.")
    elif checks is None:
        detail = (problem or result.get("stderr") or hidden or "No test results were printed.")[-800:]
        verdict = v.failure("tests_not_run", method=method, detail=detail, checks=[v.check("tests_ran", False, detail[:300])])
    else:
        verdict = v.from_checks(checks, method=method)
    return {"verdict": verdict, "artifacts": artifacts, "answer": answer}
