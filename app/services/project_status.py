"""
Servicio de Estado Actual del Proyecto (Resumen Ejecutivo, Alcance y Propuestas de Mejora).

Genera y sirve un documento estructurado (`docs/ESTADO_ACTUAL.md` + JSON) para cada proyecto
con:
  1. Descripción resumida y máximo alcance posible (README.md, PROCESO_PROYECTO.md, metadatos).
  2. Estado actual real (métricas de tareas, últimos hitos completados, últimos commits).
  3. Siguientes propuestas de mejora (backlog priorizado, mejoras documentadas y brechas de protocolo).
"""
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.services.change_tracker import get_recent_git_commits
from app.services.service_hub import _extract_git_remote_url


def _read_text_safe(path: str, max_chars: int = 24000) -> str:
    if not path or not os.path.isfile(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars)
    except Exception:
        return ""


def _extract_readme_summary(readme_text: str) -> str:
    """Extrae el primer bloque descriptivo útil de README.md (sin badges ni títulos vacíos)."""
    if not readme_text:
        return ""
    paragraphs: List[str] = []
    current: List[str] = []
    in_code = False
    for raw in readme_text.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not line:
            if current:
                paragraphs.append(" ".join(current))
                current = []
                if len(" ".join(paragraphs)) >= 420:
                    break
            continue
        # Ignorar cabeceras markdown, badges, separadores e imágenes sueltas
        if line.startswith("#") or line.startswith("![") or line.startswith("[![") or set(line) <= {"-", "=", "*"}:
            if current:
                paragraphs.append(" ".join(current))
                current = []
            continue
        if line.startswith(">"):
            line = line.lstrip(">").strip()
        if line:
            current.append(line)
    if current and len(" ".join(paragraphs)) < 420:
        paragraphs.append(" ".join(current))

    summary = " ".join(paragraphs).strip()
    summary = re.sub(r"\s+", " ", summary)
    if len(summary) > 520:
        summary = summary[:517].rsplit(" ", 1)[0] + "..."
    return summary


def _extract_process_steps(proceso_text: str, max_steps: int = 10) -> List[str]:
    """Extrae los pasos principales (## Paso N: ...) de docs/PROCESO_PROYECTO.md."""
    if not proceso_text:
        return []
    steps: List[str] = []
    for line in proceso_text.splitlines():
        m = re.match(r"^##\s+(?:Paso\s*\d+[:.\-–]?\s*)?(.+)$", line.strip(), re.IGNORECASE)
        if m:
            title = m.group(1).strip()
            if title and not title.lower().startswith(("resumen", "índice", "indice", "referencias", "historial")):
                steps.append(title)
                if len(steps) >= max_steps:
                    break
    return steps


def _extract_documented_improvements(text: str, max_items: int = 8) -> List[str]:
    """Extrae puntos de mejora/roadmap si existen secciones dedicadas en documentación."""
    if not text:
        return []
    items: List[str] = []
    in_section = False
    section_re = re.compile(
        r"^#{1,4}\s+.*(mejora|propuesta|roadmap|próximos pasos|proximos pasos|pendiente|futuro)",
        re.IGNORECASE,
    )
    for raw in text.splitlines():
        line = raw.strip()
        if re.match(r"^#{1,4}\s+", line):
            in_section = bool(section_re.match(line))
            continue
        if in_section:
            m = re.match(r"^(?:[-*]|\d+\.)\s+(?:\[[ xX]\]\s*)?(.+)$", line)
            if m:
                clean = re.sub(r"\s+", " ", m.group(1)).strip()
                if clean and clean not in items:
                    items.append(clean)
                    if len(items) >= max_items:
                        break
    return items


def _priority_rank(priority: Optional[str]) -> int:
    p = (priority or "media").strip().lower()
    if p in ("alta", "high", "urgente", "crítica", "critica"):
        return 0
    if p in ("media", "medium", "normal"):
        return 1
    return 2


