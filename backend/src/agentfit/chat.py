"""Chat: one model, one conversation, the same tools and the same place of work as a team.

A chat is not a second engine. Each message is a run of a one-agent workflow that is
built on the spot for the model the user chose, so it gets everything a team run has:
the model gateway, tools confined to the workspace, approvals or ignored permissions,
live text, Stop, and a request that waits while the previous one works. What makes it
a conversation is that the agent answers in its own words (the ``Text`` output) and
that every message is given the turns that came before.

A chat is stored as one entry in the key-value table; its turns are the runs whose
project is ``chat:<id>``, so nothing new had to be added to the database.

A session of a team has a chat of its own for the questions asked about its work once it
has ended ("how do I open the site?"): one model answers, in the place the team worked,
knowing what the team was asked and delivered. The team does not run again for that. These
chats are shown under their session, not in the list of chats.
"""

from __future__ import annotations

import contextlib
import shutil
import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field

from agentfit import blender_mcp, ecc, paths
from agentfit.blender_presets import PRESETS, VISUAL_REVIEW, BlenderPreset
from agentfit.cloud.pricing import Spend
from agentfit.cloud.pricing import spend as cloud_spend
from agentfit.config import DEFAULT_CONTEXT
from agentfit.db import Database, utcnow
from agentfit.qwen4_fast import CONTEXT as QWEN4_FAST_CONTEXT
from agentfit.qwen4_fast import KEY as QWEN4_FAST_KEY
from agentfit.strata import CONTEXT as STRATA_CONTEXT
from agentfit.strata import KEY as STRATA_KEY
from agentfit.workflows import schemas
from agentfit.workflows.dsl import (
    END,
    START,
    AgentDef,
    EdgeDef,
    LoadingPolicy,
    ModelSlot,
    WorkflowDef,
    WorkflowMeta,
)
from agentfit.workflows.runner import TERMINAL, RunManager, RunRecord

# The id every chat run carries as its workflow. Runs with it stay out of the list of sessions.
CHAT_WORKFLOW = "chat"
NAMESPACE = "chat"
# What one model working alone may use. Anything risky still asks, unless permissions are ignored.
TOOLS = ("list_dir", "read_file", "write_file", "delete_file", "run_python", "run_tests", "git", "powershell")
# Characters of earlier turns given to the model with a new message. Older turns go first.
HISTORY_CHARS = 24_000
ChatContextChoice = Literal["auto"] | Annotated[int, Field(ge=1024, le=1_048_576)]

PROMPT = """## How you work
- You are talking with one person. Answer what they ask, in their language, as briefly as the question allows.
- A question that needs no tool gets a direct answer.
- When asked to write or show a script, example, or command in the chat, give the complete code directly in a fenced Markdown block. If the person asks to save it to a file or change the project, do the work and give the result with relevant paths. Keep low-level tool arguments in the activity, not in the reply.
- If the request specifies a code length in lines, check the finished block against that count before answering. Expand or trim the implementation to meet the requested length without padding it with blank lines.
- When the request is about files or code, work in the workspace with your tools: look before you change, write real files with write_file, and run what you wrote when that settles a doubt.
- When asked to install a GitHub skill, use the git tool with args "clone <URL> <repository-name>" if it is absent. Keep the cloned repository in its own subfolder, beside the project's files. The app refreshes the workspace guides after the clone. Look for actual input files with your tools. In project briefs, paths like /foto and /musica.mp3 commonly refer to files or folders at the workspace root.
- If memory tools are available, use them for durable decisions and preferences. Search with recall for earlier decisions before asking again. Only confirm a save once the app or the remember tool reports success.
- Say plainly what you did and what you did not check. Never invent file contents, command output or results."""

