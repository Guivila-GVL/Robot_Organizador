"""
Iteración post-vídeo sobre una tarea completada (Tarea #535).

- Botones inline adjuntos al vídeo/resumen final: ✅ Dar por buena | ✏️ Pedir cambios | 🔁 Relanzar igual.
- Lee el contexto REAL de la tarea original (title, description, final_summary, commit_hash, archivos tocados)
  y crea una subtarea hija (parent_task_id, is_subtask=1) con ese contexto + el comentario exacto del usuario.

REGLA NO BLOQUEANTE: nada de este módulo espera respuesta del usuario ni toca el queue_runner salvo para
encolar/lanzar explícitamente. La cola continúa con la siguiente tarea en cuanto una termina.
"""
import logging
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import get_db_connection

logger = logging.getLogger("task_iteration")

MAX_SUMMARY_CHARS = 3000
MAX_FILES = 40


def task_review_markup(task_id: int) -> Dict[str, Any]:
    """Teclado inline post-vídeo para revisar/iterar la tarea."""
    tid = int(task_id)
    return {"inline_keyboard": [
        [{"text": "✅ Dar por buena", "callback_data": f"task_ok:{tid}"}],
        [{"text": "✏️ Pedir cambios", "callback_data": f"task_iter:{tid}"},
         {"text": "🔁 Relanzar igual", "callback_data": f"task_retry:{tid}"}],
    ]}


def iteration_confirm_markup(subtask_id: int) -> Dict[str, Any]:
    sid = int(subtask_id)
    return {"inline_keyboard": [[
        {"text": "🚀 Lanzar ahora", "callback_data": f"iter_launch:{sid}"},
        {"text": "📝 Dejar en cola", "callback_data": f"iter_queue:{sid}"},
        {"text": "❌ Cancelar", "callback_data": f"iter_cancel:{sid}"},
    ]]}


