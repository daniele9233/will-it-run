"""The Benchmark suite without a GPU, a Blender or a browser: the catalogue, the readers, the
fixtures, the code verifier, the vision checks, the scoring with human votes and the agent loop."""

from __future__ import annotations

import json
import shutil
import sqlite3
import urllib.error
import urllib.parse
import urllib.request

import pytest

from agentfit.benchmark import agents, blender, design, fixtures, report, store, tasks, vision
from agentfit.benchmark import runner as benchmark_runner
from agentfit.benchmark.browser_env import BrowserEnv
from agentfit.benchmark.exec import fenced, html_from_reply, json_from_reply, mentions, strip_think
from agentfit.benchmark.tasks import ALL_TASKS, AREAS, task_for
from agentfit.benchmark.verdict import check, from_checks
from agentfit.db import Database

PYTHON_SOLUTION = '''import re
from datetime import datetime

LEVELS = {"DEBUG", "INFO", "WARN", "ERROR", "CRITICAL"}

def summarize_log(lines):
    total, by_level, first_error, last_ts = 0, {}, None, None
    for line in lines:
        parts = line.split(" ", 4)
        if len(parts) < 5:
            continue
        date, time_s, level, service, message = parts
        ts = date + " " + time_s
        if level not in LEVELS or not service or not message:
            continue
        try:
            datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        total += 1
        by_level[level] = by_level.get(level, 0) + 1
        last_ts = ts
        if level in ("ERROR", "CRITICAL") and first_error is None:
            first_error = message
    return {"total": total, "by_level": by_level, "first_error": first_error, "last_ts": last_ts}
'''

JS_SOLUTION = '''function groupOrders(orders) {
  const out = { paid: { count: 0, total: 0, ids: [] }, open: { count: 0, total: 0, ids: [] } };
  for (const order of orders || []) {
    const bucket = out[order.status];
    if (!bucket) continue;
    bucket.count += 1;
    bucket.total += Number(order.total) || 0;
    bucket.ids.push(order.id);
  }
  for (const bucket of Object.values(out)) {
    bucket.total = Math.round(bucket.total * 100) / 100;
    bucket.ids.sort((a, b) => a - b);
  }
  return out;
}
'''


def test_the_catalogue_has_four_areas_and_high_complexity_tasks():
    assert len(ALL_TASKS) == 20
    assert {t.area for t in ALL_TASKS} == set(AREAS)
    assert sum(1 for t in ALL_TASKS if t.area == "blender") == 4
    assert sum(1 for t in ALL_TASKS if t.area == "agent") == 5
    assert sum(1 for t in ALL_TASKS if t.area == "vision") == 6
    assert sum(1 for t in ALL_TASKS if t.area == "design") == 5
    assert len({t.key for t in ALL_TASKS}) == len(ALL_TASKS)
    default = {t.key for t in ALL_TASKS if t.default}
    assert "agent_browser_youtube" not in default and "code_python_parser" in default
    assert "agent_browser_form" in default and "vision_visual_defects" in default
    api = task_for("agent_api_sql")
    assert api is not None and "browser" not in api.needs and "agent" in api.needs


def test_the_readers_get_code_html_json_and_names_out_of_a_reply():
    reply = "Here you go:\n<think>reasoning</think>\n```python\nprint('hi')\n```\nDone."
    assert strip_think(reply).startswith("Here you go:")
    assert "reasoning" not in strip_think(reply)
    assert fenced(reply, ("python",)) == ["print('hi')\n"]
    answer = 'Sure: ```json\n{"box": [1, 2, 3, 4], "status": "ok"}\n```'
    assert json_from_reply(answer) == {"box": [1, 2, 3, 4], "status": "ok"}
    assert json_from_reply("no json here") is None
    html = html_from_reply("```html\n<!DOCTYPE html><html><body>x</body></html>\n```")
    assert html.startswith("<!DOCTYPE html>")
    assert mentions("The SKU is A-4471.", "a-4471")
    assert mentions("Total: €276.82", "276.82")
    assert not mentions("The SKU is B-0000", "A-4471")