BLENDER_PROMPT = """Answer in the person's language. Use the connected Blender MCP tools when asked to inspect, create, or modify a scene or animation.
Read the current scene first with blender_scene_info. It starts empty on first use and preserves Scene.blend across earlier turns.
For requested changes, write real Blender Python with bpy compatible with the installed Blender version reported by blender_scene_info and submit it through blender_execute. Build the full requested scene or edit in one cohesive script instead of adding one primitive per call. Use Blender 4/5 API (link objects via bpy.context.collection.objects.link(obj), never scene.objects.link; create worlds/materials with .new() and assign directly). Use its returned summary and output to verify your work.
When modifying an existing scene in later turns, preserve existing objects unless asked to replace them, and do not reset to factory settings.
The tool automatically saves Scene.blend inside the active workspace. Do not call save/open/quit commands yourself or change Blender preferences.
Use relative paths for any ancillary output (renders, scripts, textures). Never say you changed, rendered or saved anything unless a tool result confirms it."""


class ChatError(Exception):
    pass


def session_chat_id(run_id: str) -> str:
    """The id of the chat that holds the questions about one session's work."""
    return f"q{run_id}"


def answering_model(definition: WorkflowDef | None, installed: list[str]) -> str | None:
    """The model that answers questions about a team's work: the one that wrote its files, when it is installed."""
    if definition is not None:
        writers = [a for a in definition.agents if "write_file" in a.tools]
        for agent in [*writers, *definition.agents]:
            slot = definition.models.get(agent.model)
            if slot is not None and slot.model_key in installed:
                return slot.model_key
    return installed[0] if installed else None


def session_background(record: RunRecord, files: list[str]) -> str:
    """What the model answering questions about a session is told about the session."""
    final = (record.result or {}).get("final")
    delivered = ""
    if isinstance(final, dict):
        for key in ("summary", "answer", "text", "markdown", "objective"):
            if isinstance(final.get(key), str) and final[key].strip():
                delivered = final[key].strip()
                break
    lines = [
        "## The work these questions are about",
        f"A team of agents was asked: {record.task.strip()[:800]}",
        f"It ended: {record.status.replace('_', ' ')}." + (f" {record.error}" if record.error and record.status != "completed" else ""),
    ]
    if delivered:
        lines.append(f"It reported:\n{delivered[:2400]}")
    if files:
        lines.append("Files it wrote, in the workspace you are in: " + ", ".join(files[:40]))
    lines.append(
        "You are not that team. Answer what you are asked about this work; look at the files before you say "
        "what is in them. Change files only when you are asked to."
    )
    return "\n".join(lines)


def definition(
    model_key: str, context_length: ChatContextChoice | None = None, *,
    blender: bool = False, blender_preset: BlenderPreset | None = None, skill_context: str = "",
    strata_max_context: int | None = None,
) -> WorkflowDef:
    """The one-agent workflow a chat message runs as."""
    strata = model_key == STRATA_KEY
    fast = model_key == QWEN4_FAST_KEY
    fixed = isinstance(context_length, int) or fast
    # Strata writes its KV cache itself and bypasses the gateway's VRAM fit: keep it at
    # the window this PC was measured to survive. A larger request is clamped, not sent.
    strata_context = max(8192, min(STRATA_CONTEXT, strata_max_context or STRATA_CONTEXT))
    if fast:
        # 128K by default; a smaller window chosen in the selector is honoured too.
        context = min(context_length, QWEN4_FAST_CONTEXT) if isinstance(context_length, int) else QWEN4_FAST_CONTEXT
    elif fixed:
        context = min(context_length, strata_context) if strata else context_length
    elif strata:
        context = strata_context
    else:
        context = DEFAULT_CONTEXT
    slot = ModelSlot(
        label="Chat",
        model_key=model_key,
        context_length=context,
        auto_tune=False if fast else context_length == "auto" or (not strata and not fixed),
        prefer_requested_context=fixed and not strata and not fast,
        loading_policy=LoadingPolicy.KEEP_LOADED if fast else LoadingPolicy.LOAD_ON_DEMAND,
    )
    prompt = f"{PROMPT}\n\n## Blender\n{BLENDER_PROMPT}" if blender else PROMPT
    if blender and blender_preset:
        prompt += f"\n\n## Selected Blender workflow\n{PRESETS[blender_preset]}\n\n{VISUAL_REVIEW}"
    if skill_context:
        prompt += f"\n\n{skill_context}"
    agent_tools = [*TOOLS, blender_mcp.SCENE_INFO, blender_mcp.EXECUTE] if blender else list(TOOLS)
    return WorkflowDef(
        workflow=WorkflowMeta(id=CHAT_WORKFLOW, name="Chat", description="One model in conversation.", max_steps=4, category="chat"),
        models={"chat": slot},
        agents=[
            AgentDef(
                id="assistant", role="Assistant", goal="Help the person you are talking with, one message at a time.",
                model="chat", system_prompt=prompt, tools=agent_tools, output_schema=schemas.TEXT,
                max_tool_rounds=16 if blender else 40,
            )
        ],
        edges=[EdgeDef(source=START, target="assistant"), EdgeDef(source="assistant", target=END)],
    )


