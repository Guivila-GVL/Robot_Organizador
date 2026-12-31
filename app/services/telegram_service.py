import os
import re
import json
import html
import logging
import urllib.request
import urllib.parse
from datetime import datetime
from typing import Optional, Dict, Any, List
from app.database import get_db_connection

logger = logging.getLogger("telegram_service")

def get_setting(key: str, default: str = "") -> str:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row["value"] if row else default

def set_setting(key: str, value: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()

def send_telegram_message(text: str, parse_mode: str = "HTML", reply_markup: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    bot_token = get_setting("telegram_bot_token", os.getenv("TELEGRAM_BOT_TOKEN", "9105103272:AAFGeDC3PgT1yLSoOkJuuMXcvJFefanyIoE"))
    chat_id = get_setting("telegram_chat_id", "7156474626")

    if not bot_token or not chat_id:
        return {"success": False, "error": "Bot token o Chat ID no configurados"}

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode
    }
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)

    try:
        data = urllib.parse.urlencode(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=10) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            return {"success": True, "result": res_data}
    except Exception as e:
        logger.error(f"Error al enviar mensaje por Telegram: {e}")
        return {"success": False, "error": str(e)}

def send_telegram_photo(photo_path: str, caption: str = "", parse_mode: str = "HTML", reply_markup: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    bot_token = get_setting("telegram_bot_token", os.getenv("TELEGRAM_BOT_TOKEN", "9105103272:AAFGeDC3PgT1yLSoOkJuuMXcvJFefanyIoE"))
    chat_id = get_setting("telegram_chat_id", "7156474626")

    if not bot_token or not chat_id:
        return {"success": False, "error": "Bot token o Chat ID no configurados"}

    if not os.path.exists(photo_path):
        # Fallback to text message if photo doesn't exist
        return send_telegram_message(f"{caption}\n\n<i>(Imagen adjunta no encontrada en disco: {os.path.basename(photo_path)})</i>", parse_mode)

    url = f"https://api.telegram.org/bot{bot_token}/sendPhoto"
    boundary = "----WebKitFormBoundaryRobotOrganizador7MA4YWxkTrZu0gW"
    
    try:
        # El límite de caption en sendPhoto de Telegram es de 1024 caracteres
        send_full_text_separately = False
        photo_caption = caption
        if caption and len(caption) > 1024:
            photo_caption = caption[:1000] + "..."
            send_full_text_separately = True

        filename = os.path.basename(photo_path)
        with open(photo_path, "rb") as f:
            file_bytes = f.read()

        parts = []
        # chat_id
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}\r\n".encode("utf-8"))
        # caption
        if photo_caption:
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{photo_caption}\r\n".encode("utf-8"))
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"parse_mode\"\r\n\r\n{parse_mode}\r\n".encode("utf-8"))
        if reply_markup:
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"reply_markup\"\r\n\r\n{json.dumps(reply_markup, ensure_ascii=False)}\r\n".encode("utf-8"))
        # photo file
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"{filename}\"\r\nContent-Type: image/jpeg\r\n\r\n".encode("utf-8"))
        parts.append(file_bytes)
        parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))

        body = b"".join(parts)
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")

        with urllib.request.urlopen(req, timeout=15) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            # Si el caption era muy largo, enviamos el texto íntegro en un mensaje subsiguiente
            if send_full_text_separately:
                send_telegram_message(caption, parse_mode=parse_mode)
            return {"success": True, "result": res_data}
    except Exception as e:
        logger.error(f"Error al enviar foto por Telegram: {e}")
        # Si falla el envío de la foto, enviamos al menos el mensaje de texto
        text_fallback = f"{caption}\n\n<i>(Nota: No se pudo subir la imagen por error de red: {e})</i>"
        return send_telegram_message(text_fallback, parse_mode)