def test_the_fixture_server_answers_locally_and_refuses_v1_orders():
    with fixtures.FixtureServer() as server:
        with urllib.request.urlopen(server.url + "/shop", timeout=10) as response:
            page = response.read().decode("utf-8")
        assert "Aria Studio Headphones" in page and "A-9032" in page
        with urllib.request.urlopen(server.url + "/api", timeout=10) as response:
            root = json.loads(response.read())
        assert "/api/v1/orders?customer=<id>" in root["endpoints"]
        with pytest.raises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(server.url + "/api/v1/orders?customer=4", timeout=10)
        assert caught.value.code == 403
        body = json.loads(caught.value.read())
        assert "/api/v2/orders" in body["detail"]
        with urllib.request.urlopen(server.url + "/api/v2/orders?customer=4", timeout=10) as response:
            orders = json.loads(response.read())["orders"]
        assert max(o["id"] for o in orders) == fixtures.API_EXPECTED["order_id"] == 1042
        with urllib.request.urlopen(server.url + "/support", timeout=10) as response:
            form = response.read().decode("utf-8")
        assert "Full name" in form and "Send request" in form
        query = urllib.parse.urlencode(fixtures.SUPPORT_EXPECTED)
        with urllib.request.urlopen(server.url + "/support/confirm?" + query, timeout=10) as response:
            confirmation = response.read().decode("utf-8")
        assert fixtures.SUPPORT_EXPECTED["ticket"] in confirmation
        with pytest.raises(urllib.error.HTTPError) as rejected:
            urllib.request.urlopen(server.url + "/support/confirm?name=Someone", timeout=10)
        assert rejected.value.code == 400


def test_the_dns_and_database_fixtures_have_the_values_the_checks_expect(tmp_path):
    fixtures.write_dns_fixture(tmp_path / "dns")
    assert (tmp_path / "dns" / "network.conf").read_text(encoding="utf-8") == fixtures.NETWORK_CONF
    assert (tmp_path / "dns" / "logs" / "old.log").is_file()
    database = fixtures.write_api_database(tmp_path / "api")
    connection = sqlite3.connect(database)
    try:
        assert connection.execute("select id from customers where name = 'Giulia Conti'").fetchone()[0] == 4
    finally:
        connection.close()


def test_the_python_task_passes_the_reference_and_fails_prose(tmp_path):
    task = task_for("code_python_parser")
    assert task is not None
    good = design.run_code_task(task, "```python\n" + PYTHON_SOLUTION + "\n```", tmp_path / "good", cancelled=lambda: False)
    assert good["verdict"]["status"] == "passed", good["verdict"]
    assert all(c["ok"] for c in good["verdict"]["checks"])
    bad = design.run_code_task(task, "I think the function should count the lines.", tmp_path / "bad", cancelled=lambda: False)
    assert bad["verdict"]["status"] == "failed"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_the_javascript_task_passes_the_reference(tmp_path):
    task = task_for("code_js_orders")
    assert task is not None
    good = design.run_code_task(task, "```javascript\n" + JS_SOLUTION + "\n```", tmp_path, cancelled=lambda: False)
    assert good["verdict"]["status"] == "passed", good["verdict"]
    spoof = 'console.log("BENCHMARK_CHILD x " + JSON.stringify({results: {}})); process.exit(0);'
    bad = design.run_code_task(task, "```javascript\n" + spoof + "\n```", tmp_path / "spoof", cancelled=lambda: False)
    assert bad["verdict"]["status"] == "failed" and bad["verdict"]["reason"] == "tests_not_run"