def _answer(record: RunRecord) -> str:
    final = (record.result or {}).get("final")
    return str(final.get("text") or "") if isinstance(final, dict) else ""


def _seconds(started_at: str | None, finished_at: str | None) -> float | None:
    """Wall-clock seconds of a turn, still counting while it is running."""
    if not started_at:
        return None
    try:
        started = datetime.fromisoformat(started_at)
        if finished_at:
            end = datetime.fromisoformat(finished_at)
        else:
            end = datetime.now(started.tzinfo)
    except ValueError:
        return None
    return round(max(0.0, (end - started).total_seconds()), 2)


def _turn_stats(record: RunRecord, events: list[dict[str, Any]]) -> dict[str, Any]:
    """What one prompt spent: its model, average speed, time and money."""
    started = next((event for event in events if event["type"] == "node.started"), None)
    completed = next((event for event in reversed(events) if event["type"] == "node.completed"), None)
    model_key = str((started or {}).get("payload", {}).get("model") or "")
    payload = (completed or {}).get("payload") or {}
    input_tokens = int(payload.get("input_tokens") or 0) if completed else 0
    output_tokens = int(payload.get("output_tokens") or 0) if completed else 0
    cost: Spend = cloud_spend(model_key, input_tokens, output_tokens) if model_key else Spend(None, True)
    return {
        "model_key": model_key or None,
        "input_tokens": input_tokens if completed else None,
        "output_tokens": output_tokens if completed else None,
        "seconds": _seconds(record.started_at, record.finished_at),
        "generation_seconds": payload.get("seconds") if completed else None,
        "tokens_per_second": payload.get("tokens_per_second") if completed else None,
        "cost_usd": cost.usd,
        "cost_estimated": cost.estimated,
    }


