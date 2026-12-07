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
ALLOWED_SEVERITIES = ("Crítico", "Alto", "Medio")
FIXED_AUDIT_DIMENSIONS = (
    "Arquitectura y Estabilidad del Servicio",
    "Calidad del Código y Deuda Técnica",
    "Tests y Validación Real",
    "Experiencia de Usuario (UX Web + Móvil)",
    "Integraciones Externas (OneNote, Telegram, n8n, GitHub, NotebookLM)",
    "Gestión de Motores IA, Cuotas y Eficiencia",
    "Seguridad, Credenciales y Red (Tailscale / .env)",
    "Documentación y Alineación GitHub ↔ OneNote (Skill 06)",
)
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUDITS_DATA_DIR = os.path.join(BASE_DIR, "data", "audits")


def score_to_traffic_light(score: float) -> str:
    """Convierte una nota numérica (0-10) al semáforo estándar."""
    try:
        val = float(score)
    except Exception:
        val = 5.0
    if val >= 7.5:
        return "🟢 Bien"
    if val >= 5.0:
        return "🟡 Regular"
    return "🔴 Mal"


def _clamp_score(raw: Any, default: float = 6.0) -> float:
    try:
        val = float(raw)
    except Exception:
        return default
    return round(max(0.0, min(10.0, val)), 1)


def _normalize_severity(raw: Optional[str]) -> str:
    val = (raw or "").strip().lower()
    if val in ("critico", "crítico", "critical"):
        return "Crítico"
    if val in ("alto", "high", "alta"):
        return "Alto"
    return "Medio"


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


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    text = (raw_text or "").strip()
    if not text:
        return None
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        return None
    return None