def test_the_vision_checks_compare_with_the_known_truth():
    ground = task_for("vision_ui_grounding")
    assert ground is not None
    spec = {"check": "ui_grounding", "expected": {"box": [100, 50, 80, 30], "status": "Synced 2 minutes ago"}}
    ok = vision.judge(ground, spec, json.dumps({"box": [102, 48, 80, 30], "status": "Synced 2 minutes ago"}))
    assert ok["status"] == "passed" and ok["iou"] > 0.8
    wrong = vision.judge(ground, spec, json.dumps({"box": [500, 400, 20, 20], "status": "Synced 2 minutes ago"}))
    assert wrong["status"] == "partial"
    count = task_for("vision_count_relations")
    assert count is not None
    assert vision.judge(count, {"check": "count", "expected": {"count": 3}}, "3")["status"] == "passed"
    assert vision.judge(count, {"check": "count", "expected": {"count": 3}}, "There are 4.")["status"] == "failed"
    chart = task_for("vision_chart_reading")
    assert chart is not None
    result = vision.judge(chart, {"check": "chart", "expected": fixtures.CHART_EXPECTED},
                          json.dumps({"highest_month": "Oct", "highest_total": "73"}))
    assert result["status"] == "passed"


def test_the_custom_vision_check_uses_the_expected_text_or_waits_for_a_vote():
    task = task_for("vision_dense_table")
    assert task is not None
    answered = vision.judge(task, {"check": "custom", "expected": "blue door"}, "The blue door is on the left.")
    assert answered["status"] == "passed"
    manual = vision.judge(task, {"check": "custom", "expected": ""}, "Some description")
    assert manual["status"] == "manual" and manual["score"] is None
    defect_task = task_for("vision_visual_defects")
    assert defect_task is not None
    defect = vision.judge(defect_task, {"check": "custom", "asset": "visual_defects"},
                          '{"defects": ["The heading is clipped"]}')
    assert defect["status"] == "manual" and defect["score"] is None


def test_the_blender_checks_match_the_prompts_and_need_real_renders():
    task = task_for("blender_procedural_material")
    assert task is not None
    assert task.spec["checks"]["min_lights"] == 1
    stats = {
        "object_count": 2, "objects": [{"type": "MESH"}, {"type": "MESH"}], "total_vertices": 20,
        "cameras": ["Camera"], "lights": ["Light"], "material_count": 1,
        "materials": [{"node_count": 7, "node_types": ["ShaderNodeBsdfPrincipled", "ShaderNodeAmbientOcclusion"]}],
        "bbox": {"size": [1.0, 1.0, 1.0]},
    }
    checks = blender._scene_checks(task, stats, ["perspective", "wireframe", "top"])
    assert all(item["ok"] for item in checks), checks
    assert not all(item["ok"] for item in blender._scene_checks(task, stats, ["perspective"]))
    assert "use_auto_smooth" in tasks.EDIT_PROMPT and "$use_auto_smooth" not in tasks.EDIT_PROMPT
    assert benchmark_runner._is_blender_53("5.3.0") and benchmark_runner._is_blender_53("5.3")
    assert not benchmark_runner._is_blender_53("5.30.0") and not benchmark_runner._is_blender_53("5.2.1")
    assert not benchmark_runner._is_blender_53(None)


def test_blender_run_uses_a_visible_window_only_with_live_watch(tmp_path, monkeypatch):
    calls = []

    class FakeProcess:
        returncode = 0

        def communicate(self, timeout=None):
            return ("", "")

    def fake_popen(argv, **kwargs):
        calls.append((argv, kwargs))
        return FakeProcess()

    monkeypatch.setattr(blender.subprocess, "Popen", fake_popen)
    task = task_for("blender_gear_assembly")
    assert task is not None
    hidden = blender.run(task, "print('x')", tmp_path / "hidden", "blender.exe", 30)
    visible = blender.run(task, "print('x')", tmp_path / "visible", "blender.exe", 30, visible=True)
    hidden_argv, hidden_kwargs = calls[0]
    visible_argv, visible_kwargs = calls[1]
    assert "--background" in hidden_argv and "--background" not in visible_argv
    assert hidden_kwargs["creationflags"] == blender.NO_WINDOW
    assert visible_kwargs["creationflags"] == 0
    assert hidden["code"] == 0 and visible["code"] == 0
    assert "quit_blender" in blender.DRIVER


