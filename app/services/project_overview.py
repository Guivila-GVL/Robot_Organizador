"""
General del Proyecto para JARVIS Móvil (#373).

Agrega en un único payload ligero y rápido (<200 ms) todo lo que en escritorio
aparece en el banner y en la tarjeta «Protocolo y Gestión Centralizada (JARVIS)»:
  - Características generales (nombre, descripción, categoría, carpeta, puerto/servicio, nota ejecutiva editable)
    y edición directa desde móvil (descripción, categoría, OneNote, NotebookLM, URL de servicio).
  - Accesos: OneNote, NotebookLM, GitHub, servicio local (con arranque seguro) y entregables (ENLACES_RESUMEN.json).
  - Infografías / imágenes de arquitectura en /docs, /diseno y /entregables (servidas con MIME exacto).
  - Skills usadas por cada paso (docs/PROCESO_PROYECTO.md) + catálogo global 01_Skills y sub-skills.
  - Validación: checks del ecosistema, protocolo de cierre activable/desactivable (project_protocols),
    criterios «¿Cómo se va a validar?» editables de tareas activas, suite de tests (tests/ y validacion/),
    guías de validación y generación en vivo de ESTADO_VALIDACION.txt sin abrir ventanas en el PC.
  - Seguimiento de últimos cambios (con enlace a commit, visor diff y confirmación) y documentación /docs.

No abre nada en el PC (sin explorer.exe ni navegador del sistema): devuelve URLs y datos estructurados.
"""
import json
import os
import re
import subprocess
import time
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import quote

WORKSPACE_ROOT = r"D:\OneDrive\04_Desarrollo_proyectos"
SKILLS_DIR = os.path.join(WORKSPACE_ROOT, "0000_Utilidades", "01_Skills")

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif")
DOC_EXTS = (".md", ".txt", ".json")
ALLOWED_SERVE_EXTS = IMAGE_EXTS + DOC_EXTS
ALLOWED_SERVE_PREFIXES = ("docs/", "validacion/", "diseno/", "entregables/")
SKIP_DOC_SUBDIRS = {
    "tmp_extract",
    "00_por_ordenar",
    "00 por ordenar",
    "notebooklm_fuentes",
    "__pycache__",
    "node_modules",
    ".next",
    "venv",
    ".venv",
    ".git",
}
KEY_DOCS = (
    "README.md",
    "docs/PROCESO_PROYECTO.md",
    "docs/ARQUITECTURA_PROCESO.md",
    "docs/ESTADO_ACTUAL.md",
    "docs/REGISTRO_HITOS.md",
    "docs/ENLACES_RESUMEN.json",
)
MAX_DOC_CHARS = 60000
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_SKILLS_CACHE: Dict[str, Any] = {"ts": 0.0, "items": []}


def _read(path: str, max_chars: int = MAX_DOC_CHARS) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars)
    except Exception:
        return ""


def _fmt_mtime(path: str) -> str:
    try:
        return datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return ""


def media_type_for_file(target_path: str) -> str:
    low = (target_path or "").lower()
    if low.endswith(".svg"):
        return "image/svg+xml"
    if low.endswith(".png"):
        return "image/png"
    if low.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if low.endswith(".webp"):
        return "image/webp"
    if low.endswith(".gif"):
        return "image/gif"
    if low.endswith(".json"):
        return "application/json; charset=utf-8"
    return "text/plain; charset=utf-8"


def resolve_project_file(folder_path: str, rel_path: str) -> Optional[str]:
    """Resuelve una ruta relativa dentro del proyecto evitando path traversal.
    Permite README.md raíz o ficheros seguros (imágenes/md/txt/json) dentro de /docs, /validacion, /diseno o /entregables."""
    if not folder_path or not rel_path:
        return None
    rel = rel_path.replace("\\", "/").lstrip("/")
    parts = rel.split("/")
    if ".." in parts or any(p.startswith(".") for p in parts if p):
        return None
    low = rel.lower()
    if not (low == "readme.md" or low.startswith(ALLOWED_SERVE_PREFIXES)):
        return None
    if not low.endswith(ALLOWED_SERVE_EXTS):
        return None
    base = os.path.realpath(folder_path)
    target = os.path.realpath(os.path.join(base, rel))
    if not (target == base or target.startswith(base + os.sep)):
        return None
    return target if os.path.isfile(target) else None


def _file_url(project_id: str, rel: str) -> str:
    return f"/api/projects/{quote(project_id)}/docs-file?path={quote(rel)}"


