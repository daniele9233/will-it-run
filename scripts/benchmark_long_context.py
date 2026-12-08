"""Measure decode with an occupied context on a local llama-server."""
from __future__ import annotations

import argparse
import http.client
import json
from pathlib import Path


def request(port: int, endpoint: str, payload: dict | None = None) -> dict:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=7200)
    try:
        connection.request("POST" if payload is not None else "GET", endpoint,
                           json.dumps(payload) if payload is not None else None,
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        data = json.loads(response.read())
        if response.status != 200:
            raise ValueError(f"{endpoint} returned {response.status}: {data}")
        return data
    finally:
        connection.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompts", type=Path, nargs="+", help="UTF-8 workloads with enough tokens to fill the context")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--context", type=int, default=1_048_576)
    parser.add_argument("--decode", type=int, default=256)
    parser.add_argument("--target", type=float, default=80.0)
    args = parser.parse_args()
    prompt_size = args.context - args.decode - 16
    if prompt_size <= 0 or args.decode <= 0 or args.target <= 0:
        parser.error("context must leave room for a positive decode length and a 16-token margin")
    try:
        props = request(args.port, "/props")
        configured_context = props["default_generation_settings"]["n_ctx"]
        if configured_context < args.context:
            raise ValueError(f"server slot has {configured_context} tokens, fewer than the requested {args.context}")
        passed = True
        for path in args.prompts:
            tokens = request(args.port, "/tokenize", {
                "content": path.read_text(encoding="utf-8-sig"), "add_special": True,
            })["tokens"]
            if len(tokens) < prompt_size:
                raise ValueError(f"{path.name} contains {len(tokens)} tokens; need at least {prompt_size}")
            result = request(args.port, "/completion", {
                "prompt": tokens[:prompt_size], "n_predict": args.decode, "cache_prompt": False,
                "temperature": 0.7, "top_p": 0.8, "top_k": 20, "seed": 1234,
                "ignore_eos": True, "stream": False,
            })
            timings = result["timings"]
            if result.get("truncated") or timings["prompt_n"] < prompt_size or timings["predicted_n"] < args.decode:
                raise ValueError(f"{path.name} did not complete the requested prompt and decode lengths")
            decode = timings["predicted_per_second"]
            passed &= decode >= args.target
            print(json.dumps({"workload": path.name, "slot_context": configured_context, "timings": timings,
                              "target_tps": args.target, "target_met": decode >= args.target}), flush=True)
        return 0 if passed else 1
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
