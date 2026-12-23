"""Local dashboard and API (v9 FINAL: live-regions workspace + Live
Meeting + Deliverable Studio at /, classic engine dashboard at /engine,
AI Orchestra, file attachments, Document Privacy Lab).

Run: python3 main.py serve  ->  http://127.0.0.1:8000

Flow: first run asks for a company or agency name, then optional
profile details or Skip for the sample persona. POST /api/run builds a
plan only (0 tokens). POST /api/runs/<id>/approve starts execution in
the background inside the token budget; progress is saved after every
agent, so a refresh never loses the result. Approving a completed run
again returns the cached result with 0 new tokens. The final draft is
never sent without final approval.
"""

from __future__ import annotations

import base64
import binascii
import threading
from pathlib import Path

import json

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .agents import AGENTS, DEPARTMENTS, PROFILE
from .config import VERSION, Settings
from .connectors import (
    delete_connector,
    list_connectors,
    monday_create_item,
    save_connector,
    test_connector,
)
from .deliverables import (
    DELIVERABLES_DIR,
    generate_client_pitch,
    generate_invoice,
    generate_prd_frd,
    generate_report,
    generate_social_pack,
)
from .multitask import TEMPLATES, approve_batch, create_batch, daily_brief, export_backup, parse_tasks
from .documents import extract_text
from .memory import add_memory, delete_memory, list_memories, search_memories, train_from_file
from .orchestrator import execute_run, process_transcript, run_task
from .privacy import clean_document, scan_document
from .prompts import meeting_brief
from .router import route
from .skills import list_skills, load_skill
from .storage import RunStore
from .tools import send_email, web_search
from .workspace import load_workspace, save_workspace

settings = Settings.from_env()
app = FastAPI(title="Agent Agency", version=VERSION)
_RUNNING: set[int] = set()
_RUNNING_LOCK = threading.Lock()
STATIC = Path(__file__).resolve().parent / "static" / "index.html"
ENGINE = Path(__file__).resolve().parent / "static" / "engine.html"
WORKSPACE = Path(__file__).resolve().parent / "static" / "workspace.html"


class AttachmentIn(BaseModel):
    name: str = "file"
    kind: str = ""
    words: int = 0
    text: str = ""


class TaskIn(BaseModel):
    task: str
    live: bool = False
    disabled: list[str] | None = None
    attachments: list[AttachmentIn] = []


class FileIn(BaseModel):
    name: str = "file"
    data_base64: str = ""


class MultiIn(BaseModel):
    tasks: list[str] = []
    text: str = ""
    priority: str = "normal"
    client: str = ""
    approve: bool = False


class ApproveAllIn(BaseModel):
    run_ids: list[int] = []
    batch_id: str = ""


class TranscriptIn(BaseModel):
    transcript: str
    live: bool = False


class WorkspaceIn(BaseModel):
    company: str = ""
    profile: str = ""
    profile_label: str = ""
    disabled: list[str] | None = None


class MemoryIn(BaseModel):
    title: str
    content: str
    category: str = "knowledge"
    tags: str = ""
    agents: list[str] = []


class TrainIn(BaseModel):
    rating: str = "useful"
    note: str = ""
    task: str = ""
    agents: list[str] = []


class WebSearchIn(BaseModel):
    query: str
    approved: bool = False
    max_results: int = 5


class EmailIn(BaseModel):
    to: str
    subject: str = "Agent Agency Deliverable"
    body: str
    confirm: bool = False


class DeliverableIn(BaseModel):
    kind: str = "social"
    topic: str = ""
    platform: str = "linkedin"
    project: str = ""
    client: str = ""
    summary: str = ""
    items: list[dict] = []
    data_points: list[dict] = []
    source_text: str = ""
    service: str = ""
    calendly_url: str = ""
    cta: str = "Book a discovery call"
    primary: str = "#0b7a5c"
    secondary: str = "#0c1824"


class ConnectorIn(BaseModel):
    api_key: str | None = None
    config: dict = {}


class MondayItemIn(BaseModel):
    item_name: str
    board_id: str = ""


