"""
Listener interactivo de Telegram (@JARVIS_Guivila_proyectos_bot) basado en polling (getUpdates).

- Seguridad: SOLO se procesan updates cuyo chat_id == AUTHORIZED_CHAT_ID (el resto se ignora).
- Menú: /menu -> ➕ Nueva tarea | 📋 Ver cola | 🚦 Estado | 📊 Resumen proyecto (/resumen).
- Nueva tarea: elegir proyecto (botones inline) -> texto o nota de voz (Groq Whisper)
  -> propuesta IA -> ✅ Crear y lanzar | 📝 Solo guardar | ❌ Cancelar.
- Estado conversacional persistente en SQLite (tabla telegram_sessions).
"""
import html
import json
import logging
import os
import threading
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import get_db_connection
from app.services import telegram_service
from app.services.telegram_service import get_setting, set_setting, send_telegram_message

logger = logging.getLogger("telegram_bot_listener")

AUTHORIZED_CHAT_ID = 7156474626
GROQ_WHISPER_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_WHISPER_MODEL = "whisper-large-v3-turbo"

BTN_NEW = "➕ Nueva tarea"
BTN_QUEUE = "📋 Ver cola"
BTN_STATUS = "🚦 Estado"
BTN_SUMMARY = "📊 Resumen proyecto"

_lock = threading.Lock()
_thread: Optional[threading.Thread] = None
_stop_event = threading.Event()
_state: Dict[str, Any] = {"running": False, "started_at": None, "last_poll": None,
                          "processed": 0, "ignored_unauthorized": 0, "last_error": ""}


# --------------------------------------------------------------------------
# Utilidades Telegram
# --------------------------------------------------------------------------
def _bot_token() -> str:
    return get_setting("telegram_bot_token", os.getenv("TELEGRAM_BOT_TOKEN", "9105103272:AAFGeDC3PgT1yLSoOkJuuMXcvJFefanyIoE"))


