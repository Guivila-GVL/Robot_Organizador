import os
import shutil
import logging
from typing import Optional, List
from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from datetime import datetime

from app.database import init_db, get_db_connection
from app.services.telegram_service import (
    send_telegram_message,
    send_telegram_photo,
    notify_task_milestone,
    get_setting,
    set_setting
)
from app.services.service_hub import (
    get_services_status,
    open_all_services_in_browser,
    start_local_service,
    open_url_in_system_browser,
    open_project_resource,
    get_combined_service_monitor,
    get_esios_live_status,
    trigger_esios_update,
    _extract_git_remote_url
)
from app.services.project_scanner import scan_and_seed_projects, smart_breakdown_task
from app.services.milestone_checker import check_and_complete_task
from app.services.watchdog_service import get_watchdog_status, build_agent_prompt_for_task, move_model_in_sequence, clear_model_exhausted
from app.services.execution_queue import (
    launch_task,
    pause_task,
    update_task_progress,
    get_launched_queue,
    reorder_queue_task
)
from app.services.queue_runner import (
    start_queue_runner,
    stop_queue_runner,
    get_runner_status
)
from app.services.activity_logger import log_activity
from app.services.change_tracker import (
    get_recent_git_commits,
    match_task_to_commit,
    build_change_links,
    get_commit_diff_detail,
    build_change_outcome,
)


class _QuietPollingAccessFilter(logging.Filter):
    """Evita que el polling periódico de la UI sature server_8002.log y tape los logs reales."""
    NOISY_PATHS = (
        "GET /api/services/monitor",
        "GET /api/services ",
        "GET /api/services/esios/status",
        "GET /api/watchdog/status",
        "GET /api/queue ",
        "GET /api/queue/runner-status",
        "GET /api/projects",
        "GET / "
    )

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        if " 200" in msg and any(p in msg for p in self.NOISY_PATHS):
            return False
        return True

app = FastAPI(title="JARVIS · Gestión Inteligente de Proyectos 2026", version="1.2.0")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")

os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(os.path.join(STATIC_DIR, "css"), exist_ok=True)
os.makedirs(os.path.join(STATIC_DIR, "js"), exist_ok=True)
os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(UPLOADS_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

templates = Jinja2Templates(directory=TEMPLATES_DIR)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    logging.getLogger("uvicorn.access").addFilter(_QuietPollingAccessFilter())
    init_db()
    scan_and_seed_projects()
    try:
        from app.services.model_selector import recalibrate_pending_unmodified_models
        recalibrate_pending_unmodified_models()
    except Exception:
        pass
    try:
        from app.services.watchdog_service import refresh_quota_snapshot, start_quota_monitor
        wd = refresh_quota_snapshot(reason="inicio JARVIS", reprioritize=True)
        top_m = wd["models"][0]["name"] if wd.get("models") else wd.get("active_model")
        log_activity("WATCHDOG", f"🔄 Secuencia de modelos priorizada al inicio de JARVIS (#1: {top_m}).")
        start_quota_monitor()
        log_activity("WATCHDOG", "🛰️ Monitor periódico de recuperación de cuota iniciado (cada 5 min).")
    except Exception as _e_wd:
        log_activity("WATCHDOG", f"⚠️ Aviso al priorizar modelos en inicio: {_e_wd}")
    try:
        from app.services.telegram_bot_listener import start_listener
        start_listener()
        log_activity("TELEGRAM", "🤖 Listener interactivo de Telegram iniciado (comentarios post-tarea, /menu y /resumen).")
    except Exception as _e_tg:
        log_activity("TELEGRAM", f"⚠️ Aviso al iniciar listener de Telegram: {_e_tg}")
    log_activity("ROBOT", "🟢 Servidor Robot Organizador (:8002) iniciado en segundo plano y conectado.")

# Models
class TaskCreate(BaseModel):
    project_id: str
    title: str
    description: Optional[str] = ""
    validation: Optional[str] = ""
    priority: Optional[str] = "media"
    milestone_type: Optional[str] = "manual"
    milestone_target: Optional[str] = ""
    milestone_description: Optional[str] = ""
    parent_task_id: Optional[int] = None
    is_subtask: Optional[bool] = False
    ai_proposal: Optional[str] = ""
    proposed_model: Optional[str] = ""
    selected_model: Optional[str] = ""
    model_selection_reason: Optional[str] = ""
    engine_mode: Optional[str] = "auto"

class TaskDecomposeItem(BaseModel):
    title: str
    description: Optional[str] = ""
    validation: Optional[str] = ""
    priority: Optional[str] = "media"
    milestone_type: Optional[str] = "manual"
    milestone_target: Optional[str] = ""
    milestone_description: Optional[str] = ""
    proposed_model: Optional[str] = ""
    selected_model: Optional[str] = ""
    model_selection_reason: Optional[str] = ""
    engine_mode: Optional[str] = "auto"

class TaskDecomposeRequest(BaseModel):
    project_id: str
    parent_task_id: Optional[int] = None
    original_prompt: Optional[str] = ""
    subtasks: List[TaskDecomposeItem]
    archive_parent: Optional[bool] = False

class SmartTaskCreate(BaseModel):
    project_id: str
    prompt: str
    selected_model: Optional[str] = ""
    auto_launch: Optional[bool] = False
    start_runner: Optional[bool] = False
    title: Optional[str] = None
    proposal: Optional[str] = None

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    validation: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    milestone_type: Optional[str] = None
    milestone_target: Optional[str] = None
    milestone_description: Optional[str] = None
    milestone_result: Optional[str] = None
    ai_proposal: Optional[str] = None
    proposed_model: Optional[str] = None
    selected_model: Optional[str] = None
    model_selection_reason: Optional[str] = None
    engine_mode: Optional[str] = None

class TaskLaunchRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    validation: Optional[str] = None
    priority: Optional[str] = None
    milestone_type: Optional[str] = None
    milestone_target: Optional[str] = None
    milestone_description: Optional[str] = None
    selected_model: Optional[str] = None
    engine_mode: Optional[str] = None
    start_runner: Optional[bool] = False

class ModelRecommendRequest(BaseModel):
    project_id: Optional[str] = ""
    title: Optional[str] = ""
    description: Optional[str] = ""
    validation: Optional[str] = ""
    priority: Optional[str] = "media"
    milestone_type: Optional[str] = "manual"
    ai_proposal: Optional[str] = ""
    engine_mode: Optional[str] = "auto"

class ModelUpdateRequest(BaseModel):
    selected_model: Optional[str] = ""
    reevaluate: Optional[bool] = False
    author: Optional[str] = "Usuario"
    engine_mode: Optional[str] = None

class CommentCreate(BaseModel):
    text: str
    author: Optional[str] = "Usuario"

class CheckRequest(BaseModel):
    comment: Optional[str] = ""
    force_status: Optional[str] = None
    image_url: Optional[str] = None
    protocols_verified: Optional[List[str]] = []

class ChangeConfirmRequest(BaseModel):
    confirmed: bool = True

class StatusNoteRequest(BaseModel):
    note: Optional[str] = ""

class ProgressUpdate(BaseModel):
    progress_pct: Optional[int] = None
    current_step: Optional[str] = None
    note: Optional[str] = None
    author: Optional[str] = "Agente"
    stage: Optional[str] = None
    notify_telegram: Optional[bool] = None

class ModelMoveRequest(BaseModel):
    model_name: str
    direction: str

class SettingsUpdate(BaseModel):
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    n8n_webhook_url: Optional[str] = None
    notify_telegram_enabled: Optional[str] = None
    notify_via_n8n: Optional[str] = None
    queue_timeout_external_min: Optional[str] = None
    queue_timeout_agy_min: Optional[str] = None
    queue_timeout_inactivity_min: Optional[str] = None

class ProjectNoteCreate(BaseModel):
    content: str
    title: Optional[str] = ""
    source: Optional[str] = "text"

class ProjectNoteUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    status: Optional[str] = None

class NoteConvertToTaskRequest(BaseModel):
    title: Optional[str] = None
    priority: Optional[str] = None
    validation: Optional[str] = ""
    auto_launch: Optional[bool] = False
    selected_model: Optional[str] = None

@app.middleware("http")
async def disable_browser_cache(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# Routes
@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "v": int(datetime.now().timestamp())
    })


@app.get("/mobile", response_class=HTMLResponse)
async def read_mobile(request: Request):
    return templates.TemplateResponse("mobile.html", {
        "request": request,
        "v": int(datetime.now().timestamp())
    })


@app.get("/sw-mobile.js")
async def read_mobile_sw():
    sw_path = os.path.join(STATIC_DIR, "sw-mobile.js")
    if not os.path.isfile(sw_path):
        raise HTTPException(status_code=404, detail="sw-mobile.js no encontrado")
    return FileResponse(
        sw_path,
        media_type="application/javascript",
        headers={
            "Service-Worker-Allowed": "/mobile",
            "Cache-Control": "no-cache",
        },
    )