def _build_heuristic_audit_report(project: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Genera un informe estructurado de 8 dimensiones basado en evidencias reales del repositorio."""
    docs = ctx["docs_status"]
    docs_ok = sum(1 for v in docs.values() if v)
    docs_total = max(1, len(docs))
    docs_score = round((docs_ok / docs_total) * 10.0, 1)
    missing_docs = [k for k, ok in docs.items() if not ok]

    test_count = ctx.get("test_count", 0)
    if test_count >= 15:
        test_score = 8.5
    elif test_count >= 5:
        test_score = 7.0
    elif test_count >= 1:
        test_score = 5.0
    else:
        test_score = 2.5

    has_service = bool(ctx.get("port") or ctx.get("service_url"))
    arch_score = 7.8 if (ctx.get("has_folder") and has_service) else (6.5 if ctx.get("has_folder") else 3.5)

    failed_cnt = ctx["task_counts"].get("failed", 0)
    code_score = 7.2 if failed_cnt == 0 else max(4.0, 7.0 - failed_cnt * 0.5)

    ux_score = 7.5 if (ctx.get("description") and ctx.get("status_note")) else 6.0

    ext_ok = sum(1 for k in ("git_remote", "onenote_url", "notebooklm_url") if ctx.get(k))
    ext_score = round(4.0 + ext_ok * 2.0, 1)

    ai_score = 7.0
    sec_score = 7.5 if docs.get(".gitignore") else 5.0

    raw_dims = [
        ("Arquitectura y Estabilidad del Servicio", arch_score, f"Carpeta={ctx['has_folder']}, puerto={ctx.get('port') or 'N/A'}, tareas={json.dumps(ctx['task_counts'], ensure_ascii=False)}."),
        ("Calidad del Código y Deuda Técnica", code_score, f"Tareas fallidas={failed_cnt}; estructura raíz con {len(ctx.get('top_entries', []))} elementos."),
        ("Tests y Validación Real", test_score, f"{test_count} archivo(s) de test detectados en tests/ ({', '.join(ctx.get('test_files', [])[:4]) or 'ninguno'})."),
        ("Experiencia de Usuario (UX Web + Móvil)", ux_score, f"Descripción={'OK' if ctx.get('description') else 'Falta'}, nota ejecutiva={'OK' if ctx.get('status_note') else 'Falta'}."),
        ("Integraciones Externas (OneNote, Telegram, n8n, GitHub, NotebookLM)", ext_score, f"GitHub={'OK' if ctx.get('git_remote') else 'Falta'}, OneNote={'OK' if ctx.get('onenote_url') else 'Falta'}, NotebookLM={'OK' if ctx.get('notebooklm_url') else 'Falta'}."),
        ("Gestión de Motores IA, Cuotas y Eficiencia", ai_score, "Configuración estándar de motores con respaldo heurístico local."),
        ("Seguridad, Credenciales y Red (Tailscale / .env)", sec_score, f".gitignore={'OK' if docs.get('.gitignore') else 'Falta'}; revisión recomendada de variables y endpoints."),
        ("Documentación y Alineación GitHub ↔ OneNote (Skill 06)", docs_score, f"{docs_ok}/{docs_total} documentos base presentes" + (f" (faltan: {', '.join(missing_docs[:3])})." if missing_docs else ".")),
    ]

    dimensions = [
        {
            "name": name,
            "score": sc,
            "status": score_to_traffic_light(sc),
            "evidence": ev,
        }
        for name, sc, ev in raw_dims
    ]
    overall = round(sum(d["score"] for d in dimensions) / len(dimensions), 1)

    strengths = []
    if ctx.get("has_folder"):
        strengths.append(f"Repositorio local estructurado en {ctx['folder_path']} con {len(ctx.get('top_entries', []))} entradas.")
    if test_count > 0:
        strengths.append(f"Cobertura automatizada existente con {test_count} fichero(s) en tests/.")
    if docs_ok >= 4:
        strengths.append(f"Documentación base sólida ({docs_ok}/{docs_total} archivos estándar presentes).")
    if not strengths:
        strengths.append("Proyecto registrado y trazable dentro de la Cola Global de JARVIS.")

    weaknesses = []
    if missing_docs:
        weaknesses.append({
            "severity": "Alto",
            "title": "Documentación estándar incompleta",
            "detail": f"Faltan archivos obligatorios: {', '.join(missing_docs)}.",
        })
    if test_count < 2:
        weaknesses.append({
            "severity": "Alto",
            "title": "Cobertura de tests insuficiente",
            "detail": f"Solo se detectaron {test_count} archivo(s) de test en tests/.",
        })
    if failed_cnt > 0:
        weaknesses.append({
            "severity": "Crítico" if failed_cnt >= 3 else "Alto",
            "title": "Tareas fallidas acumuladas",
            "detail": f"Existen {failed_cnt} tarea(s) en estado failed pendientes de revisión.",
        })
    if not weaknesses:
        weaknesses.append({
            "severity": "Medio",
            "title": "Validación continua y deuda técnica",
            "detail": "Mantener vigilancia sobre tamaño de módulos, cuotas IA y alineación GitHub ↔ OneNote.",
        })

    proposals = _build_heuristic_audit_proposals(ctx)
    improvements = [
        {
            "process": p["category"],
            "proposal": f"{p['title']}: {p['description']}",
            "impact": p["priority"],
            "effort": "Medio" if p["priority"] == "Alta" else "Bajo",
            "category": p["category"],
            "priority": p["priority"],
        }
        for p in proposals
    ]

    return {
        "overall_score": overall,
        "overall_status": score_to_traffic_light(overall),
        "audit_date": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "dimensions": dimensions,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "improvements": improvements,
        "proposals": proposals,
    }


def normalize_audit_report(
    raw_report: Dict[str, Any],
    project: Dict[str, Any],
    ctx: Dict[str, Any],
) -> Dict[str, Any]:
    """Garantiza que el informe contenga exactamente las 8 dimensiones fijas y semáforo válido."""
    fallback = _build_heuristic_audit_report(project, ctx)
    raw_dims = raw_report.get("dimensions") if isinstance(raw_report.get("dimensions"), list) else []

    by_name: Dict[str, Dict[str, Any]] = {}
    for item in raw_dims:
        if isinstance(item, dict) and item.get("name"):
            by_name[str(item["name"]).strip().lower()] = item

    dimensions: List[Dict[str, Any]] = []
    for idx, fixed_name in enumerate(FIXED_AUDIT_DIMENSIONS):
        fb_dim = fallback["dimensions"][idx]
        matched = by_name.get(fixed_name.lower())
        if not matched:
            # Coincidencia parcial por palabra clave inicial
            prefix = fixed_name.split("(")[0].strip().lower()[:18]
            for k, v in by_name.items():
                if prefix in k:
                    matched = v
                    break
        if matched:
            sc = _clamp_score(matched.get("score"), fb_dim["score"])
            ev = " ".join(str(matched.get("evidence") or matched.get("finding") or fb_dim["evidence"]).split())
            dimensions.append({
                "name": fixed_name,
                "score": sc,
                "status": score_to_traffic_light(sc),
                "evidence": ev[:450],
            })
        else:
            dimensions.append(fb_dim)

    overall_score = round(sum(d["score"] for d in dimensions) / len(dimensions), 1)
    overall_status = score_to_traffic_light(overall_score)

    raw_strengths = raw_report.get("strengths")
    strengths = [
        " ".join(str(s).split())[:300]
        for s in (raw_strengths if isinstance(raw_strengths, list) else [])
        if str(s).strip()
    ] or fallback["strengths"]

    raw_weak = raw_report.get("weaknesses")
    weaknesses: List[Dict[str, str]] = []
    if isinstance(raw_weak, list):
        for w in raw_weak:
            if isinstance(w, dict) and (w.get("title") or w.get("detail")):
                weaknesses.append({
                    "severity": _normalize_severity(w.get("severity")),
                    "title": " ".join(str(w.get("title") or "Riesgo detectado").split())[:100],
                    "detail": " ".join(str(w.get("detail") or w.get("description") or "").split())[:350],
                })
    if not weaknesses:
        weaknesses = fallback["weaknesses"]

    raw_imp = raw_report.get("improvements")
    improvements: List[Dict[str, str]] = []
    if isinstance(raw_imp, list):
        for imp in raw_imp:
            if isinstance(imp, dict) and (imp.get("proposal") or imp.get("title")):
                cat = _normalize_category(imp.get("category") or imp.get("process"))
                prio = _normalize_priority(imp.get("priority") or imp.get("impact"))
                improvements.append({
                    "process": " ".join(str(imp.get("process") or cat).split())[:60],
                    "proposal": " ".join(str(imp.get("proposal") or imp.get("title") or "").split())[:400],
                    "impact": " ".join(str(imp.get("impact") or prio).split())[:40],
                    "effort": " ".join(str(imp.get("effort") or "Medio").split())[:40],
                    "category": cat,
                    "priority": prio,
                })
    if not improvements:
        improvements = fallback["improvements"]
    improvements = improvements[:6]
    for idx, imp in enumerate(improvements, start=1):
        imp["id"] = f"M{idx}"

    proposals = parse_audit_proposals(json.dumps(raw_report.get("proposals") or [], ensure_ascii=False))
    if len(proposals) != len(improvements):
        proposals = [
            {
                "id": imp["id"],
                "title": imp["process"][:40] if len(imp["process"]) <= 40 else imp["category"],
                "description": imp["proposal"],
                "category": _normalize_category(imp.get("category")),
                "priority": _normalize_priority(imp.get("priority")),
            }
            for imp in improvements
        ]
    else:
        for idx, prop in enumerate(proposals, start=1):
            prop["id"] = f"M{idx}"

    return {
        "overall_score": overall_score,
        "overall_status": overall_status,
        "audit_date": raw_report.get("audit_date") or datetime.now().strftime("%d/%m/%Y %H:%M"),
        "dimensions": dimensions,
        "strengths": strengths[:8],
        "weaknesses": weaknesses[:8],
        "improvements": improvements,
        "proposals": proposals,
    }


def save_project_audit_report(project_id: str, report: Dict[str, Any]) -> str:
    os.makedirs(AUDITS_DATA_DIR, exist_ok=True)
    path = os.path.join(AUDITS_DATA_DIR, f"{project_id}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return path


def load_project_audit_report(project_id: str) -> Optional[Dict[str, Any]]:
    path = os.path.join(AUDITS_DATA_DIR, f"{project_id}.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def render_audit_markdown(project: Dict[str, Any], report: Dict[str, Any]) -> str:
    name = project.get("name") or project.get("id") or "Proyecto"
    lines = [
        f"# 🔍 Auditoría Estructurada — {name}",
        "",
        f"- **Nota Global:** **{report['overall_score']:.1f} / 10** ({report['overall_status']})",
        f"- **Fecha de Auditoría:** {report.get('audit_date', '')}",
        "",
        "## 📊 8 Dimensiones Auditadas",
        "",
        "| # | Dimensión | Estado | Nota /10 | Hallazgo real y evidencia |",
        "|---|---|---:|---:|---|",
    ]
    for idx, dim in enumerate(report.get("dimensions", []), start=1):
        ev = str(dim.get("evidence") or "").replace("|", "\\|")
        lines.append(
            f"| {idx} | {dim['name']} | {dim['status']} | {float(dim['score']):.1f} | {ev} |"
        )
    lines.extend(["", "## 💪 Puntos Fuertes", ""])
    for s in report.get("strengths", []):
        lines.append(f"- {s}")
    lines.extend(["", "## ⚠️ Puntos Débiles y Riesgos", ""])
    for w in report.get("weaknesses", []):
        lines.append(f"- **[{w['severity']}] {w['title']}:** {w['detail']}")
    lines.extend([
        "",
        "## 🚀 Propuestas de Mejora por Proceso",
        "",
        "| ID | Proceso | Propuesta concreta | Impacto | Esfuerzo |",
        "|---|---|---|---|---|",
    ])
    for idx, imp in enumerate(report.get("improvements", []), start=1):
        imp_id = imp.get("id") or f"M{idx}"
        prop = str(imp.get("proposal") or "").replace("|", "\\|")
        lines.append(f"| {imp_id} | {imp['process']} | {prop} | {imp['impact']} | {imp['effort']} |")
    lines.append("")
    return "\n".join(lines)


def save_audit_markdown(project: Dict[str, Any], report: Dict[str, Any]) -> Optional[str]:
    folder = (project.get("folder_path") or "").strip()
    if not folder or not os.path.isdir(folder):
        return None
    docs_dir = os.path.join(folder, "docs")
    os.makedirs(docs_dir, exist_ok=True)
    md_path = os.path.join(docs_dir, "AUDITORIA_PROYECTO.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(render_audit_markdown(project, report))
    return md_path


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
    dims_list = "\n".join(f"{i+1}. {d}" for i, d in enumerate(FIXED_AUDIT_DIMENSIONS))
    system_prompt = (
        "Eres un arquitecto de software senior y auditor técnico de JARVIS. "
        "Tu misión es auditar el estado real de un proyecto siguiendo SIEMPRE las 8 dimensiones fijas:\n"
        f"{dims_list}\n\n"
        "Responde EXCLUSIVAMENTE con un JSON object válido (sin texto adicional) con esta estructura:\n"
        "{\n"
        '  "dimensions": [{"name": "...", "score": 0-10, "evidence": "Evidencia real del proyecto"}],\n'
        '  "strengths": ["Punto fuerte concreto basado en evidencia"],\n'
        '  "weaknesses": [{"severity": "Crítico|Alto|Medio", "title": "...", "detail": "..."}],\n'
        '  "improvements": [{"process": "...", "proposal": "...", "impact": "Alto|Medio|Bajo", "effort": "Alto|Medio|Bajo", "category": "Arquitectura|UX|Calidad|Seguridad|Docs", "priority": "Alta|Media|Baja"}],\n'
        '  "proposals": [{"title": "Título breve 2-4 palabras", "description": "Descripción técnica accionable...", "category": "Arquitectura|UX|Calidad|Seguridad|Docs", "priority": "Alta|Media|Baja"}]\n'
        "}"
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
        "Evalúa las 8 dimensiones fijas con notas realistas y genera entre 3 y 6 propuestas de mejora concretas."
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


def _parse_audit_response(
    raw_text: str,
    project: Dict[str, Any],
    ctx: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    obj = _extract_json_object(raw_text)
    if obj and (isinstance(obj.get("dimensions"), list) or isinstance(obj.get("proposals"), list)):
        report = normalize_audit_report(obj, project, ctx)
        if len(report.get("proposals") or []) >= 3:
            return report
    arr = parse_audit_proposals(raw_text)
    if len(arr) >= 3:
        report = normalize_audit_report({"proposals": arr}, project, ctx)
        return report
    return None


def generate_project_audit_proposals(project: Dict[str, Any], conn: Any) -> Dict[str, Any]:
    """Genera auditoría estructurada (8 dimensiones) y 3-6 propuestas de mejora."""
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
            max_tokens=2200,
            timeout=25,
        )
        if ext_res.get("success") and ext_res.get("content"):
            report = _parse_audit_response(ext_res["content"], project, ctx)
            if report:
                return {
                    "proposals": report["proposals"][:6],
                    "audit_report": report,
                    "engine": ext_res.get("engine_label") or ext_res.get("provider") or "external",
                    "context": ctx,
                }
    except Exception:
        pass

    # 2. Fallback a Gemini CLI
    gem_raw = _call_gemini_cli_fallback(system_prompt, user_prompt)
    if gem_raw:
        report = _parse_audit_response(gem_raw, project, ctx)
        if report:
            return {
                "proposals": report["proposals"][:6],
                "audit_report": report,
                "engine": "gemini-cli",
                "context": ctx,
            }

    # 3. Respaldo heurístico determinista
    report = _build_heuristic_audit_report(project, ctx)
    return {
        "proposals": report["proposals"][:6],
        "audit_report": report,
        "engine": "heuristic/local",
        "context": ctx,
    }


def format_audit_note_fields(proposal: Dict[str, str], index: int = 1) -> Tuple[str, str]:
    """Formatea título y contenido de la Nota a partir de una propuesta de auditoría numerada (M1..Mn)."""
    code = str(proposal.get("id") or f"M{index}").strip().upper()
    if not code.startswith("M"):
        code = f"M{index}"
    category = _normalize_category(proposal.get("category"))
    priority = _normalize_priority(proposal.get("priority"))
    raw_title = " ".join(str(proposal.get("title") or "Mejora sugerida").strip().split())
    raw_title = re.sub(r"^\[Auditor[íi]a\s+M\d+\]\s*", "", raw_title, flags=re.IGNORECASE).strip()
    raw_title = re.sub(r"^\[(?:Arquitectura|UX|Calidad|Seguridad|Docs)\]\s*", "", raw_title, flags=re.IGNORECASE).strip()
    title = f"[Auditoría {code}] [{category}] {raw_title}"[:120]
    desc = str(proposal.get("description") or "").strip()
    content = f"Propuesta: {code} · Categoría: {category} · Prioridad: {priority}\n\n{desc}"
    return title, content


def run_project_audit(project_id: str, conn: Any) -> Dict[str, Any]:
    """
    Ejecuta la auditoría estructurada (8 dimensiones), guarda las propuestas numeradas (M1..Mn)
    como Notas (source='audit') evitando duplicados, persiste el informe JSON + docs/AUDITORIA_PROYECTO.md
    y devuelve el resultado.
    """
    cur = conn.cursor()
    cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cur.fetchone()
    if not row:
        raise LookupError(f"Proyecto '{project_id}' no encontrado.")
    project = dict(row)

    audit_res = generate_project_audit_proposals(project, conn)
    proposals = audit_res["proposals"]
    audit_report = audit_res["audit_report"]
    engine = audit_res["engine"]

    cur.execute(
        "SELECT id, title, status, converted_task_id FROM project_notes WHERE project_id = ? AND source = 'audit' ORDER BY id ASC",
        (project_id,),
    )
    existing_audit_notes = [dict(r) for r in cur.fetchall()]
    matched_existing_ids: set = set()

    now = datetime.now().isoformat()
    created_notes: List[Dict[str, Any]] = []
    for idx, prop in enumerate(proposals, start=1):
        code = str(prop.get("id") or f"M{idx}").strip().upper()
        note_title, note_content = format_audit_note_fields(prop, index=idx)
        code_prefix = f"[Auditoría {code}]".lower()

        matched = None
        for ex in existing_audit_notes:
            if ex["id"] in matched_existing_ids:
                continue
            ex_title_low = (ex.get("title") or "").strip().lower()
            if ex_title_low == note_title.lower() or ex_title_low.startswith(code_prefix):
                matched = ex
                break

        if matched:
            matched_existing_ids.add(matched["id"])
            if (matched.get("status") or "active").lower() == "active":
                cur.execute(
                    """
                    UPDATE project_notes
                    SET title = ?, content = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (note_title, note_content, now, matched["id"]),
                )
            cur.execute("SELECT * FROM project_notes WHERE id = ?", (matched["id"],))
            note_row = cur.fetchone()
            if note_row:
                created_notes.append(dict(note_row))
        else:
            cur.execute(
                """
                INSERT INTO project_notes (project_id, title, content, source, status, converted_task_id, created_at, updated_at)
                VALUES (?, ?, ?, 'audit', 'active', NULL, ?, ?)
                """,
                (project_id, note_title, note_content, now, now),
            )
            new_id = cur.lastrowid
            cur.execute("SELECT * FROM project_notes WHERE id = ?", (new_id,))
            note_row = cur.fetchone()
            if note_row:
                created_notes.append(dict(note_row))

    # Limpiar notas de auditoría activas no convertidas que quedaron obsoletas (ej. sin numeración M1..Mn)
    stale_ids = [
        ex["id"]
        for ex in existing_audit_notes
        if ex["id"] not in matched_existing_ids
        and (ex.get("status") or "active").lower() == "active"
        and ex.get("converted_task_id") is None
    ]
    if stale_ids:
        placeholders = ",".join("?" for _ in stale_ids)
        cur.execute(f"DELETE FROM project_notes WHERE id IN ({placeholders})", stale_ids)

    conn.commit()
    save_project_audit_report(project_id, audit_report)
    md_path = save_audit_markdown(project, audit_report)

    return {
        "success": True,
        "project_id": project_id,
        "project_name": project.get("name") or project_id,
        "engine": engine,
        "count": len(created_notes),
        "notes": created_notes,
        "audit_report": audit_report,
        "markdown_path": md_path,
    }
