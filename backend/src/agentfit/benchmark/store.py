"""Where a Benchmark session lives: sessions, their models, tasks and one row per result.

Every finished test is written at once (``save_result``), so a session that is stopped,
paused or crashed keeps everything done before it. A session is one model after another on
the same tasks; results are keyed by session, model and task.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from agentfit.db import Database, utcnow

_JSON_COLUMNS = {"settings": "settings_json", "environment": "environment_json", "info": "info_json", "spec": "spec_json",
                 "verdict": "verdict_json", "artifacts": "artifacts_json", "log": "log_json"}


def new_session_id() -> str:
    return "bench_" + uuid.uuid4().hex[:12]


def _loads(value: Any, fallback: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value) if value else fallback
    except (TypeError, ValueError):
        return fallback


def _session(row: dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    data["settings"] = _loads(data.pop("settings_json", "{}"), {})
    data["environment"] = _loads(data.pop("environment_json", "{}"), {})
    return data


def _model(row: dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    data["cloud"] = bool(data.get("cloud"))
    data["vision"] = bool(data.get("vision"))
    data["tool_use"] = bool(data.get("tool_use"))
    data["info"] = _loads(data.pop("info_json", "{}"), {})
    return data


def _task(row: dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    data["spec"] = _loads(data.pop("spec_json", "{}"), {})
    data["key"] = data.get("task_key")
    return data


def _result(row: dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    data["verdict"] = _loads(data.pop("verdict_json", "{}"), {})
    data["artifacts"] = _loads(data.pop("artifacts_json", "{}"), {})
    data["log"] = _loads(data.pop("log_json", "{}"), {})
    return data


class BenchmarkStore:
    def __init__(self, db: Database) -> None:
        self.db = db

    # -- sessions -------------------------------------------------------------
    def create_session(self, session_id: str, *, title: str, settings: dict[str, Any], environment: dict[str, Any],
                       total: int, status: str = "queued") -> None:
        self.db.execute(
            "INSERT INTO bench_session(id, title, status, created_at, finished_at, settings_json, environment_json, total, done, note) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, '')",
            (session_id, title, status, utcnow(), None, json.dumps(settings, ensure_ascii=False),
             json.dumps(environment, ensure_ascii=False), total),
        )

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM bench_session WHERE id = ?", (session_id,))
        return _session(row) if row else None

    def list_sessions(self) -> list[dict[str, Any]]:
        return [_session(r) for r in self.db.query("SELECT * FROM bench_session ORDER BY created_at DESC, id DESC")]

    def update_session(self, session_id: str, **fields: Any) -> None:
        allowed = {"title", "status", "started_at", "finished_at", "total", "done", "note"}
        sets, params = [], []
        for name, value in fields.items():
            if name not in allowed:
                raise ValueError(f"unknown session field {name}")
            sets.append(f"{name} = ?")
            params.append(value)
        if not sets:
            return
        self.db.execute(f"UPDATE bench_session SET {', '.join(sets)} WHERE id = ?", (*params, session_id))

    def delete_session(self, session_id: str) -> bool:
        if self.get_session(session_id) is None:
            return False
        for table in ("bench_result", "bench_task", "bench_model", "bench_session"):
            self.db.execute(f"DELETE FROM {table} WHERE {'id' if table == 'bench_session' else 'session_id'} = ?", (session_id,))
        return True

    def interrupt_running(self) -> int:
        """Sessions that were working when the app closed are paused: they can be resumed."""
        rows = self.db.query("SELECT id FROM bench_session WHERE status IN ('queued', 'running', 'pausing', 'stopping')")
        for row in rows:
            self.db.execute(
                "UPDATE bench_session SET status = 'paused', note = ? WHERE id = ?",
                ("Interrupted when the app closed. Resume to continue with the tests that are missing.", row["id"]),
            )
            self.db.execute("UPDATE bench_model SET status = 'pending' WHERE session_id = ? AND status = 'running'", (row["id"],))
        return len(rows)

    # -- models ---------------------------------------------------------------
    def add_model(self, session_id: str, model: dict[str, Any], position: int) -> None:
        self.db.execute(
            "INSERT INTO bench_model(session_id, model_key, label, cloud, vision, tool_use, status, info_json, position) "
            "VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)",
            (session_id, model["model_key"], model.get("label") or model["model_key"], int(bool(model.get("cloud"))),
             int(bool(model.get("vision"))), int(bool(model.get("tool_use"))), json.dumps(model.get("info") or {}, ensure_ascii=False), position),
        )

    def models(self, session_id: str) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM bench_model WHERE session_id = ? ORDER BY position, model_key", (session_id,))
        return [_model(r) for r in rows]

    def update_model(self, session_id: str, model_key: str, **fields: Any) -> None:
        allowed = {"status", "error", "context_granted", "load_seconds", "started_at", "finished_at", "info"}
        sets, params = [], []
        for name, value in fields.items():
            if name not in allowed:
                raise ValueError(f"unknown model field {name}")
            if name == "info":
                sets.append("info_json = ?")
                params.append(json.dumps(value or {}, ensure_ascii=False))
            else:
                sets.append(f"{name} = ?")
                params.append(value)
        if not sets:
            return
        self.db.execute(f"UPDATE bench_model SET {', '.join(sets)} WHERE session_id = ? AND model_key = ?", (*params, session_id, model_key))

    # -- tasks ----------------------------------------------------------------
    def add_task(self, session_id: str, position: int, task: dict[str, Any]) -> None:
        self.db.execute(
            "INSERT INTO bench_task(session_id, task_key, position, area, kind, title, prompt, spec_json, timeout_s) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (session_id, task["key"], position, task["area"], task["kind"], task["title"], task["prompt"],
             json.dumps(task.get("spec") or {}, ensure_ascii=False), int(task.get("timeout_s") or 180)),
        )

    def tasks(self, session_id: str) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM bench_task WHERE session_id = ? ORDER BY position, task_key", (session_id,))
        return [_task(r) for r in rows]

    def task(self, session_id: str, task_key: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM bench_task WHERE session_id = ? AND task_key = ?", (session_id, task_key))
        return _task(row) if row else None

    def update_task_spec(self, session_id: str, task_key: str, spec: dict[str, Any]) -> None:
        self.db.execute("UPDATE bench_task SET spec_json = ? WHERE session_id = ? AND task_key = ?",
                        (json.dumps(spec, ensure_ascii=False), session_id, task_key))

    # -- results --------------------------------------------------------------
    def save_result(self, session_id: str, model_key: str, task_key: str, result: dict[str, Any]) -> None:
        now = utcnow()
        self.db.execute(
            "INSERT INTO bench_result(session_id, model_key, task_key, status, score, auto_score, verdict_json, answer, artifacts_json, "
            "log_json, duration_s, error, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(session_id, model_key, task_key) DO UPDATE SET status = excluded.status, score = excluded.score, "
            "auto_score = excluded.auto_score, verdict_json = excluded.verdict_json, answer = excluded.answer, "
            "artifacts_json = excluded.artifacts_json, log_json = excluded.log_json, duration_s = excluded.duration_s, "
            "error = excluded.error, updated_at = excluded.updated_at",
            (
                session_id, model_key, task_key, result.get("status") or "failed", result.get("score"), result.get("auto_score"),
                json.dumps(result.get("verdict") or {}, ensure_ascii=False), result.get("answer") or "",
                json.dumps(result.get("artifacts") or {}, ensure_ascii=False), json.dumps(result.get("log") or {}, ensure_ascii=False),
                result.get("duration_s"), result.get("error"), now, now,
            ),
        )

    def results(self, session_id: str, *, model_key: str | None = None, task_key: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM bench_result WHERE session_id = ?"
        params: list[Any] = [session_id]
        if model_key is not None:
            sql += " AND model_key = ?"
            params.append(model_key)
        if task_key is not None:
            sql += " AND task_key = ?"
            params.append(task_key)
        rows = self.db.query(sql + " ORDER BY created_at, task_key, model_key", tuple(params))
        return [_result(r) for r in rows]

    def result(self, session_id: str, model_key: str, task_key: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM bench_result WHERE session_id = ? AND model_key = ? AND task_key = ?",
                                (session_id, model_key, task_key))
        return _result(row) if row else None

    def count_results(self, session_id: str) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS n FROM bench_result WHERE session_id = ?", (session_id,))
        return int(row["n"] if row else 0)

    def clear_errors(self, session_id: str) -> int:
        """Results of a technical error are asked again on resume (the model did not fail the test)."""
        cursor = self.db.execute("DELETE FROM bench_result WHERE session_id = ? AND status = 'error'", (session_id,))
        return int(cursor.rowcount or 0)

    def set_vote(self, session_id: str, model_key: str, task_key: str, vote: int | None, note: str = "") -> bool:
        cursor = self.db.execute(
            "UPDATE bench_result SET manual_vote = ?, manual_note = ?, updated_at = ? WHERE session_id = ? AND model_key = ? AND task_key = ?",
            (vote, note or "", utcnow(), session_id, model_key, task_key),
        )
        return cursor.rowcount > 0