def _blank(text: str) -> JSONResponse | None:
    if text.strip():
        return None
    return JSONResponse(
        {"error": "Write a task first, then create the plan."}, status_code=422
    )


@app.get("/")
def dashboard():
    return FileResponse(STATIC)


@app.get("/workspace")
def workspace_dashboard():
    """Live Meeting workspace: proof & plan, streaming team, Result Vault."""
    return FileResponse(WORKSPACE)


@app.get("/engine")
def engine_dashboard():
    """Classic v7 engine dashboard: real LLM runs, history, server clean."""
    return FileResponse(ENGINE)


@app.get("/api/health")
def health():
    workspace = load_workspace(settings.database_path)
    skills = list_skills()
    return {
        "ok": True,
        "version": VERSION,
        "dashboard": "workspace",
        "agents": len(AGENTS),
        "skills_loaded": sum(1 for s in skills if s.get("exists")),
        "departments": DEPARTMENTS,
        "company": workspace["company"],
        "configured": workspace["configured"],
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model(),
        "llm_ready": settings.llm_ready(),
        "quality_mode": settings.quality_mode,
        "token_budget": settings.token_budget,
        "plan_tokens": 0,
        "features": [
            "skills_loader",
            "studio_routing",
            "qa_scoring",
            "html_privacy_clean",
            "engine_bridge",
            "self_training_memory",
            "live_activity_inspector",
            "result_charts",
            "web_search",
            "email_dispatch",
            "deliverable_generator",
            "social_graphics",
            "prd_frd_generator",
            "file_self_training",
            "calendly_booking",
            "real_connectors",
            "monday_graphql",
            "result_vault",
            "live_api_connections",
            "agents_84",
            "platform_exact_social_packs",
        ],
    }


@app.get("/api/workspace")
def get_workspace():
    return load_workspace(settings.database_path)


@app.post("/api/workspace")
def post_workspace(body: WorkspaceIn):
    if not body.company.strip() and body.disabled is None:
        return JSONResponse(
            {"error": "Write your agency or company name to continue."}, status_code=422
        )
    return save_workspace(
        settings.database_path,
        company=body.company,
        profile=body.profile,
        profile_label=body.profile_label,
        disabled=body.disabled,
    )


@app.get("/api/profile")
def profile():
    return PROFILE


@app.get("/api/agents")
def agents():
    workspace = load_workspace(settings.database_path)
    disabled = set(workspace.get("disabled", []))
    return [dict(agent, active=agent["id"] not in disabled) for agent in AGENTS]


@app.get("/api/skills")
def skills_index():
    """Return parsed SKILL.md metadata for all 84 agents."""
    return list_skills()


@app.get("/api/skills/{agent_id}")
def skill_detail(agent_id: str):
    """Return parsed SKILL.md details for one agent."""
    skill = load_skill(agent_id)
    if not skill.get("exists") and agent_id not in {a["id"] for a in AGENTS}:
        return JSONResponse({"error": "Skill not found"}, status_code=404)
    return skill


@app.post("/api/route")
def route_task(body: TaskIn):
    if (error := _blank(body.task)) is not None:
        return error
    workspace = load_workspace(settings.database_path)
    disabled = (
        body.disabled if body.disabled is not None else workspace.get("disabled", [])
    )
    team = route(body.task, disabled=disabled)
    return {"team": [a["name"] for a in team], "team_ids": [a["id"] for a in team]}


@app.post("/api/run")
def run(body: TaskIn):
    if (error := _blank(body.task)) is not None:
        return error
    return run_task(
        body.task,
        settings=settings,
        live=body.live,
        disabled=body.disabled,
        attachments=[a.model_dump() for a in body.attachments[:8]],
    )


def _decode_file(body: FileIn) -> bytes | JSONResponse:
    try:
        data = base64.b64decode(body.data_base64, validate=True)
    except (binascii.Error, ValueError):
        return JSONResponse({"error": "That file could not be read."}, status_code=422)
    if not data:
        return JSONResponse({"error": "Choose a file first."}, status_code=422)
    if len(data) > 25 * 1024 * 1024:
        return JSONResponse(
            {"error": "That file is over 25 MB. Attach a smaller copy."},
            status_code=422,
        )
    return data


