import os
from datetime import datetime
from typing import Dict, Any, Optional, List
from app.database import get_db_connection
from app.services.activity_logger import log_activity

WORKSPACE_ROOT = r"D:\OneDrive\04_Desarrollo_proyectos"
QUEUE_FILE = os.path.join(WORKSPACE_ROOT, "0000_Utilidades", "COLA_EJECUCION_ANTIGRAVITY.md")

SYNTHETIC_TEST_TASK_PREFIXES = (
    "tarea temporal test",
    "tarea de prueba validación estructurada",
    "título inicial borrador",
    "título definitivo revisado",
)

SYNTHETIC_TASK_FILTER_SQL = (
    "AND LOWER(TRIM(COALESCE(t.title, ''))) NOT LIKE 'tarea temporal test%' "
    "AND LOWER(TRIM(COALESCE(t.title, ''))) NOT LIKE 'título definitivo revisado%' "
    "AND LOWER(TRIM(COALESCE(t.title, ''))) NOT LIKE 'título inicial borrador%'"
)


def get_queue_file_path() -> str:
    override = os.environ.get("ROBOT_ORGANIZADOR_QUEUE_FILE", "").strip()
    return override if override else QUEUE_FILE


def is_synthetic_test_task(title: Optional[str]) -> bool:
    norm = (title or "").strip().lower()
    if not norm:
        return False
    return any(norm.startswith(prefix) for prefix in SYNTHETIC_TEST_TASK_PREFIXES)


QUEUE_ORDER_SQL = """
    ORDER BY
        CASE WHEN COALESCE(t.queue_order, 0) > 0 THEN 0 ELSE 1 END ASC,
        COALESCE(t.queue_order, 0) ASC,
        t.launched_at ASC,
        t.id ASC
"""


def _normalize_queue_orders(cursor) -> List[Dict[str, Any]]:
    cursor.execute(f"""
        SELECT t.id, COALESCE(t.queue_order, 0) as queue_order
        FROM tasks t
        WHERE t.status = 'in_progress'
        {SYNTHETIC_TASK_FILTER_SQL}
        {QUEUE_ORDER_SQL}
    """)
    rows = [dict(r) for r in cursor.fetchall()]
    for idx, r in enumerate(rows, 1):
        if r["queue_order"] != idx:
            cursor.execute("UPDATE tasks SET queue_order = ? WHERE id = ?", (idx, r["id"]))
            r["queue_order"] = idx
    return rows


