"""
Resumen ejecutivo de proyecto (#536): estado real (BD + docs + git + notas) y próximos pasos sugeridos.

- build_project_summary(project_id) -> dict JSON (web).
- format_summary_html(summary) -> HTML conciso para Telegram (< 4000 chars).
Solo lectura: no toca la cola de ejecución.
"""
import html
import os
import re
import subprocess
from typing import Any, Dict, List, Optional

from app.database import get_db_connection

KEY_DOCS = (
    "README.md",
    "docs/ESTADO_ACTUAL.md",
    "docs/REGISTRO_HITOS.md",
    "docs/PROCESO_PROYECTO.md",
    "docs/ARQUITECTURA_PROCESO.md",
)
TELEGRAM_LIMIT = 4000
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _read(path: str, max_chars: int = 40000) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars)
    except Exception:
        return ""


def get_recent_milestones(folder: str, limit: int = 3) -> List[str]:
    """Últimos `limit` hitos (encabezados '## ' o '### ' / viñetas) de docs/REGISTRO_HITOS.md."""
    text = _read(os.path.join(folder, "docs", "REGISTRO_HITOS.md"))
    if not text:
        return []
    blocks = re.split(r"(?m)^#{2,3}\s+", text)[1:]
    items = []
    for b in blocks:
        lines = [l.strip() for l in b.strip().splitlines() if l.strip()]
        if not lines:
            continue
        head = lines[0]
        items.append(head[:220])
    if not items:  # formato en viñetas
        items = [l.lstrip("-*• ").strip()[:220] for l in text.splitlines() if l.strip().startswith(("-", "*", "•"))]
    # El registro del ecosistema es 'más reciente primero'; en formato de viñetas se asume lo mismo
    return items[:limit]


def get_state_excerpt(folder: str, max_chars: int = 500) -> str:
    text = _read(os.path.join(folder, "docs", "ESTADO_ACTUAL.md"), 6000)
    text = re.sub(r"(?m)^#+\s*", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars] + ("…" if len(text) > max_chars else "")


def get_last_commit(folder: str) -> Dict[str, str]:
    if not folder or not os.path.isdir(folder):
        return {}
    try:
        out = subprocess.run(
            ["git", "-C", folder, "log", "-1", "--format=%h|%ad|%s", "--date=short"],
            capture_output=True, text=True, timeout=8, creationflags=CREATE_NO_WINDOW,
        ).stdout.strip()
        if "|" in out:
            h, d, s = out.split("|", 2)
            return {"hash": h, "date": d, "subject": s[:140]}
    except Exception:
        pass
    return {}


def check_docs(folder: str) -> List[Dict[str, Any]]:
    res = []
    for rel in KEY_DOCS:
        p = os.path.join(folder, rel) if folder else ""
        exists = bool(p) and os.path.isfile(p)
        res.append({"file": rel, "exists": exists, "size": os.path.getsize(p) if exists else 0})
    return res


def _tasks_state(conn, project_id: str) -> Dict[str, Any]:
    rows = conn.execute(
        "SELECT id, title, status, progress_pct, current_step FROM tasks WHERE project_id = ? "
        "AND COALESCE(is_subtask,0) = 0 ORDER BY id DESC", (project_id,)).fetchall()
    done, running, pending = [], [], []
    for r in rows:
        item = {"id": r["id"], "title": r["title"], "status": r["status"]}
        if r["status"] in ("completed", "done"):
            done.append(item)
        elif r["status"] in ("running", "in_progress", "queued"):
            item["progress_pct"] = r["progress_pct"]
            running.append(item)
        elif r["status"] not in ("cancelled", "canceled"):
            pending.append(item)
    return {
        "counts": {"completed": len(done), "in_progress": len(running), "pending": len(pending)},
        "completed": done[:5], "in_progress": running[:5], "pending": pending[:5],
    }


def _recent_notes(conn, project_id: str, limit: int = 3) -> List[Dict[str, Any]]:
    try:
        rows = conn.execute(
            "SELECT id, title, content, created_at FROM project_notes WHERE project_id = ? "
            "AND COALESCE(status,'active') != 'deleted' ORDER BY id DESC LIMIT ?", (project_id, limit)).fetchall()
    except Exception:
        return []
    return [{"id": r["id"], "title": (r["title"] or "")[:100], "excerpt": (r["content"] or "")[:160].replace("\n", " "),
             "created_at": r["created_at"]} for r in rows]


def deterministic_next_steps(summary: Dict[str, Any]) -> List[str]:
    steps: List[str] = []
    for d in summary.get("docs", []):
        if not d["exists"]:
            steps.append(f"Crear la documentación faltante: {d['file']}")
    t = summary.get("tasks", {})
    for it in t.get("in_progress", [])[:2]:
        steps.append(f"Terminar la tarea en curso #{it['id']}: {it['title']}")
    for it in t.get("pending", [])[:2]:
        steps.append(f"Lanzar la tarea pendiente #{it['id']}: {it['title']}")
    for n in summary.get("notes", [])[:2]:
        steps.append(f"Valorar convertir en tarea la idea: {n['title'] or n['excerpt'][:60]}")
    if not steps:
        steps.append("Definir un nuevo hito o tarea para el siguiente ciclo del proyecto.")
    return steps[:5]


