"""The Benchmark report: the scores of one session, with the person's votes counted beside
the code's checks. A result's score is the mean of the automatic score (0-1) and the vote
(1-5, made 0-1) when both exist; a model's score is the mean of its area scores, each area
weighing the same, so a model that could not see is not punished for the skipped tasks.
"""

from __future__ import annotations

from typing import Any

from agentfit.benchmark.store import BenchmarkStore
from agentfit.benchmark.tasks import AREAS


def effective(auto_score: float | None, vote: int | None) -> float | None:
    auto = float(auto_score) if auto_score is not None else None
    manual = (float(vote) / 5.0) if vote else None
    if auto is not None and manual is not None:
        return round((auto + manual) / 2, 4)
    if auto is not None:
        return round(auto, 4)
    if manual is not None:
        return round(manual, 4)
    return None


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def build_report(store: BenchmarkStore, session_id: str) -> dict[str, Any] | None:
    session = store.get_session(session_id)
    if session is None:
        return None
    tasks = store.tasks(session_id)
    models = store.models(session_id)
    rows = store.results(session_id)
    by_model: dict[str, dict[str, dict[str, Any]]] = {}
    for row in rows:
        # A skipped test (the model or a tool cannot do it) and a technical error are
        # not evidence about the model. Even a vote left from an older report must not
        # turn either one into a score.
        scorable = row["status"] not in ("skipped", "error")
        result = {
            "status": row["status"], "score": row["score"], "auto_score": row["auto_score"], "manual_vote": row["manual_vote"],
            "manual_note": row["manual_note"],
            "effective": effective(row["auto_score"], row["manual_vote"]) if scorable else None,
            "verdict": row["verdict"], "answer": row["answer"], "artifacts": row["artifacts"], "log": row["log"],
            "duration_s": row["duration_s"], "error": row["error"], "created_at": row["created_at"], "updated_at": row["updated_at"],
        }
        by_model.setdefault(row["model_key"], {})[row["task_key"]] = result
    area_of = {t["task_key"]: t["area"] for t in tasks}
    ranking: list[dict[str, Any]] = []
    reported_models = []
    for model in models:
        results = by_model.get(model["model_key"], {})
        per_area: dict[str, list[float]] = {area: [] for area in AREAS}
        auto_values: list[float] = []
        votes: list[float] = []
        durations = 0.0
        tps_values: list[float] = []
        counts: dict[str, int] = {}
        for task_key, result in results.items():
            area = area_of.get(task_key)
            value = result["effective"]
            if area and value is not None:
                per_area[area].append(value)
            if result["auto_score"] is not None:
                auto_values.append(float(result["auto_score"]))
            if result["manual_vote"] and result["status"] not in ("skipped", "error"):
                votes.append(float(result["manual_vote"]))
            if result["duration_s"]:
                durations += float(result["duration_s"])
            log = result.get("log") or {}
            if isinstance(log.get("tps"), (int, float)):
                tps_values.append(float(log["tps"]))
            status = str(result["status"])
            counts[status] = counts.get(status, 0) + 1
        areas = {area: _mean(per_area[area]) for area in AREAS}
        area_scores = [value for value in areas.values() if value is not None]
        overall = _mean(area_scores)
        summary = {
            "overall": overall, "automatic": _mean(auto_values), "visual": _mean([min(1.0, v / 5.0) for v in votes]),
            "areas": areas, "counts": counts, "results": len(results), "duration_s": round(durations, 2) if durations else None,
            "tps": _mean(tps_values),
        }
        reported_models.append({
            "key": model["model_key"], "label": model["label"], "cloud": model["cloud"], "vision": model["vision"],
            "tool_use": model["tool_use"], "status": model["status"], "error": model["error"],
            "context_granted": model["context_granted"], "load_seconds": model["load_seconds"], "info": model["info"],
            "summary": summary,
        })
        ranking.append({
            "model": model["model_key"], "label": model["label"], "overall": overall, "automatic": summary["automatic"],
            "visual": summary["visual"], "areas": areas, "status": model["status"], "results": len(results),
            "duration_s": summary["duration_s"], "tps": summary["tps"], "counts": counts,
        })
    ranking.sort(key=lambda r: (r["overall"] is None, -(r["overall"] or 0.0), -(r["automatic"] or 0.0), r["label"].casefold()))
    for index, item in enumerate(ranking, start=1):
        item["rank"] = index if item["overall"] is not None else None
    return {
        "session": session, "tasks": tasks, "models": reported_models, "ranking": ranking,
        "results": {model["model_key"]: by_model.get(model["model_key"], {}) for model in models},
        "axes": list(AREAS),
    }
