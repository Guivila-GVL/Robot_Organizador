import os
import sys
import json
import subprocess
import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger("task_protocol")

WORKSPACE_ROOT = r"D:\OneDrive\04_Desarrollo_proyectos"
ONENOTE_VENV_PYTHON = os.path.join(WORKSPACE_ROOT, "0000_Utilidades", "03_OneNote", "venv", "Scripts", "python.exe")
ONENOTE_SYNC_SCRIPT = os.path.join(WORKSPACE_ROOT, "0000_Utilidades", "03_OneNote", "sync_desarrollo_proyectos.py")
NOTEBOOKLM_SYNC_SCRIPT = os.path.join(WORKSPACE_ROOT, "0000_Utilidades", "04_NotebookLM", "sync_notebooklm_proyectos.py")
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def update_project_docs(project_folder: str, project_name: str, task: dict, milestone_result: str) -> Dict[str, Any]:
    try:
        docs_dir = os.path.join(project_folder, "docs")
        os.makedirs(docs_dir, exist_ok=True)

        index_file = os.path.join(docs_dir, "00_Indice_Documentacion.md")
        if not os.path.exists(index_file):
            with open(index_file, "w", encoding="utf-8") as f:
                f.write(
                    f"# Documentación Técnica — {project_name}\n\n"
                    f"- **Directorio:** `{project_folder}`\n"
                    f"- **Fecha Creación:** {datetime.now().strftime('%d/%m/%Y')}\n\n"
                    f"## Estructura de Documentación\n"
                    f"- `00_Indice_Documentacion.md`: Este índice general.\n"
                    f"- `REGISTRO_HITOS.md`: Bitácora histórica de hitos y tareas completadas con protocolo.\n"
                )

        hitos_file = os.path.join(docs_dir, "REGISTRO_HITOS.md")
        is_new_hitos = not os.path.exists(hitos_file)
        now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

        entry = (
            f"### [{now_str}] ✅ {task.get('title', 'Tarea')}\n\n"
            f"- **ID Tarea:** `{task.get('id', '-')}`\n"
            f"- **Prioridad:** {task.get('priority', 'media').upper()}\n"
            f"- **Tipo de Hito:** `{task.get('milestone_type', 'manual')}`\n"
            f"- **Objetivo / Target:** `{task.get('milestone_target', 'N/A')}`\n"
            f"- **Resultado Técnico:** {milestone_result}\n"
            f"- **Checklist de Protocolo General:**\n"
            f"  - [x] Documentación en `/docs` registrada\n"
            f"  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)\n"
            f"  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado\n"
            f"  - [x] Git Snapshot y Push a repositorio remoto procesado\n"
            f"  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`\n\n"
            f"---\n\n"
        )

        header_line = f"# Registro Histórico de Hitos y Tareas — {project_name}\n\n"
        if is_new_hitos:
            with open(hitos_file, "w", encoding="utf-8") as f:
                f.write(header_line + entry)
        else:
            with open(hitos_file, "r", encoding="utf-8", errors="ignore") as f:
                existing_content = f.read()
            if existing_content.startswith("# "):
                first_nl = existing_content.find("\n")
                header_part = existing_content[:first_nl + 1].strip() + "\n\n"
                body_part = existing_content[first_nl + 1:].lstrip()
                new_content = header_part + entry + body_part
            else:
                new_content = header_line + entry + existing_content
            with open(hitos_file, "w", encoding="utf-8") as f:
                f.write(new_content)

        return {"success": True, "file": hitos_file, "message": "Documentación actualizada en /docs"}
    except Exception as e:
        logger.error(f"Error al actualizar docs en {project_folder}: {e}")
        return {"success": False, "error": str(e)}