class ChatService:
    # Where the chats are kept (key-value namespace, run project prefix, workspace folder prefix).
    namespace = NAMESPACE

    def __init__(self, db: Database, runs: RunManager, *,
                 strata_max_context: Callable[[], int] | None = None) -> None:
        self.db = db
        self.runs = runs
        self._strata_max_context = strata_max_context

    def strata_limit(self) -> int:
        """The largest Strata window this PC is trusted with."""
        return self._strata_max_context() if self._strata_max_context is not None else STRATA_CONTEXT

    def definition(self, model_key: str, entry: dict[str, Any]) -> WorkflowDef:
        """The workflow one message of this conversation runs as."""
        return definition(
            model_key, entry.get("context_length"), blender=bool(entry.get("blender")),
            blender_preset=entry.get("blender_preset"), skill_context=entry.get("skill_context", ""),
            strata_max_context=self.strata_limit(),
        )

    # -- storage ------------------------------------------------------------
    def _project(self, chat_id: str) -> str:
        return f"{self.namespace}:{chat_id}"

    def _runs(self, chat_id: str) -> list[RunRecord]:
        rows = self.db.query("SELECT id FROM workflow_run WHERE project = ? ORDER BY started_at, rowid", (self._project(chat_id),))
        return [self.runs.get(r["id"]) for r in rows]

    def _entry(self, chat_id: str) -> dict[str, Any]:
        entry = self.db.kv_get(self.namespace, chat_id)
        if not isinstance(entry, dict):
            raise ChatError("Chat not found")
        return entry

    def list(self) -> list[dict[str, Any]]:
        """Every chat, the one written to last first, with whether it is answering right now."""
        chats = []
        for entry in self.db.kv_list(self.namespace).values():
            if entry.get("session"):
                continue  # questions about a session are shown with the session
            turns = self._runs(entry["id"])
            chats.append({**entry, "turns": len(turns), "active": any(t.status not in TERMINAL for t in turns)})
        return sorted(chats, key=lambda c: c.get("updated_at") or "", reverse=True)

    def get(self, chat_id: str) -> dict[str, Any]:
        """A chat with its turns: what was asked, what was answered and what was done to answer."""
        entry = self._entry(chat_id)
        turns = []
        for record in self._runs(chat_id):
            raw = self.runs.events(record.id)
            events = [
                e for e in raw
                if e["type"] in ("tool.call", "node.retry", "node.failed", "node.context", "memory.recalled", "memory.saved",
                                 "blender.preview")
                or (e["type"] == "model.switch" and e["payload"].get("phase") in ("ready", "failed", "spilling") and not e["payload"].get("already_loaded"))
            ]
            turns.append({
                "id": record.id, "message": record.task, "status": record.status, "error": record.error, "answer": _answer(record),
                "started_at": record.started_at, "finished_at": record.finished_at, "events": events,
                "stats": _turn_stats(record, raw),
                "pending_approvals": [a.model_dump() for a in record.pending_approvals], "queued": record.queued,
            })
        has_scene = False
        if entry.get("blender_workspace"):
            with contextlib.suppress(blender_mcp.BlenderError, OSError):
                has_scene = self.blender_scene(chat_id).is_file()
        return {**entry, "turns": turns, "active": any(t["status"] not in TERMINAL for t in turns),
                "blender_has_scene": has_scene}

    def active_run(self, chat_id: str) -> str | None:
        return next((t.id for t in reversed(self._runs(chat_id)) if t.status not in TERMINAL), None)

    def create(self, message: str, model_key: str) -> dict[str, Any]:
        chat_id = uuid.uuid4().hex[:12]
        now = utcnow()
        entry = {"id": chat_id, "title": " ".join(message.split())[:60], "model_key": model_key, "source": {"kind": "none"}, "created_at": now, "updated_at": now}
        self.db.kv_set(self.namespace, chat_id, entry)
        return entry

    def for_session(self, run_id: str, title: str, model_key: str, source: dict[str, Any]) -> dict[str, Any]:
        """The chat of the questions about a session, made the first time one is asked."""
        chat_id = session_chat_id(run_id)
        entry = self.db.kv_get(self.namespace, chat_id)
        if isinstance(entry, dict):
            return entry
        now = utcnow()
        entry = {"id": chat_id, "title": title, "model_key": model_key, "source": source, "session": run_id, "created_at": now, "updated_at": now}
        self.db.kv_set(self.namespace, chat_id, entry)
        return entry

    def of_session(self, run_id: str) -> dict[str, Any] | None:
        """The questions asked about a session, or None when there are none."""
        try:
            return self.get(session_chat_id(run_id))
        except ChatError:
            return None

    def delete(self, chat_id: str) -> None:
        self._entry(chat_id)
        turns = self._runs(chat_id)
        if any(t.status not in TERMINAL for t in turns):
            raise ChatError("Stop the answer before deleting the chat.")
        self.runs.forget_workspace_memory(self.workspace(chat_id))
        for turn in turns:
            self.runs.delete(turn.id)
            with contextlib.suppress(blender_mcp.BlenderError, OSError):
                blender_mcp.preview_path(turn.id).unlink(missing_ok=True)
        self.db.kv_delete(self.namespace, chat_id)
        # Its own workspace goes with it. A folder or repository of the user's is never touched.
        with contextlib.suppress(OSError):
            shutil.rmtree(self.workspace(chat_id), ignore_errors=True)

    # -- a turn -------------------------------------------------------------
    def workspace(self, chat_id: str) -> str:
        """Where a chat with no folder of the user's works: one place for all its turns, so files outlive a message."""
        return str(paths.workspaces_dir() / f"{self.namespace}-{chat_id}")

    def blender_scene(self, chat_id: str) -> Path:
        place = self._entry(chat_id).get("blender_workspace")
        if not place:
            raise ChatError("The Blender project could not be found.")
        return blender_mcp.scene_path(Path(place))

    def blender_preview(self, chat_id: str, run_id: str) -> Path:
        self._entry(chat_id)
        if not self.db.query(
            "SELECT id FROM workflow_run WHERE id = ? AND project = ?", (run_id, self._project(chat_id))
        ):
            raise ChatError("Blender preview not found")
        preview = blender_mcp.preview_path(run_id)
        if not preview.is_file():
            raise ChatError("Blender preview not found")
        return preview

    def history(self, chat_id: str, limit: int = HISTORY_CHARS, current_message: str | None = None) -> str | None:
        """The turns so far, as the model is told them. The oldest are left out when they do not fit."""
        lines: list[str] = []
        for turn in self._runs(chat_id):
            answer = _answer(turn) or (f"[no answer: {turn.error}]" if turn.error else "[no answer]")
            lines.append(f"The person: {turn.task.strip()}\nYou: {answer.strip()}")
        if not lines:
            return None
        kept: list[str] = []
        room = limit
        for line in reversed(lines):
            if kept and len(line) > room:
                break
            kept.append(line[-room:] if len(line) > room else line)
            room -= len(line)
        dropped = len(lines) - len(kept)
        head = "## The conversation so far\n" + (f"[{dropped} earlier turns are not shown.]\n\n" if dropped else "")
        tail = (
            f"\n\n## Current request (new — answer and act on this now, not the completed turns above)\n{current_message.strip()}"
            if current_message and current_message.strip()
            else "\n\nThe message above this section is the new one: answer it."
        )
        return head + "\n\n".join(reversed(kept)) + tail

    def send(
        self, chat_id: str, message: str, *, model_key: str, workspace: str | None, protect_existing: bool,
        source: dict[str, Any], approval: str, background: str | None = None, read_roots: list[str] | None = None,
        context_length: ChatContextChoice | None = None, blender: bool = False, images: tuple[str, ...] = (),
        blender_preset: BlenderPreset | None = None, ecc_ids: list[str] | None = None,
    ) -> RunRecord:
        """Start the turn that answers ``message``. Called when nothing else of this chat is working.

        ``background`` is what the model is told before the conversation itself: for the questions
        about a session, what the team was asked and delivered.
        """
        entry = self._entry(chat_id)
        selected = entry.get("ecc_ids", []) if ecc_ids is None else list(dict.fromkeys(ecc_ids))
        skill_context, skills_root = ecc.chat_context(selected, message)
        roots = [*(read_roots or []), *([skills_root] if skills_root else [])]
        # Budget about half of a fixed window for past turns, leaving room for the
        # new request, project memory, tool output and the model's answer.
        history_limit = context_length * 2 if isinstance(context_length, int) else HISTORY_CHARS
        history = self.history(chat_id, limit=history_limit, current_message=message)
        context = "\n\n".join(part for part in (background, history) if part) or None
        place = workspace or self.workspace(chat_id)
        record = self.runs.start(
            self.definition(model_key, {**entry, "context_length": context_length, "blender": blender,
                                        "blender_preset": blender_preset, "skill_context": skill_context}),
            message, title=entry["title"], project=self._project(chat_id),
            workspace=place, protect_existing=protect_existing, source=source,
            context=context, approval=approval, keep_models=True, read_roots=roots, blender_enabled=blender,
            images=images, blender_review=bool(blender and blender_preset),
        )
        # Where the last message wrote, so the interface can say it and open it.
        self.db.kv_set(self.namespace, chat_id, {**entry, "model_key": model_key, "source": source, "approval": approval,
                                                 "workspace": place, "context_length": context_length, "blender": blender,
                                                 "blender_preset": blender_preset, "ecc_ids": selected,
                                                 "blender_workspace": place if blender else entry.get("blender_workspace"), "updated_at": utcnow()})
        return record