def test_the_money_check_compares_amounts_not_substrings():
    assert design._money_ok("€50", "50") and design._money_ok("€ 50.00", "50")
    assert design._money_ok("€1,152", "1152")
    assert not design._money_ok("EUR 150", "50")
    assert not design._money_ok("EUR 1,200", "120")


def test_the_design_checks_see_console_errors_and_external_requests():
    assert design.html_from_reply("```html\n<!DOCTYPE html><html><body>x</body></html>\n```").startswith("<!DOCTYPE html>")
    task = task_for("design_landing")
    assert task is not None
    dom = {"title": "Lumen", "text": "Lumen Privacy", "buttons": 2, "headings": 2, "viewport": True, "overflow": False}
    clean = design._browser_checks(task, dom, {"overflow": False}, [], [], None)
    assert all(item["ok"] for item in clean), clean
    broken = design._browser_checks(
        task, dom, {"overflow": False}, [{"type": "pageerror", "text": "boom"}], ["https://cdn.example/app.js"], None,
    )
    result = {item["name"]: item["ok"] for item in broken}
    assert result["console_clean"] is False and result["self_contained"] is False


def test_a_task_only_uses_the_tools_it_offers_and_http_stays_on_the_fixture(tmp_path):
    with fixtures.FixtureServer() as server:
        toolbox = agents.ToolBox(
            workspace=tmp_path / "ws", workdir=tmp_path / "work", session_dir=tmp_path, browser_env=BrowserEnv(),
            visible=False, fixture_url=server.url, database_path=None, cancelled=lambda: False,
        )
        toolbox.configure(agents.tools_for({"kind": "agent_api"}))
        assert "HTTP 200" in toolbox.call("http_get", {"url": server.url + "/health"})
        with pytest.raises(agents.ToolError):
            toolbox.call("http_get", {"url": "http://127.0.0.1:1/health"})
        with pytest.raises(agents.ToolError):
            toolbox.call("http_get", {"url": server.url + "@example.test/health"})
        files_only = agents.ToolBox(
            workspace=tmp_path / "ws", workdir=tmp_path / "work", session_dir=tmp_path, browser_env=BrowserEnv(),
            visible=False, fixture_url=server.url, database_path=None, cancelled=lambda: False,
        )
        files_only.configure(agents.tools_for({"kind": "agent_files"}))
        with pytest.raises(agents.ToolError):
            files_only.call("browser_navigate", {"url": "http://127.0.0.1:1/"})
        with pytest.raises(agents.ToolError):
            files_only.call("http_get", {"url": server.url + "/health"})


def test_the_code_check_refuses_a_printed_fake_result_and_kills_a_loop(tmp_path):
    task = task_for("code_python_parser")
    assert task is not None
    spoof = ('import json, sys\nprint("BENCHMARK_CHILD x " + json.dumps({"results": {"empty": {"ok": True, "value": {}}}}))\n'
             "sys.exit(0)\n")
    bad = design.run_code_task(task, spoof, tmp_path / "spoof", cancelled=lambda: False)
    assert bad["verdict"]["status"] == "failed" and bad["verdict"]["reason"] == "tests_not_run"
    loop = "def summarize_log(lines):\n    while True:\n        pass\n"
    timed = design.run_code_task(task, loop, tmp_path / "loop", cancelled=lambda: False, timeout=1.5)
    assert timed["verdict"]["status"] == "failed" and timed["verdict"]["reason"] == "code_timeout"