def _build_markdown_document(payload: Dict[str, Any]) -> str:
    """Construye el documento Markdown completo `docs/ESTADO_ACTUAL.md`."""
    proj_name = payload["project_name"]
    updated_at = payload["updated_at"]
    scope = payload["summary_scope"]
    metrics = payload["status_metrics"]
    recent = payload["recent_milestones"]
    commits = payload["recent_commits"]
    proposals = payload["improvement_proposals"]
    links = payload["links"]

    lines: List[str] = [
        f"# Estado Actual — {proj_name}",
        "",
        f"> Actualizado: {updated_at} | Categoría: **{scope['category']}**",
        "",
        "## 1. Descripción Resumida y Alcance",
        "",
        scope["executive_summary"] or "Proyecto registrado en el ecosistema Robot Organizador.",
        "",
    ]

    if scope["process_steps"]:
        lines.append("**Alcance funcional (flujo principal):**")
        for idx, step in enumerate(scope["process_steps"], 1):
            lines.append(f"{idx}. {step}")
        lines.append("")

    # Ecosistema / piezas conectadas
    eco_parts: List[str] = []
    for label, present in scope["ecosystem_checks"].items():
        eco_parts.append(f"{'✅' if present else '⚠️'} {label}")
    lines.append("**Piezas del ecosistema:** " + " · ".join(eco_parts))
    lines.append("")

    lines.extend([
        "## 2. Estado Actual",
        "",
        f"- **Progreso global:** {metrics['completion_pct']}% ({metrics['completed']}/{metrics['total']} tareas completadas)",
        f"- **En curso / lanzadas:** {metrics['in_progress']}",
        f"- **Pendientes en backlog:** {metrics['pending']}",
    ])
    if links.get("service_url"):
        lines.append(f"- **Servicio activo:** {links['service_url']}")
    lines.append("")

    if recent:
        lines.append("**Últimos hitos completados:**")
        for item in recent:
            outcome = f" — {item['outcome']}" if item.get("outcome") else ""
            lines.append(f"- **#{item['id']} {item['title']}**{outcome}")
        lines.append("")

    if commits:
        lines.append("**Últimos cambios en Git:**")
        for c in commits:
            lines.append(f"- `{c['short']}` {c['subject']} ({c['date']})")
        lines.append("")

    lines.extend([
        "## 3. Siguientes Propuestas de Mejora",
        "",
    ])
    if proposals:
        for idx, prop in enumerate(proposals, 1):
            badge = f"[{prop['source']}] " if prop.get("source") else ""
            detail = f" — {prop['detail']}" if prop.get("detail") else ""
            lines.append(f"{idx}. {badge}**{prop['title']}**{detail}")
    else:
        lines.append("- Sin mejoras pendientes registradas; proyecto al día.")
    lines.append("")

    # Enlaces rápidos
    link_lines: List[str] = []
    if links.get("git_url"):
        link_lines.append(f"- GitHub: {links['git_url']}")
    if links.get("onenote_url"):
        link_lines.append(f"- OneNote: {links['onenote_url']}")
    if links.get("notebooklm_url"):
        link_lines.append(f"- NotebookLM: {links['notebooklm_url']}")
    if link_lines:
        lines.append("## 4. Referencias Rápidas")
        lines.append("")
        lines.extend(link_lines)
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def build_project_status_document(project_id: str, conn: Any, refresh: bool = False) -> Dict[str, Any]:
    """
    Construye el estado actual ejecutivo del proyecto (alcance, situación y propuestas de mejora)
    y persiste `docs/ESTADO_ACTUAL.md` cuando `refresh=True` o aún no existe en disco.
    """
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    proj = cursor.fetchone()
    if not proj:
        return {"success": False, "detail": f"Proyecto '{project_id}' no encontrado"}

    proj_dict = dict(proj)
    folder_path = proj_dict.get("folder_path") or ""
    docs_dir = os.path.join(folder_path, "docs") if folder_path else ""
    doc_path = os.path.join(docs_dir, "ESTADO_ACTUAL.md") if docs_dir else ""

    readme_path = os.path.join(folder_path, "README.md") if folder_path else ""
    proceso_path = os.path.join(docs_dir, "PROCESO_PROYECTO.md") if docs_dir else ""
    hitos_path = os.path.join(docs_dir, "REGISTRO_HITOS.md") if docs_dir else ""
    arch_path = os.path.join(docs_dir, "ARQUITECTURA_PROCESO.md") if docs_dir else ""

    readme_text = _read_text_safe(readme_path)
    proceso_text = _read_text_safe(proceso_path)
    existing_status_text = _read_text_safe(doc_path)

    # 1. Descripción resumida y alcance
    readme_summary = _extract_readme_summary(readme_text)
    proj_desc = (proj_dict.get("description") or "").strip()
    if readme_summary and proj_desc and proj_desc.lower() not in readme_summary.lower():
        executive_summary = f"{proj_desc} {readme_summary}"
    else:
        executive_summary = readme_summary or proj_desc or f"Proyecto {proj_dict.get('name', project_id)}."
    if len(executive_summary) > 650:
        executive_summary = executive_summary[:647].rsplit(" ", 1)[0] + "..."

    process_steps = _extract_process_steps(proceso_text, max_steps=10)
    git_url = _extract_git_remote_url(folder_path) if folder_path else None
    onenote_url = proj_dict.get("onenote_url") or None
    notebooklm_url = proj_dict.get("notebooklm_url") or None

    ecosystem_checks = {
        "README.md": bool(readme_text),
        "PROCESO_PROYECTO.md": bool(proceso_text),
        "ARQUITECTURA_PROCESO.md": os.path.isfile(arch_path) if arch_path else False,
        "REGISTRO_HITOS.md": os.path.isfile(hitos_path) if hitos_path else False,
        "GitHub": bool(git_url),
        "OneNote": bool(onenote_url),
        "NotebookLM": bool(notebooklm_url),
    }

    # 2. Estado actual (tareas + últimos hitos + últimos commits)
    cursor.execute(
        """
        SELECT id, title, description, priority, status, milestone_result,
               created_at, completed_at, launched_at, progress_pct, current_step
        FROM tasks
        WHERE project_id = ?
        ORDER BY id DESC
        """,
        (project_id,),
    )
    all_tasks = [dict(r) for r in cursor.fetchall()]

    total_tasks = len(all_tasks)
    completed_tasks = [t for t in all_tasks if t.get("status") == "completed"]
    in_progress_tasks = [t for t in all_tasks if t.get("status") in ("in_progress", "launched")]
    pending_tasks = [t for t in all_tasks if t.get("status") not in ("completed", "in_progress", "launched")]
    completion_pct = round((len(completed_tasks) / total_tasks) * 100) if total_tasks else 0

    completed_sorted = sorted(
        completed_tasks,
        key=lambda t: (str(t.get("completed_at") or t.get("created_at") or ""), t.get("id", 0)),
        reverse=True,
    )
    recent_milestones: List[Dict[str, Any]] = []
    for t in completed_sorted[:5]:
        outcome = (t.get("milestone_result") or "").strip()
        if len(outcome) > 180:
            outcome = outcome[:177].rsplit(" ", 1)[0] + "..."
        recent_milestones.append({
            "id": t["id"],
            "title": t.get("title") or f"Tarea #{t['id']}",
            "outcome": outcome,
            "completed_at": t.get("completed_at") or "",
        })

    recent_commits_raw = get_recent_git_commits(folder_path, max_count=5) if folder_path else []
    recent_commits = [
        {
            "short": c.get("short") or (c.get("hash") or "")[:7],
            "subject": c.get("subject") or "",
            "date": (c.get("date") or "")[:10],
        }
        for c in recent_commits_raw[:5]
    ]

    # 3. Siguientes propuestas de mejora
    proposals: List[Dict[str, str]] = []
    seen_titles = set()

    # 3a. Tareas pendientes / en curso del backlog priorizadas
    open_tasks = sorted(
        in_progress_tasks + pending_tasks,
        key=lambda t: (0 if t.get("status") in ("in_progress", "launched") else 1, _priority_rank(t.get("priority")), -t.get("id", 0)),
    )
    for t in open_tasks[:7]:
        title = (t.get("title") or "").strip()
        if not title or title.lower() in seen_titles:
            continue
        seen_titles.add(title.lower())
        desc = (t.get("description") or "").strip()
        if len(desc) > 160:
            desc = desc[:157].rsplit(" ", 1)[0] + "..."
        prio = (t.get("priority") or "media").capitalize()
        status_lbl = "En curso" if t.get("status") in ("in_progress", "launched") else f"Prioridad {prio}"
        proposals.append({
            "source": f"Tarea #{t['id']} · {status_lbl}",
            "title": title,
            "detail": desc,
        })

    # 3b. Mejoras documentadas en README o ESTADO_ACTUAL previo
    for doc_src in (readme_text, proceso_text, existing_status_text):
        for item in _extract_documented_improvements(doc_src, max_items=4):
            key = item.lower()
            if key not in seen_titles and len(proposals) < 10:
                seen_titles.add(key)
                proposals.append({
                    "source": "Documentación",
                    "title": item,
                    "detail": "",
                })

    # 3c. Brechas detectadas en el protocolo del ecosistema
    gap_suggestions = [
        ("PROCESO_PROYECTO.md", "Documentar flujo paso a paso en docs/PROCESO_PROYECTO.md",
         "Mantener el mapa de proceso vivo requerido por el Gestor de Skills."),
        ("ARQUITECTURA_PROCESO.md", "Generar esquema de arquitectura en docs/ARQUITECTURA_PROCESO.md",
         "Permite visualizar la infografía y diagrama Mermaid del proyecto."),
        ("REGISTRO_HITOS.md", "Inicializar bitácora docs/REGISTRO_HITOS.md",
         "Registrar hitos completados en cada cierre de tarea."),
        ("OneNote", "Vincular y sincronizar cuaderno en OneNote",
         "Mantener sincronizadas las páginas 01. Resumen y 02. Listado de Actividades."),
        ("NotebookLM", "Vincular y sincronizar cuaderno en NotebookLM",
         "Centralizar fuentes vivas del proyecto para consultas e infografías."),
        ("GitHub", "Configurar remoto GitHub (origin)",
         "Habilitar snapshots automáticos y enlaces directos a commits."),
    ]
    for check_key, title, detail in gap_suggestions:
        if not ecosystem_checks.get(check_key) and len(proposals) < 12:
            if title.lower() not in seen_titles:
                seen_titles.add(title.lower())
                proposals.append({
                    "source": "Protocolo Ecosistema",
                    "title": title,
                    "detail": detail,
                })

    updated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    payload: Dict[str, Any] = {
        "success": True,
        "project_id": project_id,
        "project_name": proj_dict.get("name") or project_id,
        "doc_path": doc_path,
        "updated_at": updated_at,
        "summary_scope": {
            "category": proj_dict.get("category") or "General",
            "executive_summary": executive_summary,
            "process_steps": process_steps,
            "ecosystem_checks": ecosystem_checks,
        },
        "status_metrics": {
            "total": total_tasks,
            "completed": len(completed_tasks),
            "in_progress": len(in_progress_tasks),
            "pending": len(pending_tasks),
            "completion_pct": completion_pct,
        },
        "recent_milestones": recent_milestones,
        "recent_commits": recent_commits,
        "improvement_proposals": proposals,
        "links": {
            "service_url": proj_dict.get("url") or None,
            "git_url": git_url,
            "onenote_url": onenote_url,
            "notebooklm_url": notebooklm_url,
        },
    }

    markdown_doc = _build_markdown_document(payload)
    payload["markdown"] = markdown_doc

    # Guardar en docs/ESTADO_ACTUAL.md si se solicita refresh o si no existe aún
    if doc_path and folder_path and os.path.isdir(folder_path):
        if refresh or not os.path.isfile(doc_path):
            try:
                os.makedirs(docs_dir, exist_ok=True)
                with open(doc_path, "w", encoding="utf-8") as f:
                    f.write(markdown_doc)
            except Exception:
                pass
        if os.path.isfile(doc_path):
            payload["updated_at"] = datetime.fromtimestamp(os.path.getmtime(doc_path)).strftime("%d/%m/%Y %H:%M")

    return payload