@app.post("/api/files/extract")
def files_extract(body: FileIn):
    """Read an attached document locally; only its text joins the task."""
    data = _decode_file(body)
    if isinstance(data, JSONResponse):
        return data
    return extract_text(body.name, data)


@app.post("/api/privacy/scan")
def privacy_scan(body: FileIn):
    """Find metadata, hidden traces and style signals in a document."""
    data = _decode_file(body)
    if isinstance(data, JSONResponse):
        return data
    return scan_document(body.name, data)


@app.post("/api/privacy/clean")
def privacy_clean(body: FileIn):
    """Return a cleaned copy (base64) plus a before/after report."""
    data = _decode_file(body)
    if isinstance(data, JSONResponse):
        return data
    try:
        result = clean_document(body.name, data)
    except RuntimeError as exc:
        return JSONResponse({"error": str(exc)}, status_code=422)
    return {
        "filename": result["filename"],
        "data_base64": base64.b64encode(result["data"]).decode("ascii"),
        "report": result["report"],
        "before": result["before"],
        "after": result["after"],
    }


@app.post("/api/meet/brief")
def brief(body: TaskIn):
    if (error := _blank(body.task)) is not None:
        return error
    workspace = load_workspace(settings.database_path)
    team = route(body.task + " meeting agenda", disabled=workspace.get("disabled", []))
    return {
        "team": [a["name"] for a in team],
        "team_ids": [a["id"] for a in team],
        "brief_markdown": meeting_brief(
            body.task, team, company=workspace.get("company", "")
        ),
    }


@app.post("/api/meet/transcript")
def transcript(body: TranscriptIn):
    if (error := _blank(body.transcript)) is not None:
        return error
    return process_transcript(body.transcript, settings=settings, live=body.live)


@app.post("/api/multi")
def multi(body: MultiIn):
    """Plan many tasks at once (0 tokens). approve=true runs them in order."""
    text = body.text or "\n".join(body.tasks)
    tasks = parse_tasks(text, default_priority=body.priority, default_client=body.client)
    if not tasks:
        return JSONResponse(
            {"error": "Add at least one task, one per line."}, status_code=422
        )
    batch = create_batch(tasks, settings=settings)
    if body.approve:
        ids = [
            p["run_id"]
            for p in batch["plans"]
            if p.get("run_id") and not p.get("clarifying_question")
        ]
        outcome = approve_batch(ids, settings=settings)
        return {
            "batch_id": batch["batch_id"],
            "count": batch["count"],
            "plans": batch["plans"],
            "completed": len(outcome["completed"]),
            "skipped_needs_input": outcome["skipped_needs_input"],
            "failed": outcome["failed"],
            "report": outcome["report"],
        }
    return batch


@app.post("/api/approve-all")
def approve_all(body: ApproveAllIn):
    store = RunStore(settings.database_path)
    ids = body.run_ids or store.pending_ids(body.batch_id)
    if not ids:
        return {"completed": 0, "report": "Nothing is waiting for approval."}
    outcome = approve_batch(ids, settings=settings)
    return {
        "completed": len(outcome["completed"]),
        "skipped_needs_input": outcome["skipped_needs_input"],
        "failed": outcome["failed"],
        "report": outcome["report"],
    }


@app.get("/api/queue")
def queue():
    return RunStore(settings.database_path).queue()


@app.get("/api/templates")
def templates():
    return [{"name": name, "task": task} for name, task in TEMPLATES]


@app.get("/api/brief")
def brief_daily():
    return {"brief_markdown": daily_brief(settings)}


@app.get("/api/export")
def export():
    return JSONResponse(content=json.loads(export_backup(settings)))


@app.get("/api/history")
def history():
    return RunStore(settings.database_path).history()


@app.get("/api/runs/{run_id}")
def get_run(run_id: int):
    run = RunStore(settings.database_path).get_run(run_id)
    if run is None:
        return JSONResponse({"error": "Run not found"}, status_code=404)
    return run


