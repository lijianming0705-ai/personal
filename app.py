from __future__ import annotations

import argparse
import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import Body, FastAPI, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import agy_provider
import cpm_engine
import db
import decision_engine
import risk_engine
import rag_engine
import seed

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    conn = db.get_connection()
    try:
        with db.transaction(conn):
            seed.sync_workspace_docs(conn)
            seed.ensure_demo_seed(conn)
    finally:
        conn.close()
    yield


app = FastAPI(
    title="5000 Days — Personal Life Project & Energy Super-Mentor",
    version="1.0.0",
    lifespan=lifespan,
)

if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.exception_handler(db.AppError)
async def app_error_handler(_request: Request, exc: db.AppError) -> JSONResponse:
    payload: dict[str, Any] = {
        "detail": exc.detail,
        "code": exc.code,
    }
    if exc.extra:
        payload.update(exc.extra)
    return JSONResponse(status_code=exc.status_code, content=payload)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_conn():
    return db.get_connection()


def _compute_project_workflow(conn, project_id: str) -> dict[str, Any]:
    nodes = db.list_workflow_nodes(conn, project_id)
    energy_summary = db.get_energy_logs_and_summary(conn, days=14)["summary"]
    profile = db.get_profile_and_countdown(conn)["profile"]
    return cpm_engine.compute_cpm_and_ccpm(
        nodes,
        latest_energy_composite=energy_summary["composite_energy_score"],
        burnout_risk=energy_summary["burnout_risk"],
        daily_deep_work_budget_hours=float(profile["daily_deep_work_budget_hours"]),
    )


MAX_UPLOAD_BYTES = 2 * 1024 * 1024
ALLOWED_UPLOAD_EXTENSIONS = (".md", ".txt", ".json", ".csv")


def _validate_workflow_metrics(
    payload: dict[str, Any], existing: dict[str, Any] | None = None
) -> None:
    if payload.get("duration_days") is not None and float(payload["duration_days"]) <= 0:
        raise db.AppError(
            400, "duration_days must be greater than 0.", "INVALID_WORKFLOW_METRICS"
        )
    if payload.get("actual_days") is not None and float(payload["actual_days"]) < 0:
        raise db.AppError(
            400, "actual_days cannot be negative.", "INVALID_WORKFLOW_METRICS"
        )
    if payload.get("rcf_multiplier") is not None and float(payload["rcf_multiplier"]) <= 0:
        raise db.AppError(
            400, "rcf_multiplier must be greater than 0.", "INVALID_WORKFLOW_METRICS"
        )
    if payload.get("required_peak_blocks") is not None and int(payload["required_peak_blocks"]) < 0:
        raise db.AppError(
            400, "required_peak_blocks cannot be negative.", "INVALID_WORKFLOW_METRICS"
        )
    if payload.get("energy_cost") is not None and not (1 <= int(payload["energy_cost"]) <= 10):
        raise db.AppError(
            400, "energy_cost must be between 1 and 10.", "INVALID_WORKFLOW_METRICS"
        )

    for key in ("o_days", "m_days", "p_days"):
        if payload.get(key) is not None and float(payload[key]) <= 0:
            raise db.AppError(
                400, f"{key} must be greater than 0.", "INVALID_WORKFLOW_METRICS"
            )

    has_pert = any(payload.get(k) is not None for k in ("o_days", "m_days", "p_days"))
    if has_pert:
        o_val = (
            float(payload["o_days"])
            if payload.get("o_days") is not None
            else (float(existing["o_days"]) if existing else None)
        )
        m_val = (
            float(payload["m_days"])
            if payload.get("m_days") is not None
            else (float(existing["m_days"]) if existing else None)
        )
        p_val = (
            float(payload["p_days"])
            if payload.get("p_days") is not None
            else (float(existing["p_days"]) if existing else None)
        )
        if o_val is not None and m_val is not None and o_val > m_val:
            raise db.AppError(
                400,
                "PERT estimates must satisfy o_days <= m_days.",
                "INVALID_WORKFLOW_METRICS",
            )
        if m_val is not None and p_val is not None and m_val > p_val:
            raise db.AppError(
                400,
                "PERT estimates must satisfy m_days <= p_days.",
                "INVALID_WORKFLOW_METRICS",
            )
        if o_val is not None and p_val is not None and o_val > p_val:
            raise db.AppError(
                400,
                "PERT estimates must satisfy o_days <= p_days.",
                "INVALID_WORKFLOW_METRICS",
            )