def trigger_n8n_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    n8n_url = get_setting("n8n_webhook_url", "http://localhost:5678/webhook/robot-task-completed")
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(n8n_url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as response:
            return {"success": True, "status": response.status}
    except Exception as e:
        logger.warning(f"Webhook n8n no disponible o no configurado aún ({e}).")
        return {"success": False, "error": str(e)}

def format_queue_for_telegram(queue_data: Dict[str, Any]) -> str:
    """
    Genera el bloque HTML formateado para Telegram con las tareas en la Cola Global.
    Permite saber de un vistazo cuál es la siguiente tarea a trabajar.
    """
    tasks = queue_data.get("tasks", [])
    total_in_queue = queue_data.get("total_in_queue", 0)
    total_pending = queue_data.get("total_pending", 0)

    if not tasks or total_in_queue == 0:
        if total_pending > 0:
            return (
                "🎯 <b>Cola Global de Ejecución:</b>\n"
                f"✅ <i>Secuencia actual finalizada ({total_pending} tareas pendientes en backlog). Pulsa ▶️ Lanzar Tarea para añadir más a la cola.</i>"
            )
        else:
            return (
                "🎯 <b>Cola Global de Ejecución:</b>\n"
                "🎉 <i>¡Todas las tareas completadas! No quedan tareas pendientes en ningún proyecto.</i>"
            )

    header = "🚀 <b>Continuando automáticamente con la siguiente tarea:</b>" if total_in_queue == 1 else f"🚀 <b>Secuencia en marcha — Continuando automáticamente ({total_in_queue} en cola):</b>"
    lines = [header]

    for idx, t in enumerate(tasks, 1):
        safe_proj = html.escape(t.get("project_name") or "Proyecto", quote=False)
        safe_title = html.escape(t.get("title") or "", quote=False)
        icon = "▶️" if idx == 1 else "⏳"
        p_badge = ""
        p_val = (t.get("priority") or "").lower()
        if p_val in ("alta", "urgente"):
            p_badge = " 🔥"
        motor_name = (t.get("selected_model") or t.get("proposed_model") or "").strip()
        motor_badge = f" · 🤖 <code>{html.escape(motor_name, quote=False)}</code>" if motor_name else ""

        lines.append(f"{icon} <b>#{idx} [{safe_proj}]</b> {safe_title}{p_badge} <i>(ID #{t['id']})</i>{motor_badge}")

    remaining = total_in_queue - len(tasks)
    if remaining > 0:
        lines.append(f"<i>... y {remaining} tarea{'s' if remaining > 1 else ''} más en cola global</i>")

    return "\n".join(lines)

TELEGRAM_MAX_CHARS = 4096
_ALLOWED_TAGS_RE = re.compile(r"&lt;(/?)(b|i|u|s|code|pre)&gt;", re.IGNORECASE)
_STATUS_ICON = {"A": "🆕", "M": "✏️", "D": "🗑️", "R": "🔀"}


def sanitize_telegram_html(text: str) -> str:
    """Escapa el texto libre conservando solo las etiquetas HTML simples soportadas por Telegram."""
    escaped = html.escape(text or "", quote=False)
    return _ALLOWED_TAGS_RE.sub(lambda m: f"<{m.group(1)}{m.group(2).lower()}>", escaped)


def _strip_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "")


def _truncate_plain(text: str, limit: int) -> str:
    text = text or ""
    if len(text) <= limit:
        return text
    if limit <= 1:
        return "…"[:max(limit, 0)]
    cut = text[:limit - 1]
    for sep in ("\n", ". ", " "):
        pos = cut.rfind(sep)
        if pos >= int(limit * 0.6):
            cut = cut[:pos]
            break
    return cut.rstrip() + "…"


def truncate_telegram_html(text: str, limit: int = TELEGRAM_MAX_CHARS) -> str:
    """Garantiza el límite de Telegram; si hay que cortar, se eliminan etiquetas para no dejar HTML desbalanceado."""
    if len(text or "") <= limit:
        return text or ""
    plain = html.unescape(_strip_tags(text))
    out = html.escape(_truncate_plain(plain, limit - 40), quote=False)
    while len(out) > limit - 2:
        plain = plain[: max(0, len(plain) - (len(out) - limit) - 20)]
        out = html.escape(_truncate_plain(plain, len(plain)), quote=False)
    return out + "\n…"