def _list_infographics(project_id: str, folder_path: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    seen_rel = set()
    scan_roots = [
        ("docs", False),
        ("diseno", True),
        ("entregables", True),
    ]
    infog_keywords = ("infograf", "arquitectura", "esquema", "diagrama", "mockup", "resumen_visual")

    for sub_root, filter_by_keyword in scan_roots:
        start_dir = os.path.join(folder_path, sub_root)
        if not os.path.isdir(start_dir):
            continue
        for root, dirs, files in os.walk(start_dir):
            dirs[:] = [
                d for d in dirs
                if not d.startswith(".") and d.strip().lower() not in SKIP_DOC_SUBDIRS
            ]
            rel_root = os.path.relpath(root, start_dir)
            depth = 0 if rel_root == "." else (rel_root.count(os.sep) + 1)
            if depth > 3:
                dirs[:] = []
                continue
            for fn in files:
                if not fn.lower().endswith(IMAGE_EXTS):
                    continue
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, folder_path).replace("\\", "/")
                if rel in seen_rel:
                    continue
                low_rel = rel.lower()
                if filter_by_keyword and not any(kw in low_rel for kw in infog_keywords):
                    continue
                seen_rel.add(rel)
                mtime = os.path.getmtime(full)
                is_arch = fn.lower().startswith("arquitectura_proceso")
                is_infog = is_arch or ("infograf" in low_rel) or ("mockup" in low_rel)
                ext_label = os.path.splitext(fn)[1].lstrip(".").upper()
                pretty_name = (
                    f"Arquitectura del Proceso ({ext_label})"
                    if is_arch
                    else fn
                )
                items.append({
                    "name": pretty_name,
                    "filename": fn,
                    "path": rel,
                    "url": f"{_file_url(project_id, rel)}&v={int(mtime)}",
                    "updated_at": _fmt_mtime(full),
                    "is_architecture": is_arch,
                    "_is_infog": is_infog,
                    "_mtime": mtime,
                })
    items.sort(key=lambda i: (not i["is_architecture"], not i["_is_infog"], -i["_mtime"]))
    for i in items:
        i.pop("_mtime", None)
        i.pop("_is_infog", None)
    return items[:30]


def _list_docs(project_id: str, folder_path: str) -> List[Dict[str, Any]]:
    seen = set()
    docs: List[Dict[str, Any]] = []

    def add(rel: str, group: str):
        if rel in seen:
            return
        full = os.path.join(folder_path, rel)
        if not os.path.isfile(full):
            return
        seen.add(rel)
        docs.append({
            "name": os.path.basename(rel),
            "path": rel,
            "group": group,
            "url": _file_url(project_id, rel),
            "updated_at": _fmt_mtime(full),
        })

    for rel in KEY_DOCS:
        add(rel, "Clave")
    for sub, group in (
        ("docs/fases", "Fases"),
        ("validacion", "Validación"),
        ("docs/notebooklm_fuentes", "NotebookLM"),
    ):
        d = os.path.join(folder_path, sub)
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.lower().endswith(DOC_EXTS):
                    add(f"{sub}/{fn}", group)
    d = os.path.join(folder_path, "docs")
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.lower().endswith(DOC_EXTS):
                add(f"docs/{fn}", "Otros")
    return docs[:60]


