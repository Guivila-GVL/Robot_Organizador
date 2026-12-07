"""
Servicio «Analizar con IA» (estilo propuesta Antigravity).

A partir del texto libre del usuario genera una propuesta técnica completa y editable con:
  1. Propuesta y Estrategia Técnica.
  2. Plan de Pasos Secuenciales (con ficheros/módulos implicados del proyecto).
  3. Skills Globales Aplicables (lectura dinámica de 0000_Utilidades/01_Skills).
  4. Protocolo Obligatorio de Actualización y Cierre del ecosistema.
"""
import os
import re
from typing import Any, Dict, List, Optional

WORKSPACE_ROOT = r"D:\OneDrive\04_Desarrollo_proyectos"
SKILLS_DIR = os.path.join(WORKSPACE_ROOT, "0000_Utilidades", "01_Skills")
SKILLS_INDEX_FILE = "00_INDICE_SKILLS_Y_PATRONES.txt"

_SKIP_DIRS = {".git", "venv", ".venv", "env", "node_modules", "__pycache__", ".pytest_cache",
              "uploads", "data", "logs", "dist", "build", ".idea", ".vscode", "notebooklm_fuentes"}
_CODE_EXTS = {".py", ".js", ".ts", ".tsx", ".html", ".css", ".md", ".json", ".ps1", ".bat", ".sql"}

# Palabras clave -> skill (por prefijo de nombre de carpeta) para puntuar relevancia
SKILL_KEYWORDS: Dict[str, List[str]] = {
    "02_n8n_Antigravity": ["n8n", "workflow", "webhook", "automatiz", "flujo de trabajo", "nodo"],
    "n8n_developer": ["n8n", "nodo code", "workflow"],
    "02_OneNote_Management": ["onenote", "bitácora", "bitacora", "cambios introducidos", "notas y mejoras", "listado de actividades", "resumen del proyecto", "graph"],
    "03_Gestion_Proyecto": ["tarea", "protocolo", "hito", "cierre", "docs", "proceso_proyecto", "registro_hitos", "telegram"],
    "04_NotebookLM_Antigravity": ["notebooklm", "cuaderno", "arquitectura", "infograf", "audio", "research"],
    "05_Alta_Nuevo_Proyecto": ["nuevo proyecto", "alta de proyecto", "alta proyecto", "crear proyecto", "inicializar proyecto", "nomenclatura"],
    "06_Alineacion_GitHub_OneNote": ["github", "onenote", "readme", "alineaci", "fases", "documentaci", "enlaces_resumen"],
    "02_MPCs": ["mcp", "servidor mcp", "model context"],
}

# Skills que siempre aplican por el protocolo universal del ecosistema
CORE_SKILLS = ["03_Gestion_Proyecto"]

# Áreas funcionales -> (palabras clave, patrones de ficheros)
AREA_RULES: List[Dict[str, Any]] = [
    {"area": "Aplicación móvil PWA (/mobile)", "keys": ["móvil", "movil", "mobile", "pwa", "dictar", "dictado", "micrófono", "microfono"],
     "files": ["app/templates/mobile.html", "app/static/js/mobile.js", "app/static/css/mobile.css", "app/static/sw-mobile.js"]},
    {"area": "Frontend / UI web", "keys": ["ui", "interfaz", "frontend", "botón", "boton", "modal", "pantalla", "web", "ficha", "render", "vista", "css", "html"],
     "files": ["app/static/js/app.js", "app/templates/index.html", "app/static/css/style.css"]},
    {"area": "API / Backend FastAPI", "keys": ["api", "endpoint", "backend", "servidor", "fastapi", "post ", "get ", "smart-create"],
     "files": ["app/main.py"]},
    {"area": "Notificaciones Telegram", "keys": ["telegram", "notificaci", "aviso", "mensaje"],
     "files": ["app/services/telegram_service.py"]},
    {"area": "Cola Global / Ejecución", "keys": ["cola", "queue", "runner", "agy", "ejecuci"],
     "files": ["app/services/queue_runner.py", "app/services/execution_queue.py"]},
    {"area": "Protocolo de cierre", "keys": ["cierre", "protocolo", "hito", "resumen final", "check"],
     "files": ["app/services/milestone_checker.py", "app/services/task_protocol.py"]},
    {"area": "Base de datos", "keys": ["base de datos", "db", "sqlite", "tabla", "columna", "persist"],
     "files": ["app/database.py"]},
    {"area": "Análisis inteligente de tareas", "keys": ["analizar", "ia", "propuesta", "desglos", "título", "titulo"],
     "files": ["app/services/project_scanner.py", "app/services/ai_proposal.py"]},
    {"area": "Documentación", "keys": ["document", "docs", "readme", "proceso_proyecto", "arquitectura"],
     "files": ["docs/PROCESO_PROYECTO.md", "docs/ARQUITECTURA_PROCESO.md", "README.md"]},
]