def format_changed_files_for_telegram(changes: Dict[str, Any], max_files: int = 10) -> str:
    files: List[Dict[str, Any]] = []
    seen = set()
    for f in (changes.get("files") or []) + (changes.get("pending_files") or []):
        if f.get("path") and f["path"] not in seen:
            seen.add(f["path"])
            files.append(f)
    if not files:
        return ""
    lines = [f"📂 <b>Archivos clave ({len(files)}):</b>"]
    for f in files[:max_files]:
        icon = _STATUS_ICON.get(f.get("status", "M"), "✏️")
        stats = f" (+{f['additions']}/-{f['deletions']})" if "additions" in f else ""
        lines.append(f"{icon} <code>{html.escape(f['path'], quote=False)}</code>{stats}")
    if len(files) > max_files:
        lines.append(f"<i>… y {len(files) - max_files} archivo{'s' if len(files) - max_files > 1 else ''} más</i>")
    return "\n".join(lines)


def build_rich_completion_message(
    project_name: str,
    task_title: str,
    result_text: str,
    changes: Optional[Dict[str, Any]] = None,
    protocol_summary: str = "",
    queue_section: str = "",
    task_id: Optional[int] = None,
    tests: Optional[List[str]] = None,
    limit: int = TELEGRAM_MAX_CHARS
) -> str:
    """
    Mensaje de cierre (Hito 4 / 100%) enriquecido: qué se ha hecho, archivos clave, commit,
    validación y checklist de protocolo, respetando el límite de 4.096 caracteres de Telegram.
    """
    changes = changes or {}
    safe_project = html.escape(project_name or "Proyecto", quote=False)
    safe_title = html.escape(task_title or "Tarea", quote=False)
    id_badge = f" <i>(ID #{task_id})</i>" if task_id else ""
    header = f"✅ <b>Hito Completado (100%): {safe_project}</b>\n\n📌 <b>Tarea:</b> {safe_title}{id_badge}"

    if changes.get("commit_hash"):
        short = html.escape(changes.get("commit_short") or changes["commit_hash"][:7], quote=False)
        subj = html.escape(_truncate_plain(changes.get("commit_subject") or "", 90), quote=False)
        link = f'<a href="{html.escape(changes["commit_url"])}">{short}</a>' if changes.get("commit_url") else f"<code>{short}</code>"
        commit_line = f"🔀 <b>Commit:</b> {link} · {subj}"
    elif changes.get("has_git"):
        commit_line = "🔀 <b>Commit:</b> ⏳ se publica ahora en el commit del protocolo (push origin main)"
    else:
        commit_line = ""
    tests_line = f"🧪 <b>Validación:</b> {html.escape(' · '.join(tests[:3]), quote=False)}" if tests else ""
    protocol_block = sanitize_telegram_html(protocol_summary) if protocol_summary else ""
    footer = "⏱ <i>Robot Organizador 2026</i>"

    def _compose(result_html: str, files_html: str, queue_html: str) -> str:
        blocks = [header, f"💬 <b>Qué se ha implementado:</b>\n{result_html}" if result_html else "",
                  files_html, "\n".join(x for x in (commit_line, tests_line) if x), protocol_block, queue_html, footer]
        return "\n\n".join(b for b in blocks if b)

    result_html = sanitize_telegram_html(result_text)
    for max_files, queue_html in ((10, queue_section), (10, ""), (6, ""), (3, "")):
        files_html = format_changed_files_for_telegram(changes, max_files=max_files)
        msg = _compose(result_html, files_html, queue_html)
        if len(msg) <= limit:
            return msg
    # Recortar el resumen implementado (como texto plano para no romper el HTML) hasta encajar
    files_html = format_changed_files_for_telegram(changes, max_files=3)
    base_len = len(_compose("X", files_html, "")) - 1
    budget = max(80, limit - base_len - 10)
    plain = html.unescape(_strip_tags(result_text or ""))
    short = html.escape(_truncate_plain(plain, budget), quote=False)
    while len(short) > budget and budget > 20:
        plain = plain[: len(plain) - (len(short) - budget) - 5]
        short = html.escape(_truncate_plain(plain, len(plain)), quote=False)
    return truncate_telegram_html(_compose(short, files_html, ""), limit)