@app.get("/api/projects")
async def get_projects():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.*,
            COUNT(t.id) as total_tasks,
            SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) as completed_tasks,
            SUM(CASE WHEN t.status = 'pending' THEN 1 ELSE 0 END) as pending_tasks,
            SUM(CASE WHEN t.status = 'in_progress' THEN 1 ELSE 0 END) as in_progress_tasks
        FROM projects p
        LEFT JOIN tasks t ON p.id = t.project_id
        GROUP BY p.id
        ORDER BY p.order_index ASC, p.id ASC
    """)
    rows = cursor.fetchall()
    conn.close()

    projects = []
    for r in rows:
        total = r["total_tasks"]
        completed = r["completed_tasks"] or 0
        pending = r["pending_tasks"] or 0
        in_progress = r["in_progress_tasks"] or 0
        active_tasks = pending + in_progress
        pct = int((completed / total * 100)) if total > 0 else 0
        projects.append({
            "id": r["id"],
            "name": r["name"],
            "folder_name": r["folder_name"],
            "folder_path": r["folder_path"],
            "category": r["category"],
            "icon": r["icon"],
            "color": r["color"],
            "port": r["port"],
            "url": r["url"],
            "description": r["description"],
            "onenote_url": r["onenote_url"] if "onenote_url" in r.keys() else None,
            "notebooklm_id": r["notebooklm_id"] if "notebooklm_id" in r.keys() else None,
            "notebooklm_url": r["notebooklm_url"] if "notebooklm_url" in r.keys() else None,
            "notebooklm_synced_at": r["notebooklm_synced_at"] if "notebooklm_synced_at" in r.keys() else None,
            "git_url": _extract_git_remote_url(r["folder_path"]),
            "total_tasks": total,
            "completed_tasks": completed,
            "pending_tasks": pending,
            "in_progress_tasks": in_progress,
            "active_tasks": active_tasks,
            "progress_percent": pct
        })
    return projects

@app.post("/api/projects/rescan")
async def rescan_projects():
    result = scan_and_seed_projects(force_reset=False)
    return result

@app.post("/api/projects/{project_id}/open-resource/{resource_key}")
async def open_project_resource_endpoint(project_id: str, resource_key: str, open_browser: bool = True):
    return open_project_resource(project_id, resource_key, open_browser=open_browser)

@app.get("/api/projects/{project_id}/summary")
async def get_project_summary_endpoint(project_id: str, use_llm: bool = True):
    """Resumen ejecutivo del proyecto (#536): estado real, docs, notas y próximos pasos."""
    from app.services.project_summary_service import build_project_summary
    import asyncio
    res = await asyncio.to_thread(build_project_summary, project_id, use_llm)
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("error", "Proyecto no encontrado"))
    return res

@app.post("/api/projects/{project_id}/sync-onenote")
async def sync_onenote_endpoint(project_id: str, force_next_steps: bool = False):
    from app.services.task_protocol import sync_onenote_project
    res = sync_onenote_project(project_id, force_next_steps=force_next_steps)
    return res

@app.post("/api/onenote/sync-all")
async def sync_all_onenote_endpoint(force_next_steps: bool = False):
    from app.services.task_protocol import sync_onenote_project
    res = sync_onenote_project("all", force_next_steps=force_next_steps)
    return res

@app.get("/api/onenote/consistency")
async def get_onenote_consistency_endpoint():
    import importlib
    import app.services.onenote_service as ons
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        ons = importlib.reload(ons)
    return ons.audit_all_projects_onenote_consistency(fix=False)

@app.post("/api/onenote/consistency/enforce")
async def enforce_onenote_consistency_endpoint():
    import importlib
    import app.services.onenote_service as ons
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        ons = importlib.reload(ons)
    return ons.audit_all_projects_onenote_consistency(fix=True)

@app.post("/api/projects/{project_id}/sync-notebooklm")
async def sync_notebooklm_endpoint(
    project_id: str,
    architecture_only: bool = False,
    force: bool = False,
    generate_infographic: bool = False
):
    from app.services.task_protocol import sync_notebooklm_project
    res = sync_notebooklm_project(
        project_id,
        architecture_only=architecture_only,
        force=force,
        generate_infographic=generate_infographic
    )
    return res

@app.get("/api/projects/{project_id}/architecture")
async def get_project_architecture_endpoint(project_id: str, refresh: bool = False):
    import re as _re
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    proj = cur.fetchone()
    conn.close()
    if not proj:
        raise HTTPException(status_code=404, detail=f"Proyecto '{project_id}' no encontrado")

    folder_path = proj["folder_path"]
    docs_dir = os.path.join(folder_path, "docs")
    arch_path = os.path.join(docs_dir, "ARQUITECTURA_PROCESO.md")

    if refresh or not os.path.exists(arch_path):
        from app.services.task_protocol import sync_notebooklm_project
        sync_notebooklm_project(project_id, architecture_only=True)

    markdown_text = ""
    if os.path.exists(arch_path):
        with open(arch_path, "r", encoding="utf-8", errors="ignore") as f:
            markdown_text = f.read()

    mermaid_match = _re.search(r"```mermaid\s*\n(.*?)\n```", markdown_text, _re.DOTALL)
    mermaid_code = mermaid_match.group(1).strip() if mermaid_match else ""

    image_url = None
    img_candidates = [
        os.path.join(docs_dir, cand)
        for cand in ("arquitectura_proceso.png", "arquitectura_proceso.jpg", "arquitectura_proceso.webp", "arquitectura_proceso.svg")
        if os.path.exists(os.path.join(docs_dir, cand))
    ]
    if img_candidates:
        newest_img = max(img_candidates, key=lambda p: os.path.getmtime(p))
        image_url = f"/api/projects/{project_id}/architecture/image?v={int(os.path.getmtime(newest_img))}"

    updated_at = ""
    if os.path.exists(arch_path):
        updated_at = datetime.fromtimestamp(os.path.getmtime(arch_path)).strftime("%d/%m/%Y %H:%M")

    return {
        "success": True,
        "project_id": project_id,
        "project_name": proj["name"],
        "arch_path": arch_path,
        "updated_at": updated_at,
        "mermaid": mermaid_code,
        "markdown": markdown_text,
        "image_url": image_url,
        "notebooklm_url": proj["notebooklm_url"] if "notebooklm_url" in proj.keys() else None,
        "notebooklm_synced_at": proj["notebooklm_synced_at"] if "notebooklm_synced_at" in proj.keys() else None,
    }

@app.get("/api/projects/{project_id}/architecture/image")
async def get_project_architecture_image(project_id: str):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT folder_path FROM projects WHERE id = ?", (project_id,))
    proj = cur.fetchone()
    conn.close()
    if not proj:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    docs_dir = os.path.join(proj["folder_path"], "docs")
    img_candidates = [
        os.path.join(docs_dir, cand)
        for cand in ("arquitectura_proceso.png", "arquitectura_proceso.jpg", "arquitectura_proceso.webp", "arquitectura_proceso.svg")
        if os.path.exists(os.path.join(docs_dir, cand))
    ]
    if img_candidates:
        newest_img = max(img_candidates, key=lambda p: os.path.getmtime(p))
        return FileResponse(newest_img)
    raise HTTPException(status_code=404, detail="No hay imagen de arquitectura en /docs")

@app.get("/api/projects/{project_id}/status-doc")
async def get_project_status_doc(project_id: str, refresh: bool = False):
    """Genera y devuelve el documento detallado y vivo de Estado Actual del proyecto."""
    import importlib
    import app.services.project_status as ps
    ps = importlib.reload(ps)
    conn = get_db_connection()
    try:
        res = ps.build_project_status_document(project_id, conn, refresh=refresh)
        if not res.get("success"):
            raise HTTPException(status_code=404, detail=res.get("detail", "Proyecto no encontrado"))
        return res
    finally:
        conn.close()

@app.post("/api/projects/{project_id}/status-note")
async def save_project_status_note_endpoint(project_id: str, req: StatusNoteRequest):
    """Guarda un comentario o nota ejecutiva en la cabecera de descripción del proyecto y regenera ESTADO_ACTUAL.md."""
    import importlib
    import app.services.project_status as ps
    ps = importlib.reload(ps)
    conn = get_db_connection()
    try:
        res = ps.save_project_status_note(project_id, req.note or "", conn)
        if not res.get("success"):
            raise HTTPException(status_code=404, detail=res.get("detail", "Proyecto no encontrado"))
        return res
    finally:
        conn.close()

@app.post("/api/projects/status-doc/refresh-all")
async def refresh_all_project_status_docs_endpoint():
    """Regenera docs/ESTADO_ACTUAL.md y los snapshots estáticos de todos los proyectos activos."""
    import importlib
    import app.services.project_status as ps
    ps = importlib.reload(ps)
    conn = get_db_connection()
    try:
        items = ps.refresh_all_projects_status_docs(conn=conn)
        return {"success": True, "count": len(items), "projects": [i.get("project_id") for i in items]}
    finally:
        conn.close()

