"""Run with Strata's Python so its tokenizer dependencies stay outside the core."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path


def emit(**event):
    print(json.dumps(event), flush=True)


def load_tokenizer(root):
    control = root / "control"
    sys.path[:0] = [str(control), str(control / "tools")]
    from serve.frontend import ChatTemplate
    from strata_tokenizer import Tokenizer

    folder = root / "tokenizer"
    vocab = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
    tokens = [""] * len(vocab)
    for token, index in vocab.items():
        tokens[index] = token
    config = json.loads((folder / "tokenizer.json").read_text(encoding="utf-8"))
    tokenizer = Tokenizer(
        tokens, (folder / "merges.txt").read_text(encoding="utf-8").split("\n"),
        json.loads((folder / "token_type.json").read_text(encoding="utf-8")),
        config["pre"], config.get("special_ids"), normalizer=config.get("normalizer"),
    )
    return tokenizer, ChatTemplate(folder / "chat_template.jinja")


def receive(process, state, tokenizer, context, prompt_count):
    lines = queue.Queue()

    def read():
        try:
            for line in process.stdout:
                lines.put(line)
        finally:
            lines.put(None)

    threading.Thread(target=read, daemon=True).start()
    tokens, shown, ready = [], "", False
    while not (state / "cancel").exists():
        try:
            line = lines.get(timeout=0.25)
        except queue.Empty:
            emit(tick=True)
            continue
        if line is None:
            break
        if line.startswith("READY "):
            ready = int(line.split()[1]) == context
            if not ready:
                raise RuntimeError(f"Unexpected Strata context: {line.strip()}")
        elif line.startswith("ERR "):
            raise RuntimeError(line.strip())
        elif line.startswith("T "):
            tokens.append(int(line.split()[1]))
            text = tokenizer.decode(tokens).removesuffix("<|im_end|>")
            if not text.endswith("\ufffd") and text.startswith(shown):
                if text != shown:
                    emit(delta=text[len(shown):])
                shown = text
        elif line.startswith("DONE ") and ready:
            answer = tokenizer.decode(tokens).removesuffix("<|im_end|>")
            reason = "stop" if line.split()[5] == "stop" else "length"
            return {"choices": [{"message": {"content": answer}, "finish_reason": reason}],
                    "usage": {"prompt_tokens": prompt_count, "completion_tokens": len(tokens)}}
        elif line.startswith("PP "):
            emit(tick=True)
    return None


def main():
    state, engine, model, ple = map(Path, sys.argv[1:])
    request = json.loads((state / "request.json").read_text(encoding="utf-8"))
    context = request["context"]
    tokenizer, template = load_tokenizer(model.parent)
    rendered = template.render(request["messages"], reasoning_effort="off")
    prompt = tokenizer.encode(rendered, parse_special=True)
    budget = min(request["max_tokens"], context - len(prompt))
    if budget <= 0:
        emit(error="context")
        return
    temperature = request.get("temperature") or 0
    sampling = f" temperature={temperature}" if temperature > 0 else ""
    command = state / "commands.txt"
    command.write_text(f"GEN {budget}{sampling} " + ",".join(map(str, prompt)) + "\nQUIT\n",
                       encoding="ascii", newline="\n")
    log = state / "strata.log"
    if (state / "cancel").exists():
        return
    with command.open("rb") as prompt_file, log.open("wb") as errors, subprocess.Popen(
        [str(engine), "--serve", "--model", str(model), "--ple-gguf", str(ple),
         "--max-ctx", str(context), "--kv", "q4_0", "--vram-reserve", "2048"],
        cwd=model.parent, stdin=prompt_file, stdout=subprocess.PIPE, stderr=errors,
        encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        env=dict(os.environ, HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1"),
    ) as process:
        try:
            result = receive(process, state, tokenizer, context, len(prompt))
            if result is not None and process.wait(timeout=8) == 0:
                emit(result=result)
            elif not (state / "cancel").exists():
                raise RuntimeError(log.read_text(encoding="utf-8", errors="replace").strip()[-1000:])
        finally:
            if process.poll() is None:
                process.kill()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
        emit(error=str(error))