def notify_task_milestone(
    project_name: str,
    task_title: str,
    milestone_comment: str,
    image_path: Optional[str] = None,
    completed_task_id: Optional[int] = None,
    next_tasks: Optional[List[Dict[str, Any]]] = None,
    changes: Optional[Dict[str, Any]] = None,
    protocol_summary: str = "",
    tests: Optional[List[str]] = None
) -> Dict[str, Any]:
    enabled = get_setting("notify_telegram_enabled", "true").lower() == "true"
    if not enabled:
        return {"success": True, "message": "Notificaciones desactivadas"}

    use_n8n = get_setting("notify_via_n8n", "false").lower() == "true"

    # Obtener las siguientes tareas de la Cola Global si no vienen pasadas explícitamente
    if next_tasks is not None:
        queue_data = {
            "tasks": next_tasks,
            "total_in_queue": len(next_tasks),
            "total_pending": 0
        }
    else:
        try:
            from app.services.execution_queue import get_next_global_queue_tasks
            queue_data = get_next_global_queue_tasks(exclude_task_id=completed_task_id, limit=4)
        except Exception as e:
            logger.warning(f"No se pudo consultar la Cola Global para el reporte Telegram: {e}")
            queue_data = {"tasks": [], "total_in_queue": 0, "total_pending": 0}

    queue_section = format_queue_for_telegram(queue_data)

    safe_project = html.escape(project_name, quote=False)
    safe_title = html.escape(task_title, quote=False)

    if changes is not None:
        caption = build_rich_completion_message(
            project_name=project_name,
            task_title=task_title,
            result_text=milestone_comment,
            changes=changes,
            protocol_summary=protocol_summary,
            queue_section=queue_section,
            task_id=completed_task_id,
            tests=tests
        )
    else:
        caption = truncate_telegram_html(
            f"✅ <b>Hito Completado: {safe_project}</b>\n\n"
            f"📌 <b>Tarea:</b> {safe_title}\n"
            f"💬 <b>Resultado:</b>\n{milestone_comment}\n\n"
            f"{queue_section}\n\n"
            f"⏱ <i>Robot Organizador 2026</i>"
        )

    result = {}
    if use_n8n:
        payload = {
            "project": project_name,
            "task": task_title,
            "comment": milestone_comment,
            "image_path": image_path,
            "caption": caption,
            "next_tasks": queue_data.get("tasks", []),
            "total_in_queue": queue_data.get("total_in_queue", 0),
            "total_pending": queue_data.get("total_pending", 0)
        }
        result = trigger_n8n_webhook(payload)
        # Si n8n falla o no está respondiendo, hacemos fallback directo a Telegram
        if not result.get("success"):
            if image_path and os.path.exists(image_path):
                return send_telegram_photo(image_path, caption)
            else:
                return send_telegram_message(caption)
        return result

    # Envío directo por Telegram
    if image_path and os.path.exists(image_path):
        return send_telegram_photo(image_path, caption)
    else:
        return send_telegram_message(caption)


STAGE_CONFIG: Dict[str, Dict[str, str]] = {
    "plan": {
        "title": "💡 <b>Hito Intermedio: Ya se ha pensado en cómo implementarlo</b>",
        "badge": "💡 Estrategia concebida",
        "default_desc": "Se ha definido la arquitectura, los componentes a modificar y la estrategia técnica de implementación."
    },
    "development": {
        "title": "⚙️ <b>Hito Intermedio: Comienza el Desarrollo</b>",
        "badge": "🛠️ Implementación en marcha",
        "default_desc": "Comienza la fase de desarrollo, codificación y edición de archivos del proyecto."
    },
    "validation": {
        "title": "🧪 <b>Hito Intermedio: Comienza la Validación</b>",
        "badge": "🔬 Fin desarrollo ➔ Inicio validación",
        "default_desc": "Ha acabado el desarrollo y ahora comienza la fase de validación técnica y pruebas."
    }
}