@app.get("/api/projects/{project_id}/changes")
async def get_project_changes(project_id: str, limit: int = 30):
    """Seguimiento de cambios: últimas tareas completadas con enlaces a GitHub, OneNote, Docs y detalle de commit."""
    limit = max(1, min(int(limit), 200))
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, folder_path, onenote_url FROM projects WHERE id = ?", (project_id,))
        proj_row = cursor.fetchone()
        folder_path = proj_row["folder_path"] if proj_row else None
        onenote_url = (proj_row["onenote_url"] if (proj_row and "onenote_url" in proj_row.keys()) else None)
        git_url = _extract_git_remote_url(folder_path) if folder_path else None
        commits = get_recent_git_commits(folder_path, max_count=200) if folder_path else []
        project_links = build_change_links(git_url, onenote_url, None)

        cursor.execute(
            """SELECT * FROM tasks WHERE project_id = ? AND status = 'completed'
               ORDER BY COALESCE(completed_at, created_at) DESC, id DESC LIMIT ?""",
            (project_id, limit),
        )
        rows = cursor.fetchall()
        changes = []
        for r in rows:
            t = dict(r)
            cursor.execute("SELECT * FROM comments WHERE task_id = ? ORDER BY id ASC", (t["id"],))
            comments = [dict(c) for c in cursor.fetchall()]
            summary = (t.get("milestone_result") or "").strip()
            if not summary and comments:
                summary = (comments[-1].get("text") or "").strip()
            duration_min = None
            try:
                start = t.get("launched_at") or t.get("created_at")
                if start and t.get("completed_at"):
                    delta = datetime.fromisoformat(t["completed_at"]) - datetime.fromisoformat(start)
                    duration_min = max(0, int(delta.total_seconds() // 60))
            except Exception:
                pass

            matched_commit = match_task_to_commit(t, commits)
            commit_hash = (matched_commit.get("hash") if matched_commit else (t.get("commit_hash") or "")) or ""
            links = build_change_links(git_url, onenote_url, commit_hash)
            commit_url = (t.get("commit_url") or "").strip() or links["commit_url"]
            outcome = build_change_outcome(t, matched_commit=matched_commit, comments=comments)

            changes.append({
                "id": t["id"],
                "title": t["title"],
                "description": t.get("description") or "",
                "validation": t.get("validation") or t.get("milestone_description") or "",
                "summary": summary,
                "solution_summary": outcome["solution_summary"],
                "expected_behavior": outcome["expected_behavior"],
                "user_confirmed": bool(t.get("user_confirmed")),
                "user_confirmed_at": t.get("user_confirmed_at"),
                "result_image_url": t.get("result_image_url") or "",
                "priority": t.get("priority"),
                "proposed_model": t.get("proposed_model") or "",
                "selected_model": t.get("selected_model") or t.get("proposed_model") or "",
                "model_selection_reason": t.get("model_selection_reason") or "",
                "created_at": t.get("created_at"),
                "completed_at": t.get("completed_at"),
                "duration_min": duration_min,
                "comments_count": len(comments),
                "comments": comments,
                "commit_hash": commit_hash or None,
                "commit_short": (matched_commit.get("short_hash") if matched_commit else (commit_hash[:7] if commit_hash else None)),
                "commit_subject": matched_commit.get("subject") if matched_commit else None,
                "commit_date": matched_commit.get("date") if matched_commit else None,
                "commit_url": commit_url,
                "commits_url": links["commits_url"],
                "docs_hitos_url": links["docs_hitos_url"],
                "onenote_url": links["onenote_url"],
                "files_changed": matched_commit.get("files_changed", 0) if matched_commit else 0,
                "insertions": matched_commit.get("insertions", 0) if matched_commit else 0,
                "deletions": matched_commit.get("deletions", 0) if matched_commit else 0,
                "files": (matched_commit.get("files") or [])[:15] if matched_commit else [],
            })
        return {
            "project_id": project_id,
            "git_url": project_links["git_url"],
            "commits_url": project_links["commits_url"],
            "docs_hitos_url": project_links["docs_hitos_url"],
            "onenote_url": project_links["onenote_url"],
            "total": len(changes),
            "changes": changes,
        }
    finally:
        conn.close()


@app.get("/api/projects/{project_id}/changes/{task_id}/diff")
async def get_project_change_diff(project_id: str, task_id: int, max_lines: int = 260):
    """Detalle completo de un cambio: descripción, archivos tocados, diff de Git y enlaces directos."""
    max_lines = max(40, min(int(max_lines), 1000))
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, folder_path, onenote_url FROM projects WHERE id = ?", (project_id,))
        proj_row = cursor.fetchone()
        if not proj_row:
            raise HTTPException(status_code=404, detail="Proyecto no encontrado")

        cursor.execute("SELECT * FROM tasks WHERE id = ? AND project_id = ?", (task_id, project_id))
        task_row = cursor.fetchone()
        if not task_row:
            raise HTTPException(status_code=404, detail="Tarea no encontrada en este proyecto")

        t = dict(task_row)
        cursor.execute("SELECT * FROM comments WHERE task_id = ? ORDER BY id ASC", (task_id,))
        comments = [dict(c) for c in cursor.fetchall()]

        folder_path = proj_row["folder_path"]
        onenote_url = proj_row["onenote_url"] if "onenote_url" in proj_row.keys() else None
        git_url = _extract_git_remote_url(folder_path) if folder_path else None

        commit_hash = (t.get("commit_hash") or "").strip()
        if not commit_hash and folder_path:
            commits = get_recent_git_commits(folder_path, max_count=200)
            matched = match_task_to_commit(t, commits)
            if matched:
                commit_hash = matched.get("hash") or ""

        links = build_change_links(git_url, onenote_url, commit_hash)
        commit_url = (t.get("commit_url") or "").strip() or links["commit_url"]
        diff_info = get_commit_diff_detail(folder_path, commit_hash, max_diff_lines=max_lines)

        summary = (t.get("milestone_result") or "").strip()
        if not summary and comments:
            summary = (comments[-1].get("text") or "").strip()
        outcome = build_change_outcome(
            t,
            matched_commit=diff_info if diff_info.get("has_commit") else None,
            comments=comments,
        )

        return {
            "project_id": project_id,
            "task_id": task_id,
            "title": t["title"],
            "description": t.get("description") or "",
            "validation": t.get("validation") or t.get("milestone_description") or "",
            "summary": summary,
            "solution_summary": outcome["solution_summary"],
            "expected_behavior": outcome["expected_behavior"],
            "proposed_model": t.get("proposed_model") or "",
            "selected_model": t.get("selected_model") or t.get("proposed_model") or "",
            "model_selection_reason": t.get("model_selection_reason") or "",
            "user_confirmed": bool(t.get("user_confirmed")),
            "user_confirmed_at": t.get("user_confirmed_at"),
            "completed_at": t.get("completed_at"),
            "commit_url": commit_url,
            "commits_url": links["commits_url"],
            "docs_hitos_url": links["docs_hitos_url"],
            "onenote_url": links["onenote_url"],
            "comments": comments,
            "git": diff_info,
        }
    finally:
        conn.close()


@app.get("/api/tasks/completed-history")
async def get_completed_tasks_history(project_id: Optional[str] = None, limit: int = 100):
    """Devuelve el histórico global de tareas completadas (más recientes primero) con propuesta, resumen final y comentarios."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        safe_limit = max(1, min(int(limit or 100), 300))
        params: list = []
        where_sql = "WHERE t.status = 'completed'"
        if project_id and project_id != "all":
            where_sql += " AND t.project_id = ?"
            params.append(project_id)
        params.append(safe_limit)

        cursor.execute(f"""
            SELECT t.*, p.name AS project_name, p.icon AS project_icon
            FROM tasks t
            LEFT JOIN projects p ON p.id = t.project_id
            {where_sql}
            ORDER BY COALESCE(t.completed_at, t.created_at, '') DESC, t.id DESC
            LIMIT ?
        """, params)
        rows = cursor.fetchall()

        items = []
        for r in rows:
            t_dict = dict(r)
            cursor.execute("SELECT * FROM comments WHERE task_id = ? ORDER BY id ASC", (t_dict["id"],))
            t_dict["comments"] = [dict(c) for c in cursor.fetchall()]
            items.append(t_dict)

        return {
            "success": True,
            "count": len(items),
            "tasks": items,
        }
    finally:
        conn.close()


@app.post("/api/projects/{project_id}/changes/{task_id}/confirm")
async def confirm_project_change(project_id: str, task_id: int, req: ChangeConfirmRequest):
    """Permite al usuario confirmar que el cambio implementado se ve y queda como esperaba."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM tasks WHERE id = ? AND project_id = ?", (task_id, project_id))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Tarea no encontrada en este proyecto")
        confirmed_int = 1 if req.confirmed else 0
        confirmed_at = datetime.now().isoformat() if req.confirmed else None
        try:
            cursor.execute(
                "UPDATE tasks SET user_confirmed = ?, user_confirmed_at = ? WHERE id = ? AND project_id = ?",
                (confirmed_int, confirmed_at, task_id, project_id),
            )
        except Exception:
            for col_def in ("user_confirmed INTEGER DEFAULT 0", "user_confirmed_at TEXT DEFAULT NULL"):
                try:
                    cursor.execute(f"ALTER TABLE tasks ADD COLUMN {col_def}")
                except Exception:
                    pass
            cursor.execute(
                "UPDATE tasks SET user_confirmed = ?, user_confirmed_at = ? WHERE id = ? AND project_id = ?",
                (confirmed_int, confirmed_at, task_id, project_id),
            )
        conn.commit()
        return {
            "success": True,
            "project_id": project_id,
            "task_id": task_id,
            "user_confirmed": bool(confirmed_int),
            "user_confirmed_at": confirmed_at,
        }
    finally:
        conn.close()

@app.get("/api/projects/{project_id}/tasks")
async def get_project_tasks(project_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM tasks
        WHERE project_id = ?
        ORDER BY
            CASE status WHEN 'in_progress' THEN 0 WHEN 'pending' THEN 1 ELSE 2 END ASC,
            CASE WHEN status = 'completed' THEN COALESCE(completed_at, '1970-01-01') ELSE '' END DESC,
            CASE WHEN status = 'in_progress' THEN COALESCE(queue_order, 9999) ELSE 0 END ASC,
            order_index DESC,
            id DESC
    """, (project_id,))
    task_rows = cursor.fetchall()

    tasks = []
    for tr in task_rows:
        t_id = tr["id"]
        cursor.execute("SELECT * FROM comments WHERE task_id = ? ORDER BY id ASC", (t_id,))
        c_rows = cursor.fetchall()
        comments = [dict(c) for c in c_rows]
        
        t_dict = dict(tr)
        t_dict["comments"] = comments
        tasks.append(t_dict)

    conn.close()
    return tasks

@app.post("/api/tasks")
async def create_task(task_data: TaskCreate):
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().isoformat()

    cursor.execute("SELECT COALESCE(MAX(order_index), 0) + 1 as next_order FROM tasks WHERE project_id = ?", (task_data.project_id,))
    next_order = cursor.fetchone()["next_order"]
    proj_row = cursor.execute("SELECT folder_path FROM projects WHERE id = ?", (task_data.project_id,)).fetchone()
    proj_folder = proj_row["folder_path"] if proj_row else None

    val_text = (task_data.validation or task_data.milestone_description or "").strip()
    m_desc = val_text if val_text else (task_data.milestone_description or "")

    from app.services.model_selector import recommend_model_for_task, normalize_engine_mode
    from app.services.watchdog_service import canonical_model_name

    engine_mode = normalize_engine_mode(task_data.engine_mode)
    rec = recommend_model_for_task(
        title=task_data.title,
        description=task_data.description or "",
        validation=val_text,
        priority=task_data.priority or "media",
        milestone_type=task_data.milestone_type or "manual",
        ai_proposal=task_data.ai_proposal or "",
        project_id=task_data.project_id or "",
        project_folder=proj_folder,
        prefer_available=True,
        engine_mode=engine_mode,
    )
    proposed_model = canonical_model_name(task_data.proposed_model) if (task_data.proposed_model or "").strip() else rec["proposed_model"]
    selected_model = canonical_model_name(task_data.selected_model) if (task_data.selected_model or "").strip() else proposed_model
    model_reason = (task_data.model_selection_reason or "").strip() or rec["reason"]

    cursor.execute("""
        INSERT INTO tasks (
            project_id, title, description, validation, priority, status,
            milestone_type, milestone_target, milestone_description,
            order_index, parent_task_id, is_subtask, created_at, ai_proposal,
            proposed_model, selected_model, model_selection_reason, engine_mode
        ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        task_data.project_id,
        task_data.title,
        task_data.description,
        val_text,
        task_data.priority,
        task_data.milestone_type,
        task_data.milestone_target,
        m_desc,
        next_order,
        task_data.parent_task_id,
        1 if task_data.is_subtask else 0,
        now,
        task_data.ai_proposal or "",
        proposed_model,
        selected_model,
        model_reason,
        engine_mode
    ))
    new_id = cursor.lastrowid
    if (task_data.ai_proposal or "").strip():
        cursor.execute(
            "INSERT INTO comments (task_id, author, text, created_at) VALUES (?, 'Propuesta IA', ?, ?)",
            (new_id, task_data.ai_proposal.strip(), now)
        )
    conn.commit()
    conn.close()
    log_activity("MOTOR", f"🧠 Tarea #{new_id} analizada -> Motor propuesto: {proposed_model} ({rec['complexity_label']})")
    try:
        from app.services.onenote_service import trigger_project_onenote_sync_async
        trigger_project_onenote_sync_async(task_data.project_id, pages_to_sync=("03", "02", "01"))
    except Exception:
        pass
    return {
        "success": True,
        "task_id": new_id,
        "proposed_model": proposed_model,
        "selected_model": selected_model,
        "is_overridden": (selected_model != proposed_model),
        "model_selection_reason": model_reason,
        "complexity_level": rec["complexity_level"],
        "complexity_label": rec["complexity_label"],
        "complexity_score": rec["complexity_score"],
    }

@app.post("/api/tasks/smart-create")
@app.post("/api/tasks/intake")
async def smart_create_task_endpoint(req: SmartTaskCreate):
    import importlib
    import app.services.project_scanner as ps
    importlib.reload(ps)
    structured = ps.smart_breakdown_task(req.prompt, project_id=req.project_id)
    if not structured:
        raise HTTPException(status_code=400, detail="La descripción no puede estar vacía")
    val_text = structured.get("validation") or structured.get("milestone_description") or ""
    proposal_md = (structured.get("proposal") or {}).get("markdown", "")
    raw_override = (req.selected_model or "").strip()
    chosen_sel = (
        raw_override
        if (raw_override and raw_override.lower() not in ("auto", "automatico", "automático", "recommended"))
        else (structured.get("selected_model") or "")
    )
    task_obj = TaskCreate(
        project_id=req.project_id,
        title=structured["title"],
        description=structured["description"],
        validation=val_text,
        priority=structured["priority"],
        milestone_type=structured["milestone_type"],
        milestone_target=structured["milestone_target"],
        milestone_description=val_text,
        ai_proposal=proposal_md,
        proposed_model=structured.get("proposed_model") or "",
        selected_model=chosen_sel,
        model_selection_reason=structured.get("model_selection_reason") or "",
    )
    res = await create_task(task_obj)
    if isinstance(res, dict) and res.get("success"):
        final_title = (req.title or "").strip() or structured["title"]
        res["title"] = final_title
        res["structured"] = structured
        res["single_step"] = True
        if req.auto_launch and res.get("task_id"):
            launch_res = launch_task(res["task_id"], selected_model=res.get("selected_model"))
            res["launched"] = bool(launch_res.get("success"))
            res["queue_order"] = launch_res.get("queue_order")
            if req.start_runner and res["launched"]:
                run_res = start_queue_runner()
                res["runner_started"] = bool(run_res.get("success"))
                res["runner"] = run_res
    return res

@app.post("/api/tasks/analyze-proposal")
async def analyze_proposal_endpoint(req: SmartTaskCreate):
    """«Analizar con IA»: propuesta técnica + pasos + skills del catálogo 01_Skills + protocolo de cierre."""
    import importlib
    import app.services.project_scanner as ps
    importlib.reload(ps)
    structured = ps.smart_breakdown_task(req.prompt, project_id=req.project_id)
    if not structured:
        raise HTTPException(status_code=400, detail="La descripción no puede estar vacía")
    return structured

@app.get("/api/tasks/{task_id}/final-summary")
async def get_task_final_summary(task_id: int, regenerate: bool = False):
    import importlib
    import app.services.final_summary as fs
    importlib.reload(fs)
    if regenerate:
        res = fs.generate_and_persist_final_summary(task_id)
        if not res.get("success"):
            raise HTTPException(status_code=404, detail=res.get("error", "No se pudo generar"))
        return {"success": True, "task_id": task_id, "markdown": res["markdown"]}
    conn = get_db_connection()
    row = conn.execute("SELECT final_summary FROM tasks WHERE id = ?", (task_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    return {"success": True, "task_id": task_id, "markdown": row["final_summary"] or ""}

@app.post("/api/files/open")
async def open_local_file_endpoint(path: str):
    """Abre en el equipo local un fichero del workspace (enlaces file:/// del Resumen Final)."""
    from urllib.parse import unquote
    raw = unquote(path or "")
    if raw.lower().startswith("file:///"):
        raw = raw[8:]
    target = os.path.normpath(raw)
    root = os.path.normpath(r"D:\OneDrive\04_Desarrollo_proyectos")
    if not target.lower().startswith(root.lower()) or not os.path.exists(target):
        raise HTTPException(status_code=404, detail="Fichero no encontrado dentro del workspace")
    # Se muestra seleccionado en el Explorador (nunca se ejecuta: evita lanzar .py/.bat por asociación)
    import subprocess as _sp
    _sp.Popen(["explorer.exe", "/select,", target])
    return {"success": True, "path": target}

@app.post("/api/tasks/analyze-decomposition")
async def analyze_decomposition_endpoint(req: SmartTaskCreate):
    import importlib
    import app.services.project_scanner as ps
    importlib.reload(ps)
    res = ps.analyze_task_decomposition(req.prompt, project_id=req.project_id)
    return res

@app.post("/api/tasks/{task_id}/analyze-breakdown")
async def task_analyze_breakdown_endpoint(task_id: int):
    import importlib
    import app.services.project_scanner as ps
    importlib.reload(ps)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    text_to_analyze = f"{row['title']}. {row['description'] or ''}".strip()
    res = ps.analyze_task_decomposition(text_to_analyze, force_split_phases=True, project_id=row["project_id"])
    res["task_id"] = task_id
    res["project_id"] = row["project_id"]
    return res

@app.post("/api/tasks/decompose")
async def decompose_task_endpoint(req: TaskDecomposeRequest):
    if not req.subtasks:
        raise HTTPException(status_code=400, detail="No se proporcionaron subtareas para descomponer")
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().isoformat()

    cursor.execute("SELECT COALESCE(MAX(order_index), 0) as max_order FROM tasks WHERE project_id = ?", (req.project_id,))
    current_order = cursor.fetchone()["max_order"]
    proj_row = cursor.execute("SELECT folder_path FROM projects WHERE id = ?", (req.project_id,)).fetchone()
    proj_folder = proj_row["folder_path"] if proj_row else None

    from app.services.model_selector import recommend_model_for_task, normalize_engine_mode
    from app.services.watchdog_service import canonical_model_name

    created_ids = []
    created_titles = []
    created_models = []
    for idx, st in enumerate(req.subtasks):
        current_order += 1
        val_text = (st.validation or st.milestone_description or f"Verificar que '{st.title}' funciona correctamente y cumple con el objetivo descrito.").strip()
        st_mode = normalize_engine_mode(st.engine_mode)
        rec = recommend_model_for_task(
            title=st.title,
            description=st.description or "",
            validation=val_text,
            priority=st.priority or "media",
            milestone_type=st.milestone_type or "manual",
            project_id=req.project_id,
            project_folder=proj_folder,
            prefer_available=True,
            engine_mode=st_mode,
        )
        prop_m = canonical_model_name(st.proposed_model) if (st.proposed_model or "").strip() else rec["proposed_model"]
        sel_m = canonical_model_name(st.selected_model) if (st.selected_model or "").strip() else prop_m
        rsn_m = (st.model_selection_reason or "").strip() or rec["reason"]
        cursor.execute("""
            INSERT INTO tasks (
                project_id, title, description, validation, priority, status,
                milestone_type, milestone_target, milestone_description,
                order_index, parent_task_id, is_subtask, created_at,
                proposed_model, selected_model, model_selection_reason, engine_mode
            ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?)
        """, (
            req.project_id,
            st.title,
            st.description or "",
            val_text,
            st.priority or "media",
            st.milestone_type or "manual",
            st.milestone_target or "",
            val_text,
            current_order,
            req.parent_task_id,
            now,
            prop_m,
            sel_m,
            rsn_m,
            st_mode,
        ))
        created_ids.append(cursor.lastrowid)
        created_titles.append(st.title)
        created_models.append(sel_m)

    if req.parent_task_id and req.archive_parent:
        subtasks_count = len(created_ids)
        cursor.execute("""
            UPDATE tasks 
            SET status = 'completed', 
                completed_at = ?,
                current_step = ?,
                milestone_result = ?
            WHERE id = ?
        """, (
            now,
            f"Desglosada en {subtasks_count} subtareas autónomas (IDs: {', '.join(map(str, created_ids))})",
            f"Tarea dividida con éxito en {subtasks_count} subtareas para ejecución granular.",
            req.parent_task_id
        ))

    conn.commit()
    conn.close()
    return {
        "success": True,
        "created_count": len(created_ids),
        "created_ids": created_ids,
        "task_ids": created_ids,
        "titles": created_titles,
        "proposed_models": created_models,
        "parent_task_id": req.parent_task_id
    }

@app.post("/api/tasks/smart-breakdown")
async def smart_breakdown_endpoint(req: SmartTaskCreate):
    import importlib
    import app.services.project_scanner as ps
    importlib.reload(ps)
    structured = ps.smart_breakdown_task(req.prompt, project_id=req.project_id)
    if not structured:
        raise HTTPException(status_code=400, detail="La descripción no puede estar vacía")
    return structured

@app.get("/api/projects/{project_id}/protocols")
async def get_project_protocols(project_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM project_protocols WHERE project_id = ? ORDER BY order_index ASC", (project_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


class ProtocolToggleRequest(BaseModel):
    is_enabled: bool


@app.patch("/api/projects/{project_id}/protocols/{protocol_id}")
async def toggle_project_protocol(project_id: str, protocol_id: int, req: ProtocolToggleRequest):
    """Activa/desactiva un paso del protocolo de cierre (gestionable desde JARVIS Móvil)."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE project_protocols SET is_enabled = ? WHERE id = ? AND project_id = ?",
            (1 if req.is_enabled else 0, protocol_id, project_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Paso de protocolo no encontrado")
        row = cur.execute("SELECT * FROM project_protocols WHERE id = ?", (protocol_id,)).fetchone()
        return {"success": True, "protocol": dict(row)}
    finally:
        conn.close()


class ProjectGeneralUpdateRequest(BaseModel):
    description: Optional[str] = None
    category: Optional[str] = None
    onenote_url: Optional[str] = None
    notebooklm_url: Optional[str] = None
    service_url: Optional[str] = None
    url: Optional[str] = None
    status_note: Optional[str] = None


@app.patch("/api/projects/{project_id}/general")
async def update_project_general_endpoint(project_id: str, req: ProjectGeneralUpdateRequest):
    """Actualiza las características y enlaces generales del proyecto desde JARVIS Móvil."""
    import importlib
    import app.services.project_overview as po
    po = importlib.reload(po)
    conn = get_db_connection()
    try:
        payload = req.model_dump(exclude_none=True) if hasattr(req, "model_dump") else req.dict(exclude_none=True)
        res = po.update_project_general_info(project_id, payload, conn)
    finally:
        conn.close()
    if not res.get("success"):
        detail = res.get("detail", "No se pudo actualizar")
        code = 404 if "no encontrado" in detail.lower() else 400
        raise HTTPException(status_code=code, detail=detail)
    return res


@app.get("/api/projects/{project_id}/overview")
async def get_project_overview(project_id: str):
    """General del Proyecto (#373): infografías, OneNote, NotebookLM, GitHub, skills, validación y docs."""
    import importlib
    import app.services.project_overview as po
    po = importlib.reload(po)
    conn = get_db_connection()
    try:
        res = po.build_project_overview(project_id, conn)
    finally:
        conn.close()
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("detail", "Proyecto no encontrado"))
    return res


@app.get("/api/projects/{project_id}/docs-file")
async def get_project_docs_file(project_id: str, path: str):
    """Sirve en modo lectura README.md o ficheros de /docs, /validacion, /diseno y /entregables para el móvil."""
    import importlib
    import app.services.project_overview as po
    po = importlib.reload(po)
    conn = get_db_connection()
    try:
        row = conn.execute("SELECT folder_path FROM projects WHERE id = ?", (project_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    target = po.resolve_project_file(row["folder_path"], path)
    if not target:
        raise HTTPException(status_code=404, detail="Fichero no permitido o inexistente")
    media = po.media_type_for_file(target)
    return FileResponse(target, media_type=media, headers={"Cache-Control": "no-cache"})


@app.post("/api/projects/{project_id}/validation-report")
async def generate_project_validation_report_endpoint(project_id: str):
    """Regenera validacion/ESTADO_VALIDACION.txt y la guía de revisión sin abrir ventanas en el PC."""
    import importlib
    import app.services.project_overview as po
    po = importlib.reload(po)
    conn = get_db_connection()
    try:
        res = po.generate_project_validation_report(project_id, conn)
    finally:
        conn.close()
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("detail", "Proyecto no encontrado"))
    return res


@app.get("/api/skills/{folder}/doc")
async def get_global_skill_doc(folder: str, sub: Optional[str] = None):
    """Devuelve el SKILL.md (o README.md) de una skill o sub-skill global de 0000_Utilidades/01_Skills."""
    import importlib
    import app.services.project_overview as po
    po = importlib.reload(po)
    if not folder or "/" in folder or "\\" in folder or ".." in folder:
        raise HTTPException(status_code=400, detail="Skill no válida")
    if sub and ("/" in sub or "\\" in sub or ".." in sub):
        raise HTTPException(status_code=400, detail="Sub-skill no válida")
    res = po.read_skill_doc(folder, sub=sub)
    if not res:
        raise HTTPException(status_code=404, detail="Skill sin SKILL.md ni README.md")
    return res

@app.put("/api/tasks/{task_id}")
async def update_task(task_id: int, updates: TaskUpdate):
    conn = get_db_connection()
    cursor = conn.cursor()
    existing_row = cursor.execute(
        "SELECT t.*, p.folder_path FROM tasks t LEFT JOIN projects p ON p.id = t.project_id WHERE t.id = ?",
        (task_id,),
    ).fetchone()
    existing = dict(existing_row) if existing_row else {}

    data = updates.dict(exclude_unset=True)
    if "validation" in data and "milestone_description" not in data:
        data["milestone_description"] = data["validation"]
    elif "milestone_description" in data and "validation" not in data:
        data["validation"] = data["milestone_description"]

    from app.services.watchdog_service import canonical_model_name
    from app.services.model_selector import recommend_model_for_task

    raw_sel = (data.get("selected_model") or "").strip() if "selected_model" in data else None
    if raw_sel is not None:
        if raw_sel.lower() in ("", "auto", "automatico", "automático", "recommended"):
            data.pop("selected_model", None)
            raw_sel = "auto"
        else:
            data["selected_model"] = canonical_model_name(raw_sel)
    if "proposed_model" in data and data["proposed_model"]:
        data["proposed_model"] = canonical_model_name(data["proposed_model"])

    if existing and any(k in data for k in ("title", "description", "validation", "priority", "milestone_type", "ai_proposal", "engine_mode")) or raw_sel == "auto":
        merged = {**existing, **data}
        rec = recommend_model_for_task(merged, prefer_available=True)
        if "proposed_model" not in data or not data["proposed_model"]:
            data["proposed_model"] = rec["proposed_model"]
        if "model_selection_reason" not in data or not data["model_selection_reason"]:
            data["model_selection_reason"] = rec["reason"]
        prev_prop = (existing.get("proposed_model") or "").strip()
        prev_sel = (existing.get("selected_model") or "").strip()
        was_overridden = bool(prev_sel and prev_prop and prev_sel != prev_prop)
        if raw_sel == "auto" or ("selected_model" not in data and not was_overridden):
            data["selected_model"] = data["proposed_model"]

    fields = []
    values = []
    for k, v in data.items():
        fields.append(f"{k} = ?")
        values.append(v)

    if not fields:
        conn.close()
        return {"success": True, "message": "Nada que actualizar"}

    values.append(task_id)
    cursor.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?", tuple(values))
    conn.commit()
    updated_row = cursor.execute("SELECT proposed_model, selected_model, model_selection_reason, status FROM tasks WHERE id = ?", (task_id,)).fetchone()
    conn.close()
    if updated_row and updated_row["status"] == "in_progress":
        try:
            from app.services.execution_queue import sync_execution_queue_file
            sync_execution_queue_file()
        except Exception:
            pass
    if existing and updated_row and updated_row["status"] == "completed" and existing.get("status") != "completed":
        try:
            from app.services.onenote_service import trigger_project_onenote_sync_async
            trigger_project_onenote_sync_async(existing.get("project_id"), pages_to_sync=("03", "02", "01"))
        except Exception:
            pass
    return {
        "success": True,
        "proposed_model": updated_row["proposed_model"] if updated_row else "",
        "selected_model": updated_row["selected_model"] if updated_row else "",
        "model_selection_reason": updated_row["model_selection_reason"] if updated_row else "",
    }

@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    cursor.execute("DELETE FROM comments WHERE task_id = ?", (task_id,))
    conn.commit()
    conn.close()
    return {"success": True}

@app.post("/api/tasks/{task_id}/check")
async def run_task_check(task_id: int, req: CheckRequest):
    final_comment = req.comment or ""
    if req.protocols_verified:
        proto_text = "\n\n📋 <b>Protocolo Verificado:</b>\n" + "\n".join([f"  ✅ {p}" for p in req.protocols_verified])
        final_comment += proto_text

    result = check_and_complete_task(
        task_id=task_id,
        comment=final_comment,
        image_path=req.image_url,
        force_status=req.force_status
    )
    return result

@app.post("/api/tasks/{task_id}/comments")
async def add_task_comment(task_id: int, comment: CommentCreate):
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO comments (task_id, author, text, created_at)
        VALUES (?, ?, ?, ?)
    """, (task_id, comment.author or "Usuario", comment.text, now))
    conn.commit()
    conn.close()
    return {"success": True}

@app.post("/api/upload")
async def upload_image(file: UploadFile = File(...)):
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
    file_path = os.path.join(UPLOADS_DIR, filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"success": True, "file_url": f"/uploads/{filename}", "file_path": file_path}

@app.get("/api/remote-config")
def api_remote_config():
    from app.services.remote_url import get_remote_config
    return get_remote_config()


@app.get("/api/services")
def get_services():
    return get_services_status()

@app.post("/api/services/open-all")
def open_all_services():
    return open_all_services_in_browser()

@app.get("/api/services/monitor")
def services_monitor_endpoint():
    return get_combined_service_monitor()

@app.get("/api/services/esios/status")
def esios_status_endpoint():
    return get_esios_live_status()

@app.post("/api/services/esios/start")
def esios_start_endpoint():
    return trigger_esios_update()

@app.post("/api/services/{service_id}/start")
def start_service_endpoint(service_id: str, open_browser: bool = True):
    res = start_local_service(service_id, wait_ready=True)
    if res.get("success") and open_browser and res.get("url"):
        open_url_in_system_browser(res["url"])
    return res

@app.get("/api/watchdog/status")
def watchdog_status_endpoint(refresh: bool = False):
    import importlib
    import app.services.watchdog_service as ws
    importlib.reload(ws)
    if refresh:
        return ws.refresh_quota_snapshot(reason="manual")
    return ws.get_watchdog_status()

@app.post("/api/watchdog/models/move")
async def move_watchdog_model_endpoint(req: ModelMoveRequest):
    import importlib
    import app.services.watchdog_service as ws
    importlib.reload(ws)
    res = ws.move_model_in_sequence(req.model_name, req.direction)
    if res.get("success"):
        res["status"] = ws.get_watchdog_status()
    return res

@app.post("/api/watchdog/models/reset")
async def reset_watchdog_model_endpoint(req: ModelMoveRequest):
    import importlib
    import app.services.watchdog_service as ws
    importlib.reload(ws)
    ws.clear_model_exhausted(req.model_name)
    ws.reprioritize_models_by_power(reason=f"desbloqueo {req.model_name}")
    return {"success": True, "status": ws.get_watchdog_status()}

@app.post("/api/watchdog/models/reprioritize")
async def reprioritize_watchdog_models_endpoint():
    import importlib
    import app.services.watchdog_service as ws
    importlib.reload(ws)
    status = ws.refresh_quota_snapshot(reason="repriorización manual", reprioritize=True)
    return {"success": True, "status": status}


@app.get("/api/watchdog/quota-monitor")
def quota_monitor_status_endpoint():
    import app.services.watchdog_service as ws
    return ws.get_quota_monitor_status()


@app.post("/api/watchdog/quota-monitor/check")
def quota_monitor_check_endpoint():
    import app.services.watchdog_service as ws
    return ws.check_quota_recovery(trigger_notifications=True, auto_resume_queue=True)

@app.get("/api/tasks/{task_id}")
async def get_task_endpoint(task_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT t.*, p.name as project_name, p.folder_name, p.folder_path
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        WHERE t.id = ?
    """, (task_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    return dict(row)

@app.get("/api/tasks/{task_id}/prompt")
async def get_task_agent_prompt(task_id: int):
    return build_agent_prompt_for_task(task_id)

@app.get("/api/models/tasks-overview")
async def get_models_tasks_overview_endpoint(project_id: Optional[str] = None, recalibrate_pending: bool = False):
    import importlib
    import app.services.model_selector as ms
    ms = importlib.reload(ms)
    recalibrated = 0
    if recalibrate_pending:
        recalibrated = ms.recalibrate_pending_unmodified_models()
    overview = ms.get_tasks_model_overview(project_id=project_id)
    overview["recalibrated_pending"] = recalibrated
    return overview

@app.post("/api/tasks/recommend-model")
async def recommend_model_endpoint(req: ModelRecommendRequest):
    import importlib
    import app.services.model_selector as ms
    ms = importlib.reload(ms)
    from app.services.watchdog_service import get_watchdog_status
    proj_folder = None
    if req.project_id:
        conn = get_db_connection()
        pr = conn.execute("SELECT folder_path FROM projects WHERE id = ?", (req.project_id,)).fetchone()
        conn.close()
        if pr:
            proj_folder = pr["folder_path"]
    rec = ms.recommend_model_for_task(
        title=req.title or "",
        description=req.description or "",
        validation=req.validation or "",
        priority=req.priority or "media",
        milestone_type=req.milestone_type or "manual",
        ai_proposal=req.ai_proposal or "",
        project_id=req.project_id or "",
        project_folder=proj_folder,
        prefer_available=True,
        engine_mode=req.engine_mode or "auto",
    )
    wd = get_watchdog_status()
    return {
        "success": True,
        **rec,
        "available_models": wd.get("models", []),
        "external_models": wd.get("external_models", []),
    }

@app.get("/api/tasks/{task_id}/recommend-model")
async def get_task_recommended_model(task_id: int):
    conn = get_db_connection()
    row = conn.execute(
        "SELECT t.*, p.folder_path FROM tasks t LEFT JOIN projects p ON p.id = t.project_id WHERE t.id = ?",
        (task_id,),
    ).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    task = dict(row)
    from app.services.model_selector import recommend_model_for_task
    from app.services.watchdog_service import get_watchdog_status
    rec = recommend_model_for_task(task, prefer_available=True)
    wd = get_watchdog_status()
    proposed = (task.get("proposed_model") or "").strip() or rec["proposed_model"]
    selected = (task.get("selected_model") or "").strip() or proposed
    reason = (task.get("model_selection_reason") or "").strip() or rec["reason"]
    if not (task.get("proposed_model") or "").strip() or not (task.get("selected_model") or "").strip():
        try:
            conn.execute(
                "UPDATE tasks SET proposed_model = ?, selected_model = ?, model_selection_reason = ? WHERE id = ?",
                (proposed, selected, reason, task_id),
            )
            conn.commit()
        except Exception:
            pass
    conn.close()
    return {
        "success": True,
        "task_id": task_id,
        "proposed_model": proposed,
        "selected_model": selected,
        "is_overridden": (selected != proposed),
        "reason": reason,
        "complexity_level": rec["complexity_level"],
        "complexity_label": rec["complexity_label"],
        "complexity_score": rec["complexity_score"],
        "scopes": rec.get("scopes", []),
        "available_models": wd.get("models", []),
    }

@app.patch("/api/tasks/{task_id}/model")
@app.post("/api/tasks/{task_id}/model")
async def update_task_model_endpoint(task_id: int, req: ModelUpdateRequest):
    from app.services.model_selector import update_task_model_selection
    res = update_task_model_selection(
        task_id=task_id,
        selected_model=req.selected_model,
        reevaluate=bool(req.reevaluate),
        author=req.author or "Usuario",
        engine_mode=req.engine_mode,
    )
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("error", "Tarea no encontrada"))
    return res

@app.post("/api/tasks/{task_id}/launch")
async def launch_task_endpoint(task_id: int, req: Optional[TaskLaunchRequest] = None):
    kwargs = {}
    if req:
        if req.title is not None and req.title.strip():
            kwargs["title"] = req.title.strip()
        if req.description is not None:
            kwargs["description"] = req.description.strip()
        if req.validation is not None:
            kwargs["validation"] = req.validation.strip()
        elif req.milestone_description is not None:
            kwargs["validation"] = req.milestone_description.strip()
        if req.milestone_type is not None:
            kwargs["milestone_type"] = req.milestone_type
        if req.milestone_target is not None:
            kwargs["milestone_target"] = req.milestone_target.strip()
        if req.priority is not None and req.priority.strip():
            kwargs["priority"] = req.priority.strip()
        if req.selected_model is not None and req.selected_model.strip():
            kwargs["selected_model"] = req.selected_model.strip()
        if req.engine_mode is not None and req.engine_mode.strip():
            kwargs["engine_mode"] = req.engine_mode.strip()
    res = launch_task(task_id, **kwargs)
    if req and req.start_runner and isinstance(res, dict) and res.get("success"):
        run_res = start_queue_runner()
        res["runner_started"] = bool(run_res.get("success"))
        res["runner"] = run_res
    return res

class TaskIterateRequest(BaseModel):
    comment: str
    launch: Optional[bool] = False
    start_runner: Optional[bool] = False

@app.post("/api/tasks/{task_id}/iterate")
async def iterate_task_endpoint(task_id: int, req: TaskIterateRequest):
    """Crea una subtarea hija (parent_task_id) con el contexto real de la tarea + comentario. No bloquea la cola."""
    from app.services.task_iteration import create_iteration_subtask
    if not (req.comment or "").strip():
        raise HTTPException(status_code=400, detail="El comentario es obligatorio")
    res = create_iteration_subtask(task_id, req.comment, launch=bool(req.launch), start_runner=bool(req.start_runner))
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("error", "Tarea no encontrada"))
    return res

@app.post("/api/tasks/{task_id}/pause")
async def pause_task_endpoint(task_id: int):
    return pause_task(task_id)

@app.patch("/api/tasks/{task_id}/progress")
async def update_progress_endpoint(task_id: int, req: ProgressUpdate):
    import app.services.execution_queue as eq
    return eq.update_task_progress(
        task_id=task_id,
        progress_pct=req.progress_pct,
        current_step=req.current_step,
        note=req.note,
        author=req.author or "Agente",
        stage=req.stage,
        notify_telegram=req.notify_telegram
    )

@app.get("/api/queue")
async def get_queue_endpoint(project_id: Optional[str] = None):
    return get_launched_queue(project_id)

@app.post("/api/queue/{task_id}/move/{direction}")
async def move_queue_task_endpoint(task_id: int, direction: str):
    return reorder_queue_task(task_id, direction)

@app.post("/api/queue/run")
@app.post("/api/queue/advance")
async def start_queue_runner_endpoint():
    return start_queue_runner()

@app.post("/api/queue/stop")
@app.post("/api/queue/pause")
async def stop_queue_runner_endpoint():
    return stop_queue_runner()

@app.get("/api/queue/runner-status")
async def runner_status_endpoint():
    return get_runner_status()

@app.get("/api/settings")
async def get_all_settings():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT key, value FROM settings")
    rows = cursor.fetchall()
    conn.close()
    res = {r["key"]: r["value"] for r in rows}
    res.setdefault("queue_timeout_external_min", "10")
    res.setdefault("queue_timeout_agy_min", "25")
    res.setdefault("queue_timeout_inactivity_min", "6")
    return res

@app.post("/api/settings")
async def update_settings(settings: SettingsUpdate):
    for k, v in settings.dict(exclude_unset=True).items():
        if v is not None:
            set_setting(k, str(v))
    return {"success": True}

@app.get("/api/telegram/listener/status")
async def telegram_listener_status():
    from app.services.telegram_bot_listener import get_listener_status
    return get_listener_status()

@app.post("/api/telegram/listener/start")
async def telegram_listener_start():
    from app.services.telegram_bot_listener import start_listener
    return start_listener()

@app.post("/api/telegram/listener/stop")
async def telegram_listener_stop():
    from app.services.telegram_bot_listener import stop_listener
    return stop_listener()

@app.post("/api/telegram/test")
async def test_telegram():
    from app.services.telegram_service import format_queue_for_telegram
    from app.services.execution_queue import get_next_global_queue_tasks

    queue_data = get_next_global_queue_tasks(limit=3)
    queue_section = format_queue_for_telegram(queue_data)

    sample_text = (
        "🤖 <b>Robot Organizador: Prueba de Conexión y Reportes</b>\n\n"
        "✅ El bot @Bot2_Video_bot está correctamente enlazado con tu panel de control.\n"
        "📱 Los reportes automáticos incluyen el hito completado, el protocolo de cierre y las siguientes tareas en cola.\n\n"
        f"{queue_section}\n\n"
        f"⏱ <i>Hora: {datetime.now().strftime('%H:%M:%S - %d/%m/%Y')}</i>"
    )
    res = send_telegram_message(sample_text)
    return res

# --------------------------------------------------------------------------
# PROJECT NOTES (IDEAS, VOICE TRANSCRIPTION & HISTORY)
# --------------------------------------------------------------------------
def _ensure_project_notes_table(conn):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS project_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        title TEXT DEFAULT '',
        content TEXT NOT NULL,
        source TEXT DEFAULT 'text',
        status TEXT DEFAULT 'active',
        converted_task_id INTEGER DEFAULT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    );
    """)

def _derive_note_title(content: str, explicit_title: str = "") -> str:
    clean_title = (explicit_title or "").strip()
    if clean_title:
        return clean_title[:120]
    import importlib
    import app.services.project_scanner as ps
    importlib.reload(ps)
    return ps.synthesize_note_title(content)

@app.get("/api/projects/{project_id}/notes")
async def get_project_notes(project_id: str):
    conn = get_db_connection()
    try:
        _ensure_project_notes_table(conn)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM project_notes
            WHERE project_id = ?
            ORDER BY created_at DESC, id DESC
        """, (project_id,))
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

@app.post("/api/projects/{project_id}/notes")
async def create_project_note(project_id: str, note_data: ProjectNoteCreate):
    content = (note_data.content or "").strip()
    if not content:
        raise HTTPException(status_code=400, detail="El contenido de la nota no puede estar vacío.")
    source = (note_data.source or "text").strip().lower()
    if source not in ("text", "voice", "audit", "onenote"):
        source = "text"
    title = _derive_note_title(content, note_data.title or "")
    now = datetime.now().isoformat()

    conn = get_db_connection()
    try:
        _ensure_project_notes_table(conn)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO project_notes (project_id, title, content, source, status, converted_task_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'active', NULL, ?, ?)
        """, (project_id, title, content, source, now, now))
        new_id = cursor.lastrowid
        conn.commit()
        cursor.execute("SELECT * FROM project_notes WHERE id = ?", (new_id,))
        created = dict(cursor.fetchone())
        try:
            from app.services.onenote_service import trigger_project_onenote_sync_async
            trigger_project_onenote_sync_async(project_id, pages_to_sync=("03", "02", "01"))
        except Exception:
            pass
        return {"success": True, "id": new_id, "note": created}
    finally:
        conn.close()


@app.post("/api/projects/{project_id}/audit")
async def audit_project_endpoint(project_id: str):
    """Audita el proyecto con plantilla fija de 8 dimensiones, guarda Notas y sincroniza OneNote (04 y 03)."""
    from app.services.project_auditor import run_project_audit

    conn = get_db_connection()
    try:
        _ensure_project_notes_table(conn)
        res = run_project_audit(project_id, conn)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    finally:
        conn.close()

    onenote_sync_triggered = False
    try:
        from app.services.onenote_service import trigger_project_onenote_sync_async
        trigger_project_onenote_sync_async(project_id, pages_to_sync=("04", "03"))
        onenote_sync_triggered = True
    except Exception:
        onenote_sync_triggered = False

    res["onenote_sync_triggered"] = onenote_sync_triggered
    return res

@app.put("/api/notes/{note_id}")
async def update_project_note(note_id: int, note_data: ProjectNoteUpdate):
    conn = get_db_connection()
    try:
        _ensure_project_notes_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM project_notes WHERE id = ?", (note_id,))
        existing = cursor.fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Nota no encontrada.")

        new_content = existing["content"] if note_data.content is None else note_data.content.strip()
        if not new_content:
            raise HTTPException(status_code=400, detail="El contenido de la nota no puede estar vacío.")

        new_title = existing["title"] if note_data.title is None else _derive_note_title(new_content, note_data.title)
        new_status = existing["status"]
        if note_data.status is not None:
            candidate = note_data.status.strip().lower()
            if candidate in ("active", "converted", "archived"):
                new_status = candidate

        now = datetime.now().isoformat()
        cursor.execute("""
            UPDATE project_notes
            SET title = ?, content = ?, status = ?, updated_at = ?
            WHERE id = ?
        """, (new_title, new_content, new_status, now, note_id))
        conn.commit()
        cursor.execute("SELECT * FROM project_notes WHERE id = ?", (note_id,))
        updated = dict(cursor.fetchone())
        try:
            from app.services.onenote_service import trigger_project_onenote_sync_async
            trigger_project_onenote_sync_async(existing["project_id"], pages_to_sync=("03", "02", "01"))
        except Exception:
            pass
        return {"success": True, "note": updated}
    finally:
        conn.close()

@app.delete("/api/notes/{note_id}")
async def delete_project_note(note_id: int):
    conn = get_db_connection()
    try:
        _ensure_project_notes_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT id, project_id FROM project_notes WHERE id = ?", (note_id,))
        note_row = cursor.fetchone()
        if not note_row:
            raise HTTPException(status_code=404, detail="Nota no encontrada.")
        note_proj_id = note_row["project_id"]
        cursor.execute("DELETE FROM project_notes WHERE id = ?", (note_id,))
        conn.commit()
        try:
            from app.services.onenote_service import trigger_project_onenote_sync_async
            trigger_project_onenote_sync_async(note_proj_id, pages_to_sync=("03", "02", "01"))
        except Exception:
            pass
        return {"success": True, "deleted_id": note_id}
    finally:
        conn.close()

async def _convert_note_to_task_impl(
    note_id: int,
    req: Optional[NoteConvertToTaskRequest] = None,
    expected_project_id: Optional[str] = None,
):
    req = req or NoteConvertToTaskRequest()
    conn = get_db_connection()
    try:
        _ensure_project_notes_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM project_notes WHERE id = ?", (note_id,))
        note = cursor.fetchone()
        if not note:
            raise HTTPException(status_code=404, detail="Nota no encontrada.")
        if expected_project_id is not None and note["project_id"] != expected_project_id:
            raise HTTPException(status_code=404, detail="Nota no encontrada en este proyecto.")

        project_id = note["project_id"]
        note_content = (note["content"] or "").strip()
        note_title = (note["title"] or "").strip()
        note_source = (note["source"] or "text").strip().lower()
        cursor.execute("SELECT name FROM projects WHERE id = ?", (project_id,))
        proj_row = cursor.fetchone()
        project_name = proj_row["name"] if proj_row and proj_row["name"] else project_id
        prompt_text = note_content
        if note_title and note_title.lower() not in note_content.lower():
            prompt_text = f"{note_title}. {note_content}"
    finally:
        conn.close()

    # Crear la tarea usando el flujo inteligente (análisis de complejidad + selección automática de motor)
    smart_req = SmartTaskCreate(
        project_id=project_id,
        prompt=prompt_text,
        selected_model=req.selected_model,
        auto_launch=False,
    )
    smart_res = await smart_create_task_endpoint(smart_req)
    new_task_id = smart_res["task_id"]

    # Aplicar overrides explícitos si se enviaron (título, prioridad, validación)
    override_fields = {}
    if req.title and req.title.strip():
        override_fields["title"] = _derive_note_title(note_content, req.title)
    if req.priority and req.priority.strip().lower() in ("baja", "media", "alta", "urgente"):
        override_fields["priority"] = req.priority.strip().lower()
    if req.validation and req.validation.strip():
        override_fields["validation"] = req.validation.strip()

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        if override_fields:
            set_clause = ", ".join(f"{k} = ?" for k in override_fields)
            cursor.execute(
                f"UPDATE tasks SET {set_clause} WHERE id = ?",
                (*override_fields.values(), new_task_id),
            )
        # Eliminar automáticamente la nota tras convertirla en tarea para evitar duplicados
        cursor.execute("DELETE FROM project_notes WHERE id = ?", (note_id,))
        conn.commit()

        cursor.execute("SELECT * FROM tasks WHERE id = ?", (new_task_id,))
        created_task = dict(cursor.fetchone())
    finally:
        conn.close()

    launched = False
    queue_order = None
    if req.auto_launch:
        launch_res = launch_task(new_task_id, selected_model=created_task.get("selected_model"))
        launched = bool(launch_res.get("success"))
        queue_order = launch_res.get("queue_order")

    telegram_notified = False
    try:
        import html as _html
        origin_label = "una nota de voz" if note_source == "voice" else "una nota"
        action_label = "lanzado" if launched else "creado"
        safe_project = _html.escape(str(project_name))
        safe_title = _html.escape(str(created_task.get("title") or note_title or f"Tarea #{new_task_id}"))
        queue_line = f"\n📌 <b>Posición en cola:</b> #{queue_order}" if launched and queue_order is not None else ""
        tg_msg = (
            f"🎙️ <b>Nueva tarea desde {origin_label}</b>\n"
            f"Se ha {action_label} una tarea nueva desde {origin_label}.\n\n"
            f"📁 <b>Proyecto:</b> {safe_project}\n"
            f"🆔 <b>Tarea:</b> #{new_task_id} — {safe_title}"
            f"{queue_line}\n"
            f"🗑️ Nota original eliminada automáticamente."
        )
        tg_res = send_telegram_message(tg_msg)
        telegram_notified = bool(tg_res.get("success")) if isinstance(tg_res, dict) else bool(tg_res)
    except Exception:
        telegram_notified = False

    return {
        "success": True,
        "task_id": new_task_id,
        "deleted_note_id": note_id,
        "note_deleted": True,
        "note": None,
        "task": created_task,
        "launched": launched,
        "queue_order": queue_order,
        "telegram_notified": telegram_notified,
    }


@app.post("/api/projects/{project_id}/notes/{note_id}/to-task")
async def convert_project_note_to_task(
    project_id: str,
    note_id: int,
    req: Optional[NoteConvertToTaskRequest] = None,
):
    return await _convert_note_to_task_impl(note_id, req=req, expected_project_id=project_id)


@app.post("/api/notes/{note_id}/convert-to-task")
async def convert_note_to_task(note_id: int, req: Optional[NoteConvertToTaskRequest] = None):
    return await _convert_note_to_task_impl(note_id, req=req, expected_project_id=None)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8002, reload=True)
