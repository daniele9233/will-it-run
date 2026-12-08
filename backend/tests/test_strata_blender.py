"""Offline regression tests for persistent Strata worker and Blender MCP tools."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
from tests.fakes import FakeRuntime

from agentfit import blender, blender_mcp, strata, strata_worker
from agentfit.lmstudio.models import InstalledModel
from agentfit.runtime import RuntimeUnavailable
from agentfit.workflows.dsl import ModelSlot
from agentfit.workflows.model_manager import ModelManager

_FAKE_WORKER_SCRIPT = r"""
import json, os, sys, time

mode = os.environ.get("FAKE_WORKER_MODE", "normal")
pid = os.getpid()
call_index = 0
print(json.dumps({"type": "ready"}), flush=True)

for raw in sys.stdin:
    line = raw.strip()
    if not line:
        continue
    msg = json.loads(line)
    cmd = msg.get("cmd")
    if cmd == "shutdown":
        sys.exit(0)
    if cmd == "cancel":
        continue
    if cmd != "generate":
        continue
    call_index += 1
    req_id = msg["id"]
    if mode == "crash_second" and call_index == 2:
        sys.exit(1)
    if mode == "slow_cancel" and call_index == 1:
        print(json.dumps({"type": "context", "id": req_id, "context_length": msg["context"], "prompt_tokens": 12}), flush=True)
        print(json.dumps({"type": "delta", "id": req_id, "delta": "part1"}), flush=True)
        # Wait for cancel line from parent.
        for follow in sys.stdin:
            follow_msg = json.loads(follow.strip())
            if follow_msg.get("cmd") == "cancel":
                print(json.dumps({"type": "cancelled", "id": req_id}), flush=True)
                break
        continue
    print(json.dumps({"type": "context", "id": req_id, "context_length": msg["context"], "prompt_tokens": 10}), flush=True)
    text = f"pid={pid} call={call_index} msg={msg['messages'][-1]['content']}"
    print(json.dumps({"type": "delta", "id": req_id, "delta": text}), flush=True)
    result = {
        "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }
    print(json.dumps({"type": "result", "id": req_id, "result": result}), flush=True)
"""


_FAKE_ENGINE_SCRIPT = r"""
import os, sys
from pathlib import Path

state = Path(os.environ["FAKE_ENGINE_STATE"])
count_file = state / "attempts.txt"
attempt = int(count_file.read_text(encoding="utf-8")) + 1 if count_file.exists() else 1
count_file.write_text(str(attempt), encoding="utf-8")
(state / f"args-{attempt}.txt").write_text(" ".join(sys.argv[1:]), encoding="utf-8")

ctx = int(sys.argv[sys.argv.index("--max-ctx") + 1])
if attempt == 1:
    sys.stderr.write("elastic experts: stage buffer: resource already mapped\n")
    sys.stderr.flush()
    sys.exit(1)

print(f"READY {ctx} stop", flush=True)
for raw in sys.stdin:
    line = raw.strip()
    if line == "QUIT":
        break
    if line == "STOP":
        continue
    if line.startswith("GEN "):
        print("T 1", flush=True)
        print("DONE 1 5 10.0 5.0 stop 0 0 0 0 0", flush=True)
"""


def _patch_fake_worker(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mode: str = "normal") -> list[int]:
    script = tmp_path / "fake_strata_worker.py"
    script.write_text(_FAKE_WORKER_SCRIPT, encoding="utf-8")
    fake_files = (
        Path(sys.executable),
        tmp_path / "engine.exe",
        tmp_path / "model.strata",
        tmp_path / "ple.gguf",
    )
    spawned: list[int] = []

    def fake_spawn(self: strata.StrataChat, files, default_vision):
        state = tmp_path / f"state-{len(spawned)}"
        state.mkdir(parents=True, exist_ok=True)
        log_path = state / "worker.log"
        log_handle = log_path.open("wb")
        env = dict(**{"FAKE_WORKER_MODE": mode}, **__import__("os").environ)
        proc = subprocess.Popen(
            [sys.executable, "-u", str(script)],
            cwd=state,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=log_handle,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
        )
        spawned.append(proc.pid)
        return strata._WorkerSession(proc, state, log_path, log_handle, (*files, default_vision), None)

    monkeypatch.setattr(strata.StrataChat, "_files", lambda self: fake_files)
    monkeypatch.setattr(strata, "_vision_file", lambda engine, root: None)
    monkeypatch.setattr(strata.StrataChat, "_spawn_worker", fake_spawn)
    return spawned


def test_strata_reuses_persistent_worker_across_consecutive_calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    spawned = _patch_fake_worker(monkeypatch, tmp_path, mode="normal")
    chat = strata.StrataChat()
    try:
        deltas: list[str] = []
        contexts: list[tuple[int, int]] = []
        r1 = chat.complete(
            [{"role": "user", "content": "one"}],
            on_delta=lambda _, d: deltas.append(d),
            on_context=lambda ctx, tok: contexts.append((ctx, tok)),
        )
        r2 = chat.complete([{"role": "user", "content": "two"}])
        r3 = chat.complete([{"role": "user", "content": "three"}])

        assert len(spawned) == 1
        assert chat.is_loaded()
        c1 = r1["choices"][0]["message"]["content"]
        c2 = r2["choices"][0]["message"]["content"]
        c3 = r3["choices"][0]["message"]["content"]
        pid1 = c1.split()[0]
        assert c1 == f"{pid1} call=1 msg=one"
        assert c2 == f"{pid1} call=2 msg=two"
        assert c3 == f"{pid1} call=3 msg=three"
        assert deltas and contexts == [(strata.CONTEXT, 10)]
    finally:
        chat.close()
    assert not chat.is_loaded()


def test_strata_cancel_stops_active_request_and_keeps_worker_reusable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    spawned = _patch_fake_worker(monkeypatch, tmp_path, mode="slow_cancel")
    chat = strata.StrataChat()
    cancelled = threading.Event()

    class _StopNow(Exception):
        pass

    def check() -> None:
        if cancelled.is_set():
            raise _StopNow("stopped")

    def on_delta(_: str, text: str) -> None:
        if text == "part1":
            cancelled.set()

    try:
        with pytest.raises(_StopNow):
            chat.complete([{"role": "user", "content": "first"}], on_delta=on_delta, check_cancelled=check)

        # The resident worker acknowledged cancel and stays alive for the next call.
        assert chat.is_loaded()
        followup = chat.complete([{"role": "user", "content": "after cancel"}])
        assert len(spawned) == 1
        assert "call=2 msg=after cancel" in followup["choices"][0]["message"]["content"]
    finally:
        chat.close()


def test_strata_recovers_transparently_after_worker_crash(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    spawned = _patch_fake_worker(monkeypatch, tmp_path, mode="crash_second")
    chat = strata.StrataChat()
    try:
        first = chat.complete([{"role": "user", "content": "alpha"}])
        second = chat.complete([{"role": "user", "content": "beta"}])
        assert len(spawned) == 2
        c1 = first["choices"][0]["message"]["content"]
        c2 = second["choices"][0]["message"]["content"]
        assert "call=1 msg=alpha" in c1
        assert "call=1 msg=beta" in c2
        assert c1.split()[0] != c2.split()[0]
    finally:
        chat.close()


def test_strata_close_and_restart_lifecycle(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    spawned = _patch_fake_worker(monkeypatch, tmp_path, mode="normal")
    chat = strata.StrataChat()
    try:
        before = chat.complete([{"role": "user", "content": "before"}])
        assert chat.is_loaded()
        chat.close()
        assert not chat.is_loaded()
        restarted = chat.complete([{"role": "user", "content": "after"}])
        assert len(spawned) == 2
        assert "call=1 msg=after" in restarted["choices"][0]["message"]["content"]
        assert before["choices"][0]["message"]["content"].split()[0] != restarted["choices"][0]["message"]["content"].split()[0]
    finally:
        chat.close()


def test_resident_engine_retries_stage_buffer_error_with_higher_ram_reserve(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    fake_engine = tmp_path / "fake_engine.py"
    fake_engine.write_text(_FAKE_ENGINE_SCRIPT, encoding="utf-8")
    state = tmp_path / "engine-state"
    state.mkdir()
    monkeypatch.setenv("FAKE_ENGINE_STATE", str(state))

    real_popen = subprocess.Popen

    def patched_popen(args: list[str], **kwargs: Any):
        # Redirect engine executable invocation to Python running fake_engine.py.
        return real_popen([sys.executable, "-u", str(fake_engine), *args[1:]], **kwargs)

    monkeypatch.setattr(strata_worker.subprocess, "Popen", patched_popen)
    monkeypatch.setattr(strata_worker.time, "sleep", lambda _: None)

    resident = strata_worker.ResidentEngine(
        state,
        tmp_path / "strata-q4-lite.exe",
        tmp_path / "model.strata",
        tmp_path / "ple.gguf",
        ram_mib=32_768,
    )
    try:
        cancel = threading.Event()
        assert resident.ensure_started(strata.CONTEXT, None, cancel_event=cancel)
        assert resident.is_alive()
        assert resident.can_stop is True
        attempt1_args = (state / "args-1.txt").read_text(encoding="utf-8")
        attempt2_args = (state / "args-2.txt").read_text(encoding="utf-8")
        assert "--kv int8" in attempt1_args
        assert "--ram-reserve-mib 6554" in attempt1_args
        assert "--ram-reserve-mib 13107" in attempt2_args
    finally:
        resident.stop()


def test_strata_worker_helpers_and_auto_context_reuse(capsys: pytest.CaptureFixture[str]):
    assert strata_worker.choose_context(strata.CONTEXT, 20_000, True, current=strata.CONTEXT) == strata.CONTEXT
    assert strata_worker.choose_context(strata.CONTEXT, 200_000, True, current=131_072) == 262_144
    assert strata_worker.is_retryable_startup_error("elastic experts: stage buffer: resource already mapped", 1)
    assert strata_worker.is_retryable_startup_error("q4lite tier: pinning 3700 MiB of RAM failed", 1)
    assert not strata_worker.is_retryable_startup_error("cannot open model file", 1)
    profiles = strata_worker.startup_memory_profiles(32_768)
    assert profiles == [["--ram-reserve-mib", "6554"], ["--ram-reserve-mib", "13107"], ["--ram-budget-mib", "128"]]
    # emit() must produce pure ASCII JSON so isolated python -I on Windows cp1252 never raises UnicodeEncodeError.
    sample = "più \u00d7 — \ufffd"
    strata_worker.emit(type="delta", delta=sample)
    out = capsys.readouterr().out.strip()
    assert out.isascii()
    assert json.loads(out)["delta"] == sample


def test_model_manager_unloads_strata_before_loading_lmstudio_model():
    runtime = FakeRuntime()
    runtime.installed = [InstalledModel(model_key="llama", display_name="Llama")]
    unloaded: list[bool] = []

    class _FakeStrata:
        def is_loaded(self) -> bool:
            return not unloaded

        def unload(self) -> None:
            unloaded.append(True)

    runtime.strata = _FakeStrata()  # type: ignore[attr-defined]
    slots = {"chat": ModelSlot(label="Chat", model_key="llama", context_length=8192)}
    manager = ModelManager(runtime, slots, lambda *_: None)
    lease = manager.acquire("chat")
    assert lease.model_key == "llama"
    assert unloaded == [True]


def test_blender_mcp_inspect_execute_modify_and_cancel_with_fake_blender(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    fake_app = tmp_path / "blender.exe"
    fake_app.write_bytes(b"fake")
    monkeypatch.setattr(blender_mcp, "find_executable", lambda: fake_app)
    monkeypatch.setattr(blender_mcp, "executable_version", lambda exe: "5.3.0")

    info = blender_mcp.status()
    assert info == {"available": True, "status": "ready", "path": str(fake_app), "version": "5.3.0"}

    # Fake Blender runner: parses --background <blend?> ... --python <job.py> and runs a mock bpy runtime.
    fake_runner = tmp_path / "fake_blender_runner.py"
    fake_runner.write_text(
        """
import json, sys, types
from pathlib import Path

argv = sys.argv[1:]
script = Path(argv[argv.index("--python") + 1])
blend_arg = next((a for a in argv if a.endswith(".blend")), None)
objects = json.loads(Path(blend_arg).read_text(encoding="utf-8")) if blend_arg and Path(blend_arg).is_file() else []

bpy = types.ModuleType("bpy")
class _Obj:
    def __init__(self, name, kind="MESH", loc=(0.0, 0.0, 0.0)):
        self.name = name
        self.type = kind
        self.location = list(loc)
        self.dimensions = [1.0, 1.0, 1.0]

scene = types.SimpleNamespace(
    name="Scene",
    objects=[_Obj(o["name"], o.get("type", "MESH"), o.get("location", [0, 0, 0])) for o in objects],
    camera=None,
    world=types.SimpleNamespace(name="World"),
    frame_start=1,
    frame_end=250,
    render=types.SimpleNamespace(engine="CYCLES", fps=24, fps_base=1.0),
)
bpy.context = types.SimpleNamespace(scene=scene)
bpy.app = types.SimpleNamespace(version_string="5.3.0")
bpy.data = types.SimpleNamespace(collections=[], materials=[])

def add_obj(name, loc=(0.0, 0.0, 0.0)):
    scene.objects.append(_Obj(name, "MESH", loc))

def save_as_mainfile(filepath, copy=True, relative_remap=False):
    Path(filepath).write_text(
        json.dumps([{"name": o.name, "type": o.type, "location": o.location} for o in scene.objects]),
        encoding="utf-8",
    )

bpy.ops = types.SimpleNamespace(
    wm=types.SimpleNamespace(save_as_mainfile=save_as_mainfile),
    test=types.SimpleNamespace(add_obj=add_obj),
)
sys.modules["bpy"] = bpy
exec(compile(script.read_text(encoding="utf-8"), str(script), "exec"), {"__name__": "__main__"})
""",
        encoding="utf-8",
    )

    real_popen = subprocess.Popen

    def fake_popen(cmd: list[str], **kwargs: Any):
        return real_popen([sys.executable, "-u", str(fake_runner), *cmd[1:]], **kwargs)

    monkeypatch.setattr(blender_mcp.subprocess, "Popen", fake_popen)

    workspace = tmp_path / "simulaTore"
    workspace.mkdir()

    # 1. Inspect empty scene
    initial = json.loads(blender_mcp.call(workspace, blender_mcp.SCENE_INFO, {}, lambda: False, 30.0))
    assert initial["scene_exists"] is False
    assert initial["object_count"] == 0
    assert initial["blender_version"] == "5.3.0"

    # 2. Execute creation code wrapped in Markdown fences -> saved atomically
    created = blender_mcp.call(
        workspace,
        blender_mcp.EXECUTE,
        {"code": "```python\nimport bpy\nbpy.ops.test.add_obj('Biplane', (0, 0, 5))\n```"},
        lambda: False,
        30.0,
    )
    assert "Saved Scene.blend" in created
    assert "Biplane" in created
    assert (workspace / blender_mcp.SCENE_NAME).is_file()

    # 3. Follow-up modification preserves Biplane and adds Runway
    modified = blender_mcp.call(
        workspace,
        blender_mcp.EXECUTE,
        {"code": "import bpy\nbpy.ops.test.add_obj('JamaicaRunway', (0, 50, 0))"},
        lambda: False,
        30.0,
    )
    assert "Biplane" in modified and "JamaicaRunway" in modified

    # 4. Inspect confirms both objects persisted in Scene.blend
    after = json.loads(blender_mcp.call(workspace, blender_mcp.SCENE_INFO, {}, lambda: False, 30.0))
    assert after["scene_exists"] is True
    assert after["object_count"] == 2
    assert {obj["name"] for obj in after["objects"]} == {"Biplane", "JamaicaRunway"}

    # 5. Syntax error returns clean BlenderError and does not corrupt Scene.blend
    with pytest.raises(blender_mcp.BlenderError, match="Syntax error"):
        blender_mcp.call(workspace, blender_mcp.EXECUTE, {"code": "def broken(:"}, lambda: False, 30.0)
    still_intact = json.loads(blender_mcp.call(workspace, blender_mcp.SCENE_INFO, {}, lambda: False, 30.0))
    assert still_intact["object_count"] == 2

    # 5b. Runtime error in a long script reports the exact failing line instead of dumping the whole script.
    long_code = "\n".join(f"x_{i} = {i}" for i in range(120)) + "\nmissing_blender_symbol.boom()\n"
    with pytest.raises(blender_mcp.BlenderError) as exc_info:
        blender_mcp.call(workspace, blender_mcp.EXECUTE, {"code": long_code}, lambda: False, 30.0)
    err_text = str(exc_info.value)
    assert "NameError" in err_text and "missing_blender_symbol" in err_text
    assert len(err_text) < 800

    # 6. Pre-cancelled call stops cleanly
    with pytest.raises(blender_mcp.BlenderError, match="stopped"):
        blender_mcp.call(workspace, blender_mcp.SCENE_INFO, {}, lambda: True, 30.0)


def test_strata_rejects_response_format_and_missing_files(monkeypatch: pytest.MonkeyPatch):
    chat = strata.StrataChat()
    monkeypatch.setattr(chat, "_files", lambda: None)
    with pytest.raises(RuntimeUnavailable):
        chat.complete([{"role": "user", "content": "hi"}], response_format={"type": "json_object"})
    with pytest.raises(RuntimeUnavailable):
        chat.complete([{"role": "user", "content": "hi"}])


def test_blender_version_probe_handles_missing_executable():
    assert blender.executable_version(None) is None