def _parse_enlaces_resumen(folder_path: str) -> Dict[str, Any]:
    """Extrae entregables públicos y URLs de respaldo desde docs/ENLACES_RESUMEN.json si existe."""
    out: Dict[str, Any] = {"items": [], "onenote_url": None, "notebooklm_url": None, "git_url": None}
    if not folder_path:
        return out
    p = os.path.join(folder_path, "docs", "ENLACES_RESUMEN.json")
    if not os.path.isfile(p):
        return out
    try:
        data = json.loads(_read(p, 30000))
    except Exception:
        return out

    raw_items: List[Dict[str, Any]] = []
    if isinstance(data, list):
        raw_items = [x for x in data if isinstance(x, dict)]
    elif isinstance(data, dict):
        out["onenote_url"] = data.get("onenote_url") or data.get("onenote")
        out["notebooklm_url"] = data.get("notebooklm_url") or data.get("notebooklm")
        out["git_url"] = data.get("git_url") or data.get("github_url")
        for key in ("links", "enlaces", "entregables", "items"):
            if isinstance(data.get(key), list):
                raw_items.extend(x for x in data[key] if isinstance(x, dict))

    for item in raw_items:
        url = (item.get("url_publica") or item.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        name = (item.get("nombre") or item.get("title") or item.get("texto_publico") or "Enlace").strip()
        desc = (item.get("descripcion") or item.get("texto_publico") or "").strip()
        low_u = url.lower()
        if "notebooklm.google.com" in low_u or "notebook.google.com" in low_u:
            out["notebooklm_url"] = out["notebooklm_url"] or url
            continue
        if "onedrive.live.com" in low_u or "onenote.com" in low_u or "1drv.ms" in low_u:
            out["onenote_url"] = out["onenote_url"] or url
            continue
        if "github.com" in low_u and "/blob/" not in low_u:
            out["git_url"] = out["git_url"] or url
            continue
        out["items"].append({"name": name, "description": desc[:140], "url": url})

    out["items"] = out["items"][:12]
    return out


def _parse_frontmatter(text: str) -> Dict[str, str]:
    m = re.match(r"^\ufeff?---\s*\n(.*?)\n---", text, re.DOTALL)
    out: Dict[str, str] = {}
    if not m:
        return out
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip().strip('"').strip("'")
    return out


def list_global_skills(force_refresh: bool = False) -> List[Dict[str, Any]]:
    """Catálogo de skills globales de 0000_Utilidades/01_Skills con caché ligera de 30s."""
    now = time.monotonic()
    if not force_refresh and _SKILLS_CACHE["items"] and (now - _SKILLS_CACHE["ts"]) < 30.0:
        return list(_SKILLS_CACHE["items"])
    skills: List[Dict[str, Any]] = []
    if not os.path.isdir(SKILLS_DIR):
        return skills
    for entry in sorted(os.listdir(SKILLS_DIR)):
        full = os.path.join(SKILLS_DIR, entry)
        if not os.path.isdir(full) or entry.startswith("."):
            continue
        skill_md = os.path.join(full, "SKILL.md")
        meta: Dict[str, str] = {}
        if os.path.isfile(skill_md):
            meta = _parse_frontmatter(_read(skill_md, 4000))
        if not meta.get("description"):
            for cand in ("SKILL.md", "README.md"):
                cpath = os.path.join(full, cand)
                if os.path.isfile(cpath):
                    lines = [
                        ln.strip("#> -*").strip()
                        for ln in _read(cpath, 3500).splitlines()
                        if ln.strip() and not ln.strip().startswith("---")
                    ]
                    if lines:
                        meta["description"] = lines[0]
                        break
        sub_skills = []
        nested = os.path.join(full, "skills")
        if os.path.isdir(nested):
            sub_skills = sorted(d for d in os.listdir(nested) if os.path.isdir(os.path.join(nested, d)))
        skills.append({
            "folder": entry,
            "name": meta.get("name") or entry,
            "description": (meta.get("description") or "")[:400],
            "has_skill_md": os.path.isfile(skill_md) or os.path.isfile(os.path.join(full, "README.md")),
            "sub_skills": sub_skills,
        })
    _SKILLS_CACHE["ts"] = now
    _SKILLS_CACHE["items"] = skills
    return list(skills)


def read_skill_doc(folder: str, sub: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Lee SKILL.md, README.md o fichero raíz de 01_Skills (incluyendo sub-skills anidadas)."""
    if not folder or "/" in folder or "\\" in folder or ".." in folder:
        return None
    if sub and ("/" in sub or "\\" in sub or ".." in sub):
        return None

    base = os.path.realpath(os.path.join(SKILLS_DIR, folder))
    skills_real = os.path.realpath(SKILLS_DIR)
    if not (base == skills_real or base.startswith(skills_real + os.sep)):
        return None

    if os.path.isfile(base) and folder.lower().endswith((".txt", ".md")):
        return {"success": True, "folder": folder, "file": folder, "content": _read(base)}

    target_dir = base
    label_folder = folder
    if sub:
        cand_sub = os.path.realpath(os.path.join(base, "skills", sub))
        if cand_sub.startswith(skills_real + os.sep) and os.path.isdir(cand_sub):
            target_dir = cand_sub
            label_folder = f"{folder}/{sub}"

    for cand in ("SKILL.md", "README.md"):
        p = os.path.join(target_dir, cand)
        if os.path.isfile(p):
            return {"success": True, "folder": label_folder, "file": cand, "content": _read(p)}

    # Si pasaron el nombre de una sub-skill directamente como folder, buscarla en el catálogo
    if not sub:
        for entry in list_global_skills():
            if folder.lower() in [s.lower() for s in entry.get("sub_skills", [])]:
                sub_dir = os.path.join(SKILLS_DIR, entry["folder"], "skills", folder)
                for cand in ("SKILL.md", "README.md"):
                    p = os.path.join(sub_dir, cand)
                    if os.path.isfile(p):
                        return {
                            "success": True,
                            "folder": f"{entry['folder']}/{folder}",
                            "file": cand,
                            "content": _read(p),
                        }
    return None


def _split_skills(raw: str) -> List[str]:
    if not raw:
        return []
    cleaned = re.sub(r"\([^)]*\)", "", raw.replace("`", ""))
    parts = re.split(r"[,;/+]|\s+y\s+", cleaned)
    return [
        p.strip()
        for p in parts
        if p.strip() and p.strip().lower() not in ("ninguna", "n/a", "-", "no aplica")
    ]


def _match_catalog_skill(skill_token: str, catalog: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    low = skill_token.strip().lower()
    if not low:
        return None
    for s in catalog:
        if low in (s["folder"].lower(), s["name"].lower()):
            return s
        if low in [sub.lower() for sub in s.get("sub_skills", [])]:
            return s
    norm = re.sub(r"^\d+_", "", low).replace("-", "_")
    for s in catalog:
        s_norm = re.sub(r"^\d+_", "", s["folder"].lower()).replace("-", "_")
        if norm and (norm in s_norm or s_norm in norm):
            return s
    return None


def _fast_recent_git_commits(project_folder: str, max_count: int = 50) -> List[Dict[str, Any]]:
    """Lista commits recientes en ~25 ms sin --numstat para no penalizar repos grandes en OneDrive."""
    if not project_folder or not os.path.isdir(os.path.join(project_folder, ".git")):
        return []
    try:
        res = subprocess.run(
            [
                "git",
                "log",
                f"-n{max(1, min(int(max_count), 100))}",
                "--date=iso-strict",
                "--format=%H%x1f%h%x1f%aI%x1f%an%x1f%s",
            ],
            cwd=project_folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=3,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode != 0 or not res.stdout:
            return []
        commits: List[Dict[str, Any]] = []
        for ln in res.stdout.splitlines():
            parts = ln.split("\x1f")
            if len(parts) >= 5:
                commits.append({
                    "hash": parts[0].strip(),
                    "short_hash": parts[1].strip(),
                    "date": parts[2].strip(),
                    "author": parts[3].strip(),
                    "subject": parts[4].strip(),
                    "files": [],
                    "files_changed": 0,
                    "insertions": 0,
                    "deletions": 0,
                })
        return commits
    except Exception:
        return []


def _build_recent_changes(proj: Dict[str, Any], cur: Any, git_url: Optional[str], onenote_url: Optional[str], limit: int = 8) -> List[Dict[str, Any]]:
    """Obtiene los últimos cambios cerrados del proyecto con resumen de solución y confirmación."""
    try:
        from app.services.change_tracker import (
            match_task_to_commit,
            build_change_links,
            build_change_outcome,
        )
    except Exception:
        return []

    project_id = proj.get("id")
    folder_path = proj.get("folder_path") or ""
    commits = _fast_recent_git_commits(folder_path, max_count=50) if folder_path else []
    rows = cur.execute(
        """SELECT * FROM tasks WHERE project_id = ? AND status = 'completed'
           ORDER BY COALESCE(completed_at, created_at) DESC, id DESC LIMIT ?""",
        (project_id, limit),
    ).fetchall()
    if not rows:
        return []

    task_ids = [r["id"] for r in rows]
    placeholders = ",".join("?" for _ in task_ids)
    all_comments = cur.execute(
        f"SELECT * FROM comments WHERE task_id IN ({placeholders}) ORDER BY id ASC",
        tuple(task_ids),
    ).fetchall()
    comments_by_task: Dict[int, List[Dict[str, Any]]] = {}
    for c in all_comments:
        comments_by_task.setdefault(c["task_id"], []).append(dict(c))

    out: List[Dict[str, Any]] = []
    for r in rows:
        t = dict(r)
        comments = comments_by_task.get(t["id"], [])
        matched = match_task_to_commit(t, commits)
        chash = (matched.get("hash") if matched else (t.get("commit_hash") or "")) or ""
        links = build_change_links(git_url, onenote_url, chash)
        outcome = build_change_outcome(t, matched_commit=matched, comments=comments)
        out.append({
            "id": t["id"],
            "title": t["title"],
            "validation": t.get("validation") or t.get("milestone_description") or "",
            "solution_summary": (outcome.get("solution_summary") or "")[:360],
            "expected_behavior": (outcome.get("expected_behavior") or "")[:300],
            "user_confirmed": bool(t.get("user_confirmed")),
            "completed_at": t.get("completed_at") or "",
            "commit_hash": chash or None,
            "commit_short": (matched.get("short_hash") if matched else (chash[:7] if chash else None)),
            "commit_url": (t.get("commit_url") or "").strip() or links.get("commit_url"),
        })
    return out


def update_project_general_info(project_id: str, payload: Dict[str, Any], conn: Any) -> Dict[str, Any]:
    """Actualiza desde JARVIS Móvil los metadatos y enlaces generales de un proyecto."""
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not row:
        return {"success": False, "detail": f"Proyecto '{project_id}' no encontrado"}

    proj_cols = {r[1] for r in cur.execute("PRAGMA table_info(projects)").fetchall()}
    allowed_fields = ("description", "category", "onenote_url", "notebooklm_url", "url", "status_note")
    updates: Dict[str, Any] = {}
    data = payload or {}
    if "service_url" in data and "url" not in data:
        data = {**data, "url": data["service_url"]}

    for field in allowed_fields:
        if field in data and data[field] is not None and field in proj_cols:
            val = str(data[field]).strip()
            if field in ("onenote_url", "notebooklm_url", "url") and val and not val.startswith(("http://", "https://")):
                return {"success": False, "detail": f"El campo '{field}' debe ser una URL http(s) válida o quedar vacío"}
            updates[field] = val

    if updates:
        set_sql = ", ".join(f"{k} = ?" for k in updates)
        cur.execute(f"UPDATE projects SET {set_sql} WHERE id = ?", (*updates.values(), project_id))
        conn.commit()

    updated = dict(cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone())
    return {
        "success": True,
        "project_id": project_id,
        "updated_fields": list(updates.keys()),
        "project": {
            "id": updated.get("id"),
            "name": updated.get("name"),
            "description": updated.get("description") or "",
            "category": updated.get("category") or "",
            "onenote_url": updated.get("onenote_url") or "",
            "notebooklm_url": updated.get("notebooklm_url") or "",
            "url": updated.get("url") or "",
            "status_note": updated.get("status_note") or "",
        },
    }


def generate_project_validation_report(project_id: str, conn: Any) -> Dict[str, Any]:
    """Regenera validacion/00_GUIA_REVISION_GENERAL_TAREA.md y validacion/ESTADO_VALIDACION.txt
    sin abrir explorer.exe ni ventanas en el escritorio (100% apto para JARVIS Móvil)."""
    from app.services.service_hub import _extract_git_remote_url, check_port_open

    cur = conn.cursor()
    row = cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not row:
        return {"success": False, "detail": f"Proyecto '{project_id}' no encontrado"}
    proj = dict(row)
    folder_path = proj.get("folder_path") or ""
    project_name = proj.get("name") or project_id
    if not folder_path or not os.path.isdir(folder_path):
        return {"success": False, "detail": "Carpeta del proyecto no disponible"}

    tasks = [
        dict(r)
        for r in cur.execute(
            "SELECT * FROM tasks WHERE project_id = ? ORDER BY order_index ASC, id ASC",
            (project_id,),
        ).fetchall()
    ]
    tg_row = cur.execute("SELECT value FROM settings WHERE key = 'telegram_bot_token'").fetchone()
    has_tg = bool(tg_row and tg_row["value"])

    val_dir = os.path.join(folder_path, "validacion")
    os.makedirs(val_dir, exist_ok=True)
    guide_file = os.path.join(val_dir, "00_GUIA_REVISION_GENERAL_TAREA.md")
    report_file = os.path.join(val_dir, "ESTADO_VALIDACION.txt")

    guide_text = (
        f"# Protocolo de Revisión General al Acabar una Tarea — {project_name}\n\n"
        f"Este checklist define la revisión técnica obligatoria que debe ejecutarse al concluir cualquier tarea:\n\n"
        f"### 📋 Checklist de los 6 Pasos Obligatorios:\n\n"
        f"1. **📁 Documentación en /docs actualizada:** `REGISTRO_HITOS.md` y `PROCESO_PROYECTO.md` al día.\n"
        f"2. **📓 OneNote / Bitácora actualizada:** `01. Resumen del Proyecto` y `02. Listado de Actividades` sincronizados.\n"
        f"3. **📘 NotebookLM y Arquitectura del Proceso revisados:** `ARQUITECTURA_PROCESO.md` e infografía actualizados.\n"
        f"4. **🐙 Git actualizado y subido a GitHub:** commit limpio y push a `origin main`.\n"
        f"5. **🧠 Skills y forma de trabajo respetadas:** directrices de `0000_Utilidades/01_Skills` aplicadas.\n"
        f"6. **📱 Check y notificación Telegram:** resumen ejecutivo enviado al canal de Telegram.\n"
    )
    with open(guide_file, "w", encoding="utf-8") as f:
        f.write(guide_text)

    port = proj.get("port")
    port_status = "No aplica (Sin puerto local)"
    if port:
        is_open = check_port_open("127.0.0.1", int(port), timeout=0.2)
        port_status = f"Puerto :{port} -> {'ACTIVO (Escuchando)' if is_open else 'INACTIVO'}"

    docs_dir = os.path.join(folder_path, "docs")
    has_docs = os.path.isdir(docs_dir)
    has_hitos = os.path.isfile(os.path.join(docs_dir, "REGISTRO_HITOS.md"))
    has_proceso = os.path.isfile(os.path.join(docs_dir, "PROCESO_PROYECTO.md"))
    has_arch = os.path.isfile(os.path.join(docs_dir, "ARQUITECTURA_PROCESO.md"))
    has_git = os.path.isdir(os.path.join(folder_path, ".git"))
    git_remote = _extract_git_remote_url(folder_path) if has_git else "N/A"
    git_clean = "N/A"
    if has_git:
        try:
            res_git = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=folder_path,
                capture_output=True,
                text=True,
                timeout=3,
                creationflags=CREATE_NO_WINDOW,
            )
            git_clean = "Limpio (Sin cambios pendientes)" if not res_git.stdout.strip() else "Hay cambios sin commit"
        except Exception:
            git_clean = "No verificado"

    in_prog = [t for t in tasks if t.get("status") == "in_progress"]
    pending = [t for t in tasks if t.get("status") == "pending"]
    completed = [t for t in tasks if t.get("status") == "completed"]

    lines = [
        "====================================================================",
        f"  INFORME DE VALIDACIÓN TÉCNICA Y PROTOCOLO — {project_name.upper()}",
        f"  Fecha: {time.strftime('%d/%m/%Y %H:%M:%S')}",
        "====================================================================",
        "",
        "📌 ESTADO EN VIVO DE LOS 6 PUNTOS DEL PROTOCOLO DE CIERRE:",
        "--------------------------------------------------------------------",
        f"1. 📁 Documentación (/docs)  : {'✅ Presente' if has_docs else '⚠️ Falta'} | Hitos: {'✅' if has_hitos else '⚠️'} | Proceso: {'✅' if has_proceso else '⚠️'}",
        f"2. 📓 OneNote / Bitácora      : {'✅ Enlazado' if proj.get('onenote_url') else '⚠️ Sin enlazar'}",
        f"3. 📘 NotebookLM / Arquit.   : {'✅ Enlazado' if proj.get('notebooklm_url') else '⚠️ Sin enlazar'} | Arquit.: {'✅' if has_arch else '⚠️'}",
        f"4. 🐙 Git & GitHub           : {'✅ Activo' if has_git else '⚠️ Sin .git'} | {git_clean} ({git_remote})",
        f"5. 🧠 Skills y Metodología   : {'✅ Conforme' if (has_docs and has_proceso) else '⚠️ Revisar PROCESO_PROYECTO.md'}",
        f"6. 📱 Notificación Telegram  : {'✅ Configurada' if has_tg else '⚠️ Token pendiente'}",
        f"🌐 Servidor / Puerto Local  : {port_status}",
        "",
        "--------------------------------------------------------------------",
        f"Total: {len(tasks)} tareas | ⏳ En Progreso: {len(in_prog)} | ⬜ Pendientes: {len(pending)} | ✅ Completadas: {len(completed)}",
        "",
    ]
    for t in in_prog + pending[:15]:
        val_txt = t.get("validation") or t.get("milestone_description") or "Validación manual"
        lines.append(f"  • [#{t['id']} {t.get('status')}] {t.get('title')}")
        lines.append(f"    🧪 Cómo se valida: {val_txt}")

    report_content = "\n".join(lines)
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report_content)

    return {
        "success": True,
        "project_id": project_id,
        "message": "Informe ESTADO_VALIDACION.txt actualizado",
        "report_url": _file_url(project_id, "validacion/ESTADO_VALIDACION.txt"),
        "guide_url": _file_url(project_id, "validacion/00_GUIA_REVISION_GENERAL_TAREA.md"),
        "content": report_content,
    }


def _find_startable_service_id(project_id: str, port: Optional[Any], folder_path: str) -> Optional[str]:
    """Localiza el service_id arrancable desde Service Hub (excluyendo siempre :8002 / robot_organizador)."""
    if project_id == "gestion_proyectos" or (port and int(port) == 8002):
        return None
    try:
        from app.services.service_hub import SERVICES_CONFIG
        norm_fp = os.path.normcase(os.path.normpath(folder_path)) if folder_path else ""
        for svc in SERVICES_CONFIG:
            sid = svc.get("id")
            if sid == "robot_organizador" or not svc.get("start_cmd"):
                continue
            if port and svc.get("port") and int(svc["port"]) == int(port):
                return sid
            svc_cwd = os.path.normcase(os.path.normpath(svc.get("cwd") or ""))
            if norm_fp and svc_cwd and (svc_cwd == norm_fp or svc_cwd.startswith(norm_fp + os.sep)):
                return sid
    except Exception:
        pass
    return None


def build_project_overview(project_id: str, conn: Any) -> Dict[str, Any]:
    from app.services import project_status as ps
    from app.services.service_hub import _extract_git_remote_url, check_port_open

    cur = conn.cursor()
    row = cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not row:
        return {"success": False, "detail": f"Proyecto '{project_id}' no encontrado"}
    proj = dict(row)
    folder_path = proj.get("folder_path") or ""

    # --- Accesos y enlaces resumen ---
    try:
        git_url = _extract_git_remote_url(folder_path)
    except Exception:
        git_url = None
    enlaces_extra = _parse_enlaces_resumen(folder_path)
    port = proj.get("port")
    service_online = False
    if port:
        try:
            service_online = check_port_open("127.0.0.1", int(port), timeout=0.15)
        except Exception:
            service_online = False

    onenote_url = proj.get("onenote_url") or enlaces_extra.get("onenote_url")
    notebooklm_url = proj.get("notebooklm_url") or enlaces_extra.get("notebooklm_url")
    service_id = _find_startable_service_id(project_id, port, folder_path)
    links = {
        "onenote_url": onenote_url,
        "notebooklm_url": notebooklm_url,
        "notebooklm_synced_at": proj.get("notebooklm_synced_at"),
        "git_url": git_url or enlaces_extra.get("git_url"),
        "service_url": proj.get("url"),
        "port": port,
        "service_online": service_online,
        "service_id": service_id,
        "summary_links": enlaces_extra.get("items", []),
    }

    # --- Infografías ---
    infographics = _list_infographics(project_id, folder_path) if folder_path else []
    arch_md_path = os.path.join(folder_path, "docs", "ARQUITECTURA_PROCESO.md")
    arch_md = _read(arch_md_path) if folder_path else ""
    mm = re.search(r"```mermaid\s*\n(.*?)\n```", arch_md, re.DOTALL)

    # --- Skills ---
    proceso_text = _read(os.path.join(folder_path, "docs", "PROCESO_PROYECTO.md")) if folder_path else ""
    steps = ps._extract_detailed_process_steps(proceso_text) if proceso_text else []
    used: Dict[str, List[str]] = {}
    for st in steps:
        for sk in _split_skills(st.get("skills", "")):
            used.setdefault(sk, []).append(f"Paso {st.get('step_num')}: {st.get('title')}")
    catalog = list_global_skills()
    skills_used = []
    for k, v in sorted(used.items(), key=lambda kv: -len(kv[1])):
        matched = _match_catalog_skill(k, catalog)
        skills_used.append({
            "skill": k,
            "folder": matched["folder"] if matched else k,
            "description": matched["description"] if matched else "",
            "steps": v,
            "in_catalog": bool(matched),
        })

    # --- Validación ---
    protocols = [dict(r) for r in cur.execute(
        "SELECT id, item_key, title, description, is_enabled, order_index FROM project_protocols "
        "WHERE project_id = ? ORDER BY order_index ASC, id ASC", (project_id,)
    ).fetchall()]
    task_cols = {r[1] for r in cur.execute("PRAGMA table_info(tasks)").fetchall()}
    val_col = "validation" if "validation" in task_cols else "milestone_description"
    target_col = "milestone_target" if "milestone_target" in task_cols else "''"
    sel_model_col = "selected_model" if "selected_model" in task_cols else "''"
    active = [dict(r) for r in cur.execute(
        f"SELECT id, title, status, priority, progress_pct, {val_col} AS validation, "
        f"milestone_type, {target_col} AS milestone_target, {sel_model_col} AS selected_model "
        "FROM tasks WHERE project_id = ? AND status IN ('pending','in_progress') "
        "ORDER BY CASE status WHEN 'in_progress' THEN 0 ELSE 1 END, order_index ASC, id ASC LIMIT 25",
        (project_id,),
    ).fetchall()] if "progress_pct" in task_cols else []
    counts = cur.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS completed, "
        "SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending, "
        "SUM(CASE WHEN status='in_progress' THEN 1 ELSE 0 END) AS in_progress "
        "FROM tasks WHERE project_id = ?", (project_id,)
    ).fetchone()

    test_files: List[Dict[str, Any]] = []
    for sub in ("tests", "validacion"):
        t_dir = os.path.join(folder_path, sub) if folder_path else ""
        if t_dir and os.path.isdir(t_dir):
            for fn in sorted(os.listdir(t_dir)):
                if fn.startswith("test") and fn.endswith(".py"):
                    n = len(re.findall(
                        r"^\s*(?:async\s+)?def\s+test_",
                        _read(os.path.join(t_dir, fn)),
                        re.MULTILINE,
                    ))
                    test_files.append({"file": f"{sub}/{fn}", "cases": n})

    val_guides: List[Dict[str, Any]] = []
    val_dir = os.path.join(folder_path, "validacion") if folder_path else ""
    if val_dir and os.path.isdir(val_dir):
        for fn in sorted(os.listdir(val_dir)):
            if fn.lower().endswith(DOC_EXTS):
                rel = f"validacion/{fn}"
                val_guides.append({
                    "name": fn,
                    "path": rel,
                    "url": _file_url(project_id, rel),
                    "updated_at": _fmt_mtime(os.path.join(val_dir, fn)),
                })

    ecosystem_checks = {
        "README.md": os.path.isfile(os.path.join(folder_path, "README.md")) if folder_path else False,
        "PROCESO_PROYECTO.md": bool(proceso_text),
        "ARQUITECTURA_PROCESO.md": bool(arch_md),
        "ESTADO_ACTUAL.md": os.path.isfile(os.path.join(folder_path, "docs", "ESTADO_ACTUAL.md")) if folder_path else False,
        "REGISTRO_HITOS.md": os.path.isfile(os.path.join(folder_path, "docs", "REGISTRO_HITOS.md")) if folder_path else False,
        "Infografía": bool(infographics),
        "GitHub": bool(links["git_url"]),
        "OneNote": bool(links["onenote_url"]),
        "NotebookLM": bool(links["notebooklm_url"]),
    }

    total_n = counts["total"] or 0
    comp_n = counts["completed"] or 0
    pct = int((comp_n / total_n) * 100) if total_n > 0 else 0

    return {
        "success": True,
        "project_id": project_id,
        "project_name": proj.get("name"),
        "folder_name": proj.get("folder_name"),
        "icon": proj.get("icon"),
        "category": proj.get("category"),
        "description": proj.get("description"),
        "status_note": proj.get("status_note") or "",
        "generated_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "links": links,
        "infographics": infographics,
        "architecture": {
            "updated_at": _fmt_mtime(arch_md_path) if arch_md else "",
            "mermaid": mm.group(1).strip() if mm else "",
            "doc_url": _file_url(project_id, "docs/ARQUITECTURA_PROCESO.md") if arch_md else None,
        },
        "process_steps": steps,
        "skills": {
            "used": skills_used,
            "catalog": catalog,
        },
        "validation": {
            "protocols": protocols,
            "active_tasks": active,
            "tests": {
                "files": test_files,
                "file_count": len(test_files),
                "case_count": sum(t["cases"] for t in test_files),
            },
            "guides": val_guides,
            "ecosystem_checks": ecosystem_checks,
            "metrics": {
                "total": total_n,
                "completed": comp_n,
                "pending": counts["pending"] or 0,
                "in_progress": counts["in_progress"] or 0,
                "completion_pct": pct,
            },
        },
        "recent_changes": _build_recent_changes(proj, cur, links["git_url"], onenote_url, limit=8),
        "docs": _list_docs(project_id, folder_path) if folder_path else [],
    }
