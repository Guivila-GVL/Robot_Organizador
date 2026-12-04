"""
Servicio de Estado Actual Detallado y Vivo por Proyecto.

Genera, actualiza automáticamente y sirve un dossier ejecutivo vivo (`docs/ESTADO_ACTUAL.md`
+ snapshot JSON en `app/static/status_docs/{project_id}.json`) para cada proyecto con:
  1. Descripción Detallada, Contenido Vivo y Alcance del Proyecto:
     - Lema / título actual + nota o comentario ejecutivo editable por proyecto.
     - Objetivo, propósito y visión global completa (sin recortes agresivos, priorizando español).
     - Ficha técnica / especificaciones clave extraídas de la documentación.
     - Arquitectura, stack tecnológico, servicio activo y mecanismos de arranque.
     - Inventario real y vivo de todo lo que contiene hoy el repositorio por capas
       (módulos/servicios backend, endpoints API y automatizaciones n8n, vistas/frontend
       y entregables, documentación estratégica/fases y suite de tests).
     - Flujo funcional detallado paso a paso (`docs/PROCESO_PROYECTO.md`: descripción,
       archivos implicados y skills utilizadas).
     - Evolución viva incorporada con las últimas modificaciones e hitos completados.
     - Diagnóstico ejecutivo directo: «Qué tenemos consolidado ahora» vs.
       «Cuál debería ser el siguiente paso inmediato».
  2. Estado Actual Operativo (métricas de progreso, últimos hitos y últimos commits Git).
  3. Siguientes Propuestas de Mejora priorizadas y depuradas.
"""
import ast
import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.services.change_tracker import get_recent_git_commits
from app.services.service_hub import _extract_git_remote_url

STATIC_STATUS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "static",
    "status_docs",
)

SKIP_DIRS = {
    ".git",
    "__pycache__",
    "node_modules",
    ".next",
    "venv",
    ".venv",
    "env",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
    "uploads",
    "notebooklm_fuentes",
}


def _read_text_safe(path: str, max_chars: int = 48000) -> str:
    if not path or not os.path.isfile(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars)
    except Exception:
        return ""


def _ensure_status_note_column(conn: Any) -> None:
    try:
        conn.execute("ALTER TABLE projects ADD COLUMN status_note TEXT DEFAULT ''")
        conn.commit()
    except Exception:
        pass