def _tg_api(method: str, params: Optional[Dict[str, Any]] = None, timeout: int = 35) -> Dict[str, Any]:
    url = f"https://api.telegram.org/bot{_bot_token()}/{method}"
    data = urllib.parse.urlencode(params or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def is_authorized(chat_id: Any) -> bool:
    try:
        return int(chat_id) == AUTHORIZED_CHAT_ID
    except (TypeError, ValueError):
        return False


def main_menu_markup() -> Dict[str, Any]:
    return {"inline_keyboard": [
        [{"text": BTN_NEW, "callback_data": "menu:new"}],
        [{"text": BTN_QUEUE, "callback_data": "menu:queue"}, {"text": BTN_STATUS, "callback_data": "menu:status"}],
        [{"text": BTN_SUMMARY, "callback_data": "menu:summary"}],
    ]}


def summary_projects_markup() -> Dict[str, Any]:
    kb = [[{"text": f"{p.get('icon') or '📁'} {p['name']}"[:60], "callback_data": f"sum:{p['id']}"[:64]}]
          for p in list_active_projects()]
    kb.append([{"text": "❌ Cancelar", "callback_data": "draft:cancel"}])
    return {"inline_keyboard": kb}


def summary_markup(pid: str) -> Dict[str, Any]:
    return {"inline_keyboard": [[
        {"text": "➕ Nueva tarea aquí", "callback_data": f"proj:{pid}"[:64]},
        {"text": "📋 Ver tareas", "callback_data": f"sumtasks:{pid}"[:64]},
        {"text": "🔄 Actualizar", "callback_data": f"sum:{pid}"[:64]},
    ]]}


def _project_tasks_text(pid: str) -> str:
    conn = get_db_connection()
    try:
        rows = conn.execute(
            "SELECT id, title, status FROM tasks WHERE project_id = ? AND status NOT IN ('completed','done','cancelled') "
            "ORDER BY id DESC LIMIT 10", (pid,)).fetchall()
    finally:
        conn.close()
    if not rows:
        return "📋 Sin tareas activas en este proyecto."
    return "📋 <b>Tareas activas</b>\n" + "\n".join(
        f"• <b>#{r['id']}</b> {html.escape(str(r['title'] or ''))[:90]} <i>({r['status']})</i>" for r in rows)


def _send_project_summary(pid: str) -> None:
    """Resumen de solo lectura; no toca la cola de ejecución."""
    from app.services.project_summary_service import build_project_summary
    try:
        s = build_project_summary(pid)
    except Exception as ex:
        logger.error(f"Error resumen proyecto: {ex}")
        return _reply(f"⚠️ No se pudo generar el resumen: {html.escape(str(ex))}", main_menu_markup())
    if not s.get("success"):
        return _reply(f"⚠️ {html.escape(str(s.get('error')))}", main_menu_markup())
    _reply(s["telegram_html"], summary_markup(pid))


def _reply(text: str, markup: Optional[Dict[str, Any]] = None) -> None:
    send_telegram_message(text, reply_markup=markup)


# --------------------------------------------------------------------------
# Sesiones (SQLite)
# --------------------------------------------------------------------------
def _ensure_sessions_table(conn) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS telegram_sessions (
            chat_id TEXT PRIMARY KEY,
            state TEXT NOT NULL DEFAULT 'idle',
            project_id TEXT DEFAULT '',
            draft TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        )
    """)


def get_session(chat_id: Any) -> Dict[str, Any]:
    conn = get_db_connection()
    try:
        _ensure_sessions_table(conn)
        row = conn.execute("SELECT * FROM telegram_sessions WHERE chat_id = ?", (str(chat_id),)).fetchone()
    finally:
        conn.close()
    if not row:
        return {"chat_id": str(chat_id), "state": "idle", "project_id": "", "draft": {}}
    try:
        draft = json.loads(row["draft"] or "{}")
    except Exception:
        draft = {}
    return {"chat_id": str(chat_id), "state": row["state"], "project_id": row["project_id"] or "", "draft": draft}


def save_session(chat_id: Any, state: str, project_id: str = "", draft: Optional[Dict[str, Any]] = None) -> None:
    conn = get_db_connection()
    try:
        _ensure_sessions_table(conn)
        conn.execute(
            "INSERT OR REPLACE INTO telegram_sessions (chat_id, state, project_id, draft, updated_at) VALUES (?,?,?,?,?)",
            (str(chat_id), state, project_id or "", json.dumps(draft or {}, ensure_ascii=False), datetime.now().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Proyectos, cola, estado
# --------------------------------------------------------------------------
def list_active_projects(limit: int = 30) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT id, name, icon FROM projects ORDER BY order_index, name LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def projects_markup() -> Dict[str, Any]:
    kb = [[{"text": f"{p.get('icon') or '📁'} {p['name']}"[:60], "callback_data": f"proj:{p['id']}"[:64]}]
          for p in list_active_projects()]
    kb.append([{"text": "❌ Cancelar", "callback_data": "draft:cancel"}])
    return {"inline_keyboard": kb}


def _queue_text() -> str:
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """SELECT t.id, t.title, t.status, p.name AS pname FROM tasks t
               LEFT JOIN projects p ON p.id = t.project_id
               WHERE t.status IN ('queued','running','in_progress','pending')
               ORDER BY CASE t.status WHEN 'running' THEN 0 WHEN 'in_progress' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END,
                        t.queue_order, t.id LIMIT 10"""
        ).fetchall()
    finally:
        conn.close()
    if not rows:
        return "📋 <b>Cola</b>\n✅ No hay tareas pendientes ni en cola."
    lines = ["📋 <b>Cola / pendientes:</b>"]
    for r in rows:
        lines.append(f"• <b>#{r['id']}</b> [{html.escape(str(r['pname'] or ''))}] {html.escape(str(r['title'] or ''))} <i>({r['status']})</i>")
    return "\n".join(lines)


def _status_text() -> str:
    try:
        from app.services.queue_runner import get_runner_status
        st = get_runner_status() or {}
        running = "🟢 en marcha" if st.get("running") or st.get("active") else "⚪ parado"
    except Exception:
        running = "❓ desconocido"
    conn = get_db_connection()
    try:
        counts = {r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) n FROM tasks GROUP BY status").fetchall()}
    finally:
        conn.close()
    summary = ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "sin tareas"
    return f"🚦 <b>Estado</b>\nEjecutor de cola: {running}\nTareas → {html.escape(summary)}"


# --------------------------------------------------------------------------
# Voz -> texto (Groq Whisper)
# --------------------------------------------------------------------------
def transcribe_voice(file_id: str) -> Optional[str]:
    """Descarga la nota de voz (getFile) y la transcribe con Groq Whisper. None si falla."""
    try:
        from app.services.external_llm import get_env_var
        api_key = get_env_var("GROQ_API_KEY")
        if not api_key:
            return None
        info = _tg_api("getFile", {"file_id": file_id}, timeout=15)
        file_path = (info.get("result") or {}).get("file_path")
        if not file_path:
            return None
        with urllib.request.urlopen(f"https://api.telegram.org/file/bot{_bot_token()}/{file_path}", timeout=30) as r:
            audio = r.read()
        boundary = "----JarvisWhisper" + uuid.uuid4().hex
        fname = os.path.basename(file_path) or "voice.ogg"
        parts = [
            f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\n{GROQ_WHISPER_MODEL}\r\n'.encode(),
            f'--{boundary}\r\nContent-Disposition: form-data; name="language"\r\n\r\nes\r\n'.encode(),
            f'--{boundary}\r\nContent-Disposition: form-data; name="response_format"\r\n\r\njson\r\n'.encode(),
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{fname}"\r\nContent-Type: audio/ogg\r\n\r\n'.encode(),
            audio,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
        req = urllib.request.Request(GROQ_WHISPER_URL, data=b"".join(parts), method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        req.add_header("Authorization", f"Bearer {api_key}")
        req.add_header("User-Agent", "RobotOrganizador/1.0")
        with urllib.request.urlopen(req, timeout=60) as r:
            text = (json.loads(r.read().decode("utf-8")).get("text") or "").strip()
        return text or None
    except Exception as e:
        logger.error(f"Transcripción Whisper fallida: {e}")
        return None


# --------------------------------------------------------------------------
# Propuesta IA y creación de tarea
# --------------------------------------------------------------------------
def generate_proposal(text: str, project_id: str) -> Dict[str, Any]:
    """Reutiliza smart_breakdown_task (lógica LLM externa + propuesta técnica existente)."""
    try:
        from app.services.project_scanner import smart_breakdown_task
        s = smart_breakdown_task(text, project_id=project_id) or {}
    except Exception as e:
        logger.error(f"Propuesta IA fallida: {e}")
        s = {}
    title = (s.get("title") or text.strip().split("\n")[0])[:120]
    return {
        "title": title,
        "description": s.get("description") or text,
        "validation": s.get("validation") or s.get("milestone_description") or "",
        "priority": s.get("priority") or "media",
        "milestone_type": s.get("milestone_type") or "manual",
        "milestone_target": s.get("milestone_target") or "",
        "selected_model": s.get("selected_model") or s.get("proposed_model") or "",
        "proposed_model": s.get("proposed_model") or "",
        "ai_proposal": (s.get("proposal") or {}).get("markdown", "") if isinstance(s.get("proposal"), dict) else "",
        "original_text": text,
    }


def _steps_from_proposal(md: str, limit: int = 6) -> List[str]:
    steps = []
    for line in (md or "").splitlines():
        l = line.strip()
        if l[:2].rstrip(".)").isdigit() or l.startswith(("- ", "* ")) or (l[:1].isdigit() and "." in l[:4]):
            steps.append(l.lstrip("-* ").strip())
        if len(steps) >= limit:
            break
    return steps


def format_proposal(draft: Dict[str, Any], project_name: str = "") -> str:
    e = lambda v: html.escape(str(v or ""), quote=False)
    lines = ["🧠 <b>Propuesta de tarea</b>", f"📁 <b>Proyecto:</b> {e(project_name)}",
             f"🏷 <b>Título:</b> {e(draft.get('title'))}",
             f"📝 <b>Descripción técnica:</b>\n{e(str(draft.get('description') or '')[:900])}"]
    steps = _steps_from_proposal(draft.get("ai_proposal", ""))
    if steps:
        lines.append("🪜 <b>Pasos:</b>\n" + "\n".join(f"{i}. {e(s[:160])}" for i, s in enumerate(steps, 1)))
    if draft.get("validation"):
        lines.append(f"✔️ <b>Validación:</b> {e(str(draft['validation'])[:300])}")
    lines.append(f"🤖 <b>Modelo sugerido:</b> {e(draft.get('selected_model') or 'auto')}")
    return "\n\n".join(lines)[:3900]


def proposal_markup() -> Dict[str, Any]:
    return {"inline_keyboard": [[
        {"text": "✅ Crear y lanzar", "callback_data": "draft:launch"},
        {"text": "📝 Solo guardar", "callback_data": "draft:save"},
        {"text": "❌ Cancelar", "callback_data": "draft:cancel"},
    ]]}


def create_task_from_draft(project_id: str, draft: Dict[str, Any], launch: bool = False) -> Dict[str, Any]:
    import asyncio
    from app import main as main_mod
    task = main_mod.TaskCreate(
        project_id=project_id, title=draft.get("title") or "Tarea desde Telegram",
        description=draft.get("description") or "", validation=draft.get("validation") or "",
        priority=draft.get("priority") or "media", milestone_type=draft.get("milestone_type") or "manual",
        milestone_target=draft.get("milestone_target") or "", ai_proposal=draft.get("ai_proposal") or "",
        proposed_model=draft.get("proposed_model") or "", selected_model=draft.get("selected_model") or "",
    )
    res = asyncio.run(main_mod.create_task(task))
    if launch and res.get("success"):
        lres = main_mod.launch_task(res["task_id"], selected_model=res.get("selected_model"))
        res["launch"] = lres
        if isinstance(lres, dict) and lres.get("success"):
            try:
                main_mod.start_queue_runner()
            except Exception as e:
                logger.error(f"No se pudo arrancar el runner: {e}")
    return res


# --------------------------------------------------------------------------
# Manejo de updates
# --------------------------------------------------------------------------
def _project_name(project_id: str) -> str:
    for p in list_active_projects(200):
        if p["id"] == project_id:
            return p["name"]
    return project_id


def _handle_text_for_task(chat_id: Any, text: str) -> None:
    sess = get_session(chat_id)
    project_id = sess["project_id"]
    _reply("⏳ Generando propuesta…")
    draft = generate_proposal(text, project_id)
    save_session(chat_id, "await_confirm", project_id, draft)
    _reply(format_proposal(draft, _project_name(project_id)), proposal_markup())


def _parse_id(data: str) -> Optional[int]:
    try:
        return int(data.split(":", 1)[1])
    except (IndexError, ValueError):
        return None


def _handle_iteration_comment(chat_id: Any, comment: str) -> None:
    """Crea la subtarea hija de iteración con el contexto real de la tarea + comentario del usuario."""
    from app.services import task_iteration as ti
    sess = get_session(chat_id)
    parent_id = (sess.get("draft") or {}).get("task_id")
    if not parent_id:
        save_session(chat_id, "idle")
        return _reply("No hay ninguna tarea en modo comentario.", main_menu_markup())
    res = ti.create_iteration_subtask(int(parent_id), comment, launch=False)
    if not res.get("success"):
        save_session(chat_id, "idle")
        return _reply(f"⚠️ No se pudo crear la iteración: {html.escape(str(res.get('error')))}", main_menu_markup())
    ctx = res["context"]
    save_session(chat_id, "await_iter_confirm", ctx["project_id"], {"task_id": parent_id, "subtask_id": res["task_id"]})
    e = lambda v: html.escape(str(v or ""), quote=False)
    commit = (ctx.get("commit_hash") or "")[:7] or "sin commit"
    _reply(
        f"🔁 <b>Subtarea #{res['task_id']}</b> creada (hija de #{parent_id}).\n"
        f"🏷 {e(res['title'])}\n📌 Contexto: commit <code>{e(commit)}</code> · {len(ctx.get('files') or [])} archivos · "
        f"{'con' if ctx.get('final_summary') else 'sin'} resumen final\n✏️ Comentario: <i>{e(comment[:600])}</i>",
        ti.iteration_confirm_markup(res["task_id"]),
    )


def _handle_task_review_callback(chat_id: Any, data: str) -> None:
    """Callbacks post-vídeo (task_ok/task_iter/task_retry) y confirmación de iteración (iter_*). No bloquean la cola."""
    from app.services import task_iteration as ti
    tid = _parse_id(data)
    if tid is None:
        return _reply("⚠️ Acción no válida.", main_menu_markup())
    action = data.split(":", 1)[0]
    if action == "task_ok":
        res = ti.confirm_task(tid)
        return _reply(f"✅ Tarea <b>#{tid}</b> dada por buena (confirmada)." if res.get("success")
                      else f"⚠️ {html.escape(str(res.get('error')))}", main_menu_markup())
    if action == "task_iter":
        if not ti.build_task_context(tid):
            return _reply(f"⚠️ Tarea #{tid} no encontrada.", main_menu_markup())
        save_session(chat_id, "await_iter_comment", "", {"task_id": tid})
        return _reply(f"✏️ Modo comentario para la tarea <b>#{tid}</b>.\nEnvíame el texto o una 🎙 nota de voz con los cambios que quieres.")
    if action == "task_retry":
        res = ti.retry_task(tid, start_runner=True)
        return _reply(f"🔁 Tarea <b>#{tid}</b> relanzada a la cola." if res.get("success")
                      else f"⚠️ No se pudo relanzar #{tid}: {html.escape(str((res.get('launch') or {}).get('error') or res.get('error')))}",
                      main_menu_markup())
    if action in ("iter_launch", "iter_queue"):
        res = ti.enqueue_subtask(tid, start_runner=(action == "iter_launch"))
        save_session(chat_id, "idle")
        ok = (res.get("launch") or {}).get("success")
        if not ok:
            return _reply(f"⚠️ No se pudo encolar #{tid}: {html.escape(str((res.get('launch') or {}).get('error')))}", main_menu_markup())
        return _reply(f"🚀 Subtarea <b>#{tid}</b> lanzada ahora." if action == "iter_launch"
                      else f"📝 Subtarea <b>#{tid}</b> encolada (se ejecutará en su turno).", main_menu_markup())
    if action == "iter_cancel":
        res = ti.cancel_subtask(tid)
        save_session(chat_id, "idle")
        return _reply(f"❌ Iteración #{tid} cancelada." if res.get("success")
                      else f"⚠️ {html.escape(str(res.get('error')))}", main_menu_markup())
    _reply("⚠️ Acción no reconocida.", main_menu_markup())


TASK_REVIEW_PREFIXES = ("task_ok:", "task_iter:", "task_retry:", "iter_launch:", "iter_queue:", "iter_cancel:")


def _handle_callback(chat_id: Any, data: str) -> None:
    sess = get_session(chat_id)
    if data.startswith(TASK_REVIEW_PREFIXES):
        return _handle_task_review_callback(chat_id, data)
    if data == "menu:new":
        projs = list_active_projects()
        if not projs:
            return _reply("No hay proyectos activos.", main_menu_markup())
        save_session(chat_id, "await_project")
        _reply("📁 Elige el proyecto de la nueva tarea:", projects_markup())
    elif data == "menu:queue":
        _reply(_queue_text(), main_menu_markup())
    elif data == "menu:status":
        _reply(_status_text(), main_menu_markup())
    elif data == "menu:summary":
        if not list_active_projects():
            return _reply("No hay proyectos activos.", main_menu_markup())
        _reply("📊 Elige el proyecto para el resumen:", summary_projects_markup())
    elif data.startswith("sum:"):
        _send_project_summary(data[4:])
    elif data.startswith("sumtasks:"):
        pid = data[9:]
        _reply(_project_tasks_text(pid), summary_markup(pid))
    elif data.startswith("proj:"):
        pid = data[5:]
        save_session(chat_id, "await_text", pid)
        _reply(f"✍️ Proyecto <b>{html.escape(_project_name(pid))}</b>.\nEnvíame el texto o una 🎙 nota de voz describiendo la tarea.")
    elif data == "draft:cancel":
        save_session(chat_id, "idle")
        _reply("❌ Tarea cancelada.", main_menu_markup())
    elif data in ("draft:launch", "draft:save"):
        if sess["state"] != "await_confirm" or not sess["draft"]:
            return _reply("No hay ninguna propuesta pendiente.", main_menu_markup())
        launch = data == "draft:launch"
        try:
            res = create_task_from_draft(sess["project_id"], sess["draft"], launch=launch)
        except Exception as e:
            logger.error(f"Error creando tarea: {e}")
            return _reply(f"⚠️ No se pudo crear la tarea: {html.escape(str(e))}", main_menu_markup())
        save_session(chat_id, "idle")
        tid = res.get("task_id")
        _reply(f"🚀 Tarea <b>#{tid}</b> creada y lanzada a la cola." if launch else f"📝 Tarea <b>#{tid}</b> guardada (pendiente).",
               main_menu_markup())


def _handle_message(chat_id: Any, msg: Dict[str, Any]) -> None:
    text = (msg.get("text") or "").strip()
    voice = msg.get("voice") or msg.get("audio")
    sess = get_session(chat_id)
    if text in ("/start", "/menu", "menu", "Menú"):
        save_session(chat_id, "idle")
        return _reply("🤖 <b>JARVIS</b> · ¿Qué quieres hacer?", main_menu_markup())
    if text in (BTN_NEW, "/nueva"):
        return _handle_callback(chat_id, "menu:new")
    if text in (BTN_QUEUE, "/cola"):
        return _handle_callback(chat_id, "menu:queue")
    if text in (BTN_STATUS, "/estado"):
        return _handle_callback(chat_id, "menu:status")
    if text in (BTN_SUMMARY, "/resumen"):
        return _handle_callback(chat_id, "menu:summary")
    if sess["state"] == "await_iter_comment":
        if voice:
            transcript = transcribe_voice(voice.get("file_id", ""))
            if not transcript:
                return _reply("⚠️ No pude transcribir la nota de voz. Envíame el comentario como texto.")
            _reply(f"🎙 Transcripción: <i>{html.escape(transcript[:500])}</i>")
            return _handle_iteration_comment(chat_id, transcript)
        if text and not text.startswith("/"):
            return _handle_iteration_comment(chat_id, text)
    if sess["state"] == "await_text":
        if voice:
            transcript = transcribe_voice(voice.get("file_id", ""))
            if not transcript:
                return _reply("⚠️ No pude transcribir la nota de voz. Envíame la descripción como texto.")
            _reply(f"🎙 Transcripción: <i>{html.escape(transcript[:500])}</i>")
            return _handle_text_for_task(chat_id, transcript)
        if text and not text.startswith("/"):
            return _handle_text_for_task(chat_id, text)
    _reply("Usa /menu para ver las opciones.", main_menu_markup())


def process_update(update: Dict[str, Any]) -> bool:
    """Procesa un update. Devuelve False si se ignora (chat no autorizado)."""
    cb = update.get("callback_query")
    msg = update.get("message") or update.get("edited_message")
    if cb:
        chat_id = ((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id")
    elif msg:
        chat_id = (msg.get("chat") or {}).get("id")
    else:
        return False
    if not is_authorized(chat_id) or (msg and not is_authorized((msg.get("from") or {}).get("id", chat_id))):
        _state["ignored_unauthorized"] += 1
        logger.warning(f"Update ignorado: chat_id no autorizado {chat_id}")
        return False
    try:
        if cb:
            try:
                _tg_api("answerCallbackQuery", {"callback_query_id": cb.get("id", "")}, timeout=10)
            except Exception:
                pass
            _handle_callback(chat_id, cb.get("data") or "")
        else:
            _handle_message(chat_id, msg)
    except Exception as e:
        logger.exception("Error procesando update")
        _state["last_error"] = str(e)
    _state["processed"] += 1
    return True


def clear_webhook_if_present() -> Dict[str, Any]:
    """Limpia un webhook activo en Telegram si impide usar getUpdates (HTTP 409 Conflict)."""
    try:
        info = _tg_api("getWebhookInfo", timeout=10)
        wh_url = ((info.get("result") or {}).get("url") or "").strip()
        if wh_url:
            logger.info(f"Limpiando webhook previo en Telegram ({wh_url}) para activar polling getUpdates.")
            _tg_api("deleteWebhook", {"drop_pending_updates": "false"}, timeout=10)
            return {"cleared": True, "previous_url": wh_url}
        return {"cleared": False, "previous_url": ""}
    except Exception as e:
        logger.warning(f"No se pudo comprobar/limpiar webhook de Telegram: {e}")
        return {"cleared": False, "error": str(e)}


def poll_once(timeout: int = 20) -> int:
    offset = int(get_setting("telegram_listener_offset", "0") or 0)
    params = {"offset": offset, "timeout": timeout, "allowed_updates": json.dumps(["message", "callback_query"])}
    try:
        res = _tg_api("getUpdates", params, timeout=timeout + 15)
    except urllib.error.HTTPError as he:
        if he.code == 409:
            clear_webhook_if_present()
            res = _tg_api("getUpdates", params, timeout=timeout + 15)
        else:
            raise
    n = 0
    for upd in res.get("result", []):
        offset = max(offset, int(upd["update_id"]) + 1)
        set_setting("telegram_listener_offset", str(offset))
        process_update(upd)
        n += 1
    _state["last_poll"] = datetime.now().isoformat()
    return n


def _loop() -> None:
    clear_webhook_if_present()
    while not _stop_event.is_set():
        try:
            poll_once()
            _state["last_error"] = ""
        except Exception as e:
            _state["last_error"] = str(e)
            _stop_event.wait(5)
    _state["running"] = False


def start_listener() -> Dict[str, Any]:
    global _thread
    with _lock:
        if _thread and _thread.is_alive():
            return {"success": True, "already_running": True, **get_listener_status()}
        _stop_event.clear()
        _thread = threading.Thread(target=_loop, name="telegram-bot-listener", daemon=True)
        _state.update(running=True, started_at=datetime.now().isoformat())
        _thread.start()
    return {"success": True, "already_running": False, **get_listener_status()}


def stop_listener() -> Dict[str, Any]:
    _stop_event.set()
    _state["running"] = False
    return {"success": True, **get_listener_status()}


def get_listener_status() -> Dict[str, Any]:
    alive = bool(_thread and _thread.is_alive())
    return {"running": alive and not _stop_event.is_set(), "authorized_chat_id": AUTHORIZED_CHAT_ID,
            "started_at": _state["started_at"], "last_poll": _state["last_poll"], "processed": _state["processed"],
            "ignored_unauthorized": _state["ignored_unauthorized"], "last_error": _state["last_error"]}