@app.post("/api/runs/{run_id}/approve")
def approve(run_id: int):
    """Approve starts execution in the background; the dashboard polls."""
    store = RunStore(settings.database_path)
    run = store.get_run(run_id)
    if run is None:
        return JSONResponse(
            {"approved": False, "run_id": run_id, "error": "Run not found"},
            status_code=404,
        )
    result = run.get("result") or {}
    if result.get("clarifying_question"):
        return JSONResponse(
            {
                "approved": False,
                "run_id": run_id,
                "needs_input": True,
                "error": result["clarifying_question"],
            },
            status_code=422,
        )
    if run.get("status") == "completed_awaiting_final_approval":
        cached = execute_run(run_id, settings=settings)
        return {"approved": True, "running": False, "run_id": run_id, "result": cached}
    with _RUNNING_LOCK:
        if run_id in _RUNNING:
            return JSONResponse(
                {"approved": True, "running": True, "run_id": run_id}, status_code=202
            )
        _RUNNING.add(run_id)
    store.approve(run_id)

    def worker() -> None:
        try:
            execute_run(run_id, settings=settings)
        except Exception as exc:  # save a visible error, never silent
            try:
                latest = store.get_run(run_id)
                if latest:
                    data = latest.get("result") or {}
                    data["status"] = "execution_failed"
                    data["phase"] = "executed"
                    data["error"] = str(exc)
                    data["final_result"] = (
                        "# Final result\n\nExecution stopped: "
                        f"{exc}\n\nThe plan is saved. Approve and run "
                        "again; finished agents will not be charged "
                        "twice."
                    )
                    store.update_run(run_id, "execution_failed", data)
            except Exception:
                pass
        finally:
            with _RUNNING_LOCK:
                _RUNNING.discard(run_id)

    threading.Thread(
        target=worker, daemon=True, name=f"agent-agency-run-{run_id}"
    ).start()
    return JSONResponse(
        {"approved": True, "running": True, "run_id": run_id}, status_code=202
    )


@app.post("/api/runs/{run_id}/retry")
def retry_run(run_id: int):
    """Retry a failed or incomplete run, reusing already-completed agent steps."""
    return approve(run_id)


@app.get("/api/memory")
def get_memory(q: str = ""):
    """List saved & self-trained memories, or search by query."""
    if q.strip():
        return search_memories(settings.database_path, q, limit=20)
    return list_memories(settings.database_path, limit=50)


@app.post("/api/memory")
def post_memory(body: MemoryIn):
    """Save a knowledge item or preference into persistent memory."""
    try:
        return add_memory(
            settings.database_path,
            title=body.title,
            content=body.content,
            category=body.category,
            tags=body.tags,
            agents=body.agents,
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=422)


@app.post("/api/memory/train")
def train_memory(body: TrainIn):
    """Self-train the agency from user feedback or corrections."""
    note = body.note.strip() or ("Repeat successful approach." if body.rating == "useful" else "")
    if not note:
        return JSONResponse({"error": "Provide a training note or correction."}, status_code=422)
    title = (
        f"Self-trained ({body.rating}): {body.task[:60]}"
        if body.task
        else f"Self-trained rule ({body.rating})"
    )
    return add_memory(
        settings.database_path,
        title=title,
        content=note,
        category="self_trained",
        tags=body.rating,
        agents=body.agents,
    )


@app.delete("/api/memory/{memory_id}")
def remove_memory(memory_id: int):
    if not delete_memory(settings.database_path, memory_id):
        return JSONResponse({"error": "Memory not found"}, status_code=404)
    return {"deleted": True, "id": memory_id}


@app.post("/api/web/search")
def api_web_search(body: WebSearchIn):
    """Approval-gated internet search."""
    if not body.approved:
        return JSONResponse(
            {
                "ok": False,
                "status": "approval_required",
                "error": "Internet search requires explicit approval (approved=true).",
            },
            status_code=403,
        )
    return web_search(body.query, max_results=max(1, min(body.max_results, 10)))


