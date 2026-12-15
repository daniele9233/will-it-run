"""Verdicts for the Benchmark suite. The code decides; a person's vote is kept apart and
never written by the runner. Reason codes are short and stable, the interface translates them;
details are what the check saw.
"""

from __future__ import annotations

from typing import Any


def check(name: str, ok: bool, detail: str = "") -> dict[str, Any]:
    return {"name": name, "ok": bool(ok), "detail": detail}


def from_checks(checks: list[dict[str, Any]], *, method: str, reason: str | None = None, **extra: Any) -> dict[str, Any]:
    """A verdict from the checks. All passed: passed with score 1; some: partial with the share;
    none: failed. ``reason`` is the machine code the interface shows."""
    total = len(checks)
    ok = sum(1 for c in checks if c.get("ok"))
    score = round(ok / total, 4) if total else 0.0
    status = "passed" if total and ok == total else ("partial" if ok else "failed")
    code = reason or ("passed" if status == "passed" else ("partial" if status == "partial" else "checks_failed"))
    return {"status": status, "score": score, "method": method, "reason": code, "checks": checks, **extra}


def failure(reason: str, *, method: str, detail: str = "", status: str = "failed", checks: list[dict[str, Any]] | None = None,
            **extra: Any) -> dict[str, Any]:
    return {"status": status, "score": 0.0 if status == "failed" else None, "method": method, "reason": reason,
            "checks": checks or [], "detail": detail, **extra}


def skipped(reason: str, *, method: str, detail: str = "") -> dict[str, Any]:
    return {"status": "skipped", "score": None, "method": method, "reason": reason, "checks": [], "detail": detail}


def manual(reason: str = "needs_review", *, method: str, detail: str = "") -> dict[str, Any]:
    return {"status": "manual", "score": None, "method": method, "reason": reason, "checks": [], "detail": detail}