def _clean_md_inline(text: str) -> str:
    if not text:
        return ""
    s = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = s.replace("**", "").replace("__", "").replace("`", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _select_spanish_readme_section(readme_text: str) -> str:
    """Si el README es bilingüe (ej. English + Español), prioriza el bloque en español."""
    if not readme_text:
        return ""
    m = re.search(
        r"(?:<a\s+name=[\"']espa[ñn]ol[\"']\s*></a>|\n##\s+(?:🇪🇸\s*)?Espa[ñn]ol\b)",
        readme_text,
        re.IGNORECASE,
    )
    if m:
        return readme_text[m.start():]
    return readme_text


def _extract_readme_detailed_overview(readme_text: str, headline: str = "") -> Tuple[List[str], List[str]]:
    """
    Extrae:
      - `paragraphs`: párrafos descriptivos completos de propósito, visión, contexto y arquitectura.
      - `highlights`: puntos clave de ficha técnica, KPIs, características o modelo de datos.
    """
    if not readme_text:
        return [], []

    target_text = _select_spanish_readme_section(readme_text)
    paragraphs: List[str] = []
    highlights: List[str] = []
    current_para: List[str] = []
    in_code = False
    current_heading = ""
    headline_norm = _clean_md_inline(headline).lower()

    ignore_heading_re = re.compile(
        r"(inicio r[áa]pido|quick start|instalaci[óo]n|running locally|ejecución r[áa]pida|"
        r"configuraci[óo]n de api|environment variables|control de versiones|colaborar|contributing|"
        r"despliegue paso a paso)",
        re.IGNORECASE,
    )
    highlight_heading_re = re.compile(
        r"(ficha t[ée]cnica|objetivo|visi[óo]n|qu[ée] es|funcionalidades|caracter[íi]sticas|"
        r"ecosistema|v[íi]as de acceso|arquitectura|stack|modelo de datos|data model|estado actual)",
        re.IGNORECASE,
    )

    def flush_para() -> None:
        if not current_para:
            return
        joined = re.sub(r"\s+", " ", " ".join(current_para)).strip()
        current_para.clear()
        if not joined or len(joined) < 25:
            return
        low = _clean_md_inline(joined).lower()
        if "espejo 1-a-1 de 01. resumen del proyecto" in low:
            return
        if low.startswith("español | english") or low.startswith("english | español"):
            return
        if headline_norm and (low == headline_norm or headline_norm in low and len(low) < len(headline_norm) + 18):
            return
        if joined not in paragraphs and len(" ".join(paragraphs)) < 2600:
            paragraphs.append(joined)

    for raw in target_text.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            flush_para()
            in_code = not in_code
            continue
        if in_code:
            continue
        if not line or line.startswith("<a "):
            flush_para()
            continue
        if set(line) <= {"-", "=", "*", "_"}:
            flush_para()
            continue
        if line.startswith("![") or line.startswith("[!["):
            flush_para()
            continue

        heading_m = re.match(r"^(#{1,4})\s+(.+)$", line)
        if heading_m:
            flush_para()
            h_level = len(heading_m.group(1))
            h_title = _clean_md_inline(heading_m.group(2))
            if h_level >= 2:
                current_heading = h_title
            continue

        if current_heading and ignore_heading_re.search(current_heading):
            continue

        # Tablas Markdown (ej. Ficha Técnica, Stack Tecnológico, Vías de Acceso)
        if line.startswith("|") and line.endswith("|"):
            flush_para()
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not cells or all(set(c) <= {"-", ":", " "} for c in cells):
                continue
            first_low = _clean_md_inline(cells[0]).lower()
            if first_low in (
                "campo", "capa", "layer", "entregable / recurso", "servicio",
                "página", "pagina", "ruta", "fase", "modalidad", "módulo", "modulo",
                "componente", "herramienta", "recurso", "archivo",
            ):
                continue
            if len(cells) >= 2:
                k = _clean_md_inline(cells[0])
                v = _clean_md_inline(cells[1])
                extra = f" ({_clean_md_inline(cells[2])})" if len(cells) >= 3 and _clean_md_inline(cells[2]) and not cells[2].strip().startswith("[") else ""
                if k and v and len(highlights) < 12:
                    item = f"{k}: {v}{extra}"
                    if item not in highlights:
                        highlights.append(item)
                    # Si la fila es el Objetivo en una tabla de Ficha Técnica, añadir también a narrativa si está vacía
                    if "objetivo" in first_low and v not in paragraphs:
                        paragraphs.insert(0, v)
            continue

        # Bullets informativos bajo secciones relevantes
        bullet_m = re.match(r"^(?:[-*]|\d+\.)\s+(.+)$", line)
        if bullet_m:
            flush_para()
            b_txt = re.sub(r"\s+", " ", bullet_m.group(1)).strip()
            if len(b_txt) >= 15 and (not current_heading or highlight_heading_re.search(current_heading)):
                clean_b = _clean_md_inline(b_txt)
                if clean_b and clean_b not in highlights and len(highlights) < 12:
                    highlights.append(clean_b)
            continue

        if line.startswith(">"):
            q_txt = line.lstrip(">").strip()
            q_clean = _clean_md_inline(q_txt).lower()
            if "espejo 1-a-1" in q_clean or q_clean.startswith("actualizado:") or q_clean.startswith("última actualización"):
                continue
            line = q_txt

        if line:
            current_para.append(line)

    flush_para()
    return paragraphs[:6], highlights[:10]


def _extract_detailed_process_steps(proceso_text: str, max_steps: int = 15) -> List[Dict[str, str]]:
    """
    Extrae de `docs/PROCESO_PROYECTO.md` cada paso con su título completo,
    descripción detallada, archivos/programas implicados y skills utilizadas.
    """
    if not proceso_text:
        return []

    steps: List[Dict[str, str]] = []
    current: Optional[Dict[str, str]] = None

    for raw in proceso_text.splitlines():
        line = raw.strip()
        m_head = re.match(r"^##\s+(?:Paso\s*(\d+)[:.\-–]?\s*)?(.+)$", line, re.IGNORECASE)
        if m_head:
            title = m_head.group(2).strip()
            if title.lower().startswith(("resumen", "índice", "indice", "referencias", "historial")):
                current = None
                continue
            if current:
                steps.append(current)
                if len(steps) >= max_steps:
                    current = None
                    break
            step_num = m_head.group(1) or str(len(steps) + 1)
            current = {
                "step_num": step_num,
                "title": title,
                "description": "",
                "files": "",
                "skills": "",
            }
            continue

        if current is None or not line:
            continue

        m_desc = re.match(r"^[-*]\s*\*\*Descripci[óo]n:\*\*\s*(.+)$", line, re.IGNORECASE)
        if m_desc:
            current["description"] = m_desc.group(1).strip()
            continue

        m_files = re.match(r"^[-*]\s*\*\*Programas\s*/\s*Archivos:\*\*\s*(.+)$", line, re.IGNORECASE)
        if m_files:
            current["files"] = m_files.group(1).strip().strip("`")
            continue

        m_skills = re.match(r"^[-*]\s*\*\*Skills(?:\s+utilizadas)?:\*\*\s*(.+)$", line, re.IGNORECASE)
        if m_skills:
            val = m_skills.group(1).strip().strip("`")
            current["skills"] = "" if val.lower() in ("ninguna", "n/a", "-") else val
            continue

        # Texto adicional descriptivo bajo el paso si no usa el formato estándar de viñeta
        if not line.startswith("#") and not current["description"]:
            clean_extra = re.sub(r"^[-*]\s*", "", line).strip()
            if len(clean_extra) > 20:
                current["description"] = clean_extra

    if current and len(steps) < max_steps:
        steps.append(current)

    return steps


def _summarize_python_file(py_path: str) -> str:
    """Obtiene la primera línea del docstring o nombres de funciones/clases principales de un .py."""
    src = _read_text_safe(py_path, max_chars=12000)
    if not src:
        return ""
    try:
        tree = ast.parse(src)
        doc = ast.get_docstring(tree)
        if doc:
            first_line = doc.strip().splitlines()[0].strip().rstrip(".")
            if len(first_line) > 120:
                first_line = first_line[:117].rsplit(" ", 1)[0] + "..."
            return first_line
        defs: List[str] = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if not node.name.startswith("_"):
                    defs.append(node.name)
            if len(defs) >= 4:
                break
        if defs:
            return "Define: " + ", ".join(defs)
    except Exception:
        pass
    return ""


def _scan_live_project_inventory(folder_path: str, proj_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    Escanea en vivo la carpeta real del proyecto para inventariar qué contiene exactamente hoy:
      - Stack tecnológico y mecanismos de ejecución/arranque.
      - Módulos/servicios backend y scripts de cálculo/proceso.
      - Endpoints API (FastAPI / Next.js) y flujos de automatización (n8n / .bat).
      - Interfaz web, vistas, dashboards y entregables principales.
      - Documentación estratégica, arquitectura y fases técnicas.
      - Suite de tests y validación técnica.
    """
    inventory: Dict[str, Any] = {
        "tech_stack": [],
        "launchers": [],
        "backend_modules": [],
        "api_and_automation": [],
        "frontend_and_deliverables": [],
        "docs_and_phases": [],
        "tests_and_validation": [],
        "counts": {
            "code_files": 0,
            "api_endpoints": 0,
            "ui_views": 0,
            "doc_files": 0,
            "test_files": 0,
            "test_cases": 0,
        },
    }
    if not folder_path or not os.path.isdir(folder_path):
        return inventory

    tech_set: List[str] = []
    def add_tech(label: str) -> None:
        if label and label not in tech_set:
            tech_set.append(label)

    # Detectar tecnologías y lanzadores raíz
    req_txt = _read_text_safe(os.path.join(folder_path, "requirements.txt"), 6000).lower()
    if os.path.isfile(os.path.join(folder_path, "app", "main.py")) or "fastapi" in req_txt:
        add_tech("Python + FastAPI")
    if "uvicorn" in req_txt or os.path.isfile(os.path.join(folder_path, "run_uvicorn_hidden.py")):
        add_tech("Uvicorn ASGI")
    if os.path.isfile(os.path.join(folder_path, "app", "database.py")) or any(
        f.endswith(".db") for f in os.listdir(folder_path) if os.path.isfile(os.path.join(folder_path, f))
    ):
        add_tech("SQLite")
    if "ffmpeg" in req_txt or "moviepy" in req_txt or os.path.isfile(os.path.join(folder_path, "app", "core", "video_renderer.py")):
        add_tech("FFmpeg Audio/Vídeo")
    if "elevenlabs" in req_txt or "gtts" in req_txt:
        add_tech("TTS Neuronal (ElevenLabs / OpenAI / gTTS)")

    web_pkg_path = os.path.join(folder_path, "web", "package.json")
    if os.path.isfile(web_pkg_path):
        pkg_raw = _read_text_safe(web_pkg_path, 8000).lower()
        if "next" in pkg_raw:
            add_tech("Next.js (React / TypeScript)")
        if "prisma" in pkg_raw or os.path.isdir(os.path.join(folder_path, "web", "prisma")):
            add_tech("Prisma ORM (SQLite / PostgreSQL)")
        if "next-auth" in pkg_raw:
            add_tech("Auth.js (NextAuth)")
        if "playwright" in pkg_raw:
            add_tech("Playwright E2E")

    if os.path.isfile(os.path.join(folder_path, "vercel.json")) or "vercel.app" in str(proj_dict.get("url") or ""):
        add_tech("Vercel CI/CD")

    for root_dir_cand in (folder_path, os.path.join(folder_path, "01_Base_Datos_Docker")):
        if os.path.isfile(os.path.join(root_dir_cand, "docker-compose.yml")):
            dc_txt = _read_text_safe(os.path.join(root_dir_cand, "docker-compose.yml"), 8000).lower()
            add_tech("Docker Compose")
            if "timescale" in dc_txt or "postgres" in dc_txt:
                add_tech("TimescaleDB / PostgreSQL")
            if "grafana" in dc_txt:
                add_tech("Grafana Dashboards")

    if os.path.isdir(os.path.join(folder_path, "n8n")) or os.path.isdir(os.path.join(folder_path, "03_Automatizacion_n8n")):
        add_tech("n8n Workflows")
    if os.path.isdir(os.path.join(folder_path, "calculos")):
        add_tech("Modelado Científico y Financiero Python")
    if any("tailscale" in f.lower() for f in os.listdir(folder_path)):
        add_tech("Tailscale Mesh VPN + RDP / SSH")

    # Recorrido controlado del árbol del proyecto (máx profundidad 4)
    py_modules: List[Tuple[str, str]] = []
    ts_modules: List[Tuple[str, str]] = []
    fastapi_routes: List[str] = []
    nextjs_api_routes: List[str] = []
    n8n_flows: List[str] = []
    ui_items: List[str] = []
    doc_items: List[str] = []
    phase_items: List[str] = []
    test_items: List[Tuple[str, int]] = []
    launchers: List[str] = []

    base_depth = folder_path.rstrip(os.sep).count(os.sep)

    for cur_root, dirs, files in os.walk(folder_path):
        rel_dir = os.path.relpath(cur_root, folder_path)
        depth = 0 if rel_dir == "." else rel_dir.count(os.sep) + 1
        dirs[:] = sorted([
            d for d in dirs
            if d not in SKIP_DIRS and not d.startswith(".") and depth < 6
            and not (rel_dir == "." and d in ("proyectos", "data", "99_Referencia", "scratch"))
        ])

        for fname in sorted(files):
            if fname.startswith(".") or fname.endswith((".pyc", ".log", ".db", ".sqlite", ".lock")):
                continue
            full_path = os.path.join(cur_root, fname)
            rel_path = os.path.relpath(full_path, folder_path).replace("\\", "/")
            low_name = fname.lower()
            low_rel = rel_path.lower()

            # Lanzadores
            if depth <= 1 and low_name.endswith((".bat", ".vbs", ".ps1")):
                launchers.append(rel_path)
                continue

            # Tests
            is_test = (
                low_rel.startswith("tests/")
                or low_name.startswith("test_")
                or low_name.endswith(("_test.py", ".spec.ts", ".test.ts", ".spec.js", ".test.js"))
            )
            if is_test and low_name.endswith((".py", ".ts", ".js")):
                src_t = _read_text_safe(full_path, 24000)
                if low_name.endswith(".py"):
                    n_cases = len(re.findall(r"^\s*(?:async\s+)?def\s+test_[a-zA-Z0-9_]+", src_t, re.MULTILINE))
                else:
                    n_cases = len(re.findall(r"\b(?:test|it)\s*\(", src_t))
                test_items.append((rel_path, max(1, n_cases)))
                continue

            # Código Python
            if low_name.endswith(".py") and low_name != "__init__.py":
                inventory["counts"]["code_files"] += 1
                src_py = _read_text_safe(full_path, 120000)
                # Rutas FastAPI
                for m_rt in re.finditer(r"@(?:app|router)\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)[\"']", src_py):
                    route_sig = f"{m_rt.group(1).upper()} {m_rt.group(2)}"
                    if route_sig not in fastapi_routes:
                        fastapi_routes.append(route_sig)
                summary = _summarize_python_file(full_path)
                py_modules.append((rel_path, summary))
                continue

            # Next.js / React / TypeScript / JavaScript / Prisma
            is_nextjs_js = low_name.endswith((".js", ".jsx")) and low_rel.startswith(("web/app/", "web/components/", "web/lib/", "web/src/"))
            if low_name.endswith((".ts", ".tsx", ".prisma")) or is_nextjs_js:
                inventory["counts"]["code_files"] += 1
                if low_name in ("route.ts", "route.js") and "/api/" in low_rel:
                    nextjs_api_routes.append(rel_path)
                elif low_name in ("page.tsx", "page.jsx", "page.js", "page.ts"):
                    ui_items.append(f"`{rel_path}` (Página Next.js)")
                elif low_name == "schema.prisma":
                    src_pr = _read_text_safe(full_path, 16000)
                    models = re.findall(r"^\s*model\s+([A-Za-z0-9_]+)\s*\{", src_pr, re.MULTILINE)
                    ts_modules.append((rel_path, f"Esquema Prisma ({', '.join(models[:8])})" if models else "Esquema ORM Prisma"))
                elif "/components/" in low_rel or "/lib/" in low_rel:
                    ts_modules.append((rel_path, "Componente / librería frontend-backend"))
                continue

            # Workflows n8n
            if low_name.endswith(".json") and ("n8n" in low_rel or "workflow" in low_rel):
                n8n_flows.append(rel_path)
                continue

            # Plantillas HTML / JS / CSS / Entregables visuales
            if low_name.endswith((".html", ".js", ".css")) and (
                low_rel.startswith(("app/templates/", "app/static/", "entregables/", "04_visualizacion/"))
                or rel_path == "index.html"
            ):
                ui_items.append(f"`{rel_path}`")
                continue

            if low_rel.startswith(("diseno/", "entregables/", "04_visualizacion/")) and low_name.endswith(
                (".mp4", ".svg", ".png", ".pdf", ".pbix")
            ):
                ui_items.append(f"`{rel_path}`")
                continue

            # Documentación en docs/
            if low_rel.startswith("docs/") and low_name.endswith(".md"):
                inventory["counts"]["doc_files"] += 1
                if low_rel.startswith("docs/fases/"):
                    phase_items.append(rel_path)
                elif low_name not in ("00_indice_documentacion.md", "estado_actual.md"):
                    doc_items.append(rel_path)

    if not tech_set:
        add_tech("Python / Automatización Local")

    inventory["tech_stack"] = tech_set
    inventory["launchers"] = launchers[:8]

    # Formatear módulos backend / core
    formatted_backend: List[str] = []
    for rel_p, summ in py_modules[:18]:
        formatted_backend.append(f"`{rel_p}` — {summ}" if summ else f"`{rel_p}`")
    for rel_p, summ in ts_modules[:10]:
        formatted_backend.append(f"`{rel_p}` — {summ}" if summ else f"`{rel_p}`")
    if len(py_modules) + len(ts_modules) > len(formatted_backend):
        rest = (len(py_modules) + len(ts_modules)) - len(formatted_backend)
        formatted_backend.append(f"... y {rest} módulos/archivos de código adicionales en el repositorio.")
    inventory["backend_modules"] = formatted_backend

    # Formatear APIs y automatizaciones
    api_lines: List[str] = []
    total_endpoints = len(fastapi_routes) + len(nextjs_api_routes)
    inventory["counts"]["api_endpoints"] = total_endpoints
    if fastapi_routes:
        sample_routes = ", ".join(f"`{r}`" for r in fastapi_routes[:12])
        more_rt = f" (+{len(fastapi_routes) - 12} rutas adicionales)" if len(fastapi_routes) > 12 else ""
        api_lines.append(f"**API FastAPI ({len(fastapi_routes)} endpoints):** {sample_routes}{more_rt}")
    if nextjs_api_routes:
        sample_nx = ", ".join(f"`{r}`" for r in nextjs_api_routes[:10])
        api_lines.append(f"**Rutas API Next.js ({len(nextjs_api_routes)}):** {sample_nx}")
    if n8n_flows:
        api_lines.append(f"**Flujos de automatización n8n ({len(n8n_flows)}):** " + ", ".join(f"`{w}`" for w in n8n_flows[:8]))
    if launchers:
        api_lines.append("**Scripts de arranque y operación:** " + ", ".join(f"`{l}`" for l in launchers[:6]))
    inventory["api_and_automation"] = api_lines

    # Formatear UI y entregables
    inventory["counts"]["ui_views"] = len(ui_items)
    if len(ui_items) > 14:
        inventory["frontend_and_deliverables"] = ui_items[:14] + [f"... (+{len(ui_items) - 14} recursos visuales/estáticos adicionales)"]
    else:
        inventory["frontend_and_deliverables"] = ui_items

    # Formatear documentación y fases
    docs_combined: List[str] = []
    if phase_items:
        docs_combined.append(
            f"**Fases técnicas consolidadas ({len(phase_items)} documentos en `docs/fases/`):** "
            + ", ".join(f"`{os.path.basename(p)}`" for p in phase_items[:12])
        )
    if doc_items:
        docs_combined.append(
            f"**Documentos estratégicos y de arquitectura ({len(doc_items)}):** "
            + ", ".join(f"`{p}`" for p in doc_items[:12])
        )
    inventory["docs_and_phases"] = docs_combined

    # Formatear tests y validación
    total_test_cases = sum(n for _, n in test_items)
    inventory["counts"]["test_files"] = len(test_items)
    inventory["counts"]["test_cases"] = total_test_cases
    test_lines: List[str] = []
    for rel_t, n_c in test_items[:12]:
        test_lines.append(f"`{rel_t}` ({n_c} pruebas)")
    if len(test_items) > 12:
        test_lines.append(f"... (+{len(test_items) - 12} archivos de test adicionales)")
    if os.path.isfile(os.path.join(folder_path, "validacion", "ESTADO_VALIDACION.txt")):
        test_lines.append("`validacion/ESTADO_VALIDACION.txt` (Informe de validación técnica del protocolo)")
    inventory["tests_and_validation"] = test_lines

    return inventory


def _clean_milestone_outcome(raw_outcome: str, max_len: int = 230) -> str:
    if not raw_outcome:
        return ""
    txt = raw_outcome.strip()
    # Quitar bloque de protocolo verificado añadido al final
    txt = re.split(r"📋\s*<b>Protocolo Verificado", txt)[0].strip()
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = re.sub(r"^Soluci[óo]n implementada:\s*", "", txt, flags=re.IGNORECASE)
    # Cortar antes de "Validación:" si es muy largo para quedarnos con lo construido
    parts_val = re.split(r"\s+Validaci[óo]n:\s*", txt, maxsplit=1)
    core = parts_val[0].strip()
    core = re.sub(r"\s+", " ", core)
    if len(core) > max_len:
        core = core[: max_len - 3].rsplit(" ", 1)[0] + "..."
    return core


def _extract_hitos_fallback_entries(hitos_text: str, max_items: int = 6) -> List[Dict[str, Any]]:
    """Extrae hitos desde `docs/REGISTRO_HITOS.md` si un proyecto tiene pocas tareas cerradas en BD."""
    if not hitos_text:
        return []
    entries: List[Dict[str, Any]] = []
    pattern = re.compile(
        r"^###\s*\[([^\]]+)\]\s*✅\s*(.+?)\n(.*?)(?=^###\s*\[|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    for m in pattern.finditer(hitos_text):
        date_str = m.group(1).strip()[:16]
        title = m.group(2).strip()
        body = m.group(3)
        id_m = re.search(r"\*\*ID Tarea:\*\*\s*`?([^`\n]+)`?", body)
        res_m = re.search(r"\*\*Resultado T[ée]cnico:\*\*\s*(.+)", body)
        outcome = _clean_milestone_outcome(res_m.group(1) if res_m else "", max_len=220)
        entries.append({
            "id": id_m.group(1).strip() if id_m else "-",
            "title": title,
            "outcome": outcome,
            "completed_at": date_str,
        })
        if len(entries) >= max_items:
            break
    return entries


def _extract_documented_improvements(text: str, max_items: int = 6) -> List[str]:
    """
    Extrae propuestas de mejora genuinas de secciones dedicadas a roadmap / próximos pasos,
    ignorando estrictamente encabezados `## Paso N:` de `PROCESO_PROYECTO.md` y metadatos técnicos.
    """
    if not text:
        return []
    items: List[str] = []
    in_section = False
    section_re = re.compile(
        r"^#{1,4}\s+(?!Paso\s*\d+)(?:.*?\b(siguientes?\s+pasos?|pr[óo]ximos?\s+pasos?|roadmap|"
        r"mejoras?\s+futuras?|propuestas?\s+de\s+mejora|trabajo\s+futuro|pendientes?\s+de\s+implementar|"
        r"líneas?\s+abiertas?|lineas?\s+abiertas?)\b)",
        re.IGNORECASE,
    )
    ignore_item_re = re.compile(
        r"^(?:\*\*)?(?:Descripci[óo]n|Programas\s*/\s*Archivos|Skills(?:\s+utilizadas)?|"
        r"ID\s+Tarea|Prioridad|Tipo\s+de\s+Hito|Objetivo\s*/\s*Target|Resultado\s+T[ée]cnico|"
        r"Checklist\s+de\s+Protocolo)\b",
        re.IGNORECASE,
    )
    for raw in text.splitlines():
        line = raw.strip()
        if re.match(r"^#{1,4}\s+", line):
            in_section = bool(section_re.match(line))
            continue
        if in_section:
            # Solo aceptar tareas no marcadas (`[ ]`) o viñetas normales, nunca `[x]` ya completadas
            if re.match(r"^(?:[-*]|\d+\.)\s+\[[xX]\]", line):
                continue
            m = re.match(r"^(?:[-*]|\d+\.)\s+(?:\[\s*\]\s*)?(.+)$", line)
            if m:
                clean = _clean_md_inline(m.group(1))
                if not clean or len(clean) < 12 or ignore_item_re.match(clean):
                    continue
                if clean.lower().startswith("sin mejoras pendientes"):
                    continue
                if clean not in items:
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


def _build_executive_diagnosis(
    proj_name: str,
    metrics: Dict[str, Any],
    inventory: Dict[str, Any],
    detailed_steps: List[Dict[str, str]],
    living_evolution: List[Dict[str, Any]],
    proposals: List[Dict[str, str]],
    links: Dict[str, Any],
) -> Dict[str, str]:
    """
    Construye el diagnóstico directo para que el usuario revise en segundos:
      1) Qué tenemos consolidado exactamente hoy.
      2) Cuál debería ser el siguiente paso inmediato y por qué.
    """
    counts = inventory.get("counts") or {}
    parts_now: List[str] = [
        f"{proj_name} cuenta actualmente con **{metrics['completed']} de {metrics['total']} tareas completadas ({metrics['completion_pct']}%)**"
    ]
    inv_bits: List[str] = []
    if counts.get("code_files"):
        inv_bits.append(f"{counts['code_files']} módulos/archivos de código")
    if counts.get("api_endpoints"):
        inv_bits.append(f"{counts['api_endpoints']} endpoints API")
    if len(detailed_steps):
        inv_bits.append(f"{len(detailed_steps)} etapas documentadas en el flujo de proceso")
    if counts.get("test_files"):
        inv_bits.append(f"{counts['test_files']} suites de test ({counts.get('test_cases', 0)} pruebas)")
    if inv_bits:
        parts_now.append("integrando en disco " + ", ".join(inv_bits))

    if links.get("service_url"):
        parts_now.append(f"con punto de acceso operativo en `{links['service_url']}`")

    what_we_have = ", ".join(parts_now) + "."
    if living_evolution:
        latest = living_evolution[0]
        latest_summary = latest.get("outcome") or ""
        what_we_have += (
            f" La última modificación consolidada es **#{latest['id']} «{latest['title']}»**"
            + (f" ({latest_summary})" if latest_summary else "")
            + ("." if not latest_summary.endswith(".") else "")
        )

    if proposals:
        top = proposals[0]
        src = top.get("source") or "Prioridad #1"
        detail = f" ({top['detail']})" if top.get("detail") else ""
        next_step = (
            f"**{top['title']}** [{src}]{detail}. "
            + (
                f"Además hay otras {len(proposals) - 1} líneas priorizadas en la hoja de mejora."
                if len(proposals) > 1
                else "Es la única acción abierta actualmente para dejar el bloque cerrado al 100%."
            )
        )
    else:
        next_step = (
            "El backlog operativo y los 6 pasos del protocolo están 100% al día; el siguiente paso natural es "
            "definir el próximo hito funcional o evolutivo de negocio desde «Crear con IA» según uso real."
        )

    return {
        "what_we_have_now": what_we_have,
        "recommended_next_step": next_step,
    }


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
    inv = scope.get("content_inventory") or {}
    diag = scope.get("executive_diagnosis") or {}

    lines: List[str] = [
        f"# Estado Actual — {proj_name}",
        "",
        f"> Actualizado automáticamente: {updated_at} | Categoría: **{scope['category']}**",
        "",
        "## 1. Descripción Resumida y Alcance (Dossier Detallado y Contenido Vivo)",
        "",
        f"**Lema / Definición corta:** {scope.get('headline') or proj_name}",
        "",
    ]

    if scope.get("custom_note"):
        lines.extend([
            f"> 💬 **Nota / Comentario Ejecutivo del Proyecto:** {scope['custom_note']}",
            "",
        ])

    lines.append("### 1.1 Propósito, Visión y Objetivo del Proyecto")
    lines.append("")
    obj_paras = scope.get("objective_paragraphs") or [scope.get("executive_summary") or ""]
    for p in obj_paras:
        if p:
            lines.append(p)
            lines.append("")

    if scope.get("key_highlights"):
        lines.append("**Especificaciones y puntos clave del proyecto:**")
        for hl in scope["key_highlights"]:
            lines.append(f"- {hl}")
        lines.append("")

    lines.extend([
        "### 1.2 Diagnóstico Ejecutivo: Qué Tenemos Ahora vs. Siguiente Paso",
        "",
        f"- **¿Qué tenemos consolidado hoy?:** {diag.get('what_we_have_now', '')}",
        f"- **¿Cuál debería ser el siguiente paso inmediato?:** {diag.get('recommended_next_step', '')}",
        "",
        "### 1.3 Arquitectura, Stack y Piezas Conectadas",
        "",
    ])

    if inv.get("tech_stack"):
        lines.append("- **Stack tecnológico detectado:** " + " · ".join(inv["tech_stack"]))
    if links.get("service_url"):
        port_info = f" (Puerto `{scope.get('port')}`)" if scope.get("port") else ""
        lines.append(f"- **Servicio / URL principal:** {links['service_url']}{port_info}")
    if scope.get("folder_path"):
        lines.append(f"- **Ubicación local:** `{scope['folder_path']}`")

    eco_parts = [f"{'✅' if ok else '⚠️'} {lbl}" for lbl, ok in (scope.get("ecosystem_checks") or {}).items()]
    if eco_parts:
        lines.append("- **Cobertura del protocolo ecosistema:** " + " · ".join(eco_parts))
    lines.append("")

    lines.extend([
        "### 1.4 Todo lo que Contiene Hoy el Proyecto (Inventario Vivo del Repositorio)",
        "",
    ])
    if inv.get("backend_modules"):
        lines.append("**Módulos, servicios y lógica principal:**")
        for m in inv["backend_modules"]:
            lines.append(f"- {m}")
        lines.append("")
    if inv.get("api_and_automation"):
        lines.append("**APIs, endpoints y automatización:**")
        for a in inv["api_and_automation"]:
            lines.append(f"- {a}")
        lines.append("")
    if inv.get("frontend_and_deliverables"):
        lines.append("**Interfaz de usuario, vistas y entregables:**")
        for u in inv["frontend_and_deliverables"]:
            lines.append(f"- {u}")
        lines.append("")
    if inv.get("docs_and_phases"):
        lines.append("**Documentación estructural y fases:**")
        for d in inv["docs_and_phases"]:
            lines.append(f"- {d}")
        lines.append("")
    if inv.get("tests_and_validation"):
        lines.append("**Validación técnica y pruebas automatizadas:**")
        for t in inv["tests_and_validation"]:
            lines.append(f"- {t}")
        lines.append("")

    detailed_steps = scope.get("detailed_process_steps") or []
    if detailed_steps:
        lines.append("### 1.5 Mapa Funcional Paso a Paso (`docs/PROCESO_PROYECTO.md`)")
        lines.append("")
        for idx, st in enumerate(detailed_steps, 1):
            lines.append(f"{idx}. **{st['title']}**")
            if st.get("description"):
                lines.append(f"   - *Qué hace:* {st['description']}")
            if st.get("files"):
                lines.append(f"   - *Archivos clave:* `{st['files']}`")
            if st.get("skills"):
                lines.append(f"   - *Skills aplicadas:* `{st['skills']}`")
        lines.append("")

    evolution = scope.get("living_evolution") or []
    if evolution:
        lines.append("### 1.6 Evolución Incorporada con las Últimas Modificaciones")
        lines.append("")
        for ev in evolution:
            dt_lbl = f" ({ev['completed_at'][:10]})" if ev.get("completed_at") else ""
            out_lbl = f": {ev['outcome']}" if ev.get("outcome") else ""
            lines.append(f"- **#{ev['id']} {ev['title']}**{dt_lbl}{out_lbl}")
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


def _persist_static_status_json(project_id: str, payload: Dict[str, Any]) -> None:
    """Guarda un snapshot JSON estático servido en `/static/status_docs/{project_id}.json`."""
    try:
        os.makedirs(STATIC_STATUS_DIR, exist_ok=True)
        static_json_path = os.path.join(STATIC_STATUS_DIR, f"{project_id}.json")
        with open(static_json_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def save_project_status_note(project_id: str, note: str, conn: Any) -> Dict[str, Any]:
    """Guarda el comentario/nota ejecutiva del proyecto y regenera su documento de Estado Actual."""
    _ensure_status_note_column(conn)
    cur = conn.cursor()
    cur.execute("SELECT id, folder_path FROM projects WHERE id = ?", (project_id,))
    row = cur.fetchone()
    if not row:
        return {"success": False, "detail": f"Proyecto '{project_id}' no encontrado"}

    clean_note = (note or "").strip()
    cur.execute("UPDATE projects SET status_note = ? WHERE id = ?", (clean_note, project_id))
    conn.commit()

    folder_path = row["folder_path"] or ""
    if folder_path and os.path.isdir(folder_path):
        try:
            docs_dir = os.path.join(folder_path, "docs")
            os.makedirs(docs_dir, exist_ok=True)
            note_file = os.path.join(docs_dir, "ESTADO_ACTUAL_NOTA.txt")
            if clean_note:
                with open(note_file, "w", encoding="utf-8") as f:
                    f.write(clean_note + "\n")
            elif os.path.isfile(note_file):
                os.remove(note_file)
        except Exception:
            pass

    return build_project_status_document(project_id, conn, refresh=True)


def build_project_status_document(project_id: str, conn: Any, refresh: bool = False) -> Dict[str, Any]:
    """
    Construye el dossier completo de Estado Actual del proyecto (descripción exhaustiva y viva,
    situación operativa y siguientes propuestas de mejora) y actualiza `docs/ESTADO_ACTUAL.md`
    junto con `app/static/status_docs/{project_id}.json`.
    """
    _ensure_status_note_column(conn)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    proj = cursor.fetchone()
    if not proj:
        return {"success": False, "detail": f"Proyecto '{project_id}' no encontrado"}

    proj_dict = dict(proj)
    proj_name = proj_dict.get("name") or project_id
    folder_path = proj_dict.get("folder_path") or ""
    docs_dir = os.path.join(folder_path, "docs") if folder_path else ""
    doc_path = os.path.join(docs_dir, "ESTADO_ACTUAL.md") if docs_dir else ""
    note_file_path = os.path.join(docs_dir, "ESTADO_ACTUAL_NOTA.txt") if docs_dir else ""

    readme_path = os.path.join(folder_path, "README.md") if folder_path else ""
    proceso_path = os.path.join(docs_dir, "PROCESO_PROYECTO.md") if docs_dir else ""
    hitos_path = os.path.join(docs_dir, "REGISTRO_HITOS.md") if docs_dir else ""
    arch_path = os.path.join(docs_dir, "ARQUITECTURA_PROCESO.md") if docs_dir else ""

    readme_text = _read_text_safe(readme_path)
    proceso_text = _read_text_safe(proceso_path)
    hitos_text = _read_text_safe(hitos_path, max_chars=32000)

    # Comentario / nota editable por el usuario
    custom_note = (proj_dict.get("status_note") or "").strip()
    if not custom_note and note_file_path:
        custom_note = _read_text_safe(note_file_path, 2000).strip()

    # 1. Descripción detallada, inventario vivo y alcance
    headline = (proj_dict.get("description") or "").strip() or f"Proyecto {proj_name}"
    objective_paragraphs, key_highlights = _extract_readme_detailed_overview(readme_text, headline=headline)
    if not objective_paragraphs:
        objective_paragraphs = [headline]

    executive_summary = " ".join(objective_paragraphs).strip()
    if headline and headline.lower() not in executive_summary.lower():
        executive_summary = f"{headline}. {executive_summary}"

    detailed_steps = _extract_detailed_process_steps(proceso_text, max_steps=15)
    process_steps = [st["title"] for st in detailed_steps]
    content_inventory = _scan_live_project_inventory(folder_path, proj_dict)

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

    living_evolution: List[Dict[str, Any]] = []
    for t in completed_sorted[:8]:
        clean_out = _clean_milestone_outcome(t.get("milestone_result") or "", max_len=240)
        if not clean_out:
            clean_out = _clean_milestone_outcome(t.get("description") or "", max_len=180)
        living_evolution.append({
            "id": t["id"],
            "title": t.get("title") or f"Tarea #{t['id']}",
            "outcome": clean_out,
            "completed_at": t.get("completed_at") or t.get("created_at") or "",
        })

    if not living_evolution and hitos_text:
        living_evolution = _extract_hitos_fallback_entries(hitos_text, max_items=6)

    recent_milestones = living_evolution[:5]

    recent_commits_raw = get_recent_git_commits(folder_path, max_count=6) if folder_path else []
    recent_commits = [
        {
            "short": c.get("short") or (c.get("hash") or "")[:7],
            "subject": c.get("subject") or "",
            "date": (c.get("date") or "")[:10],
        }
        for c in recent_commits_raw[:6]
    ]

    # 3. Siguientes propuestas de mejora (backlog priorizado + roadmap real + brechas de protocolo)
    proposals: List[Dict[str, str]] = []
    seen_titles = set()

    open_tasks = sorted(
        in_progress_tasks + pending_tasks,
        key=lambda t: (
            0 if t.get("status") in ("in_progress", "launched") else 1,
            _priority_rank(t.get("priority")),
            -t.get("id", 0),
        ),
    )
    for t in open_tasks[:8]:
        title = (t.get("title") or "").strip()
        if not title or title.lower() in seen_titles:
            continue
        seen_titles.add(title.lower())
        desc = (t.get("description") or "").strip()
        if len(desc) > 190:
            desc = desc[:187].rsplit(" ", 1)[0] + "..."
        prio = (t.get("priority") or "media").capitalize()
        status_lbl = "En curso" if t.get("status") in ("in_progress", "launched") else f"Prioridad {prio}"
        proposals.append({
            "source": f"Tarea #{t['id']} · {status_lbl}",
            "title": title,
            "detail": desc,
        })

    # Buscar secciones genuinas de mejoras/roadmap en README y documentos estratégicos
    extra_doc_texts = [readme_text]
    if docs_dir and os.path.isdir(docs_dir):
        for cand_doc in sorted(os.listdir(docs_dir)):
            low_d = cand_doc.lower()
            if low_d.endswith(".md") and any(
                kw in low_d for kw in ("estrategia", "plan", "hoja_de_ruta", "futuro", "siguientes")
            ):
                extra_doc_texts.append(_read_text_safe(os.path.join(docs_dir, cand_doc), 16000))

    for doc_src in extra_doc_texts:
        for item in _extract_documented_improvements(doc_src, max_items=4):
            key = item.lower()
            if key not in seen_titles and len(proposals) < 10:
                seen_titles.add(key)
                proposals.append({
                    "source": "Hoja de Ruta / Docs",
                    "title": item,
                    "detail": "",
                })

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

    links = {
        "service_url": proj_dict.get("url") or None,
        "git_url": git_url,
        "onenote_url": onenote_url,
        "notebooklm_url": notebooklm_url,
    }
    status_metrics = {
        "total": total_tasks,
        "completed": len(completed_tasks),
        "in_progress": len(in_progress_tasks),
        "pending": len(pending_tasks),
        "completion_pct": completion_pct,
    }

    executive_diagnosis = _build_executive_diagnosis(
        proj_name=proj_name,
        metrics=status_metrics,
        inventory=content_inventory,
        detailed_steps=detailed_steps,
        living_evolution=living_evolution,
        proposals=proposals,
        links=links,
    )

    updated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    payload: Dict[str, Any] = {
        "success": True,
        "project_id": project_id,
        "project_name": proj_name,
        "doc_path": doc_path,
        "updated_at": updated_at,
        "summary_scope": {
            "category": proj_dict.get("category") or "General",
            "port": proj_dict.get("port"),
            "folder_path": folder_path,
            "headline": headline,
            "custom_note": custom_note,
            "executive_summary": executive_summary,
            "objective_paragraphs": objective_paragraphs,
            "key_highlights": key_highlights,
            "process_steps": process_steps,
            "detailed_process_steps": detailed_steps,
            "content_inventory": content_inventory,
            "living_evolution": living_evolution,
            "executive_diagnosis": executive_diagnosis,
            "ecosystem_checks": ecosystem_checks,
        },
        "status_metrics": status_metrics,
        "recent_milestones": recent_milestones,
        "recent_commits": recent_commits,
        "improvement_proposals": proposals,
        "links": links,
    }

    markdown_doc = _build_markdown_document(payload)
    payload["markdown"] = markdown_doc

    # Guardar en docs/ESTADO_ACTUAL.md si se solicita refresh o aún no existe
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

    # Siempre mantener sincronizado el snapshot JSON estático para lectura instantánea / fallback sin reiniciar :8002
    if folder_path and os.path.isdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")):
        # Evitar contaminar static_docs con proyectos sintéticos de tests temporales fuera del workspace
        if "temp" not in folder_path.lower() and "tmp" not in folder_path.lower() and project_id != "demo_proj":
            _persist_static_status_json(project_id, payload)

    return payload


def refresh_project_status_safe(project_id: str) -> Optional[Dict[str, Any]]:
    """Regenera silenciosamente `docs/ESTADO_ACTUAL.md` y el snapshot JSON tras cualquier cambio o hito."""
    if not project_id:
        return None
    try:
        from app.database import get_db_connection
        conn = get_db_connection()
        try:
            return build_project_status_document(project_id, conn, refresh=True)
        finally:
            conn.close()
    except Exception:
        return None


def refresh_all_projects_status_docs(conn: Any = None) -> List[Dict[str, Any]]:
    """Regenera `docs/ESTADO_ACTUAL.md` y el snapshot estático para todos los proyectos activos."""
    own_conn = False
    if conn is None:
        from app.database import get_db_connection
        conn = get_db_connection()
        own_conn = True
    results: List[Dict[str, Any]] = []
    try:
        cur = conn.cursor()
        cur.execute("SELECT id FROM projects ORDER BY order_index ASC, id ASC")
        ids = [r["id"] for r in cur.fetchall()]
        for pid in ids:
            results.append(build_project_status_document(pid, conn, refresh=True))
        return results
    finally:
        if own_conn:
            conn.close()