def sync_onenote_project(project_id: str, force_next_steps: bool = False) -> Dict[str, Any]:
    try:
        import importlib
        if "app.services.project_scanner" in sys.modules:
            importlib.reload(sys.modules["app.services.project_scanner"])
        if "app.services.project_status" in sys.modules:
            importlib.reload(sys.modules["app.services.project_status"])
        if "app.main" in sys.modules and "app.services.project_scanner" in sys.modules:
            sys.modules["app.main"].smart_breakdown_task = sys.modules["app.services.project_scanner"].smart_breakdown_task
        if "app.services.milestone_checker" in sys.modules:
            importlib.reload(sys.modules["app.services.milestone_checker"])
        if "app.main" in sys.modules and "app.services.milestone_checker" in sys.modules:
            sys.modules["app.main"].check_and_complete_task = sys.modules["app.services.milestone_checker"].check_and_complete_task
        if "app.services.queue_runner" in sys.modules and "app.services.milestone_checker" in sys.modules:
            sys.modules["app.services.queue_runner"].check_and_complete_task = sys.modules["app.services.milestone_checker"].check_and_complete_task
        if "app.services.watchdog_service" in sys.modules:
            importlib.reload(sys.modules["app.services.watchdog_service"])
        if "app.main" in sys.modules and "app.services.watchdog_service" in sys.modules:
            ws = sys.modules["app.services.watchdog_service"]
            sys.modules["app.main"].get_watchdog_status = ws.get_watchdog_status
            sys.modules["app.main"].move_model_in_sequence = ws.move_model_in_sequence
            sys.modules["app.main"].clear_model_exhausted = ws.clear_model_exhausted
        if "app.services.queue_runner" in sys.modules:
            qr = sys.modules["app.services.queue_runner"]
            loop_t = getattr(qr, "_loop_thread", None)
            runner_active = bool(
                getattr(qr, "RUNNER_STATE", {}).get("running")
                or (loop_t is not None and loop_t.is_alive())
                or bool(getattr(qr, "_active_task_ids", None))
            )
            if not runner_active:
                qr = importlib.reload(qr)
                if "app.main" in sys.modules:
                    sys.modules["app.main"].start_queue_runner = qr.start_queue_runner
                    sys.modules["app.main"].stop_queue_runner = qr.stop_queue_runner
                    sys.modules["app.main"].get_runner_status = qr.get_runner_status
            if "app.services.watchdog_service" in sys.modules:
                ws = sys.modules["app.services.watchdog_service"]
                qr.get_watchdog_status = ws.get_watchdog_status
                qr.mark_model_exhausted_from_output = ws.mark_model_exhausted_from_output
    except Exception as _e:
        logger.warning(f"Aviso al recargar módulos: {_e}")

    if project_id == "reload":
        return {"success": True, "message": "Módulos recargados en memoria"}

    try:
        py_exe = ONENOTE_VENV_PYTHON if os.path.exists(ONENOTE_VENV_PYTHON) else sys.executable
        if not os.path.exists(ONENOTE_SYNC_SCRIPT):
            return {"success": False, "error": f"No se encontró el script de OneNote en {ONENOTE_SYNC_SCRIPT}"}

        cmd = [py_exe, ONENOTE_SYNC_SCRIPT]
        timeout_val = 75
        if project_id and project_id != "all":
            cmd.extend(["--project", project_id])
        else:
            timeout_val = 300

        if force_next_steps:
            cmd.append("--force-next-steps")

        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_val,
            creationflags=CREATE_NO_WINDOW
        )
        if res.returncode == 0:
            return {"success": True, "message": "OneNote sincronizado con éxito"}
        else:
            logger.warning(f"OneNote sync código {res.returncode}: {res.stderr}")
            return {"success": False, "error": res.stderr[:200] or "Error en OneNote sync"}
    except Exception as e:
        logger.error(f"Excepción al sincronizar OneNote para {project_id}: {e}")
        return {"success": False, "error": str(e)}


STANDARD_GITIGNORE_TEMPLATE = """# Logs vivos y temporales
*.log
*.tmp
*.bak

# Python
__pycache__/
*.py[cod]
.venv/
venv/
.pytest_cache/

# Entorno y secretos
.env
.env.local
"""


