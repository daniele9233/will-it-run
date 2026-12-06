"""Run with Strata's Python so its tokenizer dependencies stay outside the core."""

from __future__ import annotations

import base64
import binascii
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

IMAGE_LIMIT = 5 * 1024 * 1024
IMAGE_FORMATS = {"image/png": ("png", b"\x89PNG\r\n\x1a\n"), "image/jpeg": ("jpg", b"\xff\xd8\xff")}


def decode_image(url: str) -> tuple[str, bytes]:
    header, _, encoded = url.partition(",")
    image_format = IMAGE_FORMATS.get(header.removeprefix("data:").removesuffix(";base64"))
    if image_format is None or not header.startswith("data:") or not header.endswith(";base64") or len(encoded) > 4 * ((IMAGE_LIMIT + 2) // 3):
        raise ValueError("Invalid image data URL")
    extension, signature = image_format
    try:
        data = base64.b64decode(encoded, validate=True)
    except binascii.Error as exc:
        raise ValueError("Invalid image data URL") from exc
    if len(data) > IMAGE_LIMIT or not data.startswith(signature):
        raise ValueError("Invalid image data URL")
    return extension, data


def image_urls(messages):
    return [part["image_url"]["url"] for message in messages
            if isinstance(message.get("content"), list)
            for part in message["content"] if part.get("type") == "image_url"]


def emit(**event):
    print(json.dumps(event), flush=True)


def choose_context(limit: int, required: int, automatic: bool) -> int:
    if not automatic:
        return limit
    return next((window for window in (131_072, 262_144) if required <= window < limit), limit)


def generation_options(request):
    sampling = request.get("sampling") or {}
    temperature = request.get("temperature") or 0
    if temperature <= 0:
        return ""
    options = [f"temperature={float(temperature)}"]
    if sampling.get("top_p") is not None:
        options.append(f"top_p={float(sampling['top_p'])}")
    if sampling.get("top_k") is not None:
        options.append(f"top_k={min(64, int(sampling['top_k']))}")
    if sampling.get("repeat_penalty") not in (None, 1):
        options.append(f"penalty_repeat={float(sampling['repeat_penalty'])}")
    if sampling.get("seed") is not None:
        options.append(f"seed={int(sampling['seed']) % 2**32}")
    return " " + " ".join(options)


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


def receive(process, state, tokenizer, context, prompt_count, parser=None, *, vision=False):
    lines = queue.Queue()

    def read():
        try:
            for line in process.stdout:
                lines.put(line)
        finally:
            lines.put(None)

    threading.Thread(target=read, daemon=True).start()
    tokens, shown, ready = [], "", False
    content, calls = [], []

    def publish(events):
        for event in events:
            if event.kind == "content" and event.text:
                content.append(event.text)
                emit(delta=event.text)
            elif event.kind == "tool_call" and event.call:
                call = event.call
                calls.append({"id": call.id, "type": "function", "function": {
                    "name": call.name, "arguments": json.dumps(call.arguments, ensure_ascii=False),
                }})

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
                    delta = text[len(shown):]
                    if parser is None:
                        emit(delta=delta)
                    else:
                        publish(parser.feed(delta))
                shown = text
        elif line.startswith("DONE ") and ready:
            answer = tokenizer.decode(tokens).removesuffix("<|im_end|>")
            reason = "stop" if line.split()[5] == "stop" else "length"
            message = {"content": answer}
            if parser is not None:
                if answer.startswith(shown) and answer != shown:
                    publish(parser.feed(answer[len(shown):]))
                publish(parser.finish(reason))
                message["content"] = "".join(content)
                if calls and reason == "stop":
                    message["tool_calls"] = calls
                    reason = "tool_calls"
            return {"choices": [{"message": message, "finish_reason": reason}],
                    "usage": {"prompt_tokens": prompt_count, "completion_tokens": len(tokens)}}
        elif line.startswith("PP "):
            fields = line.split()
            if vision and len(fields) >= 3 and fields[2].isdigit() and int(fields[2]) > prompt_count:
                prompt_count = int(fields[2])
                emit(context_length=context, prompt_tokens=prompt_count)
            else:
                emit(tick=True)
    return None


def main():
    state, engine, model, ple = map(Path, sys.argv[1:])
    request = json.loads((state / "request.json").read_text(encoding="utf-8"))
    tokenizer, template = load_tokenizer(model.parent)
    from serve.frontend import parser_for_template
    from serve.ling32_kind import encode_path

    tools = request.get("tools")
    messages = request["messages"]
    for message in messages:
        for call in message.get("tool_calls") or []:
            function = call["function"]
            if isinstance(function["arguments"], str):
                function["arguments"] = json.loads(function["arguments"])
    rendered = template.render(messages, tools=tools, reasoning_effort="off")
    parser = parser_for_template(template.source)(
        thinking=False, tools=[tool["function"] for tool in tools], declared_only=True,
    ) if tools else None
    prompt = tokenizer.encode(rendered, parse_special=True)
    context = choose_context(request["context"], len(prompt) + request["max_tokens"], request.get("auto_context", False))
    budget = min(request["max_tokens"], context - len(prompt))
    if budget <= 0:
        emit(error="context")
        return
    emit(context_length=context, prompt_tokens=len(prompt))
    options = generation_options(request)
    images = image_urls(messages)
    if images and not request.get("vision"):
        raise ValueError("The local Strata image reader is unavailable.")
    for index, url in enumerate(images):
        extension, data = decode_image(url)
        image_path = state / f"image-{index}.{extension}"
        image_path.write_bytes(data)
        options += f" image={encode_path(image_path)}"
    args = [str(engine), "--serve", "--model", str(model), "--ple-gguf", str(ple),
            "--max-ctx", str(context), "--kv", "q4_0", "--vram-reserve", "2048"]
    if images:
        args += ["--vision", request["vision"], "--vision-device", "cpu"]
    command = state / "commands.txt"
    command.write_text(f"GEN {budget}{options} " + ",".join(map(str, prompt)) + "\nQUIT\n",
                       encoding="utf-8", newline="\n")
    log = state / "strata.log"
    if (state / "cancel").exists():
        return
    with command.open("rb") as prompt_file, log.open("wb") as errors, subprocess.Popen(
        args,
        cwd=model.parent, stdin=prompt_file, stdout=subprocess.PIPE, stderr=errors,
        encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        env=dict(os.environ, HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1"),
    ) as process:
        try:
            result = receive(process, state, tokenizer, context, len(prompt), parser, vision=bool(images))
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