def _get_task(task_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (int(task_id),)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _project_folder(project_id: str) -> str:
    conn = get_db_connection()
    try:
        row = conn.execute("SELECT folder_path FROM projects WHERE id = ?", (project_id,)).fetchone()
        return (row["folder_path"] if row else "") or ""
    finally:
        conn.close()


def get_commit_files(folder: str, commit: str) -> List[str]:
    """Archivos tocados por el commit (git show --name-only). Nunca lanza."""
    if not folder or not commit:
        return []
    try:
        out = subprocess.run(["git", "show", "--name-only", "--pretty=format:", commit], cwd=folder,
                             capture_output=True, text=True, timeout=15, encoding="utf-8", errors="replace")
        if out.returncode != 0:
            return []
        return [l.strip() for l in out.stdout.splitlines() if l.strip()][:MAX_FILES]
    except Exception as e:
        logger.warning(f"No se pudieron leer archivos del commit {commit}: {e}")
        return []


def build_task_context(task_id: int) -> Optional[Dict[str, Any]]:
    """Contexto real de la tarea original para iterar sobre ella."""
    task = _get_task(task_id)
    if not task:
        return None
    commit = (task.get("commit_hash") or "").strip()
    files = get_commit_files(_project_folder(task.get("project_id") or ""), commit)
    return {
        "task_id": task["id"],
        "project_id": task.get("project_id") or "",
        "title": task.get("title") or "",
        "description": task.get("description") or "",
        "validation": task.get("validation") or task.get("milestone_description") or "",
        "final_summary": (task.get("final_summary") or "")[:MAX_SUMMARY_CHARS],
        "commit_hash": commit,
        "commit_url": task.get("commit_url") or "",
        "files": files,
        "status": task.get("status") or "",
        "selected_model": task.get("selected_model") or "",
        "engine_mode": task.get("engine_mode") or "auto",
        "priority": task.get("priority") or "media",
    }


def build_iteration_prompt(ctx: Dict[str, Any], comment: str) -> str:
    files = "\n".join(f"- {f}" for f in ctx.get("files") or []) or "- (no disponibles)"
    return (
        f"ITERACIÓN sobre la tarea #{ctx['task_id']} ya desarrollada: «{ctx['title']}».\n\n"
        f"## Comentario del usuario (aplicar exactamente)\n{comment.strip()}\n\n"
        f"## Contexto de la tarea original\n"
        f"### Descripción / prompt original\n{ctx.get('description') or '(sin descripción)'}\n\n"
        f"### Resumen final del desarrollo previo\n{ctx.get('final_summary') or '(sin resumen final)'}\n\n"
        f"### Último commit\n{ctx.get('commit_hash') or '(sin commit registrado)'}"
        f"{(' · ' + ctx['commit_url']) if ctx.get('commit_url') else ''}\n\n"
        f"### Archivos tocados\n{files}\n\n"
        f"## Instrucciones\nParte del último desarrollo realizado (commit indicado) y aplica SOLO los cambios "
        f"pedidos en el comentario, sin rehacer lo que ya funciona. Valida de nuevo al terminar."
    )


def create_iteration_subtask(task_id: int, comment: str, launch: bool = False,
                             start_runner: bool = False) -> Dict[str, Any]:
    """Crea la subtarea hija con el contexto real + comentario. Opcionalmente la encola/lanza."""
    comment = (comment or "").strip()
    if not comment:
        return {"success": False, "error": "El comentario está vacío"}
    ctx = build_task_context(task_id)
    if not ctx:
        return {"success": False, "error": f"Tarea {task_id} no encontrada"}
    title = f"Iteración #{ctx['task_id']} · {ctx['title']}"[:150]
    prompt = build_iteration_prompt(ctx, comment)
    now = datetime.now().isoformat()
    conn = get_db_connection()
    try:
        nxt = conn.execute("SELECT COALESCE(MAX(order_index), 0) + 1 FROM tasks WHERE project_id = ?",
                           (ctx["project_id"],)).fetchone()[0]
        cur = conn.execute(
            """INSERT INTO tasks (project_id, title, description, validation, priority, status,
                   milestone_type, milestone_target, milestone_description, order_index,
                   parent_task_id, is_subtask, created_at, selected_model, proposed_model,
                   model_selection_reason, engine_mode)
               VALUES (?, ?, ?, ?, ?, 'pending', 'manual', '', ?, ?, ?, 1, ?, ?, ?, ?, ?)""",
            (ctx["project_id"], title, prompt, ctx["validation"], ctx["priority"], ctx["validation"], nxt,
             ctx["task_id"], now, ctx["selected_model"], ctx["selected_model"],
             f"Heredado de la tarea padre #{ctx['task_id']} (iteración)", ctx["engine_mode"]),
        )
        sub_id = cur.lastrowid
        conn.execute("INSERT INTO comments (task_id, author, text, created_at) VALUES (?, 'Iteración Telegram', ?, ?)",
                     (ctx["task_id"], f"✏️ Cambios pedidos → subtarea #{sub_id}: {comment}", now))
        conn.commit()
    finally:
        conn.close()
    res: Dict[str, Any] = {"success": True, "task_id": sub_id, "parent_task_id": ctx["task_id"],
                           "title": title, "description": prompt, "context": ctx, "status": "pending"}
    if launch:
        res.update(enqueue_subtask(sub_id, start_runner=start_runner))
    return res


def enqueue_subtask(subtask_id: int, start_runner: bool = False) -> Dict[str, Any]:
    """Encola de forma normal (launch_task). start_runner=True además asegura que el runner esté activo."""
    from app.services import execution_queue, queue_runner
    lres = execution_queue.launch_task(int(subtask_id))
    out: Dict[str, Any] = {"launch": lres, "status": "in_progress" if lres.get("success") else "pending"}
    if start_runner and lres.get("success"):
        try:
            out["runner"] = queue_runner.start_queue_runner()
        except Exception as e:
            logger.error(f"No se pudo arrancar el runner: {e}")
    return out


def cancel_subtask(subtask_id: int) -> Dict[str, Any]:
    task = _get_task(subtask_id)
    if not task or not task.get("is_subtask"):
        return {"success": False, "error": "Subtarea no encontrada"}
    if task.get("status") not in ("pending", None, ""):
        return {"success": False, "error": f"La subtarea ya está en estado {task.get('status')}"}
    conn = get_db_connection()
    try:
        conn.execute("DELETE FROM tasks WHERE id = ?", (int(subtask_id),))
        conn.commit()
    finally:
        conn.close()
    return {"success": True, "task_id": int(subtask_id)}


def confirm_task(task_id: int) -> Dict[str, Any]:
    """✅ Dar por buena: user_confirmed=1."""
    if not _get_task(task_id):
        return {"success": False, "error": f"Tarea {task_id} no encontrada"}
    now = datetime.now().isoformat()
    conn = get_db_connection()
    try:
        conn.execute("UPDATE tasks SET user_confirmed = 1, user_confirmed_at = ? WHERE id = ?", (now, int(task_id)))
        conn.commit()
    finally:
        conn.close()
    return {"success": True, "task_id": int(task_id), "user_confirmed": True, "user_confirmed_at": now}


def retry_task(task_id: int, start_runner: bool = True) -> Dict[str, Any]:
    """🔁 Relanzar igual: reinicia progreso y la vuelve a encolar con el mismo prompt."""
    if not _get_task(task_id):
        return {"success": False, "error": f"Tarea {task_id} no encontrada"}
    conn = get_db_connection()
    try:
        conn.execute("UPDATE tasks SET progress_pct = 0, notified_stages = '', completed_at = NULL, "
                     "user_confirmed = 0, user_confirmed_at = NULL WHERE id = ?", (int(task_id),))
        conn.commit()
    finally:
        conn.close()
    out = enqueue_subtask(task_id, start_runner=start_runner)
    out["success"] = bool((out.get("launch") or {}).get("success"))
    out["task_id"] = int(task_id)
    return out