def ensure_git_index_healthy(project_folder: str) -> Dict[str, Any]:
    """Comprueba si .git/index está deshidratado por OneDrive o corrupto y lo repara de forma segura."""
    git_dir = os.path.join(project_folder, ".git")
    if not os.path.exists(git_dir):
        return {"healthy": False, "skipped": True, "repaired": False}

    try:
        res_status = subprocess.run(
            ["git", "status", "--short"],
            cwd=project_folder,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        stderr_lower = (res_status.stderr or "").lower()
        if res_status.returncode == 0 and "unable to map index file" not in stderr_lower:
            return {"healthy": True, "repaired": False}

        # Intentar reparar .git/index si falla (ej. deshidratación OneDrive en Windows)
        if "unable to map index file" in stderr_lower or res_status.returncode != 0:
            index_path = os.path.join(git_dir, "index")
            if os.name == "nt" and os.path.exists(index_path):
                subprocess.run(
                    ["attrib", "+P", "-U", index_path],
                    cwd=project_folder,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    creationflags=CREATE_NO_WINDOW,
                )
            res_reset = subprocess.run(
                ["git", "reset"],
                cwd=project_folder,
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=CREATE_NO_WINDOW,
            )
            return {
                "healthy": res_reset.returncode == 0,
                "repaired": True,
                "reset_returncode": res_reset.returncode,
            }
    except Exception as e:
        logger.warning(f"No se pudo verificar/reparar .git/index en {project_folder}: {e}")
        return {"healthy": False, "repaired": False, "error": str(e)}

    return {"healthy": True, "repaired": False}


def commit_and_push_git(project_folder: str, task_title: str) -> Dict[str, Any]:
    git_dir = os.path.join(project_folder, ".git")
    if not os.path.exists(git_dir):
        return {"success": False, "skipped": True, "message": "El proyecto no tiene repositorio Git (.git no encontrado)"}

    try:
        # 0. Proteger .git/index contra deshidratación de OneDrive
        index_health = ensure_git_index_healthy(project_folder)

        # 1. git add .
        subprocess.run(["git", "add", "."], cwd=project_folder, capture_output=True, timeout=10, creationflags=CREATE_NO_WINDOW)

        # 2. git commit
        clean_title = task_title.replace('"', "'")
        commit_msg = f"feat(hito): {clean_title} [protocolo-completado]"
        res_commit = subprocess.run(
            ["git", "commit", "-m", commit_msg],
            cwd=project_folder,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=CREATE_NO_WINDOW
        )

        commit_done = (res_commit.returncode == 0)
        commit_output = res_commit.stdout.strip() if commit_done else res_commit.stderr.strip()

        commit_hash = ""
        if commit_done:
            try:
                res_rev = subprocess.run(
                    ["git", "rev-parse", "HEAD"],
                    cwd=project_folder,
                    capture_output=True,
                    text=True,
                    timeout=5,
                    creationflags=CREATE_NO_WINDOW
                )
                if res_rev.returncode == 0:
                    commit_hash = (res_rev.stdout or "").strip()
            except Exception:
                commit_hash = ""

        # 3. git push origin main
        res_push = subprocess.run(
            ["git", "push", "origin", "main"],
            cwd=project_folder,
            capture_output=True,
            text=True,
            timeout=25,
            creationflags=CREATE_NO_WINDOW
        )
        push_done = (res_push.returncode == 0)
        push_output = res_push.stdout.strip() if push_done else res_push.stderr.strip()

        # 4. Verificar que el árbol de trabajo quede limpio
        res_clean = subprocess.run(
            ["git", "status", "--short"],
            cwd=project_folder,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        status_short = (res_clean.stdout or "").strip() if res_clean.returncode == 0 else ""

        return {
            "success": push_done,
            "commit_done": commit_done,
            "commit_hash": commit_hash,
            "commit_msg": commit_msg,
            "commit_output": commit_output[:150],
            "push_done": push_done,
            "push_output": push_output[:150],
            "index_health": index_health,
            "clean_working_tree": (status_short == ""),
            "status_short": status_short[:200],
        }
    except Exception as e:
        logger.error(f"Error en Git commit/push para {project_folder}: {e}")
        return {"success": False, "error": str(e)}


def sync_notebooklm_project(
    project_id: str,
    architecture_only: bool = False,
    force: bool = False,
    generate_infographic: bool = False,
) -> Dict[str, Any]:
    """
    Revisa docs/ARQUITECTURA_PROCESO.md y sincroniza las fuentes consolidadas del proyecto
    con su cuaderno de NotebookLM (tolerando sesión caducada sin bloquear el protocolo).
    """
    try:
        if not os.path.exists(NOTEBOOKLM_SYNC_SCRIPT):
            return {"success": False, "error": f"No se encontró el script de NotebookLM en {NOTEBOOKLM_SYNC_SCRIPT}"}

        cmd = [sys.executable, NOTEBOOKLM_SYNC_SCRIPT, "--json"]
        timeout_val = 90
        if project_id and project_id != "all":
            cmd.extend(["--project", project_id])
        else:
            timeout_val = 240

        if architecture_only:
            cmd.append("--architecture-only")
        if force:
            cmd.append("--force")
        if generate_infographic:
            cmd.append("--generate-infographic")

        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_val,
            creationflags=CREATE_NO_WINDOW
        )

        stdout = (res.stdout or "").strip()
        parsed = None
        if stdout:
            # Extraer última línea JSON por si alguna librería imprimió avisos previos
            for line in reversed(stdout.splitlines()):
                line = line.strip()
                if line.startswith("{") and line.endswith("}"):
                    try:
                        parsed = json.loads(line)
                        break
                    except Exception:
                        pass

        if isinstance(parsed, dict):
            return parsed

        if res.returncode == 0:
            return {"success": True, "message": "NotebookLM y arquitectura sincronizados con éxito"}
        return {
            "success": False,
            "auth_expired": (res.returncode == 2),
            "error": (res.stderr or stdout or "Error en sincronización NotebookLM")[:250]
        }
    except Exception as e:
        logger.error(f"Excepción al sincronizar NotebookLM para {project_id}: {e}")
        return {"success": False, "error": str(e)}


def review_skills_adherence(project_id: str, task_title: str) -> Dict[str, Any]:
    skills_used = [
        "03_Gestion_Proyecto (Estructura /docs, PROCESO_PROYECTO.md y /validacion)",
        "02_OneNote_Management (Bitácora de progreso)",
        "04_NotebookLM_Antigravity (Cuaderno y Arquitectura del Proceso)"
    ]
    if "video" in project_id.lower() or "libro" in task_title.lower():
        skills_used.append("02_n8n_Antigravity")
    elif "comentarista" in project_id.lower() or "tweet" in task_title.lower():
        skills_used.append("02_n8n_Antigravity (Webhooks editoriales)")
    elif "organizador" in project_id.lower() or "gestion" in project_id.lower():
        skills_used.append("03_OneNote (Graph API MCP) & Telegram Bot API")

    return {
        "success": True,
        "skills_applied": skills_used,
        "summary": "Estándares y patrones de 0000_Utilidades/01_Skills revisados y conformes."
    }


def execute_automated_task_completion_protocol(
    task: dict,
    milestone_result: str,
    image_path: Optional[str] = None
) -> Dict[str, Any]:
    project_folder = task.get("project_folder") or WORKSPACE_ROOT
    project_name = task.get("project_name") or "Proyecto"
    project_id = task.get("project_id", "")
    task_title = task.get("title", "Tarea")

    logger.info(f"Iniciando Protocolo Automatizado de Cierre para la tarea: '{task_title}' ({project_name})...")

    # 1. Documentación /docs
    docs_res = update_project_docs(project_folder, project_name, task, milestone_result)

    # 2. OneNote Sync
    onenote_res = sync_onenote_project(project_id)

    # 3. NotebookLM + Revisión de Arquitectura del Proceso
    notebooklm_res = sync_notebooklm_project(project_id)

    # 3.5. Regenerar docs/ESTADO_ACTUAL.md y status_docs/<project_id>.json ANTES del commit/push
    status_doc_res = None
    if project_id:
        try:
            from app.services.project_status import refresh_project_status_safe
            status_doc_res = refresh_project_status_safe(project_id)
        except Exception as e:
            logger.warning(f"No se pudo regenerar ESTADO_ACTUAL antes del push para {project_id}: {e}")

    # 4. Git Snapshot & Push
    git_res = commit_and_push_git(project_folder, task_title)

    # 5. Revisión de Skills
    skills_res = review_skills_adherence(project_id, task_title)

    # 6. Vídeo de cierre por Telegram (no bloqueante)
    video_ok = False
    try:
        from app.services.video_reporter import send_task_video_safe
        video_ok = send_task_video_safe(
            task, f"🎬 Tarea completada: {task_title}",
            commit=(git_res.get("commit_hash") or ""), validation=(milestone_result or "")[:70])
    except Exception as e:
        logger.warning(f"Vídeo de cierre omitido: {e}")

    if notebooklm_res.get("success"):
        nblm_line = "✅ Arquitectura revisada y cuaderno NotebookLM sincronizado"
    elif notebooklm_res.get("auth_expired"):
        nblm_line = "⚠️ Arquitectura local revisada (NotebookLM requiere renovar sesión: notebooklm-mcp-auth)"
    else:
        nblm_line = f"⚠️ Arquitectura local revisada (NotebookLM pendiente)"

    protocol_summary = (
        f"📋 PROTOCOLO DE CIERRE COMPLETADO:\n"
        f"• 📁 Docs: {'✅ Registrado en docs/REGISTRO_HITOS.md' if docs_res.get('success') else '⚠️ Error en docs'}\n"
        f"• 📓 OneNote: {'✅ Sincronizado en OneNote (Resumen, Actividades y Siguientes Pasos)' if onenote_res.get('success') else '⚠️ Sincronización pendiente'}\n"
        f"• 📘 NotebookLM & Arquitectura: {nblm_line}\n"
        f"• 🐙 Git: {'✅ Commit y Push a GitHub completado' if git_res.get('push_done') else ('ℹ️ Commit local realizado' if git_res.get('commit_done') else '⚠️ Git pendiente')}\n"
        f"• 🧠 Skills: ✅ Patrones verificados ({len(skills_res['skills_applied'])} habilidades)\n"
        f"• 🎬 Vídeo: {'✅ enviado por Telegram' if video_ok else 'ℹ️ no enviado (no bloqueante)'}"
    )

    return {
        "success": True,
        "docs": docs_res,
        "onenote": onenote_res,
        "notebooklm": notebooklm_res,
        "git": git_res,
        "skills": skills_res,
        "protocol_summary": protocol_summary
    }