async def _build_status_payload(conn) -> dict[str, Any]:
    cfg = decision_engine.load_runtime_config()
    custom_bin = cfg.get("agy_binary_path") or ""
    agy_bin = agy_provider.resolve_agy_binary(custom_bin or None)
    agy_avail = agy_bin is not None
    force_local = bool(cfg.get("force_local_ai"))
    mode = (
        "local_demo"
        if (force_local or cfg.get("provider") == "local_demo" or not agy_avail)
        else "antigravity_cli"
    )
    agy_models = await asyncio.to_thread(agy_provider.list_agy_models, custom_bin or None)
    docs_count = int(conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
    qa_count = int(conn.execute("SELECT COUNT(*) FROM qa_archive").fetchone()[0])
    chunks_count = int(conn.execute("SELECT COUNT(*) FROM rag_chunks").fetchone()[0])

    return {
        "mode": mode,
        "provider": cfg.get("provider", "antigravity_cli"),
        "model": agy_provider.normalize_agy_model(cfg.get("model")),
        "agy_available": agy_avail,
        "agy_binary": agy_bin or "",
        "agy_models": agy_models,
        "agy_effort": cfg.get("agy_effort", ""),
        "force_local_ai": force_local,
        "docs_count": docs_count,
        "qa_count": qa_count,
        "chunks_count": chunks_count,
    }


def _sse_line(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class ConfigUpdateReq(BaseModel):
    provider: str | None = None
    model: str | None = None
    agy_effort: str | None = None
    force_local_ai: bool | None = None
    timeout_s: int | None = None


class ProfileUpdateReq(BaseModel):
    display_name: str | None = None
    birth_date: str | None = None
    horizon_title: str | None = None
    horizon_start_date: str | None = None
    horizon_days: int | None = None
    daily_deep_work_budget_hours: float | None = None
    max_active_projects: int | None = None
    locale: str | None = None


class EnergyLogCreateReq(BaseModel):
    log_date: str | None = None
    physical_energy: int
    mental_focus: int
    emotional_calm: int
    sleep_hours: float
    cognitive_load: int
    deep_work_hours: float = 0.0
    mood_tag: str = "steady"
    notes: str = ""


class ProjectCreateReq(BaseModel):
    title: str
    vision: str
    not_do_list: str = ""
    target_days: int = 90
    energy_requirement: str = "medium"
    status: str = "active"
    priority_rank: int = 1
    seed_starter_workflow: bool = False


class ProjectPatchReq(BaseModel):
    title: str | None = None
    vision: str | None = None
    not_do_list: str | None = None
    status: str | None = None
    current_stage: int | None = None
    target_days: int | None = None
    energy_requirement: str | None = None
    priority_rank: int | None = None


class ChecklistPatchReq(BaseModel):
    is_checked: bool | int | None = None
    evidence_note: str | None = None


class ChecklistAddReq(BaseModel):
    stage_num: int = 1
    title: str
    code: str = ""
    check_type: str = "Do-Confirm"
    guidance_tip: str = ""
    blindspot_trap: str = ""
    evidence_required: str = ""
    gate_severity: str = "WARNING"
    is_critical_gate: bool | int | None = None


class AdvanceStageReq(BaseModel):
    force: bool = False


class MentorAskReq(BaseModel):
    stage_num: int = 1
    question: str
    model: str | None = None
    force_demo: bool = False
    locale: str = "zh-CN"


class DocumentCreateReq(BaseModel):
    project_id: str | None = None
    stage_num: int = 0
    title: str
    doc_type: str = "markdown"
    content: str
    source_ref: str = ""
    tags: list[str] = Field(default_factory=list)


class DocumentUpdateReq(BaseModel):
    title: str | None = None
    content: str | None = None
    doc_type: str | None = None
    stage_num: int | None = None
    tags: list[str] | None = None


class WorkflowNodeCreateReq(BaseModel):
    stage_num: int = 1
    title: str
    description: str = ""
    duration_days: float | None = None
    o_days: float | None = None
    m_days: float | None = None
    p_days: float | None = None
    actual_days: float | None = None
    rcf_multiplier: float | None = 1.35
    cognitive_load: str = "medium"
    required_peak_blocks: int = 2
    energy_cost: int = 5
    status: str = "todo"
    dependencies: list[str] = Field(default_factory=list)
    owner_note: str = ""


class WorkflowNodePatchReq(BaseModel):
    stage_num: int | None = None
    title: str | None = None
    description: str | None = None
    duration_days: float | None = None
    o_days: float | None = None
    m_days: float | None = None
    p_days: float | None = None
    actual_days: float | None = None
    rcf_multiplier: float | None = None
    cognitive_load: str | None = None
    required_peak_blocks: int | None = None
    energy_cost: int | None = None
    status: str | None = None
    dependencies: list[str] | None = None
    owner_note: str | None = None


class RiskAckReq(BaseModel):
    acknowledged: bool = True


class DecisionStreamReq(BaseModel):
    prompt: str
    stage_num: int | None = None
    user_prior_hypothesis: str = ""
    stop_loss_gates: list[Any] = Field(default_factory=list)
    pre_mortem_causes: list[str] = Field(default_factory=list)
    force_demo: bool = False
    model: str | None = None
    locale: str = "zh-CN"


# ---------------------------------------------------------------------------
# SPA Root & System Status
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
async def serve_spa():
    index_path = STATIC_DIR / "index.html"
    if not index_path.is_file():
        raise db.AppError(404, "Frontend static/index.html not found.", "SPA_NOT_FOUND")
    return FileResponse(str(index_path), media_type="text/html")


@app.get("/favicon.ico", include_in_schema=False)
async def serve_favicon():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="14" fill="#171A20"/>'
        '<rect x="6" y="6" width="52" height="52" rx="10" fill="none" stroke="#3E6AE1" stroke-width="3"/>'
        '<text x="32" y="40" text-anchor="middle" font-family="system-ui,-apple-system,sans-serif" '
        'font-size="22" font-weight="700" fill="#FFFFFF">5K</text>'
        '</svg>'
    )
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/status")
async def api_status():
    conn = _get_conn()
    try:
        return await _build_status_payload(conn)
    finally:
        conn.close()


@app.post("/api/config")
async def api_update_config(req: ConfigUpdateReq):
    decision_engine.save_runtime_config(req.model_dump(exclude_none=True))
    conn = _get_conn()
    try:
        return await _build_status_payload(conn)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Profile & Energy Telemetry
# ---------------------------------------------------------------------------

@app.get("/api/profile/countdown")
async def api_profile_countdown():
    conn = _get_conn()
    try:
        return db.get_profile_and_countdown(conn)
    finally:
        conn.close()


@app.put("/api/profile")
async def api_update_profile(req: ProfileUpdateReq):
    conn = _get_conn()
    try:
        return db.update_profile(conn, req.model_dump(exclude_none=True))
    finally:
        conn.close()


@app.get("/api/energy")
async def api_get_energy(days: int = Query(default=14, ge=1, le=365)):
    conn = _get_conn()
    try:
        return db.get_energy_logs_and_summary(conn, days=days)
    finally:
        conn.close()


@app.post("/api/energy", status_code=201)
async def api_post_energy(req: EnergyLogCreateReq):
    conn = _get_conn()
    try:
        return db.log_energy(conn, req.model_dump())
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Projects & Stage Checklists
# ---------------------------------------------------------------------------

@app.get("/api/projects")
async def api_list_projects(status: str | None = Query(default=None)):
    conn = _get_conn()
    try:
        items = db.list_projects(conn, status=status or None)
        return {"items": items}
    finally:
        conn.close()


@app.post("/api/projects", status_code=201)
async def api_create_project(req: ProjectCreateReq):
    conn = _get_conn()
    try:
        return db.create_project(conn, req.model_dump())
    finally:
        conn.close()


@app.get("/api/projects/{project_id}")
async def api_get_project_bundle(project_id: str):
    conn = _get_conn()
    try:
        project = db.get_project(conn, project_id)
        stages = db.get_project_stages(conn, project_id)
        checklist_items = [item for s in stages for item in s["items"]]
        documents = db.list_documents(conn, project_id=project_id, include_global=True)
        qa_archive = db.list_qa_entries(conn, project_id)
        workflow = _compute_project_workflow(conn, project_id)
        risks = db.list_project_risks(conn, project_id)
        decisions = db.list_project_decisions(conn, project_id)
        return {
            "project": project,
            "stages": stages,
            "checklist_items": checklist_items,
            "documents": documents,
            "qa_archive": qa_archive,
            "workflow": workflow,
            "risks": risks,
            "decisions": decisions,
        }
    finally:
        conn.close()


@app.patch("/api/projects/{project_id}")
async def api_patch_project(project_id: str, req: ProjectPatchReq):
    conn = _get_conn()
    try:
        return db.update_project(conn, project_id, req.model_dump(exclude_none=True))
    finally:
        conn.close()


@app.delete("/api/projects/{project_id}")
async def api_delete_project(project_id: str):
    conn = _get_conn()
    try:
        db.delete_project(conn, project_id)
        return {"ok": True}
    finally:
        conn.close()


@app.get("/api/projects/{project_id}/stages")
async def api_project_stages(project_id: str):
    conn = _get_conn()
    try:
        return {"stages": db.get_project_stages(conn, project_id)}
    finally:
        conn.close()


@app.patch("/api/checklists/{item_id}")
async def api_patch_checklist(item_id: str, req: ChecklistPatchReq):
    conn = _get_conn()
    try:
        return db.update_checklist_item(
            conn,
            item_id,
            is_checked=req.is_checked,
            evidence_note=req.evidence_note,
        )
    finally:
        conn.close()


@app.post("/api/projects/{project_id}/checklists", status_code=201)
async def api_add_checklist(project_id: str, req: ChecklistAddReq):
    conn = _get_conn()
    try:
        return db.add_checklist_item(conn, project_id, req.model_dump())
    finally:
        conn.close()


@app.post("/api/projects/{project_id}/advance-stage")
async def api_advance_stage(
    project_id: str,
    req: AdvanceStageReq | None = Body(default=None),
):
    conn = _get_conn()
    try:
        force = bool(req.force) if req is not None else False
        return db.advance_project_stage(conn, project_id, force=force)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Super Mentor Q&A (SSE) & Q&A Archive
# ---------------------------------------------------------------------------

@app.post("/api/projects/{project_id}/mentor/ask/stream")
async def api_mentor_ask_stream(project_id: str, req: MentorAskReq):
    if not (req.question or "").strip():
        raise db.AppError(400, "Question cannot be empty.", "INVALID_QUESTION")
    conn = _get_conn()
    try:
        db.get_project(conn, project_id)
    finally:
        conn.close()

    async def event_generator():
        stream_conn = _get_conn()
        try:
            async for evt in decision_engine.stream_mentor_ask(
                stream_conn,
                project_id=project_id,
                stage_num=req.stage_num,
                question=req.question,
                model=req.model,
                force_demo=req.force_demo,
                locale=req.locale,
            ):
                yield _sse_line(evt)
        except db.AppError as exc:
            yield _sse_line({"type": "error", "message": exc.detail, "code": exc.code})
        except Exception as exc:
            yield _sse_line({"type": "error", "message": str(exc)})
        finally:
            stream_conn.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/projects/{project_id}/qa")
async def api_list_qa(
    project_id: str,
    stage_num: int | None = Query(default=None, ge=1, le=6),
):
    conn = _get_conn()
    try:
        return {"items": db.list_qa_entries(conn, project_id, stage_num=stage_num)}
    finally:
        conn.close()


@app.delete("/api/qa/{qa_id}")
async def api_delete_qa(qa_id: str):
    conn = _get_conn()
    try:
        db.delete_qa_entry(conn, qa_id)
        return {"ok": True}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Stage Documents & Global Hybrid RAG
# ---------------------------------------------------------------------------

@app.get("/api/documents")
async def api_list_documents(
    project_id: str | None = Query(default=None),
    stage_num: int | None = Query(default=None, ge=0, le=6),
    include_global: bool = Query(default=False),
):
    conn = _get_conn()
    try:
        items = db.list_documents(
            conn,
            project_id=project_id or None,
            stage_num=stage_num,
            include_global=include_global,
        )
        return {"items": items}
    finally:
        conn.close()


@app.post("/api/documents", status_code=201)
async def api_create_document(req: DocumentCreateReq):
    conn = _get_conn()
    try:
        return db.create_document(conn, req.model_dump())
    finally:
        conn.close()


@app.post("/api/documents/upload", status_code=201)
async def api_upload_document(
    file: UploadFile = File(...),
    project_id: str | None = Form(default=None),
    stage_num: int = Form(default=1),
    title: str = Form(default=""),
    doc_type: str = Form(default="markdown"),
):
    safe_name = Path(file.filename or "upload.txt").name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise db.AppError(
            400,
            f"Unsupported file extension '{ext or '(none)'}'. Allowed: .md, .txt, .json, .csv",
            "UNSUPPORTED_FILE_TYPE",
        )
    raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise db.AppError(
            413,
            f"Uploaded file exceeds maximum allowed size ({MAX_UPLOAD_BYTES} bytes).",
            "FILE_TOO_LARGE",
        )
    if b"\x00" in raw_bytes:
        raise db.AppError(
            400,
            "Binary files containing NUL bytes are not allowed.",
            "INVALID_FILE_ENCODING",
        )
    try:
        content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise db.AppError(
            400,
            "Uploaded file must be valid UTF-8 text.",
            "INVALID_FILE_ENCODING",
        ) from exc

    doc_title = (title or "").strip() or Path(safe_name).stem
    conn = _get_conn()
    try:
        return db.create_document(
            conn,
            {
                "project_id": project_id if (project_id and project_id.strip()) else None,
                "stage_num": stage_num,
                "title": doc_title,
                "doc_type": doc_type or "markdown",
                "content": content,
                "source_ref": safe_name,
                "tags": ["upload", ext.lstrip(".")],
            },
        )
    finally:
        conn.close()


@app.put("/api/documents/{doc_id}")
async def api_update_document(doc_id: str, req: DocumentUpdateReq):
    conn = _get_conn()
    try:
        return db.update_document(conn, doc_id, req.model_dump(exclude_none=True))
    finally:
        conn.close()


@app.delete("/api/documents/{doc_id}")
async def api_delete_document(doc_id: str):
    conn = _get_conn()
    try:
        db.delete_document(conn, doc_id)
        return {"ok": True}
    finally:
        conn.close()


@app.get("/api/rag/search")
async def api_rag_search(
    q: str = Query(default=""),
    project_id: str | None = Query(default=None),
    stage_num: int | None = Query(default=None, ge=0, le=6),
    source_type: str | None = Query(default=None),
    include_global: bool = Query(default=False),
    limit: int = Query(default=8, ge=1, le=50),
):
    conn = _get_conn()
    try:
        results = rag_engine.search_rag(
            conn,
            query=q,
            project_id=project_id or None,
            stage_num=stage_num,
            source_type=source_type or None,
            limit=limit,
            include_global=include_global,
        )
        return {
            "query": q,
            "total_hits": len(results),
            "results": results,
        }
    finally:
        conn.close()


@app.post("/api/rag/sync-docs")
async def api_rag_sync_docs():
    conn = _get_conn()
    try:
        with db.transaction(conn):
            return seed.sync_workspace_docs(conn)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Workflow & Critical Path (CPM + PERT + CCPM)
# ---------------------------------------------------------------------------

@app.get("/api/projects/{project_id}/workflow")
async def api_get_workflow(project_id: str):
    conn = _get_conn()
    try:
        return _compute_project_workflow(conn, project_id)
    finally:
        conn.close()


@app.post("/api/projects/{project_id}/workflow/nodes", status_code=201)
async def api_create_workflow_node(project_id: str, req: WorkflowNodeCreateReq):
    payload = req.model_dump()
    _validate_workflow_metrics(payload)
    conn = _get_conn()
    try:
        node = db.create_workflow_node(conn, project_id, payload)
        workflow = _compute_project_workflow(conn, project_id)
        return {"node": node, "workflow": workflow}
    finally:
        conn.close()


@app.patch("/api/workflow/nodes/{node_id}")
async def api_patch_workflow_node(node_id: str, req: WorkflowNodePatchReq):
    conn = _get_conn()
    try:
        payload = req.model_dump(exclude_unset=True)
        row = conn.execute("SELECT * FROM workflow_nodes WHERE id = ?", (node_id,)).fetchone()
        if row is not None:
            _validate_workflow_metrics(payload, db._row_to_workflow_node(row))
        else:
            _validate_workflow_metrics(payload)
        node = db.update_workflow_node(conn, node_id, payload)
        workflow = _compute_project_workflow(conn, node["project_id"])
        return {"node": node, "workflow": workflow}
    finally:
        conn.close()


@app.delete("/api/workflow/nodes/{node_id}")
async def api_delete_workflow_node(node_id: str):
    conn = _get_conn()
    try:
        project_id = db.delete_workflow_node(conn, node_id)
        workflow = _compute_project_workflow(conn, project_id)
        return {"ok": True, "workflow": workflow}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Evidence-Grounded Risk Scanner
# ---------------------------------------------------------------------------

@app.get("/api/projects/{project_id}/risks")
async def api_list_risks(project_id: str):
    conn = _get_conn()
    try:
        return {"items": db.list_project_risks(conn, project_id)}
    finally:
        conn.close()


@app.post("/api/projects/{project_id}/risks/scan")
async def api_scan_risks(project_id: str):
    conn = _get_conn()
    try:
        return risk_engine.scan_project_risks(conn, project_id)
    finally:
        conn.close()


@app.patch("/api/risks/{risk_id}")
async def api_ack_risk(risk_id: str, req: RiskAckReq):
    conn = _get_conn()
    try:
        return db.acknowledge_risk(conn, risk_id, acknowledged=req.acknowledged)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Project Decision Fusion (SSE) & History
# ---------------------------------------------------------------------------

@app.post("/api/projects/{project_id}/decision/stream")
async def api_decision_stream(project_id: str, req: DecisionStreamReq):
    if not (req.prompt or "").strip():
        raise db.AppError(400, "Decision prompt cannot be empty.", "INVALID_DECISION")
    conn = _get_conn()
    try:
        db.get_project(conn, project_id)
    finally:
        conn.close()

    async def event_generator():
        stream_conn = _get_conn()
        try:
            async for evt in decision_engine.stream_project_decision(
                stream_conn,
                project_id=project_id,
                prompt=req.prompt,
                stage_num=req.stage_num,
                user_prior_hypothesis=req.user_prior_hypothesis,
                stop_loss_gates=req.stop_loss_gates,
                pre_mortem_causes=req.pre_mortem_causes,
                force_demo=req.force_demo,
                model=req.model,
                locale=req.locale,
            ):
                yield _sse_line(evt)
        except db.AppError as exc:
            yield _sse_line({"type": "error", "message": exc.detail, "code": exc.code})
        except Exception as exc:
            yield _sse_line({"type": "error", "message": str(exc)})
        finally:
            stream_conn.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/projects/{project_id}/decisions")
async def api_list_decisions(project_id: str):
    conn = _get_conn()
    try:
        return {"items": db.list_project_decisions(conn, project_id)}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CLI Entrypoint (supports start.bat: python app.py -gy --model ... --host ... --port ...)
# ---------------------------------------------------------------------------

def _parse_cli_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="5000 Days Workbench Server")
    parser.add_argument("-gy", "--antigravity", action="store_true", help="Prefer agy CLI provider")
    parser.add_argument("--local-only", action="store_true", help="Force local deterministic fallback")
    parser.add_argument("--model", default=None, help="Default agy model (e.g., gemini-4-neon-high)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host")
    parser.add_argument("--port", type=int, default=8770, help="Bind port")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_cli_args()
    if args.local_only:
        os.environ["FORCE_LOCAL_AI"] = "true"
    if args.model:
        os.environ["AGY_DEFAULT_MODEL"] = agy_provider.normalize_agy_model(args.model)
    if args.antigravity or args.model:
        cfg_updates: dict[str, Any] = {}
        if args.antigravity:
            cfg_updates["provider"] = "antigravity_cli"
        if args.model:
            cfg_updates["model"] = agy_provider.normalize_agy_model(args.model)
        if args.local_only:
            cfg_updates["force_local_ai"] = True
        try:
            decision_engine.save_runtime_config(cfg_updates)
        except Exception:
            pass

    uvicorn.run(app, host=args.host, port=args.port)
