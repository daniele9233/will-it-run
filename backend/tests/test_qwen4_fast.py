from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentfit.cloud.service import HybridRuntime
from agentfit.qwen4_fast import (
    CONTEXT,
    DFLASH_BYTES,
    KEY,
    MODEL_BYTES,
    PLE_BYTES,
    Qwen4FastChat,
)
from agentfit.runtime import RuntimeUnavailable


class _Response:
    status_code = 200

    def __init__(self, lines: list[str]) -> None:
        self._lines = lines

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def iter_lines(self):
        yield from self._lines

    def read(self) -> bytes:
        return b""


class _Client:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines

    def stream(self, method: str, url: str, json: dict) -> _Response:
        return _Response(self._lines)


class _Proc:
    def poll(self) -> None:
        return None


def _event(payload: dict) -> str:
    return "data: " + json.dumps(payload)


def test_installed_is_none_without_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WILLITRUN_QWEN4_FAST_DIR", str(tmp_path))
    assert Qwen4FastChat().installed() is None


def test_installed_describes_the_local_model() -> None:
    service = Qwen4FastChat()
    service._files = lambda: {"model": Path("qwen4_iq.q4iq")}  # type: ignore[method-assign]

    model = service.installed()

    assert model is not None
    assert model.model_key == KEY
    assert "qwen4_fast" in model.display_name
    assert model.max_context_length == CONTEXT
    assert model.size_bytes == MODEL_BYTES + PLE_BYTES + DFLASH_BYTES
    assert model.tool_use is True
    assert model.vision is False
    assert model.specialties == ["Fast", "Tool calling"]
    assert model.estimated_tokens_per_second == 90.6


def test_stream_collects_text_reasoning_and_tool_calls() -> None:
    lines = [
        _event({"choices": [{"delta": {"reasoning_content": "penso"}}]}),
        _event({"choices": [{"delta": {"content": "Ciao"}}]}),
        _event({"choices": [{"delta": {"tool_calls": [{
            "index": 0,
            "id": "call_1",
            "type": "function",
            "function": {"name": "read_file", "arguments": "{\"path\":"},
        }]}}]}),
        _event({"choices": [{"delta": {"tool_calls": [{
            "index": 0,
            "function": {"arguments": "\"a.txt\"}"},
        }]}}]}),
        _event({"choices": [{"delta": {}, "finish_reason": "tool_calls"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}}),
        "data: [DONE]",
    ]
    service = Qwen4FastChat(idle_seconds=0)
    service._proc = _Proc()  # type: ignore[assignment]
    service._port = 1
    service._client = _Client(lines)  # type: ignore[assignment]
    seen: list[tuple[str, str]] = []

    result = service.complete(
        [{"role": "user", "content": "leggi a.txt"}],
        on_delta=lambda kind, text: seen.append((kind, text)),
    )

    message = result["choices"][0]["message"]
    assert message["content"] == "Ciao"
    assert message["reasoning_content"] == "penso"
    assert message["tool_calls"][0]["function"]["name"] == "read_file"
    assert message["tool_calls"][0]["function"]["arguments"] == "{\"path\":\"a.txt\"}"
    assert result["usage"]["completion_tokens"] == 2
    assert result["choices"][0]["finish_reason"] == "tool_calls"
    assert ("content", "Ciao") in seen
    assert ("reasoning", "penso") in seen
    # Tool-call chunks keep the live token speed moving even without visible text.
    assert any(kind == "tokens" and int(text) >= 1 for kind, text in seen)

    service._proc = None
    service._client = None


def test_context_over_the_limit_is_refused() -> None:
    service = Qwen4FastChat(idle_seconds=0)
    with pytest.raises(RuntimeUnavailable):
        service.complete([], context_length=CONTEXT + 1)


def test_images_are_refused() -> None:
    service = Qwen4FastChat(idle_seconds=0)
    messages = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}}]}]
    with pytest.raises(RuntimeUnavailable):
        service.complete(messages)


def test_hybrid_runtime_routes_the_local_key() -> None:
    class _Local:
        def complete(self, model: str, messages: list[dict], **options: object) -> dict:
            raise AssertionError("the local LM Studio runtime must not be called")

    class _Fast:
        def complete(self, messages: list[dict], **options: object) -> dict:
            return {"choices": [], "usage": {}, "options": options}

    runtime = HybridRuntime(_Local(), object(), qwen4_fast=_Fast())  # type: ignore[arg-type]
    result = runtime.complete(KEY, [{"role": "user", "content": "ciao"}], max_tokens=7)
    assert result["options"]["max_tokens"] == 7