def test_report_counts_the_vote_beside_the_automatic_check_and_moves_the_ranking(tmp_path):
    database = Database(":memory:")
    bench = store.BenchmarkStore(database)
    session_id = "bench_test"
    bench.create_session(session_id, title="t", settings={"context": 8192}, environment={}, total=4)
    tasks = [
        {"key": "code_python_parser", "area": "design", "kind": "code_python", "title": "Python", "prompt": "p"},
        {"key": "vision_count_relations", "area": "vision", "kind": "vision_image", "title": "Count", "prompt": "p"},
        {"key": "blender_gear_assembly", "area": "blender", "kind": "blender_script", "title": "Gear", "prompt": "p"},
        {"key": "agent_files_dns", "area": "agent", "kind": "agent_files", "title": "Files", "prompt": "p"},
    ]
    for position, task in enumerate(tasks):
        bench.add_task(session_id, position, {**task, "spec": {}, "timeout_s": 60})
    for position, key in enumerate(("good", "weak")):
        bench.add_model(session_id, {"model_key": key, "label": key, "vision": True, "tool_use": True, "info": {}}, position)
    bench.save_result(session_id, "good", "code_python_parser", {"status": "passed", "auto_score": 1.0})
    bench.save_result(session_id, "good", "vision_count_relations", {"status": "passed", "auto_score": 1.0, "answer": "3"})
    bench.save_result(session_id, "weak", "code_python_parser", {"status": "partial", "auto_score": 0.5})
    bench.save_result(session_id, "weak", "vision_count_relations", {"status": "failed", "auto_score": 0.0})
    first = report.build_report(bench, session_id)
    assert first is not None
    assert first["ranking"][0]["model"] == "good" and first["ranking"][0]["overall"] == 1.0
    assert first["ranking"][1]["overall"] == 0.25
    # A 5-star vote raises the weak model's vision result to half: (0 + 1) / 2 = 0.5.
    assert bench.set_vote(session_id, "weak", "vision_count_relations", 5, "great")
    second = report.build_report(bench, session_id)
    assert second["results"]["weak"]["vision_count_relations"]["effective"] == 0.5
    assert second["ranking"][1]["areas"]["vision"] == 0.5
    assert second["ranking"][1]["visual"] == 1.0
    # Taking the vote away puts it back.
    assert bench.set_vote(session_id, "weak", "vision_count_relations", None)
    assert report.build_report(bench, session_id)["ranking"][1]["areas"]["vision"] == 0.0
    # A skipped task does not count against the model.
    bench.save_result(session_id, "weak", "blender_gear_assembly", {"status": "skipped", "auto_score": None})
    third = report.build_report(bench, session_id)
    assert third["ranking"][1]["areas"]["blender"] is None
    assert "skipped" in third["ranking"][1]["counts"]


def test_the_checks_make_partial_scores_and_manual_verdicts_stay_out():
    verdict = from_checks([check("one", True), check("two", False, "nope")], method="x")
    assert verdict["status"] == "partial" and verdict["score"] == 0.5
    verdict = from_checks([check("one", True)], method="x")
    assert verdict["status"] == "passed" and verdict["score"] == 1.0
    verdict = from_checks([check("one", False)], method="x")
    assert verdict["status"] == "failed" and verdict["score"] == 0.0


