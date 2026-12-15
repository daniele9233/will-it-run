"""The Benchmark suite over HTTP and through its runner on a fake runtime: a full short session,
the report, the person's vote, pause/stop when idle, the settings and the files of a session."""

from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from agentfit.api.server import create_app
from agentfit.app import AppServices
from agentfit.benchmark.browser_env import BrowserEnv
from agentfit.benchmark.runner import BenchmarkService, RunRequest
from agentfit.benchmark.store import BenchmarkStore
from agentfit.config import Settings
from agentfit.db import Database
from agentfit.events import EventBus
from agentfit.lmstudio.models import InstalledModel, LMStudioInstall, LoadedInstance, LoadResult
from agentfit.qwen4_fast import KEY as QWEN4_FAST_KEY
from agentfit.runtime import ModelRuntime
from agentfit.workflows.runner import RunManager
from conftest import load_profile
from test_benchmark_suite import PYTHON_SOLUTION

CODE_PROMPT = "summarize_log"


class BenchRuntime(ModelRuntime):
    name = "benchmark-fake"
    modalities = frozenset({"text", "vision"})
    supports_streaming = True

    def __init__(self) -> None:
        self.models: list[InstalledModel] = [
            InstalledModel(model_key="good", display_name="Good model", vision=True, tool_use=True, params_string="7B",
                           quant="Q4_K_M", size_bytes=4_000_000_000, max_context_length=32768)
        ]
        self.loaded: dict[str, str] = {}
        self.contexts: dict[str, int | None] = {}
        self.calls: list[dict[str, Any]] = []
        self.load_log: list[str] = []

    def is_available(self) -> bool:
        return True

    def ensure_server(self) -> bool:
        return True

    def status(self, deep: bool = False) -> LMStudioInstall:
        return LMStudioInstall(installed=True, server_running=True, api_reachable=True, server_port=1234, cli_version="0.4.0")

    def list_installed(self) -> list[InstalledModel]:
        return self.models

    def list_loaded(self) -> list[LoadedInstance]:
        return [LoadedInstance(instance_id=i, model_key=k, context_length=self.contexts.get(k)) for k, i in self.loaded.items()]

    def load(self, model_key: str, *, context_length: int | None = None, gpu: str | None = None, ttl_seconds: int | None = None) -> LoadResult:
        self.load_log.append(model_key)
        self.loaded[model_key] = model_key
        self.contexts[model_key] = context_length
        return LoadResult(instance_id=model_key, model_key=model_key, load_time_seconds=0.01,
                          load_config={"context_length": context_length} if context_length else None)

    def unload(self, instance_id: str) -> None:
        self.loaded = {k: v for k, v in self.loaded.items() if v != instance_id}

    def measure(self, model: str, prompt: str, *, max_output_tokens: int = 256) -> Any:
        raise NotImplementedError

    def estimate(self, model_key: str, context_length: int | None = None) -> None:
        return None

    def complete(self, model: str, messages: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
        self.calls.append({"model": model, "messages": messages, "kwargs": kwargs})
        text = "```python\n" + PYTHON_SOLUTION + "\n```" if any(CODE_PROMPT in str(m.get("content") or "") for m in messages) else "I am done."
        on_delta = kwargs.get("on_delta")
        if on_delta is not None:
            on_delta("content", text[:64])
            on_delta("content", text[64:])
        return {"choices": [{"message": {"role": "assistant", "content": text}}],
                "usage": {"prompt_tokens": 40, "completion_tokens": 30}, "model": model}


class PausingRuntime(BenchRuntime):
    """The first model call waits until the test releases it, so Pause/Stop hit it mid-turn."""

    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()
        self._blocked = False

    def complete(self, model: str, messages: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
        if not self._blocked:
            self._blocked = True
            self.started.set()
            self.release.wait(10)
        return super().complete(model, messages, **kwargs)


class FakeInstall:
    def __init__(self, install_dir: Path) -> None:
        self.install_dir = install_dir

    def installed_version(self) -> str:
        return "1.58.2"

    def node(self) -> dict[str, Any]:
        return {"path": "node.exe", "version": "v24.0.0", "ok": True}

    def node_command(self) -> str:
        return "node.exe"

    def status(self) -> dict[str, Any]:
        return {"installed": True, "version": "1.58.2", "job": None}


@pytest.fixture
def bench(monkeypatch, tmp_path):
    monkeypatch.setattr("agentfit.app.nvidia_vram_probe", lambda: None)
    monkeypatch.setattr("agentfit.app.model_spill_mib", lambda: None)
    monkeypatch.delenv("AGENTFIT_TOKEN", raising=False)
    db = Database(":memory:")
    services = AppServices(db=db, settings=Settings(), event_bus=EventBus())
    services._profile = load_profile("rtx4080super_16gb_32gb")
    runtime = BenchRuntime()
    services._runtime = runtime  # type: ignore[assignment]
    services._runs = RunManager(db, runtime, bus=services.bus, vram_budget_gb=lambda: 14.2, checkpoint_path=":memory:")
    browser_env = BrowserEnv(host_factory=None, install=FakeInstall(tmp_path / "browser"), find_browser=lambda: None)
    services._benchmark_suite = BenchmarkService(
        BenchmarkStore(db), lambda: services.models_runtime, services.bus, installed=services.chat_models,
        gateway=services._arena_gateway, environment=services._arena_environment, browser_env=browser_env,
        workdir=tmp_path / "bench", other_busy=lambda: None, find_blender=lambda: None,
    )
    client = TestClient(create_app(services))
    client.services = services  # type: ignore[attr-defined]
    client.runtime = runtime  # type: ignore[attr-defined]
    client.workdir = tmp_path / "bench"  # type: ignore[attr-defined]
    return client


def finish(client: TestClient, session_id: str, timeout: float = 30.0) -> dict[str, Any]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        report = client.get(f"/api/benchmark/sessions/{session_id}").json()
        if report["session"]["status"] in ("done", "failed", "stopped", "paused"):
            return report
        time.sleep(0.05)
    raise AssertionError("the session did not finish")


def test_the_overview_lists_the_suite_and_what_is_missing(bench):
    data = bench.get("/api/benchmark/overview").json()
    assert data["suite"]["id"] == "willitrun-benchmark" and data["areas"] == ["blender", "agent", "vision", "design"]
    assert len(data["tasks"]) == 20
    assert data["tools"]["blender"]["path"] is None and data["tools"]["browser"]["ready"] is False
    assert data["settings"]["blender_ok"] is False
    assert data["defaults"]["context"] == 32768 and data["busy"] is None


def test_blender_settings_refuse_a_path_that_is_not_an_executable(bench):
    bad = bench.put("/api/benchmark/settings", json={"blender_path": str(Path("C:/does-not-exist/blender.exe"))})
    assert bad.status_code == 400 and bad.json()["code"] == "bad_blender_path"
    empty = bench.put("/api/benchmark/settings", json={"blender_path": ""})
    assert empty.status_code == 200 and empty.json()["blender_path"] == ""


def test_unknown_tasks_are_refused_before_anything_starts(bench):
    reply = bench.post("/api/benchmark/sessions", json={"models": ["good"], "tasks": ["astrology"]})
    assert reply.status_code == 400 and "astrology" in reply.json()["detail"]
    empty = bench.post("/api/benchmark/sessions", json={"models": ["good"], "tasks": []})
    assert empty.status_code == 400


def test_a_session_runs_a_task_keeps_its_result_and_takes_a_vote(bench):
    reply = bench.post("/api/benchmark/sessions", json={"models": ["good"], "tasks": ["code_python_parser"], "title": "Short"})
    assert reply.status_code == 200, reply.text
    session_id = reply.json()["id"]
    report = finish(bench, session_id)
    assert report["session"]["status"] == "done" and report["session"]["done"] == 1
    assert report["session"]["title"] == "Short"
    result = report["results"]["good"]["code_python_parser"]
    assert result["status"] == "passed" and result["auto_score"] == 1.0
    assert report["ranking"][0]["model"] == "good" and report["ranking"][0]["overall"] == 1.0
    assert report["tasks"][0]["key"] == "code_python_parser"
    # Automatic result plus a 3-star vote: (1 + 3/5) / 2 = 0.8.
    voted = bench.patch(f"/api/benchmark/sessions/{session_id}/vote",
                        json={"model": "good", "task": "code_python_parser", "vote": 3, "note": "fine"})
    assert voted.status_code == 200
    report = voted.json()["report"]
    assert report["results"]["good"]["code_python_parser"]["effective"] == 0.8
    assert report["ranking"][0]["overall"] == 0.8 and report["ranking"][0]["visual"] == 0.6
    no_vote = bench.patch(f"/api/benchmark/sessions/{session_id}/vote",
                          json={"model": "good", "task": "code_python_parser", "vote": None})
    assert no_vote.json()["report"]["ranking"][0]["overall"] == 1.0
    assert bench.patch(f"/api/benchmark/sessions/{session_id}/vote",
                       json={"model": "good", "task": "code_python_parser", "vote": 9}).status_code == 400
    listing = bench.get("/api/benchmark/sessions").json()["sessions"]
    assert listing[0]["id"] == session_id and listing[0]["done"] == 1 and listing[0]["models"][0]["key"] == "good"
    renamed = bench.patch(f"/api/benchmark/sessions/{session_id}", json={"title": "Renamed", "note": "checked"})
    assert renamed.status_code == 200
    report = bench.get(f"/api/benchmark/sessions/{session_id}").json()
    assert report["session"]["title"] == "Renamed" and report["session"]["note"] == "checked"
    # Pause/stop on a finished session do nothing; a resume says there is nothing left.
    assert bench.post(f"/api/benchmark/sessions/{session_id}/pause").json()["pausing"] is False
    assert bench.post(f"/api/benchmark/sessions/{session_id}/stop").json()["stopping"] is False
    assert bench.post(f"/api/benchmark/sessions/{session_id}/resume").status_code == 409


def test_the_files_of_a_session_are_served_only_from_its_folder(bench):
    reply = bench.post("/api/benchmark/sessions", json={"models": ["good"], "tasks": ["code_python_parser"]})
    session_id = reply.json()["id"]
    finish(bench, session_id)
    folder = bench.workdir / session_id  # type: ignore[attr-defined]
    (folder / "note.txt").write_text("hello", encoding="utf-8")
    assert bench.get(f"/api/benchmark/sessions/{session_id}/files/note.txt").text == "hello"
    assert bench.get(f"/api/benchmark/sessions/{session_id}/files/missing.txt").status_code == 404
    assert bench.get(f"/api/benchmark/sessions/{session_id}/files/..%2F..%2Fsecret.txt").status_code == 404
    assert bench.delete(f"/api/benchmark/sessions/{session_id}").status_code == 200
    assert bench.get(f"/api/benchmark/sessions/{session_id}").status_code == 404
    assert not folder.exists()
    # A session id is an id, not a path: an encoded drive or parent folder must not resolve.
    assert bench.get("/api/benchmark/sessions/C%3A%5CWindows/files/win.ini").status_code == 404
    assert bench.get("/api/benchmark/sessions/..%5C..%5CWindows/files/win.ini").status_code == 404


def test_pause_and_resume_keep_progress_and_clear_stale_attempt_files(bench):
    runtime = PausingRuntime()
    bench.services._runtime = runtime  # type: ignore[attr-defined]
    reply = bench.post("/api/benchmark/sessions", json={"models": ["good"], "tasks": ["code_python_parser"]})
    assert reply.status_code == 200, reply.text
    session_id = reply.json()["id"]
    assert runtime.started.wait(10)
    assert bench.post(f"/api/benchmark/sessions/{session_id}/pause").json()["pausing"] is True
    runtime.release.set()
    report = finish(bench, session_id)
    assert report["session"]["status"] == "paused" and report["session"]["done"] == 0
    assert report["models"][0]["status"] == "paused"
    digest = hashlib.sha1(b"good").hexdigest()[:8]
    workdir = bench.workdir / session_id / "models" / f"good-{digest}" / "code_python_parser"  # type: ignore[attr-defined]
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "stale.txt").write_text("from the interrupted attempt", encoding="utf-8")
    resumed = bench.post(f"/api/benchmark/sessions/{session_id}/resume", json={"confirm_unload": True})
    assert resumed.status_code == 200, resumed.text
    report = finish(bench, session_id)
    assert report["session"]["status"] == "done" and report["session"]["done"] == 1
    assert report["results"]["good"]["code_python_parser"]["status"] == "passed"
    assert not (workdir / "stale.txt").exists()


def test_stop_mid_turn_marks_the_session_stopped(bench):
    runtime = PausingRuntime()
    bench.services._runtime = runtime  # type: ignore[attr-defined]
    reply = bench.post("/api/benchmark/sessions", json={"models": ["good"], "tasks": ["code_python_parser"]})
    session_id = reply.json()["id"]
    assert runtime.started.wait(10)
    assert bench.post(f"/api/benchmark/sessions/{session_id}/stop").json()["stopping"] is True
    runtime.release.set()
    report = finish(bench, session_id)
    assert report["session"]["status"] == "stopped" and report["session"]["done"] == 0
    assert report["models"][0]["status"] == "stopped"
    assert bench.post(f"/api/benchmark/sessions/{session_id}/resume", json={"confirm_unload": True}).status_code == 200
    report = finish(bench, session_id)
    assert report["session"]["status"] == "done" and report["session"]["done"] == 1


def test_a_benchmark_refuses_to_start_while_another_run_is_working(bench):
    service = bench.services._benchmark_suite  # type: ignore[attr-defined]
    service._other_busy = lambda: "workflow_run_1"
    reply = bench.post("/api/benchmark/sessions", json={"models": ["good"], "tasks": ["code_python_parser"]})
    assert reply.status_code == 409 and reply.json()["code"] == "busy"
    assert reply.json()["run"] == "workflow_run_1"


def test_skipped_tests_are_not_scored_and_cannot_be_voted(bench):
    runtime = bench.runtime  # type: ignore[attr-defined]
    runtime.models = [runtime.models[0].model_copy(update={"vision": False, "tool_use": False})]
    reply = bench.post("/api/benchmark/sessions",
                       json={"models": ["good"], "tasks": ["vision_count_relations", "agent_files_dns"]})
    assert reply.status_code == 200, reply.text
    session_id = reply.json()["id"]
    report = finish(bench, session_id)
    assert report["session"]["status"] == "done" and report["session"]["done"] == 2
    assert report["results"]["good"]["vision_count_relations"]["status"] == "skipped"
    assert report["results"]["good"]["agent_files_dns"]["status"] == "skipped"
    assert report["ranking"][0]["overall"] is None
    vote = bench.patch(f"/api/benchmark/sessions/{session_id}/vote",
                       json={"model": "good", "task": "vision_count_relations", "vote": 5})
    assert vote.status_code == 400
    # Even a vote written by an older version never turns a skipped task into a score.
    bench.services._benchmark_suite.store.set_vote(session_id, "good", "vision_count_relations", 5)  # type: ignore[attr-defined]
    report = bench.get(f"/api/benchmark/sessions/{session_id}").json()
    assert report["results"]["good"]["vision_count_relations"]["effective"] is None
    assert report["ranking"][0]["overall"] is None


def test_the_context_is_capped_to_the_smallest_selected_model(bench):
    runtime = bench.runtime  # type: ignore[attr-defined]
    runtime.models = [runtime.models[0].model_copy(update={"max_context_length": 8192})]
    service = bench.services._benchmark_suite  # type: ignore[attr-defined]
    plan = service._plan(RunRequest(models=["good"], tasks=["code_python_parser"], context=32768))
    assert plan["context"] == 8192


def test_a_native_only_session_does_not_need_lm_studio(bench, monkeypatch):
    runtime = bench.runtime  # type: ignore[attr-defined]
    monkeypatch.setattr(runtime, "is_available", lambda: False)
    service = bench.services._benchmark_suite  # type: ignore[attr-defined]
    assert service._loaded_to_unload([QWEN4_FAST_KEY], False) == []
