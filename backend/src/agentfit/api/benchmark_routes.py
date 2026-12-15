"""HTTP routes for the Benchmark suite: the catalogue, the Blender setting, sessions from start
to report, pause/resume/stop, the person's visual vote and the files a report shows."""

from __future__ import annotations

import mimetypes
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from agentfit.app import AppServices
from agentfit.benchmark.runner import BenchmarkError, RunRequest
from agentfit.i18n import tr


class SettingsBody(BaseModel):
    blender_path: str = ""


class ResumeBody(BaseModel):
    confirm_unload: bool = False


class RenameBody(BaseModel):
    title: str | None = None
    note: str | None = None


class VoteBody(BaseModel):
    model: str
    task: str
    vote: int | None = None
    note: str = ""


MEDIA_TYPES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif",
    ".mp4": "video/mp4", ".webm": "video/webm", ".json": "application/json", ".html": "text/html; charset=utf-8",
    ".txt": "text/plain; charset=utf-8", ".log": "text/plain; charset=utf-8", ".blend": "application/octet-stream",
}


def _summary(service: Any, session: dict[str, Any]) -> dict[str, Any]:
    models = service.store.models(session["id"])
    tasks = service.store.tasks(session["id"])
    results = service.store.results(session["id"])
    by_model: dict[str, int] = {}
    for result in results:
        by_model[result["model_key"]] = by_model.get(result["model_key"], 0) + 1
    return {
        "id": session["id"], "title": session["title"], "status": session["status"], "created_at": session["created_at"],
        "started_at": session["started_at"], "finished_at": session["finished_at"], "total": session["total"],
        "done": session["done"], "note": session["note"], "task_count": len(tasks),
        "areas": list(dict.fromkeys(t["area"] for t in tasks)),
        "settings": session["settings"], "environment": session.get("environment") or {},
        "models": [{"key": m["model_key"], "label": m["label"], "status": m["status"], "cloud": m["cloud"], "vision": m["vision"],
                    "tool_use": m["tool_use"], "error": m["error"], "done": by_model.get(m["model_key"], 0)} for m in models],
    }


def install_routes(app: FastAPI, svc: AppServices, guard: list[Any]) -> None:
    service = lambda: svc.benchmark_suite  # noqa: E731

    @app.exception_handler(BenchmarkError)
    async def _benchmark_error(_: Request, exc: BenchmarkError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content={"detail": str(exc), "code": exc.code, **exc.extra})

    @app.get("/api/benchmark/overview", dependencies=guard)
    def benchmark_overview() -> dict[str, Any]:
        data = service().overview()
        return data

    @app.get("/api/benchmark/settings", dependencies=guard)
    def benchmark_settings() -> dict[str, Any]:
        return service().settings()

    @app.put("/api/benchmark/settings", dependencies=guard)
    def benchmark_save_settings(body: SettingsBody) -> dict[str, Any]:
        return service().save_settings({"blender_path": body.blender_path})

    @app.post("/api/benchmark/browser/install", dependencies=guard)
    def benchmark_browser_install() -> dict[str, Any]:
        """Prepare the same browser engine the site cloner uses (Playwright core, in the app's folder)."""
        try:
            job = svc.browser_install.install()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"job": job}

    @app.get("/api/benchmark/sessions", dependencies=guard)
    def benchmark_sessions() -> dict[str, Any]:
        sessions = service().store.list_sessions()
        return {"sessions": [_summary(service(), s) for s in sessions], "busy": service().busy(),
                "other_busy": service().other_busy()}

    @app.post("/api/benchmark/sessions", dependencies=guard)
    def benchmark_start(body: RunRequest) -> dict[str, Any]:
        return {"id": service().start(body)}

    @app.get("/api/benchmark/sessions/{session_id}", dependencies=guard)
    def benchmark_session(session_id: str) -> dict[str, Any]:
        report = service().report(session_id)
        if report is None:
            raise HTTPException(status_code=404, detail=tr("This session does not exist."))
        return report

    @app.post("/api/benchmark/sessions/{session_id}/pause", dependencies=guard)
    def benchmark_pause(session_id: str) -> dict[str, Any]:
        return {"pausing": service().pause(session_id)}

    @app.post("/api/benchmark/sessions/{session_id}/stop", dependencies=guard)
    def benchmark_stop(session_id: str) -> dict[str, Any]:
        return {"stopping": service().stop(session_id)}

    @app.post("/api/benchmark/sessions/{session_id}/resume", dependencies=guard)
    def benchmark_resume(session_id: str, body: ResumeBody | None = None) -> dict[str, Any]:
        service().resume(session_id, confirm_unload=bool(body and body.confirm_unload))
        return {"id": session_id}

    @app.patch("/api/benchmark/sessions/{session_id}", dependencies=guard)
    def benchmark_rename(session_id: str, body: RenameBody) -> dict[str, Any]:
        if service().store.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail=tr("This session does not exist."))
        changes = {k: v for k, v in (("title", body.title), ("note", body.note)) if v is not None}
        service().store.update_session(session_id, **changes)
        return {"id": session_id, **changes}

    @app.delete("/api/benchmark/sessions/{session_id}", dependencies=guard)
    def benchmark_delete(session_id: str) -> dict[str, Any]:
        if not service().delete(session_id):
            raise HTTPException(status_code=404, detail=tr("This session does not exist."))
        return {"deleted": session_id}

    @app.patch("/api/benchmark/sessions/{session_id}/vote", dependencies=guard)
    def benchmark_vote(session_id: str, body: VoteBody) -> dict[str, Any]:
        if service().store.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail=tr("This session does not exist."))
        vote = body.vote
        if vote is not None and not (1 <= vote <= 5):
            raise HTTPException(status_code=400, detail=tr("A vote goes from 1 to 5 stars, or none."))
        existing = service().store.result(session_id, body.model, body.task)
        if existing is None:
            raise HTTPException(status_code=404, detail=tr("There is no such result."))
        if vote is not None and existing["status"] in ("skipped", "error"):
            raise HTTPException(status_code=400, detail=tr("A skipped or failed test cannot be voted on."))
        service().store.set_vote(session_id, body.model, body.task, vote, body.note[:1000])
        return {"ok": True, "report": service().report(session_id)}

    @app.get("/api/benchmark/sessions/{session_id}/files/{path:path}", dependencies=guard)
    def benchmark_file(session_id: str, path: str) -> FileResponse:
        target = service().session_file(session_id, path)
        if target is None:
            raise HTTPException(status_code=404, detail=tr("That file is not part of this session."))
        media = MEDIA_TYPES.get(target.suffix.lower()) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        return FileResponse(target, media_type=media, headers={"Cache-Control": "no-store"})