def notify_task_started(
    project_name: str,
    task_title: str,
    task_id: Optional[int] = None,
    model_name: Optional[str] = None,
    started_at: Optional[str] = None,
    queue_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Informa por Telegram del arranque de una nueva tarea:
    - Nombre del proyecto y de la tarea (con ID).
    - Hora exacta en la que comienza la tarea.
    - Motor de IA asignado.
    - Estado de la Cola Global y siguientes tareas programadas.
    """
    enabled = get_setting("notify_telegram_enabled", "true").lower() == "true"
    if not enabled:
        return {"success": True, "message": "Notificaciones desactivadas"}

    start_str = started_at or datetime.now().strftime("%H:%M:%S (%d/%m/%Y)")
    safe_project = html.escape(project_name, quote=False)
    safe_title = html.escape(task_title, quote=False)
    id_badge = f" <i>(ID #{task_id})</i>" if task_id else ""
    model_line = f"\n🧠 <b>Motor IA:</b> {html.escape(model_name, quote=False)}" if model_name else ""

    if queue_data is None:
        try:
            from app.services.execution_queue import get_next_global_queue_tasks
            queue_data = get_next_global_queue_tasks(exclude_task_id=task_id, limit=3)
        except Exception as e:
            logger.warning(f"No se pudo consultar la Cola Global para aviso de inicio: {e}")
            queue_data = {"tasks": [], "total_in_queue": 0, "total_pending": 0}

    queue_section = format_queue_for_telegram(queue_data)

    text = (
        f"🚀 <b>Nueva Tarea Iniciada: {safe_project}</b>\n\n"
        f"📌 <b>Tarea:</b> {safe_title}{id_badge}\n"
        f"⏰ <b>Hora de inicio:</b> {start_str}"
        f"{model_line}\n\n"
        f"{queue_section}\n\n"
        f"⏱ <i>Robot Organizador 2026</i>"
    )

    use_n8n = get_setting("notify_via_n8n", "false").lower() == "true"
    if use_n8n:
        payload = {
            "event": "task_started",
            "project": project_name,
            "task": task_title,
            "task_id": task_id,
            "model": model_name,
            "started_at": start_str,
            "caption": text,
            "next_tasks": queue_data.get("tasks", []),
            "total_in_queue": queue_data.get("total_in_queue", 0)
        }
        res = trigger_n8n_webhook(payload)
        if not res.get("success"):
            return send_telegram_message(text)
        return res

    return send_telegram_message(text)


def notify_task_intermediate_stage(
    project_name: str,
    task_title: str,
    stage: str,
    stage_description: str = "",
    task_id: Optional[int] = None,
    progress_pct: Optional[int] = None,
    current_time: Optional[str] = None
) -> Dict[str, Any]:
    """
    Informa por Telegram de un hito intermedio de la tarea en curso:
    - 'plan': Ya se ha pensado en cómo implementarlo (estrategia técnica definida).
    - 'development': Comienza el desarrollo (codificación en curso).
    - 'validation': Ha acabado el desarrollo y ahora comienza la validación.
    """
    enabled = get_setting("notify_telegram_enabled", "true").lower() == "true"
    if not enabled:
        return {"success": True, "message": "Notificaciones desactivadas"}

    now_str = current_time or datetime.now().strftime("%H:%M:%S (%d/%m/%Y)")
    safe_project = html.escape(project_name, quote=False)
    safe_title = html.escape(task_title, quote=False)
    id_badge = f" <i>(ID #{task_id})</i>" if task_id else ""
    pct_badge = f" <b>[{progress_pct}%]</b>" if progress_pct is not None else ""

    stage_key = stage.lower().strip() if stage else "custom"
    cfg = STAGE_CONFIG.get(stage_key, {
        "title": f"📊 <b>Hito Intermedio de Avance{pct_badge}</b>",
        "badge": "📌 Avance registrado",
        "default_desc": stage_description or "Paso intermedio en curso."
    })

    header = cfg["title"]
    badge_label = cfg["badge"]
    detail = stage_description.strip() if stage_description and stage_description.strip() else cfg["default_desc"]
    safe_detail = html.escape(detail, quote=False)

    text = (
        f"{header}\n\n"
        f"📁 <b>Proyecto:</b> {safe_project}\n"
        f"📌 <b>Tarea:</b> {safe_title}{id_badge}\n"
        f"🏷️ <b>Hito:</b> {badge_label}{pct_badge}\n"
        f"📝 <b>Detalle:</b>\n{safe_detail}\n\n"
        f"⏰ <b>Hora:</b> {now_str}\n"
        f"⏱ <i>Robot Organizador 2026</i>"
    )

    use_n8n = get_setting("notify_via_n8n", "false").lower() == "true"
    if use_n8n:
        payload = {
            "event": f"task_stage_{stage_key}",
            "stage": stage_key,
            "project": project_name,
            "task": task_title,
            "task_id": task_id,
            "progress_pct": progress_pct,
            "detail": detail,
            "time": now_str,
            "caption": text
        }
        res = trigger_n8n_webhook(payload)
        if not res.get("success"):
            return send_telegram_message(text)
        return res

    return send_telegram_message(text)


def notify_quota_recovered(
    recovered_models: List[Dict[str, Any]],
    queued_tasks: Optional[List[Dict[str, Any]]] = None,
    pending_tasks: Optional[List[Dict[str, Any]]] = None,
    all_were_exhausted: bool = False,
) -> Dict[str, Any]:
    """Envía por Telegram un aviso de recuperación de cuota de modelos IA con el resumen de tareas pendientes."""
    if not recovered_models:
        return {"success": False, "skipped": True, "reason": "no_recovered_models"}

    now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    header = (
        "🟢 <b>Watchdog Antigravity: ¡Cuota Recuperada! (Todos estaban agotados)</b>"
        if all_were_exhausted
        else "🟢 <b>Watchdog Antigravity: Cuota de Motor(es) Recuperada</b>"
    )

    model_lines = []
    for m in recovered_models:
        name = html.escape(str(m.get("name") or "Modelo"), quote=False)
        pct = int(m.get("quota_remaining_pct", 0) or 0)
        model_lines.append(f"• 🤖 <b>{name}</b> — <code>{pct}%</code> disponible")

    queued = queued_tasks or []
    pending = pending_tasks or []

    task_lines = []
    if queued:
        task_lines.append(f"\n📋 <b>En Cola Global ({len(queued)} en progreso):</b>")
        for idx, t in enumerate(queued[:8], 1):
            proj = html.escape(str(t.get("project_name") or "Proyecto"), quote=False)
            title = html.escape(str(t.get("title") or ""), quote=False)
            icon = "▶️" if idx == 1 else "⏳"
            task_lines.append(f"{icon} <b>#{t['id']} [{proj}]</b> {title}")
        if len(queued) > 8:
            task_lines.append(f"<i>... y {len(queued) - 8} tarea(s) más en cola</i>")

    if pending:
        task_lines.append(f"\n🗂️ <b>Pendientes en Backlog ({len(pending)}):</b>")
        for t in pending[:8]:
            proj = html.escape(str(t.get("project_name") or "Proyecto"), quote=False)
            title = html.escape(str(t.get("title") or ""), quote=False)
            task_lines.append(f"• <b>#{t['id']} [{proj}]</b> {title}")
        if len(pending) > 8:
            task_lines.append(f"<i>... y {len(pending) - 8} pendiente(s) más</i>")

    if not queued and not pending:
        task_lines.append("\n✅ <i>No hay tareas pendientes ni en cola esperando ejecución.</i>")

    text = (
        f"{header}\n\n"
        f"🔋 <b>Motores disponibles de nuevo:</b>\n"
        + "\n".join(model_lines)
        + "\n"
        + "\n".join(task_lines)
        + f"\n\n⏰ <b>Hora:</b> {now_str}\n⏱ <i>Robot Organizador 2026</i>"
    )
    return send_telegram_message(truncate_telegram_html(text))


def notify_queue_resumed_after_quota(
    task: Dict[str, Any],
    recovered_models: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Notifica por Telegram la reanudación automática de la Cola Global tras recuperar cuota."""
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    proj = html.escape(str(task.get("project_name") or "Proyecto"), quote=False)
    title = html.escape(str(task.get("title") or ""), quote=False)
    tid = task.get("id")
    motor_info = ""
    if recovered_models:
        top = recovered_models[0]
        m_name = html.escape(str(top.get("name") or ""), quote=False)
        m_pct = int(top.get("quota_remaining_pct", 0) or 0)
        motor_info = f"\n🤖 <b>Motor disponible:</b> {m_name} (<code>{m_pct}%</code>)"

    text = (
        "▶️ <b>Cola Global Reanudada Automáticamente</b>\n\n"
        f"📌 <b>Tarea reanudada:</b> #{tid} [{proj}] {title}"
        f"{motor_info}\n"
        f"⏰ <b>Hora:</b> {now_str}\n"
        "⏱ <i>Robot Organizador 2026</i>"
    )
    return send_telegram_message(truncate_telegram_html(text))




def send_telegram_video(video_path: str, caption: str = "", parse_mode: str = "HTML", reply_markup: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Envía un .mp4 vía sendVideo (multipart/form-data). Fallback a send_telegram_message."""
    bot_token = get_setting("telegram_bot_token", os.getenv("TELEGRAM_BOT_TOKEN", "9105103272:AAFGeDC3PgT1yLSoOkJuuMXcvJFefanyIoE"))
    chat_id = get_setting("telegram_chat_id", "7156474626")
    if not bot_token or not chat_id:
        return {"success": False, "error": "Bot token o Chat ID no configurados"}
    if not video_path or not os.path.exists(video_path):
        return send_telegram_message(f"{caption}\n\n<i>(Vídeo no encontrado)</i>", parse_mode, reply_markup=reply_markup)
    boundary = "----RobotOrganizadorVideoBoundary7MA4YWxkTrZu0gW"
    try:
        vcaption = caption or ""
        extra_text = False
        if len(vcaption) > 1024:
            vcaption = vcaption[:1000] + "..."
            extra_text = True
        with open(video_path, "rb") as f:
            file_bytes = f.read()
        def field(n, v):
            return f'--{boundary}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode("utf-8")
        parts = [field("chat_id", chat_id), field("supports_streaming", "true")]
        if vcaption:
            parts += [field("caption", vcaption), field("parse_mode", parse_mode)]
        if reply_markup:
            parts.append(field("reply_markup", json.dumps(reply_markup, ensure_ascii=False)))
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="video"; filename="{os.path.basename(video_path)}"\r\nContent-Type: video/mp4\r\n\r\n'.encode("utf-8"))
        parts.append(file_bytes)
        parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
        req = urllib.request.Request(f"https://api.telegram.org/bot{bot_token}/sendVideo", data=b"".join(parts), method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        with urllib.request.urlopen(req, timeout=60) as response:
            res_data = json.loads(response.read().decode("utf-8"))
        if extra_text:
            send_telegram_message(caption, parse_mode=parse_mode)
        return {"success": True, "result": res_data}
    except Exception as e:
        logger.error(f"Error al enviar vídeo por Telegram: {e}")
        return send_telegram_message(f"{caption}\n\n<i>(No se pudo subir el vídeo: {e})</i>", parse_mode, reply_markup=reply_markup)
