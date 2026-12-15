from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentfit import inkling, qwen4_fast, strata, strata_worker


def _touch(path: Path, data: bytes = b"x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def test_strata_detection_prefers_the_pinned_runtime_and_ple_on_another_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "strata"
    ple_root = tmp_path / "ple"
    _touch(root / strata.COMPACT)
    for name in ("vocab.json", "merges.txt", "tokenizer.json", "token_type.json", "chat_template.jinja"):
        _touch(root / "tokenizer" / name)
    for runtime, control in (("runtime-0.1.77", "control-0.1.77"), ("runtime", "control")):
        _touch(root / control / "python" / "python.exe")
        _touch(root / runtime / "strata-q4-lite.exe")
    ple = ple_root / strata.PLE
    _touch(ple)
    monkeypatch.setattr(strata, "DEFAULT_ROOTS", (root,))
    monkeypatch.setattr(strata, "DEFAULT_PLE_ROOTS", (ple_root,))
    monkeypatch.setattr(strata, "DEFAULT_RUNTIME_ROOTS", ())
    monkeypatch.setattr(strata, "COMPACT_BYTES", 1)
    monkeypatch.setattr(strata, "PLE_BYTES", 1)
    monkeypatch.delenv("WILLITRUN_STRATA_DIR", raising=False)
    monkeypatch.delenv("WILLITRUN_STRATA_RUNTIME_DIR", raising=False)
    if strata.sys.platform != "win32":
        monkeypatch.setattr(strata.sys, "platform", "win32")

    files = strata.StrataChat()._files()

    assert files == (
        root / "control-0.1.77" / "python" / "python.exe",
        root / "runtime-0.1.77" / "strata-q4-lite.exe",
        root / strata.COMPACT,
        ple,
    )


def test_strata_detection_prefers_the_0_2_31_engine_pair(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "strata"
    ple_root = tmp_path / "ple"
    _touch(root / strata.COMPACT)
    for name in ("vocab.json", "merges.txt", "tokenizer.json", "token_type.json", "chat_template.jinja"):
        _touch(root / "tokenizer" / name)
    for runtime, control in (
        ("runtime-0.1.79", "control-0.1.80"),
        ("runtime-0.1.77", "control-0.1.77"),
        ("runtime", "control"),
    ):
        _touch(root / control / "python" / "python.exe")
        _touch(root / runtime / "strata-q4-lite.exe")
    ple = ple_root / strata.PLE
    _touch(ple)
    monkeypatch.setattr(strata, "DEFAULT_ROOTS", (root,))
    monkeypatch.setattr(strata, "DEFAULT_PLE_ROOTS", (ple_root,))
    monkeypatch.setattr(strata, "DEFAULT_RUNTIME_ROOTS", ())
    monkeypatch.setattr(strata, "COMPACT_BYTES", 1)
    monkeypatch.setattr(strata, "PLE_BYTES", 1)
    monkeypatch.delenv("WILLITRUN_STRATA_DIR", raising=False)
    monkeypatch.delenv("WILLITRUN_STRATA_RUNTIME_DIR", raising=False)
    if strata.sys.platform != "win32":
        monkeypatch.setattr(strata.sys, "platform", "win32")

    assert strata.StrataChat()._files() == (
        root / "control-0.1.80" / "python" / "python.exe",
        root / "runtime-0.1.79" / "strata-q4-lite.exe",
        root / strata.COMPACT,
        ple,
    )


def test_strata_detection_finds_the_engine_outside_the_model_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "Qwen4-Strata-512K"
    runtime_root = tmp_path / "Models-Runtime" / "Qwen4-Strata-512K"
    _touch(root / strata.COMPACT)
    for name in ("vocab.json", "merges.txt", "tokenizer.json", "token_type.json", "chat_template.jinja"):
        _touch(root / "tokenizer" / name)
    _touch(runtime_root / "control-0.1.80" / "python" / "python.exe")
    _touch(runtime_root / "runtime-0.1.79" / "strata-q4-lite.exe")
    ple = root / strata.PLE
    _touch(ple)
    monkeypatch.setattr(strata, "DEFAULT_ROOTS", (root,))
    monkeypatch.setattr(strata, "DEFAULT_RUNTIME_ROOTS", (runtime_root,))
    monkeypatch.setattr(strata, "DEFAULT_PLE_ROOTS", ())
    monkeypatch.setattr(strata, "COMPACT_BYTES", 1)
    monkeypatch.setattr(strata, "PLE_BYTES", 1)
    monkeypatch.delenv("WILLITRUN_STRATA_DIR", raising=False)
    monkeypatch.delenv("WILLITRUN_STRATA_RUNTIME_DIR", raising=False)
    if strata.sys.platform != "win32":
        monkeypatch.setattr(strata.sys, "platform", "win32")

    assert strata.StrataChat()._files() == (
        runtime_root / "control-0.1.80" / "python" / "python.exe",
        runtime_root / "runtime-0.1.79" / "strata-q4-lite.exe",
        root / strata.COMPACT,
        ple,
    )


def test_strata_detection_honours_the_runtime_directory_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "Qwen4-Strata-512K"
    runtime_root = tmp_path / "custom-runtime"
    _touch(root / strata.COMPACT)
    for name in ("vocab.json", "merges.txt", "tokenizer.json", "token_type.json", "chat_template.jinja"):
        _touch(root / "tokenizer" / name)
    _touch(runtime_root / "control-0.1.80" / "python" / "python.exe")
    _touch(runtime_root / "runtime-0.1.79" / "strata-q4-lite.exe")
    ple = root / strata.PLE
    _touch(ple)
    monkeypatch.setattr(strata, "DEFAULT_ROOTS", (root,))
    monkeypatch.setattr(strata, "DEFAULT_RUNTIME_ROOTS", (tmp_path / "missing-runtime",))
    monkeypatch.setattr(strata, "DEFAULT_PLE_ROOTS", ())
    monkeypatch.setattr(strata, "COMPACT_BYTES", 1)
    monkeypatch.setattr(strata, "PLE_BYTES", 1)
    monkeypatch.delenv("WILLITRUN_STRATA_DIR", raising=False)
    monkeypatch.setenv("WILLITRUN_STRATA_RUNTIME_DIR", str(runtime_root))
    if strata.sys.platform != "win32":
        monkeypatch.setattr(strata.sys, "platform", "win32")

    assert strata.StrataChat()._files() == (
        runtime_root / "control-0.1.80" / "python" / "python.exe",
        runtime_root / "runtime-0.1.79" / "strata-q4-lite.exe",
        root / strata.COMPACT,
        ple,
    )


def test_inkling_detection_finds_the_local_weights_and_server(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "inkling"
    _touch(root / inkling.FILENAME)
    _touch(root / inkling.PROJECTOR)
    server = tmp_path / "llama-server.exe"
    _touch(server)
    monkeypatch.setattr(inkling, "DEFAULT_MODEL_ROOTS", (root,))
    monkeypatch.setattr(inkling, "DEFAULT_SERVER_PATHS", (server,))
    monkeypatch.setattr(inkling, "_MODEL_BYTES", 1)
    monkeypatch.setattr(inkling, "_PROJECTOR_BYTES", 1)
    monkeypatch.delenv("WILLITRUN_INKLING_MODEL_DIR", raising=False)
    monkeypatch.delenv("WILLITRUN_INKLING_SERVER", raising=False)
    monkeypatch.setattr(inkling.shutil, "which", lambda _: None)

    assert inkling.InklingChat()._files() == (
        server.resolve(),
        (root / inkling.FILENAME).resolve(),
        (root / inkling.PROJECTOR).resolve(),
    )


def test_local_model_roots_prefer_d_models() -> None:
    assert strata.DEFAULT_ROOTS[0] == Path("D:/Models/Qwen4-Strata-512K")
    assert strata.DEFAULT_RUNTIME_ROOTS[0] == Path("D:/Models-Runtime/Qwen4-Strata-512K")
    assert strata.DEFAULT_PLE_ROOTS[0] == Path("D:/Models/strata-engine/Qwen4-35B-A3B-Strata")
    assert inkling.DEFAULT_MODEL_ROOTS[0] == Path("D:/Models") / inkling.REPO
    assert inkling.DEFAULT_SERVER_PATHS[0] == Path(
        "D:/Models/llama.cpp/runtime-b13145/llama-server.exe"
    )
    assert qwen4_fast.DEFAULT_ROOTS[0] == Path("D:/Models/qwen4_fast")


def test_inkling_detection_finds_the_optional_dflash2_draft(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    model = tmp_path / inkling.FILENAME
    draft = tmp_path / inkling.DRAFT
    _touch(model)
    _touch(draft)
    monkeypatch.setattr(inkling, "_DRAFT_BYTES", 1)

    assert inkling._draft_file(model) == draft


def test_inkling_command_adds_the_dflash2_draft_and_cpu_projector() -> None:
    command = inkling.InklingChat._command(
        Path("llama-server.exe"),
        Path("model.gguf"),
        Path("mmproj.gguf"),
        Path("draft.gguf"),
        8192,
        9999,
    )

    assert command[command.index("--spec-type") + 1] == "draft-dflash2"
    assert command[command.index("-md") + 1] == "draft.gguf"
    assert command[command.index("-ngld") + 1] == "99"
    assert command[command.index("--spec-draft-n-max") + 1] == "6"
    assert command[command.index("--mmproj") + 1] == "mmproj.gguf"
    assert "--no-mmproj-offload" in command
    assert command[command.index("-ngl") + 1] == "99"
    assert command[command.index("--fit") + 1] == "on"
    assert command[command.index("--reasoning") + 1] == "off"
    assert command[command.index("-c") + 1] == "8192"


def test_qwen4_fast_detection_falls_back_to_another_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "qwen4_fast"
    for name in (
        ".venv/Scripts/python.exe",
        "src/tools/serve.py",
        "src/qwen4_fast_iq.exe",
        "models/iq3_xxs/qwen4_iq.q4iq",
        "models/iq3_xxs/Qwen4-35B-A3B-ngram-IQ4_NL.gguf",
        "models/iq3_xxs/dflash2_q4.q4iq",
        "models/tokenizer-compat/tokenizer.json",
        "models/tokenizer-compat/tokenizer_config.json",
        "models/tokenizer-compat/chat_template.jinja",
    ):
        _touch(root / name)
    monkeypatch.setattr(qwen4_fast, "DEFAULT_ROOTS", (tmp_path / "missing", root))
    for name in ("MODEL_BYTES", "PLE_BYTES", "DFLASH_BYTES"):
        monkeypatch.setattr(qwen4_fast, name, 1)
    monkeypatch.delenv("WILLITRUN_QWEN4_FAST_DIR", raising=False)

    files = qwen4_fast.Qwen4FastChat()._files()

    assert files is not None
    assert files["root"] == root.resolve()
    assert files["model"] == root / "models" / "iq3_xxs" / "qwen4_iq.q4iq"


def test_native_chat_models_publish_their_profile_and_speed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    model_file = tmp_path / "model.strata"
    _touch(model_file)
    files = (tmp_path / "python.exe", tmp_path / "engine.exe", model_file, tmp_path / "ple.gguf")
    monkeypatch.setattr(strata.StrataChat, "_files", lambda self: files)
    monkeypatch.setattr(strata, "_vision_file", lambda engine, root: tmp_path / "vision.strata")
    strata_model = strata.StrataChat().installed()
    assert strata_model is not None
    assert strata_model.specialties == ["Blender", "Tool calling", "Vision"]
    assert strata_model.estimated_tokens_per_second == 155.0

    monkeypatch.setattr(
        inkling.InklingChat,
        "_files",
        lambda self: (Path("llama-server.exe"), Path("model.gguf"), Path("mmproj.gguf")),
    )
    inkling_model = inkling.InklingChat().installed()
    assert inkling_model is not None
    assert inkling_model.specialties == ["Computer Use", "Tool calling", "Vision"]
    assert inkling_model.estimated_tokens_per_second == 110.0


def test_worker_passes_dflash2_only_when_the_engine_and_context_allow_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    engine_dir = tmp_path / "runtime-0.1.77"
    engine_dir.mkdir()
    (engine_dir / "BUILD.json").write_text(json.dumps({"version": "0.1.77"}), encoding="utf-8")
    engine = engine_dir / "strata-q4-lite.exe"
    _touch(engine)
    model = tmp_path / "Qwen4-35B-A3B-Compact.strata"
    _touch(model)
    _touch(tmp_path / strata_worker.DFLASH2_MODEL)
    _touch(tmp_path / strata_worker.DFLASH2_VOCAB)
    monkeypatch.setattr(strata_worker, "DFLASH2_MODEL_BYTES", 1)
    monkeypatch.setattr(strata_worker, "DFLASH2_VOCAB_BYTES", 1)
    monkeypatch.delenv("WILLITRUN_STRATA_KV", raising=False)

    resident = strata_worker.ResidentEngine(tmp_path / "state", engine, model, tmp_path / "ple.gguf")
    short = resident._build_args(8192, None, [])
    long = resident._build_args(131_072, None, [])

    assert short[short.index("--draft") + 1] == "dflash2"
    assert short[short.index("--draft-model") + 1] == str(tmp_path / strata_worker.DFLASH2_MODEL)
    assert short[short.index("--draft-fallback") + 1] == "none"
    assert short[short.index("--draft-tap") + 1] == "block-input"
    assert short[short.index("--mtp-draft-vocab") + 1] == str(tmp_path / strata_worker.DFLASH2_VOCAB)
    assert short[short.index("--spec") + 1] == str(strata_worker.DFLASH2_SPEC)
    assert short[short.index("--draft-conf") + 1] == str(strata_worker.DFLASH2_CONF)
    assert short[short.index("--kv") + 1] == "q4_0"
    assert long[long.index("--kv") + 1] == "int8"
    assert "--draft" not in long


def test_worker_does_not_pass_dflash2_to_an_older_engine(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    engine_dir = tmp_path / "runtime"
    engine_dir.mkdir()
    (engine_dir / "BUILD.json").write_text(json.dumps({"version": "0.1.75.1"}), encoding="utf-8")
    engine = engine_dir / "strata-q4-lite.exe"
    _touch(engine)
    model = tmp_path / "Qwen4-35B-A3B-Compact.strata"
    _touch(model)
    _touch(tmp_path / strata_worker.DFLASH2_MODEL)
    _touch(tmp_path / strata_worker.DFLASH2_VOCAB)
    monkeypatch.setattr(strata_worker, "DFLASH2_MODEL_BYTES", 1)
    monkeypatch.setattr(strata_worker, "DFLASH2_VOCAB_BYTES", 1)

    resident = strata_worker.ResidentEngine(tmp_path / "state", engine, model, tmp_path / "ple.gguf")

    assert "--draft" not in resident._build_args(8192, None, [])


def test_strata_worker_honours_the_kv_cache_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    engine = tmp_path / "runtime" / "strata-q4-lite.exe"
    _touch(engine)
    model = tmp_path / "Qwen4-35B-A3B-Compact.strata"
    _touch(model)
    monkeypatch.setenv("WILLITRUN_STRATA_KV", "q4_0")

    resident = strata_worker.ResidentEngine(tmp_path / "state", engine, model, tmp_path / "ple.gguf")
    args = resident._build_args(8192, None, [])

    assert args[args.index("--kv") + 1] == "q4_0"


def test_strata_worker_keeps_the_safe_kv_cache_without_dflash2(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    engine = tmp_path / "runtime" / "strata-q4-lite.exe"
    _touch(engine)
    model = tmp_path / "Qwen4-35B-A3B-Compact.strata"
    _touch(model)
    monkeypatch.delenv("WILLITRUN_STRATA_KV", raising=False)

    resident = strata_worker.ResidentEngine(tmp_path / "state", engine, model, tmp_path / "ple.gguf")
    args = resident._build_args(8192, None, [])

    assert args[args.index("--kv") + 1] == "int8"