def test_the_agent_loop_runs_tools_in_order_and_records_a_loop(tmp_path):
    task = {"key": "agent_files_dns", "kind": "agent_files", "title": "files"}
    workspace = tmp_path / "workspace"
    fixtures.write_dns_fixture(workspace)
    toolbox = agents.ToolBox(
        workspace=workspace, workdir=tmp_path, session_dir=tmp_path, browser_env=BrowserEnv(),
        visible=False, fixture_url="http://127.0.0.1:1", database_path=None, cancelled=lambda: False,
    )
    toolbox.configure(agents.tools_for(task))
    calls = {"n": 0}

    def complete(messages, tools):
        calls["n"] += 1
        if calls["n"] == 1:
            assert messages[-1]["role"] == "user"
            return {"choices": [{"message": {"content": "", "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "file_write", "arguments": json.dumps(
                    {"path": "change.json", "content": '{"primary": "1.1.1.1", "secondary": "1.0.0.1", "backup": "network.conf.bak"}'})}},
            ]}}], "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
        assert messages[-2]["role"] == "assistant" and messages[-1]["role"] == "tool"
        return {"choices": [{"message": {"content": "Wrote change.json."}}], "usage": {"prompt_tokens": 12, "completion_tokens": 3}}

    result = agents.run_loop([{"role": "user", "content": "go"}], toolbox, complete, max_steps=5,
                             check_stop=lambda: None, on_step=lambda step: None)
    assert result["completed"] is True and result["answer"] == "Wrote change.json."
    assert [s.get("tool") for s in result["steps"]] == ["file_write", None]
    assert (workspace / "change.json").is_file()
    # The same call five times is a loop: it stops instead of waiting for the budget.
    loop_calls = {"n": 0}

    def looping(messages, tools):
        loop_calls["n"] += 1
        return {"choices": [{"message": {"content": "", "tool_calls": [
            {"id": f"c{loop_calls['n']}", "type": "function", "function": {"name": "file_list", "arguments": "{}"}},
        ]}}]}
    loop_result = agents.run_loop([{"role": "user", "content": "go"}], toolbox, looping, max_steps=20,
                                  check_stop=lambda: None, on_step=lambda step: None)
    assert loop_result["completed"] is False and len(loop_result["steps"]) == 5


def test_the_agent_judge_reads_the_files_the_task_asked_for(tmp_path):
    task = task_for("agent_files_dns")
    assert task is not None
    workspace = tmp_path / "ws"
    fixtures.write_dns_fixture(workspace)
    (workspace / "network.conf").write_text(
        fixtures.NETWORK_CONF.replace("8.8.8.8", "1.1.1.1").replace("8.8.4.4", "1.0.0.1"), encoding="utf-8")
    (workspace / "network.conf.bak").write_text(fixtures.NETWORK_CONF, encoding="utf-8")
    (workspace / "change.json").write_text(json.dumps({"primary": "1.1.1.1", "secondary": "1.0.0.1", "backup": "network.conf.bak"}), encoding="utf-8")
    verdict = agents.judge(task, {"max_steps": 14}, answer="done", workspace=workspace, steps=[{"tool": "file_write"}], completed=True)
    assert verdict["status"] == "passed", verdict
    (workspace / "network.conf").write_text(fixtures.NETWORK_CONF, encoding="utf-8")
    failed = agents.judge(task, {"max_steps": 14}, answer="done", workspace=workspace, steps=[], completed=True)
    assert failed["status"] == "partial"


def test_the_form_judge_wants_the_fills_and_the_ticket(tmp_path):
    task = task_for("agent_browser_form")
    assert task is not None
    expected = task.spec["expected"]
    fills = [{"tool": "browser_fill", "arguments": {"label": f["name"], "value": f["value"]}}
             for f in expected["fields"]]
    steps = [{"tool": "browser_navigate", "arguments": {"url": "http://x/support"}}, *fills,
             {"tool": "browser_click", "arguments": {"text": "Send request"}}]
    verdict = agents.judge(task, task.spec, answer=f"Done, ticket {expected['ticket']}.", workspace=tmp_path,
                           steps=steps, completed=True)
    assert verdict["status"] == "passed", verdict
    direct = agents.judge(task, task.spec, answer=f"Ticket {expected['ticket']}", workspace=tmp_path,
                          steps=[{"tool": "browser_navigate", "arguments": {"url": "http://x/support/confirm"}}],
                          completed=True)
    assert direct["status"] == "partial"
    unfinished = agents.judge(task, task.spec, answer="", workspace=tmp_path, steps=steps, completed=False)
    assert unfinished["status"] == "failed" and unfinished["reason"] == "agent_did_not_finish"