@app.post("/api/actions/send-email")
def api_send_email(body: EmailIn):
    """Approval-gated email dispatch (SMTP or .eml draft)."""
    res = send_email(
        to=body.to,
        subject=body.subject,
        body=body.body,
        confirm=body.confirm,
    )
    if not res.get("ok") and res.get("status") == "approval_required":
        return JSONResponse(res, status_code=403)
    if not res.get("ok"):
        return JSONResponse(res, status_code=422)
    return res


@app.post("/api/memory/train-file")
def api_train_file(body: FileIn):
    """Upload a file and self-train persistent agency memory from its content."""
    data = _decode_file(body)
    if isinstance(data, JSONResponse):
        return data
    try:
        return train_from_file(settings.database_path, body.name, data)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=422)


@app.post("/api/deliverables/generate")
def api_generate_deliverable(body: DeliverableIn):
    """Generate real downloadable graphics, PRD/FRD, invoices, reports, or client pitches."""
    workspace = load_workspace(settings.database_path)
    company = str(workspace.get("company") or "Agent Agency")
    kind = (body.kind or "social").lower().strip()
    if kind in ("social", "graphic", "image"):
        return generate_social_pack(
            topic=body.topic or body.project or "Agency Update",
            platform=body.platform,
            brand_name=company,
            primary=body.primary,
            secondary=body.secondary,
            cta=body.cta,
            calendly_url=body.calendly_url,
        )
    if kind in ("prd", "frd", "frc"):
        return generate_prd_frd(
            project_name=body.project or body.topic or "Project Specification",
            summary=body.summary or body.topic,
            doc_type="FRD" if kind in ("frd", "frc") else "PRD & FRD",
            company=company,
        )
    if kind == "invoice":
        return generate_invoice(
            client_name=body.client or "Client",
            project_name=body.project or body.topic or "Agency Services",
            items=body.items or None,
            company=company,
        )
    if kind == "report":
        return generate_report(
            title=body.topic or body.project or "Executive Data Report",
            data_points=body.data_points or None,
            source_text=body.source_text or body.summary,
            company=company,
        )
    if kind in ("pitch", "client", "booking", "calendly"):
        return generate_client_pitch(
            client_or_niche=body.client or body.topic or "Target Clients",
            service=body.service or body.project or "AI & Digital Delivery",
            calendly_url=body.calendly_url,
            company=company,
        )
    return JSONResponse({"error": f"Unknown deliverable kind: {kind}"}, status_code=422)


@app.get("/api/deliverables/download/{filename}")
def api_download_deliverable(filename: str):
    """Safely download a generated deliverable file."""
    safe_name = Path(filename).name
    target = (DELIVERABLES_DIR / safe_name).resolve()
    if not str(target).startswith(str(DELIVERABLES_DIR.resolve())) or not target.exists():
        return JSONResponse({"error": "Deliverable file not found"}, status_code=404)
    return FileResponse(target, filename=safe_name)


@app.get("/api/connectors")
def api_list_connectors():
    """Return all supported platform connectors with masked API key status."""
    return list_connectors(settings.database_path)


@app.post("/api/connectors/{connector_id}")
def api_save_connector(connector_id: str, body: ConnectorIn):
    """Save an API key/token or webhook URL for a platform (stored locally)."""
    try:
        return save_connector(
            settings.database_path,
            connector_id,
            api_key=body.api_key,
            config=body.config,
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)


@app.post("/api/connectors/{connector_id}/test")
def api_test_connector(connector_id: str):
    """Verify the saved API key against the platform's live auth endpoint."""
    try:
        res = test_connector(settings.database_path, connector_id)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return res if res.get("ok") else JSONResponse(res, status_code=422)


@app.delete("/api/connectors/{connector_id}")
def api_delete_connector(connector_id: str):
    """Disconnect a platform and wipe its locally stored credentials."""
    delete_connector(settings.database_path, connector_id)
    return {"disconnected": True, "id": connector_id}


@app.post("/api/connectors/monday/create-item")
def api_monday_create_item(body: MondayItemIn):
    """Create a real item in a connected Monday.com board via GraphQL."""
    res = monday_create_item(settings.database_path, body.item_name, board_id=body.board_id)
    return res if res.get("ok") else JSONResponse(res, status_code=422)