# ---------------------------------------------------------------------------
# 1. Catálogo dinámico de skills
# ---------------------------------------------------------------------------
def load_skills_catalog(skills_dir: Optional[str] = None) -> List[Dict[str, str]]:
    """
    Lee dinámicamente el catálogo de skills globales: entradas '* NN_Nombre:' del índice
    `00_INDICE_SKILLS_Y_PATRONES.txt` (con su propósito) más las carpetas de skills existentes
    que no aparezcan en el índice (leyendo la descripción de su SKILL.md si existe).
    """
    base = skills_dir or SKILLS_DIR
    catalog: Dict[str, Dict[str, str]] = {}
    index_path = os.path.join(base, SKILLS_INDEX_FILE)

    if os.path.exists(index_path):
        try:
            with open(index_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.read().splitlines()
            in_skills_section = False
            current: Optional[str] = None
            for raw in lines:
                line = raw.strip()
                if re.match(r"^1\.\s", line):
                    in_skills_section = True
                    continue
                if in_skills_section and re.match(r"^2\.\s", line):
                    break
                if not in_skills_section:
                    continue
                m = re.match(r"^\*\s+([0-9A-Za-z_\-]+)(?:\s*/\s*([^:]+))?:\s*$", line)
                if m:
                    current = m.group(1).strip()
                    catalog[current] = {
                        "name": current,
                        "alias": (m.group(2) or "").strip(),
                        "purpose": "",
                        "path": os.path.join(base, current),
                        "source": "indice",
                    }
                    continue
                if current and line.startswith("- Propósito:"):
                    catalog[current]["purpose"] = line.split(":", 1)[1].strip()
        except Exception:
            pass

    if os.path.isdir(base):
        for entry in sorted(os.listdir(base)):
            full = os.path.join(base, entry)
            if not os.path.isdir(full) or entry.startswith("."):
                continue
            if entry not in catalog:
                catalog[entry] = {"name": entry, "alias": "", "purpose": "", "path": full, "source": "carpeta"}
            if not catalog[entry]["purpose"]:
                skill_md = os.path.join(full, "SKILL.md")
                if os.path.exists(skill_md):
                    try:
                        with open(skill_md, "r", encoding="utf-8", errors="ignore") as f:
                            head = f.read(3000)
                        dm = re.search(r"^description:\s*(.+)$", head, re.MULTILINE)
                        if dm:
                            catalog[entry]["purpose"] = dm.group(1).strip().strip('"')
                    except Exception:
                        pass

    return list(catalog.values())


def recommend_skills(prompt: str, catalog: Optional[List[Dict[str, str]]] = None, max_items: int = 6) -> List[Dict[str, Any]]:
    """Puntúa cada skill del catálogo según el texto de la petición y devuelve las relevantes con su motivo."""
    lower = (prompt or "").lower()
    catalog = catalog if catalog is not None else load_skills_catalog()
    scored: List[Dict[str, Any]] = []
    for skill in catalog:
        name = skill["name"]
        keys = SKILL_KEYWORDS.get(name)
        if keys is None:
            # Skill desconocida: usar los tokens del propio nombre/alias como palabras clave
            tokens = re.split(r"[_\-\s/]+", f"{name} {skill.get('alias', '')}".lower())
            keys = [t for t in tokens if len(t) >= 4 and not t.isdigit()]
        hits = [k for k in keys if k in lower]
        score = len(hits)
        is_core = name in CORE_SKILLS
        if score == 0 and not is_core:
            continue
        reason = (f"Coincidencias en la petición: {', '.join(hits[:4])}" if hits
                  else "Protocolo universal de ejecución de actividades (hitos 20/50/80/100 y cierre)")
        scored.append({
            "name": name,
            "alias": skill.get("alias", ""),
            "purpose": skill.get("purpose", ""),
            "path": skill.get("path", ""),
            "score": score + (0.5 if is_core else 0),
            "reason": reason,
        })
    scored.sort(key=lambda s: (-s["score"], s["name"]))
    return scored[:max_items]


# ---------------------------------------------------------------------------
# 2. Ficheros del proyecto implicados
# ---------------------------------------------------------------------------
def _list_project_files(project_folder: str, limit: int = 1500) -> List[str]:
    rel_files: List[str] = []
    if not project_folder or not os.path.isdir(project_folder):
        return rel_files
    for root, dirs, files in os.walk(project_folder):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
        for fn in files:
            if os.path.splitext(fn)[1].lower() in _CODE_EXTS:
                rel = os.path.relpath(os.path.join(root, fn), project_folder).replace("\\", "/")
                rel_files.append(rel)
                if len(rel_files) >= limit:
                    return rel_files
    return rel_files


def detect_project_files(prompt: str, project_folder: Optional[str]) -> Dict[str, Any]:
    """Detecta ficheros mencionados explícitamente y áreas funcionales implicadas en la petición."""
    lower = (prompt or "").lower()
    existing = _list_project_files(project_folder) if project_folder else []
    existing_set = set(existing)
    by_basename: Dict[str, List[str]] = {}
    for rel in existing:
        by_basename.setdefault(os.path.basename(rel).lower(), []).append(rel)

    mentioned: List[str] = []
    for token in re.findall(r"[\w\-/\\\.]+\.(?:py|js|ts|html|css|md|json|ps1|bat|sql)", prompt or "", re.IGNORECASE):
        norm = token.replace("\\", "/").strip("`'\"./")
        if norm in existing_set:
            cand = [norm]
        else:
            cand = by_basename.get(os.path.basename(norm).lower(), [])
            if not cand and not existing:
                cand = [norm]
        for c in cand:
            if c not in mentioned:
                mentioned.append(c)

    areas: List[Dict[str, Any]] = []
    for rule in AREA_RULES:
        hits = [k for k in rule["keys"] if re.search(r"(?<![a-záéíóúñ])" + re.escape(k.strip()), lower)]
        if hits:
            files = [f for f in rule["files"] if (not existing) or f in existing_set]
            areas.append({"area": rule["area"], "files": files, "hits": hits})

    all_files: List[str] = list(mentioned)
    for a in areas:
        for f in a["files"]:
            if f not in all_files:
                all_files.append(f)
    return {"mentioned": mentioned, "areas": areas, "files": all_files[:14]}


# ---------------------------------------------------------------------------
# 3. Protocolo de cierre
# ---------------------------------------------------------------------------
def build_closure_protocol() -> List[Dict[str, str]]:
    return [
        {"key": "docs", "title": "Actualizar documentación del proyecto",
         "detail": "Actualizar `docs/PROCESO_PROYECTO.md` (pasos/skills afectados) y registrar el hito en `docs/REGISTRO_HITOS.md`."},
        {"key": "onenote", "title": "Sincronizar OneNote",
         "detail": "`01. Resumen del Proyecto`, `02. Cambios Introducidos`, `03. Notas y Mejoras Propuestas` y páginas adicionales numeradas como Notas (`04. Nota 01 — ...`) con estándar `1080 px`; verificar alineación con la Skill 06 (`verificar_alineacion_github_onenote.py`)."},
        {"key": "architecture", "title": "Revisar arquitectura y NotebookLM",
         "detail": "Revisar `docs/ARQUITECTURA_PROCESO.md` y sincronizar el cuaderno `[Proyecto] <Nombre>` de NotebookLM."},
        {"key": "tests_git", "title": "Tests + Git Snapshot & Push",
         "detail": "Ejecutar tests unitarios / validación real y hacer `git commit` + `git push origin main`."},
        {"key": "telegram", "title": "Notificación final a Telegram",
         "detail": "Cerrar con `POST /api/tasks/{id}/check` para enviar el resumen detallado de lo implementado (archivos, commit, validación y checklist)."},
    ]


# ---------------------------------------------------------------------------
# 4. Propuesta completa
# ---------------------------------------------------------------------------
def _split_actions(prompt: str) -> List[str]:
    """Mantiene siempre propuesta unificada en un solo flujo directo sin desglosar en múltiples subtareas."""
    return []


def _fmt_files(files: List[str], limit: int = 4) -> str:
    if not files:
        return ""
    shown = ", ".join(f"`{f}`" for f in files[:limit])
    extra = f" (+{len(files) - limit})" if len(files) > limit else ""
    return f" — Ficheros: {shown}{extra}"


def build_task_proposal(prompt: str, project_folder: Optional[str] = None, title: Optional[str] = None,
                        skills_dir: Optional[str] = None) -> Dict[str, Any]:
    """Genera la propuesta estructurada (dict + markdown editable) para una petición en texto libre."""
    clean = (prompt or "").strip()
    if not clean:
        return {}
    if not title:
        try:
            from app.services.project_scanner import synthesize_smart_title
            title = synthesize_smart_title(clean)
        except Exception:
            title = clean[:80]

    detected = detect_project_files(clean, project_folder)
    areas = detected["areas"]
    catalog = load_skills_catalog(skills_dir)
    skills = recommend_skills(clean, catalog)
    protocol = build_closure_protocol()

    # --- Estrategia técnica ---
    area_names = [a["area"] for a in areas] or ["Lógica de negocio del proyecto"]
    strategy_lines = [
        f"Objetivo: **{title}**.",
        f"Se abordará de forma incremental sobre las áreas: {', '.join(area_names)}.",
    ]
    if detected["mentioned"]:
        strategy_lines.append("Se parte de los ficheros indicados explícitamente: " + ", ".join(f"`{f}`" for f in detected["mentioned"][:6]) + ".")
    strategy_lines.append(
        "Decisiones clave: mantener compatibilidad con los endpoints y datos existentes, aislar la nueva lógica en "
        "funciones/servicios testeables, no detener el servidor FastAPI `:8002` y cubrir el cambio con tests unitarios en `tests/`."
    )
    if any(a["area"].startswith("Frontend") for a in areas):
        strategy_lines.append("La interfaz se actualizará sin romper el flujo actual (cambios aditivos en `app.js` / `index.html`).")
    strategy = " ".join(strategy_lines)

    # --- Priorizar motor gratuito/externo (OpenRouter :free / Groq / DeepSeek) con fallback a Gemini/local ---
    proposal_engine = "gemini/local"
    try:
        from app.services.external_llm import call_external_chat_completion
        ext_prompt = (
            f"Analiza brevemente esta tarea del proyecto y propón una estrategia técnica concisa (máx 4 frases) "
            f"sin inventar rutas inexistentes.\nTítulo: {title}\nPetición: {clean[:1200]}\n"
            f"Ficheros detectados: {', '.join(detected['files'][:8]) or 'por determinar'}"
        )
        ext_res = call_external_chat_completion(
            messages=[
                {"role": "system", "content": "Eres un arquitecto de software conciso. Responde en español en un párrafo breve."},
                {"role": "user", "content": ext_prompt},
            ],
            temperature=0.2,
            max_tokens=350,
            timeout=15,
        )
        if ext_res.get("success") and (ext_res.get("content") or "").strip():
            strategy = f"{ext_res['content'].strip()}\n\n{strategy}"
            proposal_engine = ext_res.get("engine_label") or ext_res.get("provider") or "external"
    except Exception:
        proposal_engine = "gemini/local"

    # --- Pasos secuenciales ---
    steps: List[Dict[str, Any]] = []
    analysis_files = detected["files"][:6]
    steps.append({"title": "Análisis del código existente y diseño de la solución (Hito 1 · 20%)", "files": analysis_files})
    actions = _split_actions(clean)
    if actions:
        for act in actions:
            act_files = detect_project_files(act, project_folder)["files"] or analysis_files[:3]
            steps.append({"title": f"Implementar: {act}", "files": act_files[:5]})
    elif areas:
        for a in areas:
            steps.append({"title": f"Implementar cambios en {a['area']}", "files": a["files"]})
    else:
        steps.append({"title": f"Implementar: {title}", "files": analysis_files})
    steps[1]["title"] += " (Hito 2 · 50%)"
    import unicodedata
    ascii_title = unicodedata.normalize("NFKD", title or "tarea").encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_title.lower()).strip("_")[:40].strip("_") or "tarea"
    steps.append({"title": "Añadir/actualizar tests unitarios y ejecutar validación real (Hito 3 · 80%)", "files": [f"tests/test_{slug}.py"]})
    steps.append({"title": "Actualizar documentación y ejecutar protocolo de cierre (Hito 4 · 100%)",
                  "files": ["docs/PROCESO_PROYECTO.md", "docs/REGISTRO_HITOS.md"]})
    for i, st in enumerate(steps, 1):
        st["number"] = i

    # --- Recomendación inteligente de motor IA (sin desaprovechar motores potentes) ---
    model_rec: Dict[str, Any] = {}
    try:
        from app.services.model_selector import recommend_model_for_task
        model_rec = recommend_model_for_task(
            title=title or "",
            description=clean,
            project_folder=project_folder,
            prefer_available=True,
        )
    except Exception:
        model_rec = {}

    # --- Markdown editable ---
    md: List[str] = [f"# 🧠 Propuesta IA — {title}", ""]
    if model_rec.get("proposed_model"):
        md += [
            f"> 🤖 **Motor IA Propuesto:** `{model_rec['proposed_model']}` — _{model_rec.get('reason', '')}_",
            "",
        ]
    md += ["## 1. Propuesta y Estrategia Técnica", strategy, "",
           "## 2. Plan de Pasos Secuenciales"]
    for st in steps:
        md.append(f"{st['number']}. {st['title']}{_fmt_files(st['files'])}")
    md += ["", "## 3. Skills Globales Aplicables"]
    if skills:
        for s in skills:
            purpose = f" — {s['purpose']}" if s.get("purpose") else ""
            md.append(f"- **{s['name']}**{purpose} _(motivo: {s['reason']})_")
    else:
        md.append("- (No se encontraron skills en el catálogo `0000_Utilidades/01_Skills`)")
    md += ["", "## 4. Protocolo Obligatorio de Actualización y Cierre"]
    for p in protocol:
        md.append(f"- [ ] **{p['title']}:** {p['detail']}")
    markdown = "\n".join(md)

    return {
        "title": title,
        "strategy": strategy,
        "areas": areas,
        "files": detected["files"],
        "steps": steps,
        "skills": skills,
        "skills_catalog_size": len(catalog),
        "protocol": protocol,
        "model_recommendation": model_rec,
        "proposed_model": model_rec.get("proposed_model", ""),
        "model_selection_reason": model_rec.get("reason", ""),
        "proposal_engine": proposal_engine,
        "markdown": markdown,
    }


def extract_proposal_sections(markdown: str) -> Dict[str, str]:
    """Extrae las secciones '## N. ...' de una propuesta (posiblemente editada por el usuario)."""
    sections: Dict[str, str] = {}
    if not markdown:
        return sections
    parts = re.split(r"^##\s+", markdown, flags=re.MULTILINE)
    for part in parts[1:]:
        head, _, body = part.partition("\n")
        h = head.lower()
        key = ("strategy" if "estrategia" in h else "steps" if "pasos" in h
               else "skills" if "skill" in h else "protocol" if "protocolo" in h else head.strip())
        sections[key] = body.strip()
    return sections