def sync_execution_queue_file() -> str:
    """Sincroniza todas las tareas en estado 'in_progress' en orden secuencial."""
    conn = get_db_connection()
    cursor = conn.cursor()
    _normalize_queue_orders(cursor)
    conn.commit()

    cursor.execute(f"""
        SELECT t.*, p.name as project_name, p.folder_name, p.folder_path
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        WHERE t.status = 'in_progress'
        {SYNTHETIC_TASK_FILTER_SQL}
        {QUEUE_ORDER_SQL}
    """)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    queue_file = get_queue_file_path()
    os.makedirs(os.path.dirname(queue_file), exist_ok=True)
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    lines = [
        "# 🚀 Cola Global de Tareas Lanzadas (Secuencia de Ejecución)",
        "",
        f"*Actualizado automáticamente desde Robot de Gestión de Proyectos: {now_str}*",
        f"*Total tareas activas en ejecución: **{len(rows)}***",
        "",
        "---",
        ""
    ]

    if not rows:
        lines.append("No hay tareas en progreso en este momento.")
    else:
        for idx, t in enumerate(rows, 1):
            pct = t.get("progress_pct") or 0
            step = t.get("current_step") or "En cola de lanzamiento"
            lines.extend([
                f"## #{idx}. [{t['project_name']}] {t['title']} (ID `{t['id']}`)",
                f"- **Proyecto / Carpeta:** `{t['folder_path']}`",
                f"- **Prioridad:** {t['priority'].upper()} | **Progreso:** `{pct}%` — *{step}*",
                f"- **Motor IA asignado:** `{t.get('selected_model') or t.get('proposed_model') or 'Automático'}`",
                f"- **Descripción:** {t['description'] or 'Sin descripción adicional'}",
                f"- **Criterio de éxito ({t['milestone_type']}):** {t['milestone_description'] or t['milestone_target'] or 'Validación técnica estándar'}",
                ""
            ])

    lines.extend([
        "---",
        "### 📡 Instrucciones para el Agente (Tracking de Hitos Telegram + Cierre):",
        "1. Ejecuta las tareas estrictamente en el orden `#1 -> #2 -> #3...` definido arriba.",
        "2. Reporta los hitos intermedios obligatorios por Telegram vía `PATCH http://127.0.0.1:8002/api/tasks/{id}/progress`:",
        "   - Hito 1 (~20-25%): `{\"progress_pct\": 20, \"stage\": \"plan\", \"current_step\": \"Ya se ha pensado en cómo implementarlo: [estrategia]\"}`",
        "   - Hito 2 (~50%): `{\"progress_pct\": 50, \"stage\": \"development\", \"current_step\": \"Comienza el desarrollo: [implementación]\"}`",
        "   - Hito 3 (~80%): `{\"progress_pct\": 80, \"stage\": \"validation\", \"current_step\": \"Ha acabado el desarrollo y ahora comienza la validación: [pruebas]\"}`",
        "3. Al terminar y validar la tarea, ciérrala llamando a:",
        "   `POST http://127.0.0.1:8002/api/tasks/{id}/check` con `{\"force_status\": \"completed\", \"comment\": \"...\"}`",
        "   (Esto disparará automáticamente el protocolo en /docs, OneNote, GitHub, Skills y Telegram)."
    ])

    with open(queue_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return queue_file


def launch_task(
    task_id: int,
    title: Optional[str] = None,
    description: Optional[str] = None,
    validation: Optional[str] = None,
    milestone_type: Optional[str] = None,
    milestone_target: Optional[str] = None,
    priority: Optional[str] = None,
    selected_model: Optional[str] = None,
    engine_mode: Optional[str] = None,
) -> Dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    task = cursor.fetchone()

    if not task:
        conn.close()
        return {"success": False, "error": f"Tarea {task_id} no encontrada"}

    now = datetime.now().isoformat()
    current_pct = task["progress_pct"] if "progress_pct" in task.keys() and task["progress_pct"] else 0
    new_pct = max(10, current_pct)
    step_text = "🚀 En cola de lanzamiento (lista para ejecutar)"

    cursor.execute("SELECT COALESCE(MAX(queue_order), 0) + 1 as next_q FROM tasks WHERE status = 'in_progress'")
    next_q = cursor.fetchone()["next_q"]
    existing_q = task["queue_order"] if "queue_order" in task.keys() and task["queue_order"] else 0
    final_q = existing_q if (task["status"] == "in_progress" and existing_q > 0) else next_q

    # Actualizar campos editados antes de subir a ejecución (título, prompt/descripción, validación)
    update_title = title.strip() if title and title.strip() else task["title"]
    update_desc = description.strip() if description is not None else task["description"]
    update_val = validation.strip() if validation is not None else (task["validation"] if "validation" in task.keys() and task["validation"] else (task["milestone_description"] or ""))
    update_mtype = milestone_type if milestone_type else (task["milestone_type"] or "manual")
    update_mtarget = milestone_target.strip() if milestone_target is not None else (task["milestone_target"] or "")
    update_priority = priority.strip() if priority and priority.strip() else (task["priority"] or "media")

    from app.services.model_selector import recommend_model_for_task, normalize_engine_mode
    from app.services.watchdog_service import canonical_model_name

    proj_row = cursor.execute("SELECT folder_path FROM projects WHERE id = ?", (task["project_id"],)).fetchone()
    proj_folder = proj_row["folder_path"] if proj_row else None

    existing_proposed = (task["proposed_model"] if "proposed_model" in task.keys() else "") or ""
    existing_reason = (task["model_selection_reason"] if "model_selection_reason" in task.keys() else "") or ""
    existing_selected = (task["selected_model"] if "selected_model" in task.keys() else "") or ""
    existing_mode = normalize_engine_mode(task["engine_mode"] if "engine_mode" in task.keys() else "auto")
    update_mode = normalize_engine_mode(engine_mode) if engine_mode is not None else existing_mode

    content_changed = (
        update_title != (task["title"] or "")
        or update_desc != (task["description"] or "")
        or update_mode != existing_mode
    )

    rec = recommend_model_for_task(
        title=update_title,
        description=update_desc,
        validation=update_val,
        priority=update_priority,
        milestone_type=update_mtype,
        ai_proposal=(task["ai_proposal"] if "ai_proposal" in task.keys() else "") or "",
        project_id=task["project_id"] or "",
        project_folder=proj_folder,
        prefer_available=True,
        engine_mode=update_mode,
    )
    final_proposed = rec["proposed_model"] if (content_changed or not existing_proposed.strip()) else existing_proposed.strip()
    final_reason = rec["reason"] if (content_changed or not existing_reason.strip()) else existing_reason.strip()
    if selected_model and selected_model.strip() and selected_model.strip().lower() not in ("auto", "automatico", "automático"):
        final_selected = canonical_model_name(selected_model.strip())
    elif selected_model and selected_model.strip().lower() in ("auto", "automatico", "automático"):
        final_selected = final_proposed
    elif existing_selected.strip():
        final_selected = canonical_model_name(existing_selected.strip())
    else:
        final_selected = final_proposed

    cursor.execute("""
        UPDATE tasks
        SET title = ?,
            description = ?,
            validation = ?,
            milestone_description = ?,
            milestone_type = ?,
            milestone_target = ?,
            priority = ?,
            proposed_model = ?,
            selected_model = ?,
            model_selection_reason = ?,
            engine_mode = ?,
            status = 'in_progress',
            progress_pct = ?,
            current_step = ?,
            queue_order = ?,
            launched_at = COALESCE(launched_at, ?)
        WHERE id = ?
    """, (
        update_title, update_desc, update_val, update_val, update_mtype, update_mtarget,
        update_priority, final_proposed, final_selected, final_reason, update_mode,
        new_pct, step_text, final_q, now, task_id
    ))

    cursor.execute("""
        INSERT INTO comments (task_id, author, text, created_at)
        VALUES (?, 'Sistema', ?, ?)
    """, (task_id, f"🚀 Tarea lanzada a 'En Progreso' y añadida a la Cola Global (Motor IA: {final_selected}).", now))

    conn.commit()
    conn.close()

    log_activity("TAREA", f"🚀 #{task_id} lanzada a En Progreso [{final_selected}]: {update_title[:70]}")
    queue_path = sync_execution_queue_file()
    return {
        "success": True,
        "task_id": task_id,
        "title": update_title,
        "description": update_desc,
        "validation": update_val,
        "priority": update_priority,
        "proposed_model": final_proposed,
        "selected_model": final_selected,
        "model_selection_reason": final_reason,
        "status": "in_progress",
        "progress_pct": new_pct,
        "queue_order": final_q,
        "current_step": step_text,
        "queue_file": queue_path
    }


def pause_task(task_id: int) -> Dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM tasks WHERE id = ?", (task_id,))
    if not cursor.fetchone():
        conn.close()
        return {"success": False, "error": f"Tarea {task_id} no encontrada"}

    now = datetime.now().isoformat()
    step_text = "⏸️ Pausada en pendientes"

    cursor.execute("""
        UPDATE tasks
        SET status = 'pending',
            queue_order = 0,
            current_step = ?
        WHERE id = ?
    """, (step_text, task_id))

    cursor.execute("""
        INSERT INTO comments (task_id, author, text, created_at)
        VALUES (?, 'Sistema', ?, ?)
    """, (task_id, "⏸️ Tarea pausada y devuelta a la lista de Pendientes.", now))

    conn.commit()
    conn.close()

    log_activity("TAREA", f"⏸️ #{task_id} pausada y devuelta a Pendientes.")
    sync_execution_queue_file()
    return {"success": True, "task_id": task_id, "status": "pending"}


def reorder_queue_task(task_id: int, direction: str) -> Dict[str, Any]:
    """Sube ('up') o baja ('down') una tarea en la secuencia global de ejecución."""
    if direction not in ("up", "down"):
        return {"success": False, "error": "Dirección inválida. Usa 'up' o 'down'."}

    conn = get_db_connection()
    cursor = conn.cursor()
    rows = _normalize_queue_orders(cursor)

    idx = next((i for i, r in enumerate(rows) if r["id"] == task_id), None)
    if idx is None:
        conn.close()
        return {"success": False, "error": "La tarea no está en progreso en la cola activa"}

    swap_idx = idx - 1 if direction == "up" else idx + 1
    if 0 <= swap_idx < len(rows):
        rows[idx], rows[swap_idx] = rows[swap_idx], rows[idx]
        for pos, r in enumerate(rows, 1):
            cursor.execute("UPDATE tasks SET queue_order = ? WHERE id = ?", (pos, r["id"]))
        conn.commit()

    conn.close()
    log_activity("COLA", f"🔀 Secuencia reordenada: tarea #{task_id} movida ({direction}).")
    sync_execution_queue_file()
    return {"success": True, "task_id": task_id, "direction": direction}


def normalize_stage(stage_or_step: Optional[str], pct: Optional[int] = None) -> Optional[str]:
    txt = (stage_or_step or "").lower().strip()
    if txt in ("started", "inicio", "comienzo", "start"):
        return "started"
    if txt in ("plan", "pensado", "pensar", "diseno", "diseño", "analisis", "análisis"):
        return "plan"
    if txt in ("development", "desarrollo", "dev", "implementacion", "implementación", "codificacion", "codificación"):
        return "development"
    if txt in ("validation", "validacion", "validación", "test", "pruebas", "verificacion", "verificación"):
        return "validation"

    # Detección por palabras clave en la descripción del paso
    if "comienza la validaci" in txt or "comenzando validaci" in txt or "acabado el desarrollo" in txt or "fin del desarrollo" in txt or "validación técnica" in txt:
        return "validation"
    if "comienza el desarrollo" in txt or "iniciando desarrollo" in txt or "fase de desarrollo" in txt or "implementando" in txt:
        return "development"
    if "pensado en c" in txt or "pensado como" in txt or "estrategia definida" in txt or "planificaci" in txt or "diseño t" in txt:
        return "plan"

    # Mapeo según el porcentaje de progreso estándar (20-25% plan, 50% dev, 80% val)
    if pct is not None:
        if 15 <= pct <= 35:
            return "plan"
        elif 45 <= pct <= 65:
            return "development"
        elif 75 <= pct <= 90:
            return "validation"

    return None


def update_task_progress(
    task_id: int,
    progress_pct: Optional[int] = None,
    current_step: Optional[str] = None,
    note: Optional[str] = None,
    author: str = "Agente",
    stage: Optional[str] = None,
    notify_telegram: Optional[bool] = None
) -> Dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT t.*, p.name as project_name
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        WHERE t.id = ?
    """, (task_id,))
    task = cursor.fetchone()
    if not task:
        conn.close()
        return {"success": False, "error": f"Tarea {task_id} no encontrada"}

    now = datetime.now().isoformat()
    new_pct = task["progress_pct"] if progress_pct is None else max(0, min(100, int(progress_pct)))
    new_step = task["current_step"] if current_step is None else current_step.strip()

    # Si llega al 100% y aún no estaba completada, cerrar automáticamente con el protocolo completo
    if new_pct >= 100 and task["status"] != "completed":
        conn.close()
        note_part = f" · {note.strip()[:80]}" if note and note.strip() else ""
        log_activity("PROGRESO", f"📊 #{task_id} ({author}) [100%] {new_step}{note_part} -> Disparando cierre automático")
        from app.services.milestone_checker import check_and_complete_task
        final_comment = (note.strip() if note and note.strip() else "") or new_step or "Tarea completada al 100%."
        res = check_and_complete_task(
            task_id=task_id,
            comment=final_comment,
            force_status="completed"
        )
        return {
            "success": True,
            "task_id": task_id,
            "status": "completed",
            "progress_pct": 100,
            "current_step": "✅ Completada y verificada con protocolo",
            "auto_completed": True,
            "protocol": res.get("protocol", {})
        }

    new_status = "in_progress" if task["status"] == "pending" and new_pct > 0 else task["status"]

    # Procesar y notificar hito intermedio a Telegram si corresponde
    detected_stage = normalize_stage(stage, new_pct) or normalize_stage(new_step, new_pct)
    raw_stages = task["notified_stages"] if "notified_stages" in task.keys() and task["notified_stages"] else ""
    notified_set = set(s.strip() for s in raw_stages.split(",") if s.strip())
    telegram_sent = False

    stage_is_new = bool(detected_stage) and detected_stage not in notified_set
    if detected_stage and detected_stage not in notified_set:
        should_notify = notify_telegram if notify_telegram is not None else True
        if should_notify:
            try:
                if detected_stage == "started":
                    from app.services.telegram_service import notify_task_started
                    tg_res = notify_task_started(
                        project_name=task["project_name"],
                        task_title=task["title"],
                        task_id=task_id
                    )
                    telegram_sent = tg_res.get("success", False)
                else:
                    from app.services.telegram_service import notify_task_intermediate_stage
                    desc = (note.strip() if note and note.strip() else "") or new_step
                    tg_res = notify_task_intermediate_stage(
                        project_name=task["project_name"],
                        task_title=task["title"],
                        stage=detected_stage,
                        stage_description=desc,
                        task_id=task_id,
                        progress_pct=new_pct
                    )
                    telegram_sent = tg_res.get("success", False)
                log_activity("HITO", f"📱 Hito #{task_id} [{detected_stage}] notificado por Telegram (éxito={telegram_sent}).")
                if telegram_sent:
                    notified_set.add(detected_stage)
            except Exception as e:
                log_activity("HITO", f"⚠️ Error al notificar hito #{task_id} [{detected_stage}] a Telegram: {e}")

    updated_notified_stages = ",".join(sorted(notified_set))

    cursor.execute("""
        UPDATE tasks
        SET status = ?,
            progress_pct = ?,
            current_step = ?,
            notified_stages = ?,
            launched_at = COALESCE(launched_at, ?)
        WHERE id = ?
    """, (new_status, new_pct, new_step, updated_notified_stages, now, task_id))

    if note and note.strip():
        cursor.execute("""
            INSERT INTO comments (task_id, author, text, created_at)
            VALUES (?, ?, ?, ?)
        """, (task_id, author, f"[{new_pct}%] {note.strip()}", now))
    elif stage_is_new and detected_stage in ("plan", "development", "validation") and new_step:
        # Trazabilidad del ciclo de vida (20% Plan -> 50% Desarrollo -> 80% Validación) en el historial
        stage_labels = {"plan": "💡 Plan", "development": "⚙️ Desarrollo", "validation": "🧪 Validación"}
        cursor.execute("""
            INSERT INTO comments (task_id, author, text, created_at)
            VALUES (?, 'Hito', ?, ?)
        """, (task_id, f"[{new_pct}%] {stage_labels[detected_stage]}: {new_step}", now))

    conn.commit()
    conn.close()

    note_part = f" · {note.strip()[:80]}" if note and note.strip() else ""
    stage_part = f" [{detected_stage}]" if detected_stage else ""
    log_activity("PROGRESO", f"📊 #{task_id} ({author}) [{new_pct}%]{stage_part} {new_step}{note_part}")
    sync_execution_queue_file()
    return {
        "success": True,
        "task_id": task_id,
        "status": new_status,
        "progress_pct": new_pct,
        "current_step": new_step,
        "stage": detected_stage,
        "telegram_notified": telegram_sent
    }


def get_next_global_queue_tasks(exclude_task_id: Optional[int] = None, limit: int = 5) -> Dict[str, Any]:
    """
    Obtiene las próximas tareas en la Cola Global ('in_progress')
    ordenadas por la secuencia de ejecución global (queue_order),
    excluyendo opcionalmente una tarea (por ejemplo la recién completada).
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    params: List[Any] = []
    where_clause = f"WHERE t.status = 'in_progress' {SYNTHETIC_TASK_FILTER_SQL}"
    if exclude_task_id is not None:
        where_clause += " AND t.id != ?"
        params.append(exclude_task_id)

    query = f"""
        SELECT t.id, t.title, t.priority, t.progress_pct, t.current_step,
               t.proposed_model, t.selected_model, t.model_selection_reason,
               COALESCE(t.queue_order, 0) as queue_order,
               p.name as project_name, p.folder_name, p.icon as project_icon
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        {where_clause}
        {QUEUE_ORDER_SQL}
    """
    cursor.execute(query, tuple(params))
    all_queue = [dict(r) for r in cursor.fetchall()]

    total_in_queue = len(all_queue)
    tasks_to_show = all_queue[:limit] if (limit and limit > 0) else all_queue

    cursor.execute(f"SELECT COUNT(*) as total FROM tasks t WHERE t.status = 'pending' {SYNTHETIC_TASK_FILTER_SQL}")
    total_pending = cursor.fetchone()["total"]
    conn.close()

    return {
        "tasks": tasks_to_show,
        "total_in_queue": total_in_queue,
        "total_pending": total_pending
    }


def get_launched_queue(project_id: Optional[str] = None) -> Dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    _normalize_queue_orders(cursor)
    conn.commit()

    query = f"""
        SELECT t.*, p.name as project_name, p.folder_name, p.folder_path, p.icon as project_icon, p.color as project_color
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        WHERE t.status = 'in_progress'
        {SYNTHETIC_TASK_FILTER_SQL}
    """
    params: List[Any] = []
    if project_id:
        query += " AND t.project_id = ?"
        params.append(project_id)

    query += QUEUE_ORDER_SQL
    cursor.execute(query, tuple(params))
    tasks = [dict(r) for r in cursor.fetchall()]

    if tasks:
        task_ids = [t["id"] for t in tasks]
        placeholders = ",".join("?" for _ in task_ids)
        cursor.execute(
            f"SELECT task_id, text FROM comments WHERE task_id IN ({placeholders}) ORDER BY id ASC",
            tuple(task_ids),
        )
        summaries_by_task: Dict[int, Dict[str, str]] = {}
        for c in cursor.fetchall():
            tid = c["task_id"]
            txt = (c["text"] or "").strip()
            stage_key = None
            if "[20%]" in txt or "💡 Plan" in txt:
                stage_key = "plan"
            elif "[50%]" in txt or "⚙️ Desarrollo" in txt:
                stage_key = "development"
            elif "[80%]" in txt or "🧪 Validación" in txt:
                stage_key = "validation"
            elif "[95%]" in txt or "[100%]" in txt or "protocolo de cierre" in txt.lower():
                stage_key = "check"
            if stage_key:
                summaries_by_task.setdefault(tid, {})[stage_key] = txt
        for t in tasks:
            t["stage_summaries"] = summaries_by_task.get(t["id"], {})

    cursor.execute(f"SELECT COUNT(*) as total FROM tasks t WHERE t.status = 'in_progress' {SYNTHETIC_TASK_FILTER_SQL}")
    total_global = cursor.fetchone()["total"]

    cursor.execute(f"SELECT COUNT(*) as total FROM tasks t WHERE t.status = 'pending' {SYNTHETIC_TASK_FILTER_SQL}")
    total_pending = cursor.fetchone()["total"]
    conn.close()

    # Incluir estado en vivo del Watchdog (trabajando vs esperando) + secuencia de motores
    watchdog_info = {}
    try:
        from app.services.watchdog_service import get_watchdog_status
        watchdog_info = get_watchdog_status()
    except Exception:
        pass

    if not tasks:
        master_prompt = ""
    else:
        lines = [
            "Mira, ponte a ejecutar en este orden exacto estas tareas de la Cola Global del Robot de Gestión de Proyectos:\n"
        ]
        for idx, t in enumerate(tasks, 1):
            target_info = f" | Target: `{t['milestone_target']}`" if t.get("milestone_target") else ""
            assigned_m = t.get("selected_model") or t.get("proposed_model") or "Automático"
            lines.append(
                f"{idx}. **[{t['project_name']}]** (`{t['folder_name']}`) — **{t['title']}** (ID `{t['id']}`)\n"
                f"   - Motor IA asignado: `{assigned_m}`\n"
                f"   - Descripción: {t['description'] or 'Implementar funcionalidad solicitada.'}\n"
                f"   - Criterio de éxito: {t['milestone_description'] or 'Validación funcional completa.'}{target_info}"
            )

        models_seq = watchdog_info.get("models", [])
        seq_str = " → ".join([f"#{m['order']} {m['name']} ({m['quota_remaining_pct']}%)" for m in models_seq]) if models_seq else "Flash → Argon → Flash Lite"
        lines.append(
            f"\n🤖 **Estrategia de Motores & Autonomía:** Secuencia configurada: {seq_str}.\n"
            "- Para maximizar el tiempo de trabajo sin agotar cuota principal, delega subtareas mecánicas/de lectura en subagentes `flash` o `flash_lite` cuando proceda.\n"
            "- Mientras avanzas, ve actualizando el progreso de cada tarea en el Robot "
            "(`PATCH http://127.0.0.1:8002/api/tasks/{id}/progress`) y cuando termines cada una ciérrala "
            "(`POST http://127.0.0.1:8002/api/tasks/{id}/check`) para ejecutar la revisión general (Docs, OneNote, Git, Skills y Telegram)."
        )
        master_prompt = "\n\n".join(lines)

    runner_info = {}
    try:
        from app.services.queue_runner import get_runner_status
        runner_info = get_runner_status()
    except Exception:
        pass

    return {
        "success": True,
        "count": len(tasks),
        "total_global": total_global,
        "total_pending": total_pending,
        "watchdog": watchdog_info,
        "runner": runner_info,
        "tasks": tasks,
        "master_prompt": master_prompt,
        "queue_file": get_queue_file_path()
    }


MOTOR_SWITCH_VALIDATION_PREFIX = "🔍 [Validación Cambio de Motor]"
MOTOR_SWITCH_VALIDATION_MARKER = "[POST_MOTOR_SWITCH_VALIDATION]"


def is_motor_switch_validation_task(task: Optional[Dict[str, Any]]) -> bool:
    """Devuelve True si la tarea ya es una validación automática post-cambio de motor."""
    if not task:
        return False
    title = (task.get("title") or "").strip()
    desc = (task.get("description") or "").strip()
    return title.startswith(MOTOR_SWITCH_VALIDATION_PREFIX) or MOTOR_SWITCH_VALIDATION_MARKER in desc


def enqueue_motor_switch_validation_task(
    original_task: Dict[str, Any],
    switched_from_models: List[Dict[str, str]],
    last_model_name: str,
) -> Dict[str, Any]:
    """Crea y coloca al frente de la Cola Global una tarea de revisión integral tras un cambio de motor."""
    from app.services.watchdog_service import canonical_model_name

    orig_id = original_task["id"]
    orig_title = (original_task.get("title") or f"Tarea #{orig_id}").strip()
    orig_desc = (original_task.get("description") or orig_title).strip()
    orig_val = (
        original_task.get("validation")
        or original_task.get("milestone_description")
        or original_task.get("milestone_target")
        or "Validación técnica estándar"
    ).strip()
    orig_priority = (original_task.get("priority") or "alta").strip()
    orig_mtype = (original_task.get("milestone_type") or "manual").strip()
    orig_mtarget = (original_task.get("milestone_target") or "").strip()
    orig_proposal = (original_task.get("ai_proposal") or "").strip()

    canonical_last = canonical_model_name(last_model_name)
    chain_parts = [
        f"{canonical_model_name(item.get('model', '?'))} ({item.get('reason', 'cambio de motor')})"
        for item in switched_from_models
    ]
    chain_parts.append(f"{canonical_last} (motor final)")
    chain_text = " → ".join(chain_parts)

    val_title = f"{MOTOR_SWITCH_VALIDATION_PREFIX} {orig_title[:75]} (Tarea #{orig_id})"
    proposal_block = f"\n- Propuesta técnica original:\n{orig_proposal[:2000]}\n" if orig_proposal else ""
    val_desc = (
        f"{MOTOR_SWITCH_VALIDATION_MARKER}\n"
        f"Durante la ejecución de la tarea #{orig_id} ('{orig_title}') se produjo un cambio de motor por cuota/incidencia:\n"
        f"Secuencia de motores: {chain_text}.\n\n"
        f"Tu objetivo como último motor activo ({canonical_last}) es realizar una auditoría y validación integral "
        f"para garantizar que NO se perdió nada del alcance original durante el relevo entre motores:\n"
        f"1. Revisa el estado del repositorio y los cambios realizados (`git status`, `git diff`, archivos modificados o creados).\n"
        f"2. Verifica punto por punto que TODO el alcance de la tarea #{orig_id} está completo y correcto:\n"
        f"   - Descripción original: {orig_desc}\n"
        f"   - Criterio de validación original: {orig_val}{proposal_block}\n"
        f"3. Ejecuta las pruebas reales o comprobaciones necesarias para validar el funcionamiento.\n"
        f"4. Si detectas cualquier parte incompleta, inconsistencia, regresión o detalle pendiente, impleméntalo y déjalo "
        f"exactamente como debería estar usando este último motor ({canonical_last}).\n"
        f"5. Cuando todo esté verificado y completo, cierra esta tarea de validación con /check."
    )
    val_criteria = (
        f"Revisión integral post-cambio de motor de la tarea #{orig_id} con {canonical_last}: "
        f"confirmar alcance completo, corregir cualquier hueco y validar: {orig_val}"
    )

    now = datetime.now().isoformat()
    step_text = f"🔍 Pendiente de validación final con {canonical_last} (tras cambio de motor)"

    conn = get_db_connection()
    cursor = conn.cursor()
    # Desplazar tareas activas en cola para que esta validación se ejecute inmediatamente a continuación
    cursor.execute("""
        UPDATE tasks
        SET queue_order = COALESCE(queue_order, 0) + 1
        WHERE status = 'in_progress'
    """)

    cursor.execute("""
        INSERT INTO tasks (
            project_id, title, description, validation,
            milestone_description, milestone_type, milestone_target,
            priority, status, queue_order, progress_pct, current_step,
            proposed_model, selected_model, model_selection_reason,
            ai_proposal, launched_at, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'in_progress', 1, 10, ?, ?, ?, ?, ?, ?, ?)
    """, (
        original_task["project_id"],
        val_title,
        val_desc,
        val_criteria,
        val_criteria,
        orig_mtype,
        orig_mtarget,
        orig_priority,
        step_text,
        canonical_last,
        canonical_last,
        f"Validación obligatoria con el último motor activo ({canonical_last}) tras cambio de motor en tarea #{orig_id}",
        orig_proposal,
        now,
        now,
    ))
    new_task_id = cursor.lastrowid

    _normalize_queue_orders(cursor)

    cursor.execute("""
        INSERT INTO comments (task_id, author, text, created_at)
        VALUES (?, 'Sistema', ?, ?)
    """, (
        new_task_id,
        f"🔍 Tarea de validación automática creada tras cambio de motor en #{orig_id} ({chain_text}). Asignada a {canonical_last}.",
        now,
    ))
    cursor.execute("""
        INSERT INTO comments (task_id, author, text, created_at)
        VALUES (?, 'Sistema', ?, ?)
    """, (
        orig_id,
        f"🔍 Cambio de motor detectado ({chain_text}). Se ha añadido la tarea de validación #{new_task_id} al frente de la Cola Global con {canonical_last}.",
        now,
    ))

    conn.commit()
    conn.close()

    log_activity(
        "COLA",
        f"🔍 Creada tarea de validación #{new_task_id} al frente de la Cola Global con {canonical_last} tras cambio de motor en #{orig_id}."
    )
    queue_path = sync_execution_queue_file()
    return {
        "success": True,
        "validation_task_id": new_task_id,
        "original_task_id": orig_id,
        "title": val_title,
        "selected_model": canonical_last,
        "engine_chain": chain_text,
        "queue_file": queue_path,
    }