def llm_next_steps(summary: Dict[str, Any], timeout: int = 12) -> List[str]:
    """Pide a un LLM externo existente 3-4 próximos pasos; devuelve [] si no responde."""
    try:
        from app.services.external_llm import call_external_chat_completion
        ctx = (
            f"Proyecto: {summary['name']}\nTareas: {summary['tasks']['counts']}\n"
            f"En curso: {[i['title'] for i in summary['tasks']['in_progress']]}\n"
            f"Pendientes: {[i['title'] for i in summary['tasks']['pending']]}\n"
            f"Hitos recientes: {summary['milestones']}\nEstado: {summary['state_excerpt'][:300]}\n"
            f"Docs faltantes: {[d['file'] for d in summary['docs'] if not d['exists']]}\n"
            f"Notas: {[n['title'] or n['excerpt'] for n in summary['notes']]}"
        )
        res = call_external_chat_completion(
            messages=[
                {"role": "system", "content": "Eres un jefe de proyecto. Responde SOLO con 3 o 4 líneas, una por próximo paso accionable, en español, sin introducción."},
                {"role": "user", "content": ctx},
            ],
            temperature=0.3, max_tokens=300, timeout=timeout,
        )
        if res.get("success") and (res.get("content") or "").strip():
            lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", l).strip() for l in res["content"].splitlines()]
            return [l[:200] for l in lines if l][:4]
    except Exception:
        pass
    return []


def build_project_summary(project_id: str, use_llm: bool = True) -> Dict[str, Any]:
    conn = get_db_connection()
    try:
        proj = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj:
            return {"success": False, "error": f"Proyecto '{project_id}' no encontrado"}
        folder = proj["folder_path"] or ""
        summary: Dict[str, Any] = {
            "success": True,
            "project_id": project_id,
            "name": proj["name"],
            "icon": proj["icon"] or "📁",
            "description": (proj["description"] or "")[:300],
            "tasks": _tasks_state(conn, project_id),
            "notes": _recent_notes(conn, project_id),
        }
    finally:
        conn.close()
    summary["milestones"] = get_recent_milestones(folder)
    summary["state_excerpt"] = get_state_excerpt(folder)
    summary["last_commit"] = get_last_commit(folder)
    summary["docs"] = check_docs(folder)
    steps = llm_next_steps(summary) if use_llm else []
    summary["next_steps_source"] = "llm" if steps else "deterministic"
    summary["next_steps"] = steps or deterministic_next_steps(summary)
    summary["telegram_html"] = format_summary_html(summary)
    return summary


def format_summary_html(s: Dict[str, Any]) -> str:
    e = lambda v: html.escape(str(v or ""), quote=False)
    c = s["tasks"]["counts"]
    L = [f"📊 <b>Resumen · {e(s['icon'])} {e(s['name'])}</b>",
         f"✅ {c['completed']} completadas · 🔄 {c['in_progress']} en curso · ⏳ {c['pending']} pendientes"]
    for it in s["tasks"]["in_progress"][:3]:
        L.append(f"  🔄 #{it['id']} {e(it['title'])[:80]}")
    for it in s["tasks"]["pending"][:3]:
        L.append(f"  ⏳ #{it['id']} {e(it['title'])[:80]}")
    if s["milestones"]:
        L.append("\n🏁 <b>Últimos hitos</b>")
        L += [f"• {e(m)[:150]}" for m in s["milestones"]]
    if s["state_excerpt"]:
        L.append(f"\n📌 <b>Estado</b>: {e(s['state_excerpt'])[:300]}")
    lc = s["last_commit"]
    if lc:
        L.append(f"\n🔧 <b>Commit</b>: <code>{e(lc['hash'])}</code> {e(lc['date'])} {e(lc['subject'])[:90]}")
    L.append("\n📚 <b>Docs</b>: " + " ".join(("✅" if d["exists"] else "❌") + os.path.basename(d["file"]) for d in s["docs"]))
    if s["notes"]:
        L.append("\n💡 <b>Notas/ideas</b>")
        L += [f"• {e(n['title'] or n['excerpt'])[:90]}" for n in s["notes"]]
    L.append("\n🚀 <b>Próximos pasos</b>" + (" (IA)" if s.get("next_steps_source") == "llm" else ""))
    L += [f"{i}. {e(x)[:160]}" for i, x in enumerate(s["next_steps"], 1)]
    out = "\n".join(L)
    if len(out) > TELEGRAM_LIMIT:
        out = out[:TELEGRAM_LIMIT - 20].rsplit("\n", 1)[0] + "\n…"
    return out
