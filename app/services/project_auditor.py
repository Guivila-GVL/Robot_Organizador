"""
Servicio de Auditoría de Mejora por Proyecto para JARVIS.

Analiza el estado actual de un proyecto (estructura, README/docs, tests,
tareas pendientes/recientes, enlaces y notas existentes) usando motores IA
rápidos configurados (OpenRouter / Groq / DeepSeek) con fallback a Gemini
y respaldo heurístico local si no hay motores disponibles.

Genera de 3 a 6 propuestas concretas y priorizadas que se guardan
automáticamente como Notas del proyecto (source='audit') para revisión y
conversión a tareas en 1 clic, disparando la sincronización de
`03. Siguientes Pasos y Notas` en OneNote.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

ALLOWED_CATEGORIES = ("Arquitectura", "UX", "Calidad", "Seguridad", "Docs")
ALLOWED_PRIORITIES = ("Alta", "Media", "Baja")
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def _normalize_category(raw: Optional[str]) -> str:
    val = (raw or "").strip().lower()
    mapping = {
        "arquitectura": "Arquitectura",
        "architecture": "Arquitectura",
        "ux": "UX",
        "ui": "UX",
        "ui/ux": "UX",
        "calidad": "Calidad",
        "quality": "Calidad",
        "tests": "Calidad",
        "testing": "Calidad",
        "seguridad": "Seguridad",
        "security": "Seguridad",
        "docs": "Docs",
        "documentacion": "Docs",
        "documentación": "Docs",
    }
    return mapping.get(val, "Calidad")


def _normalize_priority(raw: Optional[str]) -> str:
    val = (raw or "").strip().lower()
    if val in ("alta", "high", "critica", "crítica"):
        return "Alta"
    if val in ("baja", "low"):
        return "Baja"
    return "Media"


def _read_text_excerpt(path: str, max_chars: int = 1200) -> str:
    if not path or not os.path.isfile(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars).strip()
    except Exception:
        return ""


def collect_project_audit_context(project: Dict[str, Any], conn: Any) -> Dict[str, Any]:
    """Recopila el contexto técnico y documental del proyecto para auditarlo."""
    folder = (project.get("folder_path") or "").strip()
    has_folder = bool(folder and os.path.isdir(folder))

    top_entries: List[str] = []
    docs_status: Dict[str, bool] = {
        "README.md": False,
        "docs/PROCESO_PROYECTO.md": False,
        "docs/REGISTRO_HITOS.md": False,
        "docs/ARQUITECTURA_PROCESO.md": False,
        "docs/ENLACES_RESUMEN.json": False,
        ".gitignore": False,
    }
    test_files: List[str] = []
    readme_excerpt = ""
    git_remote = ""

    if has_folder:
        try:
            top_entries = sorted(os.listdir(folder))[:40]
        except Exception:
            top_entries = []

        for rel in list(docs_status.keys()):
            full = os.path.join(folder, rel.replace("/", os.sep))
            docs_status[rel] = os.path.isfile(full)

        readme_excerpt = _read_text_excerpt(os.path.join(folder, "README.md"), max_chars=1200)

        tests_dir = os.path.join(folder, "tests")
        if os.path.isdir(tests_dir):
            try:
                test_files = sorted(
                    f for f in os.listdir(tests_dir)
                    if f.endswith((".py", ".js", ".ts")) and not f.startswith("__")
                )[:25]
            except Exception:
                test_files = []

        if os.path.isdir(os.path.join(folder, ".git")):
            try:
                from app.services.onenote_service import _get_git_remote_url
                git_remote = _get_git_remote_url(folder)
            except Exception:
                git_remote = ""

    cur = conn.cursor()
    project_id = project["id"]

    cur.execute(
        "SELECT status, COUNT(*) as cnt FROM tasks WHERE project_id = ? GROUP BY status",
        (project_id,),
    )
    task_counts = {row["status"]: row["cnt"] for row in cur.fetchall()}

    cur.execute(
        """
        SELECT id, title, status, priority
        FROM tasks
        WHERE project_id = ? AND status IN ('pending', 'in_progress', 'failed')
        ORDER BY CASE status WHEN 'in_progress' THEN 0 WHEN 'failed' THEN 1 ELSE 2 END, id DESC
        LIMIT 12
        """,
        (project_id,),
    )
    active_tasks = [dict(r) for r in cur.fetchall()]

    cur.execute(
        """
        SELECT id, title, completed_at
        FROM tasks
        WHERE project_id = ? AND status = 'completed'
        ORDER BY completed_at DESC, id DESC
        LIMIT 8
        """,
        (project_id,),
    )
    recent_completed = [dict(r) for r in cur.fetchall()]

    existing_notes: List[Dict[str, Any]] = []
    try:
        cur.execute(
            """
            SELECT title, source, status
            FROM project_notes
            WHERE project_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 12
            """,
            (project_id,),
        )
        existing_notes = [dict(r) for r in cur.fetchall()]
    except Exception:
        existing_notes = []

    return {
        "project_id": project_id,
        "name": project.get("name") or project_id,
        "description": (project.get("description") or "").strip(),
        "category": (project.get("category") or "General").strip(),
        "status_note": (project.get("status_note") or "").strip(),
        "folder_path": folder,
        "has_folder": has_folder,
        "top_entries": top_entries,
        "docs_status": docs_status,
        "readme_excerpt": readme_excerpt,
        "test_files": test_files,
        "test_count": len(test_files),
        "git_remote": git_remote,
        "onenote_url": (project.get("onenote_url") or "").strip(),
        "notebooklm_url": (project.get("notebooklm_url") or "").strip(),
        "service_url": (project.get("service_url") or "").strip(),
        "port": project.get("port"),
        "task_counts": task_counts,
        "active_tasks": active_tasks,
        "recent_completed": recent_completed,
        "existing_notes": existing_notes,
    }


def _extract_json_array(raw_text: str) -> Optional[List[Any]]:
    text = (raw_text or "").strip()
    if not text:
        return None

    # Limpiar bloques markdown ```json ... ```
    fenced = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    else:
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]

    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict) and isinstance(parsed.get("proposals"), list):
            return parsed["proposals"]
    except Exception:
        return None
    return None


def parse_audit_proposals(raw_text: str) -> List[Dict[str, str]]:
    """Valida y normaliza entre 3 y 6 propuestas desde la respuesta de la IA."""
    items = _extract_json_array(raw_text)
    if not items:
        return []

    proposals: List[Dict[str, str]] = []
    seen_titles = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        title = " ".join(str(item.get("title") or "").strip().split())
        desc = str(item.get("description") or item.get("detail") or "").strip()
        if not title or not desc:
            continue
        key = title.lower()
        if key in seen_titles:
            continue
        seen_titles.add(key)
        proposals.append({
            "title": title[:80],
            "description": desc[:900],
            "category": _normalize_category(item.get("category")),
            "priority": _normalize_priority(item.get("priority")),
        })
        if len(proposals) >= 6:
            break
    return proposals


def _build_audit_prompt(ctx: Dict[str, Any]) -> Tuple[str, str]:
    system_prompt = (
        "Eres un arquitecto de software senior y auditor técnico de JARVIS. "
        "Tu misión es auditar el estado real de un proyecto y proponer entre 3 y 6 mejoras "
        "concretas, priorizadas y accionables. "
        "Responde EXCLUSIVAMENTE con un JSON array válido (sin texto adicional) con objetos de la forma:\n"
        '[{"title": "Título breve 2-4 palabras", "description": "Descripción técnica accionable...", '
        '"category": "Arquitectura|UX|Calidad|Seguridad|Docs", "priority": "Alta|Media|Baja"}]'
    )

    docs_lines = [f"- {k}: {'OK' if v else 'FALTA'}" for k, v in ctx["docs_status"].items()]
    active_lines = [
        f"- [{t['status']}] {t['title']}" for t in ctx["active_tasks"][:10]
    ] or ["- Ninguna"]
    done_lines = [f"- {t['title']}" for t in ctx["recent_completed"][:6]] or ["- Ninguna"]
    note_lines = [f"- ({n['status']}) {n['title']}" for n in ctx["existing_notes"][:10]] or ["- Ninguna"]

    user_prompt = (
        f"Proyecto: {ctx['name']} (ID: {ctx['project_id']})\n"
        f"Categoría: {ctx['category']}\n"
        f"Descripción: {ctx['description'] or 'No definida'}\n"
        f"Estado ejecutivo: {ctx['status_note'] or 'Sin nota ejecutiva'}\n"
        f"Carpeta: {ctx['folder_path'] or 'Sin carpeta'} (existe={ctx['has_folder']})\n"
        f"Archivos raíz: {', '.join(ctx['top_entries'][:25]) or 'N/A'}\n"
        f"Tests en tests/: {ctx['test_count']} ({', '.join(ctx['test_files'][:10]) or 'ninguno'})\n"
        f"Enlaces: Git={ctx['git_remote'] or 'FALTA'} | OneNote={'OK' if ctx['onenote_url'] else 'FALTA'} | "
        f"NotebookLM={'OK' if ctx['notebooklm_url'] else 'FALTA'} | Servicio={ctx['service_url'] or 'N/A'} (puerto={ctx['port']})\n"
        f"Conteo tareas: {json.dumps(ctx['task_counts'], ensure_ascii=False)}\n\n"
        f"Documentación obligatoria:\n" + "\n".join(docs_lines) + "\n\n"
        f"Tareas activas/pendientes/fallidas (NO duplicar):\n" + "\n".join(active_lines) + "\n\n"
        f"Últimas tareas completadas:\n" + "\n".join(done_lines) + "\n\n"
        f"Notas existentes (NO duplicar):\n" + "\n".join(note_lines) + "\n\n"
        f"Extracto README.md:\n{ctx['readme_excerpt'] or 'Sin README.md'}\n\n"
        "Genera entre 3 y 6 propuestas de mejora concretas, distintas a las tareas y notas existentes."
    )
    return system_prompt, user_prompt


def _call_gemini_cli_fallback(system_prompt: str, user_prompt: str, timeout: int = 35) -> Optional[str]:
    gemini_bin = shutil.which("gemini")
    if not gemini_bin:
        return None
    full_prompt = f"{system_prompt}\n\n{user_prompt}"
    try:
        res = subprocess.run(
            [gemini_bin, "-p", full_prompt],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode == 0 and (res.stdout or "").strip():
            return res.stdout.strip()
    except Exception:
        return None
    return None


def _build_heuristic_audit_proposals(ctx: Dict[str, Any]) -> List[Dict[str, str]]:
    """Respaldo determinista basado en evidencias reales del proyecto si fallan los LLMs."""
    proposals: List[Dict[str, str]] = []
    docs = ctx["docs_status"]

    missing_docs = [k for k, ok in docs.items() if not ok]
    if missing_docs:
        proposals.append({
            "title": "Completar documentación base",
            "description": f"Crear o actualizar los archivos faltantes ({', '.join(missing_docs[:3])}) y alinear README con el estado actual del proyecto.",
            "category": "Docs",
            "priority": "Alta",
        })

    if ctx["test_count"] < 2:
        proposals.append({
            "title": "Ampliar cobertura tests",
            "description": "Añadir suite de tests unitarios e integración en tests/ cubriendo los flujos principales y casos de error críticos.",
            "category": "Calidad",
            "priority": "Alta",
        })

    if not ctx["git_remote"] or not ctx["onenote_url"] or not ctx["notebooklm_url"]:
        missing_links = []
        if not ctx["git_remote"]:
            missing_links.append("GitHub")
        if not ctx["onenote_url"]:
            missing_links.append("OneNote")
        if not ctx["notebooklm_url"]:
            missing_links.append("NotebookLM")
        proposals.append({
            "title": "Alinear enlaces ecosistema",
            "description": f"Configurar y verificar la sincronización de {', '.join(missing_links)} en General del Proyecto y docs/ENLACES_RESUMEN.json.",
            "category": "Arquitectura",
            "priority": "Media",
        })

    failed_cnt = ctx["task_counts"].get("failed", 0)
    if failed_cnt > 0:
        proposals.append({
            "title": "Resolver tareas fallidas",
            "description": f"Revisar las {failed_cnt} tarea(s) en estado fallido para diagnosticar causa raíz, añadir guardas y reencolarlas.",
            "category": "Calidad",
            "priority": "Alta",
        })

    if not ctx["description"] or not ctx["status_note"]:
        proposals.append({
            "title": "Definir visión ejecutiva",
            "description": "Completar la descripción general y la nota ejecutiva de Estado Actual para facilitar el seguimiento rápido en Web y Móvil.",
            "category": "UX",
            "priority": "Media",
        })

    if len(proposals) < 3:
        proposals.append({
            "title": "Revisar seguridad configuración",
            "description": "Auditar variables sensibles, manejo de errores en endpoints y validación de entradas en los módulos principales.",
            "category": "Seguridad",
            "priority": "Media",
        })
    if len(proposals) < 3:
        proposals.append({
            "title": "Optimizar flujo UX",
            "description": "Revisar tiempos de respuesta, mensajes de feedback al usuario y accesos directos entre Web PC y JARVIS Móvil.",
            "category": "UX",
            "priority": "Baja",
        })

    return proposals[:5]


def generate_project_audit_proposals(project: Dict[str, Any], conn: Any) -> Dict[str, Any]:
    """Genera de 3 a 6 propuestas de mejora usando motores rápidos y fallback Gemini/local."""
    ctx = collect_project_audit_context(project, conn)
    system_prompt, user_prompt = _build_audit_prompt(ctx)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    # 1. Motores rápidos configurados (OpenRouter / Groq / DeepSeek)
    try:
        from app.services.external_llm import call_external_chat_completion
        ext_res = call_external_chat_completion(
            messages,
            temperature=0.25,
            max_tokens=1400,
            timeout=25,
        )
        if ext_res.get("success") and ext_res.get("content"):
            parsed = parse_audit_proposals(ext_res["content"])
            if len(parsed) >= 3:
                return {
                    "proposals": parsed[:6],
                    "engine": ext_res.get("engine_label") or ext_res.get("provider") or "external",
                    "context": ctx,
                }
    except Exception:
        pass

    # 2. Fallback a Gemini CLI
    gem_raw = _call_gemini_cli_fallback(system_prompt, user_prompt)
    if gem_raw:
        parsed = parse_audit_proposals(gem_raw)
        if len(parsed) >= 3:
            return {
                "proposals": parsed[:6],
                "engine": "gemini-cli",
                "context": ctx,
            }

    # 3. Respaldo heurístico determinista
    return {
        "proposals": _build_heuristic_audit_proposals(ctx),
        "engine": "heuristic/local",
        "context": ctx,
    }


def format_audit_note_fields(proposal: Dict[str, str]) -> Tuple[str, str]:
    """Formatea título y contenido de la Nota a partir de una propuesta de auditoría."""
    category = _normalize_category(proposal.get("category"))
    priority = _normalize_priority(proposal.get("priority"))
    raw_title = " ".join(str(proposal.get("title") or "Mejora sugerida").strip().split())
    title = f"[{category}] {raw_title}"[:120]
    desc = str(proposal.get("description") or "").strip()
    content = f"Categoría: {category} · Prioridad: {priority}\n\n{desc}"
    return title, content


def run_project_audit(project_id: str, conn: Any) -> Dict[str, Any]:
    """
    Ejecuta la auditoría del proyecto, guarda las propuestas como Notas (source='audit')
    y devuelve el resumen de notas creadas.
    """
    cur = conn.cursor()
    cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cur.fetchone()
    if not row:
        raise LookupError(f"Proyecto '{project_id}' no encontrado.")
    project = dict(row)

    audit_res = generate_project_audit_proposals(project, conn)
    proposals = audit_res["proposals"]
    engine = audit_res["engine"]

    now = datetime.now().isoformat()
    created_notes: List[Dict[str, Any]] = []
    for prop in proposals:
        note_title, note_content = format_audit_note_fields(prop)
        cur.execute(
            """
            INSERT INTO project_notes (project_id, title, content, source, status, converted_task_id, created_at, updated_at)
            VALUES (?, ?, ?, 'audit', 'active', NULL, ?, ?)
            """,
            (project_id, note_title, note_content, now, now),
        )
        new_id = cur.lastrowid
        cur.execute("SELECT * FROM project_notes WHERE id = ?", (new_id,))
        created_row = cur.fetchone()
        if created_row:
            created_notes.append(dict(created_row))

    conn.commit()
    return {
        "success": True,
        "project_id": project_id,
        "project_name": project.get("name") or project_id,
        "engine": engine,
        "count": len(created_notes),
        "notes": created_notes,
    }
