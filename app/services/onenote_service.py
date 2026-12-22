"""
Servicio centralizado de sincronización y consistencia OneNote (Microsoft Graph API) para JARVIS.

Garantiza en TODOS los proyectos:
  1. Estructura obligatoria de 3 fases base:
     - `01. Resumen del Proyecto` (ficha técnica + todos los enlaces del ecosistema).
     - `02. Cambios Introducidos` (historial cronológico inverso de cambios/actividades del proyecto).
     - `03. Notas y Mejoras Propuestas` (notas de voz/texto/auditoría/OneNote + mejoras y siguientes pasos).
  2. Resto de páginas de OneNote normalizadas y numeradas como Notas:
     - `04. Nota 01 — <Título>`, `05. Nota 02 — <Título>`, ... e importadas en `project_notes` de JARVIS
       para que se consideren mejoras propuestas convertibles en tarea en 1 clic.
  3. Título explícito (<title>...</title>), estándar obligatorio de ancho 1080 px (contenedor 1120 px),
     anti-duplicados con guarda de indexación asíncrona y autocuración de páginas base faltantes.
"""
from __future__ import annotations

import html
import json
import logging
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger("onenote_service")

WORKSPACE_ROOT = r"D:\OneDrive\04_Desarrollo_proyectos"
ONENOTE_UTILS_DIR = os.path.join(WORKSPACE_ROOT, "0000_Utilidades", "03_OneNote")
DEFAULT_DB_PATH = os.path.join(
    WORKSPACE_ROOT, "2026_Proyecto_RobotOrganizador", "app", "robot_organizador.db"
)
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

TITLE_SUMMARY = "01. Resumen del Proyecto"
TITLE_ACTIVITIES = "02. Cambios Introducidos"
TITLE_NEXT_STEPS = "03. Notas y Mejoras Propuestas"
TITLE_AUDIT = "04. Auditoría del Proyecto"

LEGACY_TITLES_SLOT_02 = (
    "02. listado de actividades",
    "02. cambios introducidos",
    "02. cambios e hitos",
)
LEGACY_TITLES_SLOT_03 = (
    "03. siguientes pasos y notas",
    "03. siguientes pasos y evolución",
    "03. siguientes pasos y evolucion",
    "03. notas y mejoras propuestas",
)

_CANONICAL_NOTE_RE = re.compile(
    r"^(\d{2})\.\s*Nota\s+(\d{2})\s*[—–\-:]\s*(.+)$",
    flags=re.IGNORECASE,
)
_LEADING_NUM_RE = re.compile(r"^\s*(\d{1,2})\s*[\.\-:]\s*(.+)$")
_LEADING_NOTA_RE = re.compile(r"^\s*Nota\s+\d{1,2}\s*[—–\-:]\s*(.+)$", flags=re.IGNORECASE)

_SYNC_LOCK = threading.RLock()
_TAILSCALE_SERVE_CACHE: Dict[str, Any] = {"ts": 0.0, "ports": {}, "domain": "desktop-jepf068.tail371773.ts.net"}


def get_graph_api():
    """Carga perezosa del módulo graph_api de 0000_Utilidades/03_OneNote."""
    if ONENOTE_UTILS_DIR not in sys.path:
        sys.path.insert(0, ONENOTE_UTILS_DIR)
    import graph_api  # type: ignore
    return graph_api


def sanitize_section_name(name: str) -> str:
    cleaned = (name or "").replace("&", "y")
    for ch in ['?', '*', '\\', '/', ':', '<', '>', '|', '#', '"', '%', '~']:
        cleaned = cleaned.replace(ch, ' ')
    return " ".join(cleaned.split())


def format_project_section_name(name: str) -> str:
    cleaned = sanitize_section_name(name)
    if not cleaned.lower().startswith("proyecto "):
        return f"Proyecto {cleaned}"
    return cleaned


def _normalize_title(title: Optional[str]) -> str:
    return " ".join((title or "").strip().lower().split())


def _canonical_slot(title: Optional[str]) -> Optional[str]:
    low = _normalize_title(title)
    if not low:
        return None
    if "01. resumen" in low or low.startswith("01."):
        return "01"
    if (
        "02. cambios" in low
        or "02. listado" in low
        or any(leg in low for leg in LEGACY_TITLES_SLOT_02)
        or low.startswith("02.")
    ):
        return "02"
    if (
        "notas y mejoras" in low
        or "siguientes pasos" in low
        or any(leg in low for leg in LEGACY_TITLES_SLOT_03)
        or low.startswith("03.")
    ):
        return "03"
    if "04. auditoria" in low or "04. auditoría" in low:
        return "04"
    return None


def extract_clean_note_subject(raw_title: Optional[str]) -> str:
    """
    Extrae el asunto limpio de una página adicional de OneNote eliminando numeraciones
    previas ('04.', '5 -') y prefijos repetidos ('Nota 01 — ...') de forma idempotente.
    """
    text = " ".join((raw_title or "").strip().split())
    if not text:
        return "Mejora propuesta"
    for _ in range(3):
        prev = text
        m_can = _CANONICAL_NOTE_RE.match(text)
        if m_can:
            text = m_can.group(3).strip()
            continue
        m_num = _LEADING_NUM_RE.match(text)
        if m_num:
            text = m_num.group(2).strip()
        m_nota = _LEADING_NOTA_RE.match(text)
        if m_nota:
            text = m_nota.group(1).strip()
        if text == prev:
            break
    return text.strip(" —–-:") or "Mejora propuesta"


def format_numbered_note_page_title(page_num: int, note_index: int, raw_title: str) -> str:
    """
    Formatea una página adicional de OneNote como Nota numerada del proyecto:
    ejemplo: page_num=4, note_index=1 -> '04. Nota 01 — Estrategia de Integración IA'.
    """
    subject = extract_clean_note_subject(raw_title)
    return f"{int(page_num):02d}. Nota {int(note_index):02d} — {subject}"


def is_canonical_numbered_note_title(
    title: Optional[str],
    expected_page_num: Optional[int] = None,
    expected_note_index: Optional[int] = None,
) -> bool:
    clean = " ".join((title or "").strip().split())
    m = _CANONICAL_NOTE_RE.match(clean)
    if not m:
        return False
    p_num = int(m.group(1))
    n_idx = int(m.group(2))
    subj = m.group(3).strip()
    if not subj or _LEADING_NOTA_RE.match(subj):
        return False
    if expected_page_num is not None and p_num != int(expected_page_num):
        return False
    if expected_note_index is not None and n_idx != int(expected_note_index):
        return False
    return p_num >= 4 and n_idx >= 1


def sort_extra_pages_for_numbering(extra_pages: Sequence[dict]) -> List[dict]:
    """
    Ordena de forma determinista las páginas adicionales (fuera de 01, 02 y 03):
      1. Primero las que ya tenían prefijo numérico >= 04 en orden ascendente.
      2. A continuación las páginas sin numerar, por fecha de creación ascendente y título.
    """
    def _sort_key(page: dict) -> Tuple[int, int, str, str]:
        raw = " ".join((page.get("title") or "").strip().split())
        m = _LEADING_NUM_RE.match(raw)
        if m:
            num = int(m.group(1))
            if num >= 4:
                return (0, num, page.get("createdDateTime") or "", raw.lower())
        return (1, 9999, page.get("createdDateTime") or "", raw.lower())

    return sorted(list(extra_pages), key=_sort_key)


def validate_section_consistency(pages: Sequence[dict]) -> Dict[str, Any]:
    """
    Valida la consistencia de una sección de proyecto en OneNote:
      - Exactamente 1 página `01. Resumen del Proyecto`.
      - Exactamente 1 página `02. Cambios Introducidos`.
      - Exactamente 1 página `03. Notas y Mejoras Propuestas`.
      - Sin páginas vacías/sin título ni duplicadas.
      - Todas las demás páginas renombradas y numeradas correlativamente como
        `04. Nota 01 — ...`, `05. Nota 02 — ...`, etc.
    """
    issues: List[str] = []
    slot_pages: Dict[str, List[dict]] = {"01": [], "02": [], "03": []}
    untitled_ids: List[str] = []
    extra_pages: List[dict] = []
    seen_norm_titles: Dict[str, int] = {}

    for p in pages:
        raw_title = " ".join((p.get("title") or "").strip().split())
        if not raw_title:
            untitled_ids.append(p.get("id") or "")
            continue
        norm = _normalize_title(raw_title)
        seen_norm_titles[norm] = seen_norm_titles.get(norm, 0) + 1
        slot = _canonical_slot(raw_title)
        if slot in slot_pages:
            slot_pages[slot].append(p)
        elif slot == "04":
            # 04. Auditoría del Proyecto es un slot canónico reservado (no se renombra como Nota)
            continue
        else:
            extra_pages.append(p)

    if untitled_ids:
        issues.append(f"Existen {len(untitled_ids)} página(s) sin título.")

    expected_map = {
        "01": TITLE_SUMMARY,
        "02": TITLE_ACTIVITIES,
        "03": TITLE_NEXT_STEPS,
    }
    for slot_key, expected_title in expected_map.items():
        found = slot_pages[slot_key]
        if not found:
            issues.append(f"Falta la página base obligatoria '{expected_title}'.")
        else:
            if len(found) > 1:
                issues.append(f"Slot {slot_key} duplicado ({len(found)} páginas).")
            actual_title = " ".join((found[0].get("title") or "").strip().split())
            if actual_title != expected_title:
                issues.append(
                    f"Título no canónico en slot {slot_key}: '{actual_title}' (esperado '{expected_title}')."
                )

    for norm_t, count in seen_norm_titles.items():
        if count > 1:
            issues.append(f"Título duplicado '{norm_t}' ({count} repeticiones).")

    ordered_extra = sort_extra_pages_for_numbering(extra_pages)
    proposed_renames: List[Dict[str, str]] = []
    normalized_extra: List[Dict[str, Any]] = []
    for idx, ep in enumerate(ordered_extra, start=1):
        page_num = idx + 3
        current_title = " ".join((ep.get("title") or "").strip().split())
        target_title = format_numbered_note_page_title(page_num, idx, current_title)
        is_ok = is_canonical_numbered_note_title(current_title, expected_page_num=page_num, expected_note_index=idx)
        if not is_ok:
            issues.append(
                f"Página adicional '{current_title}' debe numerarse como nota: '{target_title}'."
            )
            proposed_renames.append({
                "page_id": ep.get("id") or "",
                "old_title": current_title,
                "new_title": target_title,
            })
        normalized_extra.append({
            "id": ep.get("id") or "",
            "old_title": current_title,
            "title": target_title if not is_ok else current_title,
            "clean_subject": extract_clean_note_subject(current_title),
            "page_num": page_num,
            "note_index": idx,
            "web_url": (ep.get("links") or {}).get("oneNoteWebUrl", {}).get("href", ""),
        })

    return {
        "consistent": len(issues) == 0,
        "issues": issues,
        "slots": {
            k: (slot_pages[k][0].get("title") if slot_pages[k] else None)
            for k in ("01", "02", "03")
        },
        "untitled_count": len(untitled_ids),
        "extra_notes_count": len(ordered_extra),
        "extra_notes": normalized_extra,
        "proposed_renames": proposed_renames,
    }


def ensure_explicit_title(html_content: str, expected_title: str) -> str:
    """Asegura que el HTML enviado a Graph API contiene un <title> explícito y no vacío."""
    clean_title = (expected_title or "").strip()
    if not clean_title:
        raise ValueError("El título de la página OneNote no puede estar vacío.")
    escaped_title = html.escape(clean_title)
    title_tag = f"<title>{escaped_title}</title>"

    if re.search(r"<title>.*?</title>", html_content, flags=re.IGNORECASE | re.DOTALL):
        return re.sub(
            r"<title>.*?</title>",
            title_tag,
            html_content,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
    if re.search(r"<head>", html_content, flags=re.IGNORECASE):
        return re.sub(
            r"<head>",
            f"<head>{title_tag}",
            html_content,
            count=1,
            flags=re.IGNORECASE,
        )
    if re.search(r"<html>", html_content, flags=re.IGNORECASE):
        return re.sub(
            r"<html>",
            f"<html><head>{title_tag}</head>",
            html_content,
            count=1,
            flags=re.IGNORECASE,
        )
    return f"<!DOCTYPE html><html><head>{title_tag}</head><body>{html_content}</body></html>"


def _normalize_github_url(remote: str) -> str:
    r = (remote or "").strip()
    if not r:
        return ""
    if r.startswith("git@github.com:"):
        r = "https://github.com/" + r[len("git@github.com:"):]
    if r.endswith(".git"):
        r = r[:-4]
    return r


def _get_git_remote_url(folder_path: Optional[str]) -> str:
    if not folder_path or not os.path.isdir(os.path.join(folder_path, ".git")):
        return ""
    try:
        res = subprocess.run(
            ["git", "-C", folder_path, "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=4,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode == 0:
            return _normalize_github_url(res.stdout.strip())
    except Exception:
        pass
    return ""


def _get_tailscale_serve_map() -> Tuple[Dict[int, str], str]:
    """Obtiene el mapa puerto_local -> URL HTTPS de `tailscale serve status` (con caché de 60s)."""
    now = time.time()
    if now - _TAILSCALE_SERVE_CACHE["ts"] < 60.0 and _TAILSCALE_SERVE_CACHE["ports"]:
        return _TAILSCALE_SERVE_CACHE["ports"], _TAILSCALE_SERVE_CACHE["domain"]

    ports: Dict[int, str] = {
        8002: "https://desktop-jepf068.tail371773.ts.net",
        8006: "https://desktop-jepf068.tail371773.ts.net:8443",
    }
    domain = "desktop-jepf068.tail371773.ts.net"
    try:
        res = subprocess.run(
            ["tailscale", "serve", "status"],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode == 0 and res.stdout:
            current_https = ""
            for line in res.stdout.splitlines():
                s = line.strip()
                m_https = re.match(r"^(https://[^\s]+)", s)
                if m_https:
                    current_https = m_https.group(1).rstrip("/")
                    m_dom = re.match(r"^https://([^:/]+)", current_https)
                    if m_dom:
                        domain = m_dom.group(1)
                elif "proxy" in s and current_https:
                    m_port = re.search(r":(\d+)", s)
                    if m_port:
                        ports[int(m_port.group(1))] = current_https
    except Exception:
        pass

    _TAILSCALE_SERVE_CACHE["ts"] = now
    _TAILSCALE_SERVE_CACHE["ports"] = ports
    _TAILSCALE_SERVE_CACHE["domain"] = domain
    return ports, domain


def collect_project_links(project: dict) -> Dict[str, Any]:
    """Recopila todos los enlaces relevantes del proyecto para `01. Resumen del Proyecto`."""
    folder = project.get("folder_path") or ""
    port = project.get("port")
    local_url = (project.get("url") or "").strip()
    if not local_url and port:
        local_url = f"http://localhost:{port}"

    github_url = (project.get("github_url") or "").strip() or _get_git_remote_url(folder)

    ts_ports, ts_domain = _get_tailscale_serve_map()
    tailscale_url = (project.get("tailscale_url") or "").strip()
    if not tailscale_url and port:
        try:
            p_int = int(port)
            if p_int in ts_ports:
                tailscale_url = ts_ports[p_int]
            elif local_url.startswith(("http://localhost", "http://127.0.0.1")):
                tailscale_url = f"https://{ts_domain} (vía Tailscale, puerto local {p_int})"
        except (TypeError, ValueError):
            pass

    onenote_url = (project.get("onenote_url") or "").strip()
    notebooklm_url = (project.get("notebooklm_url") or "").strip()

    associated_services: List[Dict[str, str]] = []
    proj_id = (project.get("id") or "").lower()
    if proj_id == "gestion_proyectos" or port == 8002:
        associated_services.append({"name": "JARVIS Móvil (PWA)", "url": f"{tailscale_url or local_url}/mobile"})
        associated_services.append({"name": "Swagger / OpenAPI", "url": f"{local_url}/docs"})
    elif proj_id == "automatizacion" or port == 5678:
        associated_services.append({"name": "n8n Workflows UI", "url": local_url or "http://127.0.0.1:5678"})
    elif proj_id == "energia_graficos":
        associated_services.append({"name": "Portal Energía (Favoritos, Grafana y Power BI)", "url": local_url or "http://localhost:8050"})
        associated_services.append({"name": "Grafana Dashboards", "url": "http://localhost:3000"})

    enlaces_json_path = os.path.join(folder, "docs", "ENLACES_RESUMEN.json") if folder else ""
    enlaces_list: List[Dict[str, Any]] = []
    if enlaces_json_path and os.path.exists(enlaces_json_path):
        try:
            with open(enlaces_json_path, "r", encoding="utf-8") as ef:
                loaded = json.load(ef)
                if isinstance(loaded, list):
                    enlaces_list = loaded
        except Exception as exc:
            logger.warning("No se pudo leer %s: %s", enlaces_json_path, exc)

    return {
        "github_url": github_url,
        "local_url": local_url,
        "tailscale_url": tailscale_url,
        "onenote_url": onenote_url,
        "notebooklm_url": notebooklm_url,
        "associated_services": associated_services,
        "enlaces_resumen": enlaces_list,
    }


def _link_cell(url: str, label: Optional[str] = None, empty_text: str = "No configurado") -> str:
    clean = (url or "").strip()
    if not clean:
        return f'<span style="color: #94a3b8;">{html.escape(empty_text)}</span>'
    if clean.startswith(("http://", "https://", "file:///")) and " " not in clean:
        text = html.escape(label or clean)
        return f'<a href="{html.escape(clean)}">{text}</a>'
    return html.escape(clean)


PROJECT_ECOSYSTEM_PROFILES: Dict[str, Dict[str, str]] = {
    "gestion_proyectos": {
        "objetivo": (
            "JARVIS (Proyecto Gestión / RobotOrganizador) es el centro de mando y orquestación "
            "multi-proyecto del ecosistema en el puerto local :8002. Centraliza la cola global de "
            "tareas, la ejecución autónoma con agentes de IA (Antigravity/Codex), la gestión de "
            "notas de proyecto y el seguimiento de hitos en tiempo real."
        ),
        "proposito": (
            "Existe para eliminar la dispersión operativa de gestionar diez proyectos simultáneos "
            "en carpetas, repositorios y servicios distintos. Resuelve la necesidad de planificar, "
            "priorizar y ejecutar trabajo técnico continuo con trazabilidad automática, sin perder "
            "el contexto entre sesiones ni depender de supervisión manual constante."
        ),
        "relaciones": (
            "Actúa como núcleo coordinador conectado con todos los proyectos del ecosistema: "
            "notifica hitos y recibe comandos mediante bots de Telegram, sincroniza de forma "
            "automática las secciones de OneNote y los cuadernos de NotebookLM, publica snapshots "
            "en GitHub, consume el catálogo y matriz de 2026_Proyecto_Gestion_Skills (:8005), "
            "se expone de forma segura por Tailscale HTTPS (Proyecto Remoto) e intercambia "
            "eventos y automatizaciones con n8n (:5678, Proyecto Automatización)."
        ),
    },
    "prospectiva": {
        "objetivo": (
            "Proyecto Prospectiva es el espacio de aprendizaje y análisis de prospectiva "
            "estratégica: fundamentos, metodologías (escenarios, horizon scanning, backcasting) "
            "y áreas de análisis para anticipar futuros posibles."
        ),
        "proposito": (
            "Existe para dotar de método riguroso la reflexión sobre el futuro, reuniendo "
            "aprendizaje, técnicas y casos de análisis en un repositorio trazable en lugar de "
            "ideas dispersas."
        ),
        "relaciones": (
            "Se gestiona desde la cola de tareas de JARVIS (:8002), documenta su estado en "
            "OneNote y NotebookLM, se versiona en GitHub y aplica las skills globales "
            "catalogadas en Proyecto Skills (:8005), con avisos de hitos por Telegram."
        ),
    },
    "organizador": {
        "objetivo": (
            "Proyecto Organizador (:8006) es la aplicación familiar de organización diaria para "
            "Papá, Mamá, Paula y Guille, optimizada para tablets Android y móviles. Gestiona "
            "rutinas diarias, calendario escolar (días con cole / sin cole), tareas del hogar, "
            "sistema de puntos y recompensas e integración de agenda."
        ),
        "proposito": (
            "Nace para sustituir listados en papel, recordatorios sueltos y calendarios "
            "fragmentados por una interfaz visual única, clara y motivadora para toda la familia. "
            "Resuelve el seguimiento diario de hábitos escolares y domésticos con reglas simples "
            "adaptadas a cada miembro."
        ),
        "relaciones": (
            "Se apoya en JARVIS (:8002) para la planificación y ejecución de mejoras, en "
            "Microsoft Graph / Outlook para la sincronización de calendarios y en OneNote, "
            "NotebookLM y GitHub para mantener su documentación viva. Además, puede servirse en "
            "tablets y móviles domésticos mediante Tailscale HTTPS (Proyecto Remoto) y apoyarse en "
            "flujos de n8n (:5678) y bots de Telegram para avisos familiares."
        ),
    },
    "automatizacion": {
        "objetivo": (
            "Proyecto Automatización es el hub central de flujos n8n (:5678), webhooks y robots "
            "transversales del ecosistema sobre la red Docker compartida ecosistema_net. Orquesta "
            "disparadores programados, integraciones HTTP y tareas repetitivas entre servicios "
            "locales y APIs externas."
        ),
        "proposito": (
            "Existe para desacoplar la lógica de automatización e integración entre aplicaciones "
            "sin duplicar scripts ni cronjobs dispersos en cada proyecto. Resuelve la necesidad "
            "de contar con un motor visual y auditable que conecte eventos, colas y notificaciones."
        ),
        "relaciones": (
            "Conecta directamente con JARVIS (:8002) vía webhooks y APIs de tareas, con Proyecto "
            "Energía Gráficos (ingesta ESIOS, TimescaleDB y alertas), con Proyecto Comentarista "
            "(flujos editoriales), con Proyecto Organizador (recordatorios) y con bots de "
            "Telegram. Su documentación y arquitectura se sincronizan con GitHub, OneNote, "
            "NotebookLM y el Gestor de Skills (:8005)."
        ),
    },
    "certificado_humano": {
        "objetivo": (
            "Proyecto Certificado Humano (Human Certified, puerto local :3001 y despliegue público "
            "en human-certified.vercel.app) es una plataforma web de verificación, certificación y "
            "auditoría de contenido creado por personas frente a contenido generado por IA."
        ),
        "proposito": (
            "Surge ante la creciente dificultad para distinguir trabajos auténticamente humanos en "
            "entornos académicos, editoriales y profesionales. Resuelve la necesidad de aportar "
            "trazabilidad verificable, sellos públicos de autoría y criterios transparentes de "
            "auditoría."
        ),
        "relaciones": (
            "Se gestiona y evoluciona desde la cola de tareas de JARVIS (:8002), mantiene su "
            "código y despliegues continuos vinculados a GitHub y Vercel, y sincroniza su estado "
            "documental en OneNote y NotebookLM. Sigue las skills globales de diseño y alineación "
            "catalogadas en Proyecto Skills (:8005) y recibe avisos de hitos por Telegram."
        ),
    },
    "reactor": {
        "objetivo": (
            "Proyecto Reactor (CRISOL ATÓMICO / CRISOL-1000, con visor público en "
            "crisol-atomico.vercel.app) es el proyecto de diseño conceptual, ingeniería, "
            "simulación y documentación técnica de un reactor nuclear modular de Generación IV "
            "de sales fundidas y ciclo cerrado."
        ),
        "proposito": (
            "Existe para estructurar con rigor de ingeniería un concepto energético avanzado, "
            "reuniendo cálculos térmicos, arquitectura de planta, análisis de seguridad y memoria "
            "visual en un repositorio unificado. Resuelve el reto de iterar especificaciones "
            "técnicas complejas con trazabilidad documental completa."
        ),
        "relaciones": (
            "Utiliza JARVIS (:8002) para coordinar entregas e hitos de documentación, se alinea "
            "1-a-1 entre GitHub, Vercel y las páginas numeradas de OneNote mediante la skill "
            "06_Alineacion_GitHub_OneNote, alimenta su cuaderno técnico en NotebookLM y aplica "
            "las skills de infografías y publicación gestionadas desde Proyecto Skills (:8005)."
        ),
    },
    "energia_graficos": {
        "objetivo": (
            "Proyecto Energía Gráficos (:3000) es la plataforma de captura, almacenamiento y "
            "visualización de series temporales del mercado eléctrico español (ESIOS/REE), "
            "respaldada por TimescaleDB/PostgreSQL en Docker y dashboards en Grafana."
        ),
        "proposito": (
            "Nace para disponer de histórico propio, limpio y consultable de precios, demanda y "
            "generación eléctrica sin depender de consultas manuales en portales externos. "
            "Resuelve la monitorización continua y la generación de gráficos analíticos listos "
            "para análisis y divulgación."
        ),
        "relaciones": (
            "Provee los gráficos y métricas energéticas que consume Proyecto Comentarista (:8000) "
            "para publicar hilos en X, automatiza sus ingestas con flujos de n8n (:5678, Proyecto "
            "Automatización) sobre ecosistema_net, reporta avances a JARVIS (:8002) y Telegram, "
            "y mantiene su documentación sincronizada en GitHub, OneNote y NotebookLM."
        ),
    },
    "videos": {
        "objetivo": (
            "Proyecto Videos (VideoStudio AI, puerto local :8001) es un estudio web integral para "
            "producir vídeos cortos verticales (TikTok, Reels, YouTube Shorts) a partir de libros "
            "y capítulos literarios con flujo Human-in-the-Loop."
        ),
        "proposito": (
            "Existe para reemplazar flujos frágiles repartidos entre bots y webhooks por una "
            "aplicación visual robusta que garantice consistencia de personajes, locución, "
            "subtítulos y montaje por escenas. Resuelve la producción ágil de narrativa "
            "audiovisual con control editorial en cada paso."
        ),
        "relaciones": (
            "Orquesta su evolución y tareas desde JARVIS (:8002), puede conectarse con "
            "automatizaciones de n8n (:5678) y notificaciones de Telegram, es accesible de forma "
            "remota mediante Tailscale (Proyecto Remoto), y sincroniza sus especificaciones y "
            "cambios con GitHub, OneNote, NotebookLM y el catálogo de Proyecto Skills (:8005)."
        ),
    },
    "comentarista": {
        "objetivo": (
            "Proyecto Comentarista (:8000) es el asistente editorial de escritorio para redactar, "
            "refinar y previsualizar publicaciones e hilos para X (Twitter) y redes sociales con "
            "apoyo de inteligencia artificial y datos visuales."
        ),
        "proposito": (
            "Nace para eliminar la fricción entre detectar un dato relevante del mercado o una "
            "idea y transformarlo en un hilo claro, verificado y bien maquetado. Resuelve la "
            "preparación rápida de contenido divulgativo manteniendo tono consistente y vista "
            "previa fiel."
        ),
        "relaciones": (
            "Integra gráficos generados por Proyecto Energía Gráficos (:3000, Grafana y "
            "TimescaleDB), puede apoyarse en flujos de n8n (:5678, Proyecto Automatización) para "
            "programación o alertas, recibe mejoras planificadas desde JARVIS (:8002) y Telegram, "
            "y mantiene alineados su repositorio en GitHub, OneNote y NotebookLM."
        ),
    },
    "remoto": {
        "objetivo": (
            "Proyecto Remoto es la infraestructura de acceso, monitorización y control remoto del "
            "PC de desarrollo desde tablet y smartphone mediante Tailscale HTTPS, PWA móvil, RDP, "
            "SSH y pasarelas seguras sin abrir puertos en el router."
        ),
        "proposito": (
            "Existe para permitir trabajar, revisar servicios locales, aprobar tareas y enviar "
            "instrucciones a los agentes de IA desde cualquier lugar con seguridad cifrada de "
            "extremo a extremo. Resuelve la movilidad operativa sin sacrificar el control sobre "
            "el entorno local."
        ),
        "relaciones": (
            "Da conectividad HTTPS externa a JARVIS (:8002, incluida su PWA móvil), Proyecto "
            "Organizador (:8006), Proyecto Skills (:8005), n8n (:5678), Grafana (:3000) y el "
            "resto de puertos locales del ecosistema, combinándose con bots de Telegram, GitHub, "
            "OneNote y NotebookLM para supervisión continua."
        ),
    },
    "gestion_skills": {
        "objetivo": (
            "Proyecto Skills (Gestor de Skills, puerto local :8005) es la aplicación web de "
            "inventario, documentación y gobierno del catálogo compartido "
            "0000_Utilidades/01_Skills, junto con la matriz de uso por proyecto y el radar de "
            "nuevas skills y servidores MCP en GitHub."
        ),
        "proposito": (
            "Surge para evitar que las instrucciones reutilizables, estándares (como el ancho "
            "1080 px de OneNote o el alta de proyectos) y servidores MCP queden dispersos o "
            "desactualizados. Resuelve la estandarización y reutilización transversal del "
            "conocimiento operativo entre todos los agentes y proyectos."
        ),
        "relaciones": (
            "Lee directamente los documentos PROCESO_PROYECTO.md de los 10 proyectos para trazar "
            "qué skills usa cada uno, alimenta los protocolos que ejecuta JARVIS (:8002), se "
            "expone por Tailscale HTTPS (Proyecto Remoto), y mantiene sincronizados sus cambios "
            "con GitHub, OneNote, NotebookLM y notificaciones de Telegram."
        ),
    },
}


def get_project_ecosystem_profile(project: dict) -> Dict[str, str]:
    """Devuelve los 3 párrafos estructurados (objetivo, propósito, relaciones) de un proyecto."""
    pid = (project.get("id") or "").strip()
    if pid in PROJECT_ECOSYSTEM_PROFILES:
        return PROJECT_ECOSYSTEM_PROFILES[pid]
    name = (project.get("name") or "Este proyecto").strip()
    desc = (project.get("description") or "Proyecto integrado en el ecosistema de desarrollo.").strip()
    return {
        "objetivo": f"{name} tiene como objetivo principal: {desc}",
        "proposito": (
            "Existe para resolver una necesidad específica dentro del entorno de trabajo local "
            "de forma estructurada, automatizable y mantenible."
        ),
        "relaciones": (
            "Se coordina con JARVIS (:8002) para tareas e hitos, reporta avances por Telegram y "
            "mantiene sincronizada su documentación en GitHub, OneNote y NotebookLM siguiendo las "
            "skills globales de Proyecto Skills (:8005)."
        ),
    }


def build_ecosystem_narrative_html(project: dict) -> str:
    """Construye el bloque HTML (1080 px) con objetivo, propósito y relaciones en el ecosistema."""
    profile = get_project_ecosystem_profile(project)
    objetivo = html.escape(profile["objetivo"])
    proposito = html.escape(profile["proposito"])
    relaciones = html.escape(profile["relaciones"])
    return f"""
  <h2>🎯 Objetivo, Propósito y Relaciones en el Ecosistema</h2>
  <table border="1" cellpadding="10" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; background-color: #f8fafc;">
    <tr>
      <td width="1080" style="width: 1080px; line-height: 1.55;">
        <p style="margin: 0 0 10px 0;"><b>Qué es y objetivo:</b> {objetivo}</p>
        <p style="margin: 0 0 10px 0;"><b>Por qué existe:</b> {proposito}</p>
        <p style="margin: 0;"><b>Relaciones en el ecosistema:</b> {relaciones}</p>
      </td>
    </tr>
  </table>"""


def build_summary_page_html(
    project: dict,
    total_tasks: int,
    completed_tasks_list: Sequence[dict],
    links: Optional[Dict[str, Any]] = None,
) -> str:
    """Genera el HTML estándar 1080 px para `01. Resumen del Proyecto` con TODOS los links."""
    completed_tasks = len(completed_tasks_list)
    pct = int(round((completed_tasks / total_tasks) * 100)) if total_tasks > 0 else 0
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    name = html.escape(project.get("name") or "Proyecto")
    icon = project.get("icon") or "📁"
    cat = html.escape(project.get("category") or "General")
    desc = html.escape(project.get("description") or "")
    folder = (project.get("folder_path") or "").replace("\\", "/")
    docs_folder = f"{folder}/docs" if folder else ""
    val_folder = f"{folder}/validacion" if folder else ""
    port_val = str(project.get("port")) if project.get("port") else "N/A"

    if links is None:
        links = collect_project_links(project)

    local_url = links.get("local_url") or ""
    github_url = links.get("github_url") or ""
    tailscale_url = links.get("tailscale_url") or ""
    onenote_url = links.get("onenote_url") or ""
    notebooklm_url = links.get("notebooklm_url") or ""
    assoc_services = links.get("associated_services") or []
    enlaces_list = links.get("enlaces_resumen") or []

    assoc_html = "—"
    if assoc_services:
        parts = []
        for svc in assoc_services:
            s_name = html.escape(svc.get("name", "Servicio"))
            s_url = (svc.get("url") or "").strip()
            if s_url.startswith(("http://", "https://")):
                parts.append(f'<b>{s_name}:</b> <a href="{html.escape(s_url)}">{html.escape(s_url)}</a>')
            else:
                parts.append(f"<b>{s_name}:</b> {html.escape(s_url)}")
        assoc_html = "<br />".join(parts)

    enlaces_html = ""
    if enlaces_list:
        rows_e = ""
        for idx_e, item in enumerate(enlaces_list):
            bg_e = "#f8fafc" if idx_e % 2 == 1 else "#ffffff"
            nom = html.escape(item.get("nombre", ""))
            dsc = html.escape(item.get("descripcion", ""))
            upub = item.get("url_publica", "")
            tpub = html.escape(item.get("texto_publico", "Abrir online"))
            rloc = (item.get("ruta_local", "") or "").replace("\\", "/")
            pub_cell = f'<a href="{html.escape(upub)}"><b>{tpub}</b></a>' if upub else "—"
            loc_cell = f'<a href="file:///{html.escape(rloc)}">Abrir local</a>' if rloc else "—"
            rows_e += f"""
    <tr style="background-color: {bg_e};">
      <td><b>{nom}</b><br /><span style="color: #64748b; font-size: 9pt;">{dsc}</span></td>
      <td>{pub_cell}</td>
      <td>{loc_cell}</td>
    </tr>"""
        enlaces_html = f"""
  <br />
  <h2>📦 Entregables y Web Pública (ENLACES_RESUMEN.json)</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1;">
    <tr style="background-color: #0f172a; color: #ffffff;">
      <th width="560" style="width: 560px;">Entregable / Recurso</th>
      <th width="320" style="width: 320px;">Enlace Online 24/7</th>
      <th width="200" style="width: 200px;">Acceso Local (PC)</th>
    </tr>{rows_e}
  </table>"""

    narrative_html = build_ecosystem_narrative_html(project)

    return f"""<!DOCTYPE html>
<html>
<head><title>{TITLE_SUMMARY}</title></head>
<body style="font-family: Calibri, sans-serif; font-size: 11pt; color: #1e293b;">
  <div style="position:absolute;left:48px;top:48px;width:1120px;">
  <h1 style="color: #4f46e5;">{icon} {name} - Resumen General</h1>
  <p style="color: #64748b;"><em>Sincronizado desde JARVIS (Robot de Gestión de Proyectos): {now_str}</em></p>
  <hr />{narrative_html}
  <br />
  <h2>📌 Ficha Técnica del Proyecto</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1;">
    <tr>
      <td width="240" style="background-color: #f1f5f9; font-weight: bold; width: 240px;">Categoría</td>
      <td width="840" style="width: 840px;">{cat}</td>
    </tr>
    <tr>
      <td style="background-color: #f1f5f9; font-weight: bold;">Descripción y Objetivo</td>
      <td>{desc}</td>
    </tr>
    <tr>
      <td style="background-color: #f1f5f9; font-weight: bold;">Carpeta Local (OneDrive)</td>
      <td><a href="file:///{html.escape(folder)}">{html.escape(folder)}</a></td>
    </tr>
    <tr>
      <td style="background-color: #f1f5f9; font-weight: bold;">Puerto Local</td>
      <td><code>{port_val}</code></td>
    </tr>
    <tr>
      <td style="background-color: #f1f5f9; font-weight: bold;">Progreso de Hitos</td>
      <td><b>{pct}% completado</b> ({completed_tasks} de {total_tasks} tareas finalizadas)</td>
    </tr>
  </table>
  <br />
  <h2>🔗 Enlaces del Ecosistema y Accesos</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1;">
    <tr style="background-color: #0f172a; color: #ffffff;">
      <th width="240" style="width: 240px;">Plataforma / Canal</th>
      <th width="840" style="width: 840px;">URL / Enlace Directo</th>
    </tr>
    <tr>
      <td width="240" style="background-color: #f8fafc; font-weight: bold; width: 240px;">🐙 GitHub (Repositorio)</td>
      <td width="840" style="width: 840px;">{_link_cell(github_url)}</td>
    </tr>
    <tr>
      <td style="background-color: #f8fafc; font-weight: bold;">💻 URL Local</td>
      <td>{_link_cell(local_url)}</td>
    </tr>
    <tr>
      <td style="background-color: #f8fafc; font-weight: bold;">🔒 URL Tailscale HTTPS</td>
      <td>{_link_cell(tailscale_url, empty_text="Sin servicio Tailscale activo")}</td>
    </tr>
    <tr>
      <td style="background-color: #f8fafc; font-weight: bold;">📓 OneNote (Sección)</td>
      <td>{_link_cell(onenote_url, label="Abrir sección en OneNote")}</td>
    </tr>
    <tr>
      <td style="background-color: #f8fafc; font-weight: bold;">📘 NotebookLM (Cuaderno)</td>
      <td>{_link_cell(notebooklm_url, label="Abrir cuaderno en NotebookLM")}</td>
    </tr>
    <tr>
      <td style="background-color: #f8fafc; font-weight: bold;">⚙️ Servicios Asociados</td>
      <td>{assoc_html}</td>
    </tr>
  </table>{enlaces_html}
  <br />
  <h2>📂 Accesos Directos y Estructura Estándar</h2>
  <ul>
    <li><b>Documentación (/docs):</b> <a href="file:///{html.escape(docs_folder)}">Abrir carpeta /docs</a></li>
    <li><b>Validación Técnica (/validacion):</b> <a href="file:///{html.escape(val_folder)}">Abrir carpeta /validacion</a></li>
    <li><b>Skills Globales:</b> <a href="file:///d:/OneDrive/04_Desarrollo_proyectos/0000_Utilidades/01_Skills">0000_Utilidades/01_Skills</a></li>
  </ul>
  </div>
</body>
</html>"""


def build_activities_page_html(
    project: dict,
    completed_tasks: Sequence[dict],
    in_progress_tasks: Sequence[dict],
    pending_tasks: Sequence[dict],
) -> str:
    """Genera el HTML estándar 1080 px para `02. Listado de Actividades`."""
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    name = html.escape(project.get("name") or "Proyecto")
    comp_total = len(completed_tasks)

    rows_html = ""
    for idx_zero, t in enumerate(completed_tasks):
        hist_num = comp_total - idx_zero
        num_label = f"#{hist_num}" + (" 🆕" if idx_zero == 0 else "")
        comp_time = ""
        if t.get("completed_at"):
            try:
                dt = datetime.fromisoformat(t["completed_at"])
                comp_time = f'<br /><span style="color: #059669; font-size: 8.5pt;">🕒 {dt.strftime("%d/%m/%Y %H:%M")}</span>'
            except Exception:
                comp_time = f'<br /><span style="color: #059669; font-size: 8.5pt;">🕒 {html.escape(str(t["completed_at"])[:16])}</span>'
        st_badge = f"✅ Completada{comp_time}"
        bg = "#ecfdf5"

        title = html.escape(t.get("title") or "")
        desc = html.escape(t.get("description") or "")
        prio = html.escape((t.get("priority") or "media").upper())
        m_desc = html.escape(t.get("milestone_description") or t.get("milestone_target") or "Validación manual")
        m_res = html.escape(t.get("milestone_result") or "-")

        rows_html += f"""
    <tr style="background-color: {bg};">
      <td style="text-align: center; font-weight: bold; color: #047857;">{num_label}</td>
      <td><b>{title}</b><br /><span style="color: #475569; font-size: 9.5pt;">{desc}</span></td>
      <td>{st_badge}</td>
      <td style="text-align: center;">{prio}</td>
      <td>{m_desc}</td>
      <td>{m_res}</td>
    </tr>"""

    for idx_pend, t in enumerate(list(in_progress_tasks) + list(pending_tasks), 1):
        status = t.get("status")
        if status == "in_progress":
            st_badge = "⏳ En Progreso"
            bg = "#fffbeb"
            num_label = f"⏳ P{idx_pend}"
        else:
            st_badge = "⬜ Pendiente"
            bg = "#f8fafc"
            num_label = f"⬜ P{idx_pend}"

        title = html.escape(t.get("title") or "")
        desc = html.escape(t.get("description") or "")
        prio = html.escape((t.get("priority") or "media").upper())
        m_desc = html.escape(t.get("milestone_description") or t.get("milestone_target") or "Validación manual")
        m_res = html.escape(t.get("milestone_result") or "-")

        rows_html += f"""
    <tr style="background-color: {bg};">
      <td style="text-align: center; font-weight: bold; color: #64748b;">{num_label}</td>
      <td><b>{title}</b><br /><span style="color: #475569; font-size: 9.5pt;">{desc}</span></td>
      <td>{st_badge}</td>
      <td style="text-align: center;">{prio}</td>
      <td>{m_desc}</td>
      <td>{m_res}</td>
    </tr>"""

    if not rows_html:
        rows_html = """
    <tr>
      <td colspan="6" style="text-align: center; color: #64748b; padding: 12px;">
        No hay actividades registradas aún para este proyecto.
      </td>
    </tr>"""

    return f"""<!DOCTYPE html>
<html>
<head><title>{TITLE_ACTIVITIES}</title></head>
<body style="font-family: Calibri, sans-serif; font-size: 11pt; color: #1e293b;">
  <div style="position:absolute;left:48px;top:48px;width:1120px;">
  <h1 style="color: #4f46e5;">🛠️ Cambios Introducidos y Actividades - {name}</h1>
  <p style="color: #64748b;"><em>Sincronizado con JARVIS ({now_str}) — Orden inverso: de último cambio introducido (#{comp_total}) a primero histórico (#1)</em></p>
  <hr />
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1;">
    <thead>
      <tr style="background-color: #e2e8f0; font-weight: bold;">
        <th width="65" style="width: 65px;">Hito #</th>
        <th width="255" style="width: 255px;">Actividad / Tarea</th>
        <th width="110" style="width: 110px;">Estado</th>
        <th width="80" style="width: 80px;">Prioridad</th>
        <th width="260" style="width: 260px;">Criterio de Éxito / Hito</th>
        <th width="310" style="width: 310px;">Resultado Registrado</th>
      </tr>
    </thead>
    <tbody>
      {rows_html}
    </tbody>
  </table>
  </div>
</body>
</html>"""


def _strip_html_fragment(fragment: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", fragment or "")
    txt = html.unescape(txt)
    return " ".join(txt.split()).strip()


def _truncate_text(text: str, max_chars: int) -> str:
    clean = " ".join((text or "").split()).strip()
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 1].rstrip(" ,;:-") + "…"


def _is_boilerplate_note_line(line: str, norm_title: str = "", norm_subject: str = "") -> bool:
    low = _normalize_title(line)
    if not low:
        return True
    if low.startswith("mejora propuesta importada de onenote"):
        return True
    if low.startswith("enlace onenote:"):
        return True
    if low.startswith("http://") or low.startswith("https://"):
        return True
    if norm_title and low == norm_title:
        return True
    if norm_subject and low == norm_subject:
        return True
    return False


def extract_note_summary_and_proposals(
    raw_content: str,
    title: str = "",
    max_summary_chars: int = 260,
    max_proposals: int = 4,
) -> Dict[str, Any]:
    """
    Extrae un resumen conciso y la lista de propuestas clave a partir del HTML
    de una hoja de nota OneNote (04+) o del contenido textual guardado en `project_notes`.
    """
    raw = (raw_content or "").strip()
    if not raw:
        return {"summary": "", "proposals": []}

    norm_title = _normalize_title(title)
    norm_subject = _normalize_title(extract_clean_note_subject(title)) if title else ""

    proposals: List[str] = []
    seen_prop_keys: set = set()

    def _add_proposal(candidate: str) -> None:
        if len(proposals) >= max_proposals:
            return
        cleaned = re.sub(r"^\s*(?:[-•*▪▫▸►]+|\d+[\.\)])\s*", "", (candidate or "").strip())
        cleaned = _truncate_text(cleaned, 145)
        if not cleaned or len(cleaned) < 6:
            return
        if _is_boilerplate_note_line(cleaned, norm_title=norm_title, norm_subject=norm_subject):
            return
        key = _normalize_title(cleaned)
        if key in seen_prop_keys:
            return
        seen_prop_keys.add(key)
        proposals.append(cleaned)

    is_html = bool(re.search(r"<[a-zA-Z][^>]*>", raw))
    if is_html:
        body = re.sub(r"<head\b[^>]*>.*?</head>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
        body = re.sub(r"<style\b[^>]*>.*?</style>", " ", body, flags=re.IGNORECASE | re.DOTALL)
        body = re.sub(r"<script\b[^>]*>.*?</script>", " ", body, flags=re.IGNORECASE | re.DOTALL)

        # 1. Elementos explicitos de propuestas/tareas en HTML (to-do y listas <li>)
        for m in re.finditer(
            r"<(?:p|div)[^>]*data-tag=['\"]to-do['\"][^>]*>(.*?)</(?:p|div)>",
            body,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            _add_proposal(_strip_html_fragment(m.group(1)))

        for m in re.finditer(r"<li\b[^>]*>(.*?)</li>", body, flags=re.IGNORECASE | re.DOTALL):
            _add_proposal(_strip_html_fragment(m.group(1)))

        plain_text = extract_plain_excerpt_from_onenote_html(body, max_chars=2400)
    else:
        plain_text = raw

    lines: List[str] = []
    for ln in plain_text.splitlines():
        clean_ln = " ".join(ln.split()).strip()
        if not clean_ln:
            continue
        if _is_boilerplate_note_line(clean_ln, norm_title=norm_title, norm_subject=norm_subject):
            continue
        lines.append(clean_ln)

    # 2. Viñetas o líneas con lenguaje de propuesta si aún faltan propuestas
    proposal_verb_re = re.compile(
        r"\b(propon\w*|mejor\w*|añad\w*|agreg\w*|implement\w*|crea\w*|integr\w*|automatiz\w*|optimiz\w*|refactor\w*|revis\w*|unific\w*|habilit\w*|soport\w*|permit\w*|incluir|usar|definir|mostrar)\b",
        flags=re.IGNORECASE,
    )
    for ln in lines:
        if re.match(r"^\s*(?:[-•*▪▫▸►]+|\d+[\.\)])\s+", ln):
            _add_proposal(ln)

    if len(proposals) < max_proposals:
        for ln in lines:
            if proposal_verb_re.search(ln):
                _add_proposal(ln)

    # 3. Resumen ejecutivo: priorizar líneas descriptivas (no redundantes con el título)
    summary_parts: List[str] = []
    total_len = 0
    for ln in lines:
        clean_ln = re.sub(r"^\s*(?:[-•*▪▫▸►]+|\d+[\.\)])\s*", "", ln).strip()
        if not clean_ln:
            continue
        if summary_parts and _normalize_title(clean_ln) == _normalize_title(summary_parts[-1]):
            continue
        sep = " · " if summary_parts else ""
        if total_len + len(sep) + len(clean_ln) > max_summary_chars:
            if not summary_parts:
                summary_parts.append(_truncate_text(clean_ln, max_summary_chars))
            break
        summary_parts.append(clean_ln)
        total_len += len(sep) + len(clean_ln)
        if len(summary_parts) >= 3:
            break

    summary = " · ".join(summary_parts).strip()

    # Si solo había una frase idéntica en summary y proposals, evitar duplicarla visualmente
    if len(proposals) == 1 and _normalize_title(proposals[0]) == _normalize_title(summary):
        proposals = []

    return {
        "summary": summary,
        "proposals": proposals,
    }


def enrich_extra_onenote_notes(
    extra_notes: Sequence[dict],
    notes: Optional[Sequence[dict]] = None,
    api=None,
    html_cache: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """
    Enriquece la lista de páginas de notas adicionales de OneNote (04+) con:
      - `summary`: resumen de lo que contiene la hoja.
      - `proposals`: lista de propuestas/acciones clave contenidas en la hoja.
      - `status` / `converted_task_id`: estado enlazado desde `project_notes` de JARVIS.
    """
    notes_by_subject: Dict[str, dict] = {}
    for n in notes or []:
        subj_key = _normalize_title(extract_clean_note_subject(n.get("title")))
        if subj_key and subj_key not in notes_by_subject:
            notes_by_subject[subj_key] = n

    cache = html_cache if html_cache is not None else {}
    enriched: List[Dict[str, Any]] = []

    for idx_ep, raw_ep in enumerate(extra_notes or [], start=1):
        ep = dict(raw_ep)
        pid = ep.get("id") or ""
        ep_title = ep.get("title") or format_numbered_note_page_title(idx_ep + 3, idx_ep, ep.get("clean_subject") or "")
        clean_subj = extract_clean_note_subject(ep.get("clean_subject") or ep_title)
        subj_key = _normalize_title(clean_subj)
        linked_note = notes_by_subject.get(subj_key)

        if linked_note:
            ep.setdefault("status", linked_note.get("status") or "active")
            ep.setdefault("converted_task_id", linked_note.get("converted_task_id"))
        else:
            ep.setdefault("status", "active")

        has_summary = bool((ep.get("summary") or "").strip())
        has_proposals = bool(ep.get("proposals"))

        if not has_summary and not has_proposals:
            raw_source = ""
            if pid and pid in cache:
                raw_source = cache[pid]
            elif api is not None and pid and hasattr(api, "get_page_content"):
                try:
                    fetched = api.get_page_content(pid)
                    if fetched:
                        cache[pid] = fetched
                        raw_source = fetched
                except Exception as exc:
                    logger.debug("No se pudo leer contenido HTML de hoja OneNote %s: %s", pid, exc)

            parsed = extract_note_summary_and_proposals(raw_source, title=ep_title) if raw_source else {"summary": "", "proposals": []}
            if not parsed["summary"] and not parsed["proposals"] and linked_note:
                parsed = extract_note_summary_and_proposals(linked_note.get("content") or "", title=ep_title)

            ep["summary"] = parsed["summary"]
            ep["proposals"] = parsed["proposals"]
        else:
            ep["summary"] = (ep.get("summary") or "").strip()
            ep["proposals"] = list(ep.get("proposals") or [])

        enriched.append(ep)

    return enriched


def build_next_steps_page_html(
    project: dict,
    in_progress_tasks: Sequence[dict],
    pending_tasks: Sequence[dict],
    notes: Optional[Sequence[dict]] = None,
    title: str = TITLE_NEXT_STEPS,
    extra_onenote_notes: Optional[Sequence[dict]] = None,
) -> str:
    """
    Genera el HTML estándar 1080 px para `03. Notas y Mejoras Propuestas` sincronizado con JARVIS.
    Prioriza:
      1. Resumen ejecutivo del resto de hojas de notas (04+) con su contenido y propuestas clave.
      2. Notas y mejoras propuestas registradas en JARVIS (voz, texto, OneNote).
      3. Estado actual de las tareas del proyecto (en progreso y pendientes).
    """
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    name = html.escape(project.get("name") or "Proyecto")
    icon = project.get("icon") or "🚀"
    desc = html.escape(project.get("description") or "Sin descripción definida.")
    cat = html.escape(project.get("category") or "General")

    notes_list = list(notes or [])
    active_tasks = list(in_progress_tasks) + list(pending_tasks)

    # Enriquecer hojas de notas 04+ con resumen y propuestas (o derivar de notas source='onenote' si no se pasaron)
    enriched_extra: List[Dict[str, Any]] = []
    if extra_onenote_notes:
        enriched_extra = enrich_extra_onenote_notes(extra_onenote_notes, notes=notes_list, api=None)
    else:
        onenote_only = [n for n in notes_list if (n.get("source") or "").lower() == "onenote"]
        for idx_on, n in enumerate(onenote_only, start=1):
            parsed = extract_note_summary_and_proposals(n.get("content") or "", title=n.get("title") or "")
            enriched_extra.append({
                "id": f"note-{n.get('id', idx_on)}",
                "title": format_numbered_note_page_title(idx_on + 3, idx_on, n.get("title") or f"Nota {idx_on:02d}"),
                "clean_subject": extract_clean_note_subject(n.get("title") or ""),
                "page_num": idx_on + 3,
                "note_index": idx_on,
                "web_url": "",
                "status": n.get("status") or "active",
                "converted_task_id": n.get("converted_task_id"),
                "summary": parsed["summary"],
                "proposals": parsed["proposals"],
            })

    # Contadores para el resumen ejecutivo superior
    extra_count = len(enriched_extra)
    active_notes_count = sum(1 for n in notes_list if (n.get("status") or "active").lower() == "active")
    converted_notes_count = sum(1 for n in notes_list if (n.get("status") or "").lower() == "converted")
    in_progress_count = len(in_progress_tasks)
    pending_count = len(pending_tasks)

    # 1. Tabla principal: Resumen del resto de hojas de notas (04+) y sus propuestas
    if enriched_extra:
        ep_rows = ""
        for idx_ep, ep in enumerate(enriched_extra, 1):
            bg_ep = "#ffffff" if idx_ep % 2 == 1 else "#f8fafc"
            note_idx = int(ep.get("note_index") or idx_ep)
            ep_title = html.escape(ep.get("title") or f"{note_idx + 3:02d}. Nota {note_idx:02d}")
            ep_url = (ep.get("web_url") or "").strip()
            ep_link = (
                f'<br /><a href="{html.escape(ep_url)}" style="font-size: 9pt;">Abrir hoja ↗</a>'
                if ep_url
                else ""
            )
            ep_status = (ep.get("status") or "active").lower()
            if ep_status == "converted":
                ep_st_badge = '<span style="color: #047857; font-size: 8.5pt;">✅ En tarea</span>'
            elif ep_status == "archived":
                ep_st_badge = '<span style="color: #64748b; font-size: 8.5pt;">📦 Archivada</span>'
            else:
                ep_st_badge = '<span style="color: #b45309; font-size: 8.5pt;">💡 Propuesta</span>'

            ep_summary = (ep.get("summary") or "").strip()
            ep_proposals = [p for p in (ep.get("proposals") or []) if (p or "").strip()]

            detail_parts: List[str] = []
            if ep_summary:
                detail_parts.append(f"<span>{html.escape(ep_summary)}</span>")
            if ep_proposals:
                prop_items = "".join(
                    f'<li style="margin: 2px 0;">{html.escape(prop)}</li>'
                    for prop in ep_proposals
                )
                detail_parts.append(
                    f'<div style="margin-top: 6px;"><b style="color: #312e81; font-size: 9.5pt;">Propuestas clave:</b>'
                    f'<ul style="margin: 4px 0 0 18px; padding: 0;">{prop_items}</ul></div>'
                )
            if not detail_parts:
                detail_parts.append(
                    '<span style="color: #64748b; font-style: italic;">Hoja de nota registrada sin texto resumible todavía.</span>'
                )

            ep_rows += f"""
      <tr style="background-color: {bg_ep};">
        <td width="150" style="width: 150px; text-align: center; vertical-align: top;">
          <b style="color: #4f46e5;">Nota {note_idx:02d}</b><br />{ep_st_badge}{ep_link}
        </td>
        <td width="230" style="width: 230px; vertical-align: top;"><b>{ep_title}</b></td>
        <td width="700" style="width: 700px; vertical-align: top;">{"".join(detail_parts)}</td>
      </tr>"""
    else:
        ep_rows = """
      <tr>
        <td colspan="3" style="text-align: center; color: #64748b; font-style: italic; padding: 12px;">
          No hay hojas adicionales de notas (04+) en esta sección todavía. Cuando añadas hojas 04+, aparecerá aquí automáticamente el resumen de su contenido y propuestas.
        </td>
      </tr>"""

    # 2. Tabla de notas rápidas y mejoras registradas en JARVIS
    notes_rows = ""
    if notes_list:
        for idx_n, n in enumerate(notes_list, 1):
            bg_n = "#ffffff" if idx_n % 2 == 1 else "#f8fafc"
            src = (n.get("source") or "text").lower()
            if src == "voice":
                src_badge = "🎤 Voz"
            elif src == "audit":
                src_badge = "🔍 Auditoría"
            elif src == "onenote":
                src_badge = "📓 OneNote"
            else:
                src_badge = "📝 Texto"
            st = (n.get("status") or "active").lower()
            if st == "converted":
                st_label = "✅ Convertida en tarea"
            elif st == "archived":
                st_label = "📦 Archivada"
            else:
                st_label = "💡 Mejora propuesta"
            n_title = html.escape(n.get("title") or f"Nota {idx_n:02d}")
            n_content = html.escape(n.get("content") or "").replace("\n", "<br />")
            n_date = ""
            if n.get("created_at"):
                try:
                    dt = datetime.fromisoformat(n["created_at"])
                    n_date = dt.strftime("%d/%m/%Y %H:%M")
                except Exception:
                    n_date = str(n["created_at"])[:16]
            notes_rows += f"""
      <tr style="background-color: {bg_n};">
        <td width="130" style="width: 130px; text-align: center;"><b>#{idx_n:02d}</b><br />{src_badge}<br /><span style="font-size: 8.5pt; color: #64748b;">{html.escape(n_date)}</span></td>
        <td width="250" style="width: 250px;"><b>{n_title}</b></td>
        <td width="540" style="width: 540px;">{n_content}</td>
        <td width="160" style="width: 160px; text-align: center;">{st_label}</td>
      </tr>"""
    else:
        notes_rows = """
      <tr>
        <td colspan="4" style="text-align: center; color: #64748b; font-style: italic; padding: 12px;">
          No hay notas ni mejoras propuestas guardadas en JARVIS para este proyecto todavía.
        </td>
      </tr>"""

    # 3. Tabla de estado actual de las tareas (en progreso y pendientes)
    steps_rows = ""
    if active_tasks:
        for t in active_tasks:
            t_title = html.escape(t.get("title") or "")
            t_desc = html.escape(t.get("description") or "")
            t_prio = html.escape((t.get("priority") or "media").upper())
            is_ip = t.get("status") == "in_progress"
            st_badge = "⏳ En Progreso" if is_ip else "⬜ Pendiente"
            bg = "#fffbeb" if is_ip else "#f8fafc"
            color = "#b45309" if is_ip else "#475569"
            steps_rows += f"""
      <tr style="background-color: {bg};">
        <td width="140" style="width: 140px; text-align: center; font-weight: bold; color: {color};">{st_badge}</td>
        <td width="840" style="width: 840px;"><b>{t_title}</b><br /><span style="color: #64748b; font-size: 9.5pt;">{t_desc}</span></td>
        <td width="100" style="width: 100px; text-align: center; font-weight: bold;">{t_prio}</td>
      </tr>"""
    else:
        steps_rows = """
      <tr>
        <td colspan="3" style="text-align: center; color: #64748b; font-style: italic; padding: 12px;">
          Actualmente no hay tareas en progreso ni pendientes en la cola.
        </td>
      </tr>"""

    return f"""<!DOCTYPE html>
<html>
<head><title>{html.escape(title)}</title></head>
<body style="font-family: Calibri, sans-serif; font-size: 11pt; color: #1e293b; line-height: 1.5;">
  <div style="position:absolute;left:48px;top:48px;width:1120px;">
  <h1 style="color: #4f46e5; margin-bottom: 4px;">{icon} {name} — Notas y Mejoras Propuestas</h1>
  <p style="color: #64748b; margin-top: 0;"><em>Resumen de hojas de notas (04+), propuestas y estado actual de tareas — Sincronizado desde JARVIS: {now_str}</em></p>
  <hr style="border: 0; border-top: 2px solid #e2e8f0; margin: 15px 0;" />

  <div style="background-color: #f8fafc; border-left: 4px solid #4f46e5; padding: 12px 16px; margin-bottom: 16px;">
    <h3 style="margin: 0 0 6px 0; color: #1e1b4b;">📌 Resumen Ejecutivo de Notas y Estado de Tareas</h3>
    <p style="margin: 0 0 8px 0; color: #334155;"><b>Categoría:</b> {cat} | <b>Objetivo:</b> {desc}</p>
  </div>

  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 20px;">
    <tr style="background-color: #eef2ff;">
      <td width="270" style="width: 270px; text-align: center;"><b>📓 Hojas de Notas (04+)</b><br /><span style="font-size: 13pt; color: #4338ca;"><b>{extra_count}</b></span></td>
      <td width="270" style="width: 270px; text-align: center;"><b>💡 Propuestas Activas / Convertidas</b><br /><span style="font-size: 13pt; color: #0f766e;"><b>{active_notes_count}</b></span> <span style="color: #64748b; font-size: 9.5pt;">({converted_notes_count} en tarea)</span></td>
      <td width="270" style="width: 270px; text-align: center;"><b>⏳ Tareas en Progreso</b><br /><span style="font-size: 13pt; color: #b45309;"><b>{in_progress_count}</b></span></td>
      <td width="270" style="width: 270px; text-align: center;"><b>⬜ Tareas Pendientes</b><br /><span style="font-size: 13pt; color: #475569;"><b>{pending_count}</b></span></td>
    </tr>
  </table>

  <h2>📚 1. Resumen del Resto de Hojas de Notas (04+) y sus Propuestas</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 20px;">
    <thead>
      <tr style="background-color: #e2e8f0; font-weight: bold;">
        <th width="150" style="width: 150px; text-align: center;">Hoja / Estado</th>
        <th width="230" style="width: 230px;">Página de Nota (04+)</th>
        <th width="700" style="width: 700px;">Resumen del Contenido y Propuestas Clave</th>
      </tr>
    </thead>
    <tbody>
      {ep_rows}
    </tbody>
  </table>

  <h2>📝 2. Notas y Mejoras Propuestas en JARVIS (Voz, Texto y OneNote)</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 20px;">
    <thead>
      <tr style="background-color: #e2e8f0; font-weight: bold;">
        <th width="130" style="width: 130px; text-align: center;"># / Origen</th>
        <th width="250" style="width: 250px;">Título / Nota</th>
        <th width="540" style="width: 540px;">Detalle de la Mejora Propuesta</th>
        <th width="160" style="width: 160px; text-align: center;">Estado</th>
      </tr>
    </thead>
    <tbody>
      {notes_rows}
    </tbody>
  </table>

  <h2>📋 3. Estado Actual de las Tareas (En Progreso y Pendientes)</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 20px;">
    <thead>
      <tr style="background-color: #e2e8f0; font-weight: bold;">
        <th width="140" style="width: 140px; text-align: center;">Estado</th>
        <th width="840" style="width: 840px;">Tarea / Siguiente Paso</th>
        <th width="100" style="width: 100px; text-align: center;">Prioridad</th>
      </tr>
    </thead>
    <tbody>
      {steps_rows}
    </tbody>
  </table>
  </div>
</body>
</html>"""


def build_audit_page_html(
    project: dict,
    audit_report: dict,
    title: str = TITLE_AUDIT,
) -> str:
    """
    Genera el HTML estándar 1080 px para `04. Auditoría del Proyecto` con:
      - Cabecera y Semáforo Global (Nota X.X / 10, 🟢 Bien / 🟡 Regular / 🔴 Mal, fecha)
      - Tabla fija de 8 Dimensiones Auditadas (280 + 120 + 100 + 580 = 1080 px)
      - 💪 Puntos Fuertes
      - ⚠️ Puntos Débiles y Riesgos (Crítico / Alto / Medio)
      - 🚀 Propuestas de Mejora por Proceso (70 + 200 + 530 + 140 + 140 = 1080 px, numeradas M1..Mn)
    """
    from app.services.project_auditor import FIXED_AUDIT_DIMENSIONS, score_to_traffic_light

    name = html.escape(project.get("name") or "Proyecto")
    icon = project.get("icon") or "🔍"
    audit_date = html.escape(str(audit_report.get("audit_date") or datetime.now().strftime("%d/%m/%Y %H:%M")))

    raw_dims = list(audit_report.get("dimensions") or [])
    by_name = {str(d.get("name") or "").strip().lower(): d for d in raw_dims if isinstance(d, dict)}

    dims_normalized: List[Dict[str, Any]] = []
    for fixed_name in FIXED_AUDIT_DIMENSIONS:
        d = by_name.get(fixed_name.lower())
        if d:
            try:
                sc = round(max(0.0, min(10.0, float(d.get("score", 6.0)))), 1)
            except Exception:
                sc = 6.0
            st = str(d.get("status") or score_to_traffic_light(sc))
            ev = str(d.get("evidence") or "Sin evidencia registrada.")
        else:
            sc = 6.0
            st = score_to_traffic_light(sc)
            ev = "Pendiente de evaluación detallada."
        dims_normalized.append({"name": fixed_name, "score": sc, "status": st, "evidence": ev})

    try:
        overall_score = round(float(audit_report.get("overall_score")), 1)
    except Exception:
        overall_score = round(sum(d["score"] for d in dims_normalized) / len(dims_normalized), 1)
    overall_status = str(audit_report.get("overall_status") or score_to_traffic_light(overall_score))

    if "🟢" in overall_status:
        badge_bg, badge_fg, badge_border = "#dcfce7", "#166534", "#86efac"
    elif "🟡" in overall_status:
        badge_bg, badge_fg, badge_border = "#fef9c3", "#854d0e", "#fde047"
    else:
        badge_bg, badge_fg, badge_border = "#fee2e2", "#991b1b", "#fca5a5"

    dim_rows = ""
    for idx, dim in enumerate(dims_normalized):
        bg = "#f8fafc" if idx % 2 == 1 else "#ffffff"
        d_name = html.escape(dim["name"])
        d_status = html.escape(dim["status"])
        d_score = f"{dim['score']:.1f} / 10"
        d_ev = html.escape(dim["evidence"])
        dim_rows += f"""
    <tr style="background-color: {bg};">
      <td width="280" style="width: 280px; font-weight: bold;">{idx + 1}. {d_name}</td>
      <td width="120" style="width: 120px; text-align: center; font-weight: bold;">{d_status}</td>
      <td width="100" style="width: 100px; text-align: center; font-weight: bold;">{d_score}</td>
      <td width="580" style="width: 580px;">{d_ev}</td>
    </tr>"""

    strengths = [str(s) for s in (audit_report.get("strengths") or []) if str(s).strip()]
    strengths_html = "".join(
        f'<li style="margin-bottom: 6px;">{html.escape(s)}</li>' for s in strengths
    ) or "<li>Sin puntos fuertes registrados.</li>"

    weaknesses = [w for w in (audit_report.get("weaknesses") or []) if isinstance(w, dict)]
    if weaknesses:
        weak_items = ""
        for w in weaknesses:
            sev = str(w.get("severity") or "Medio")
            if "crít" in sev.lower() or "crit" in sev.lower():
                sev_color = "#dc2626"
            elif "alt" in sev.lower():
                sev_color = "#d97706"
            else:
                sev_color = "#0284c7"
            w_title = html.escape(str(w.get("title") or "Riesgo"))
            w_detail = html.escape(str(w.get("detail") or ""))
            weak_items += (
                f'<li style="margin-bottom: 6px;">'
                f'<b style="color: {sev_color};">[{html.escape(sev)}]</b> '
                f'<b>{w_title}:</b> {w_detail}</li>'
            )
    else:
        weak_items = "<li>No se detectaron riesgos críticos en esta auditoría.</li>"

    improvements = [imp for imp in (audit_report.get("improvements") or []) if isinstance(imp, dict)]
    if improvements:
        imp_rows = ""
        for idx, imp in enumerate(improvements):
            bg = "#f8fafc" if idx % 2 == 1 else "#ffffff"
            imp_id = html.escape(str(imp.get("id") or f"M{idx + 1}"))
            proc = html.escape(str(imp.get("process") or imp.get("category") or "General"))
            prop = html.escape(str(imp.get("proposal") or ""))
            impact = html.escape(str(imp.get("impact") or imp.get("priority") or "Media"))
            effort = html.escape(str(imp.get("effort") or "Medio"))
            imp_rows += f"""
    <tr style="background-color: {bg};">
      <td width="70" style="width: 70px; text-align: center; font-weight: bold; color: #4f46e5;">{imp_id}</td>
      <td width="200" style="width: 200px; font-weight: bold;">{proc}</td>
      <td width="530" style="width: 530px;">{prop}</td>
      <td width="140" style="width: 140px; text-align: center;">{impact}</td>
      <td width="140" style="width: 140px; text-align: center;">{effort}</td>
    </tr>"""
    else:
        imp_rows = """
    <tr>
      <td colspan="5" width="1080" style="width: 1080px; text-align: center; color: #64748b;">Sin propuestas de mejora registradas.</td>
    </tr>"""

    return f"""<!DOCTYPE html>
<html>
<head><title>{html.escape(title)}</title></head>
<body style="font-family: Calibri, sans-serif; font-size: 11pt; color: #1e293b;">
  <div style="position:absolute;left:48px;top:48px;width:1120px;">
  <h1 style="color: #4f46e5;">{icon} {name} — Auditoría del Proyecto</h1>
  <p style="color: #64748b;"><em>Auditoría estructurada JARVIS (estándar 8 dimensiones) · Fecha: {audit_date}</em></p>
  <table border="1" cellpadding="10" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: {badge_border}; background-color: {badge_bg}; margin-bottom: 16px;">
    <tr>
      <td width="360" style="width: 360px; font-size: 13pt; font-weight: bold; color: {badge_fg};">Nota Global: {overall_score:.1f} / 10</td>
      <td width="360" style="width: 360px; font-size: 13pt; font-weight: bold; text-align: center; color: {badge_fg};">Estado: {html.escape(overall_status)}</td>
      <td width="360" style="width: 360px; text-align: right; color: {badge_fg};">Fecha: {audit_date}</td>
    </tr>
  </table>
  <hr />
  <h2>📊 8 Dimensiones Auditadas</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 18px;">
    <thead>
      <tr style="background-color: #0f172a; color: #ffffff;">
        <th width="280" style="width: 280px; text-align: left;">Dimensión</th>
        <th width="120" style="width: 120px; text-align: center;">Estado</th>
        <th width="100" style="width: 100px; text-align: center;">Nota /10</th>
        <th width="580" style="width: 580px; text-align: left;">Hallazgo real y evidencia</th>
      </tr>
    </thead>
    <tbody>{dim_rows}
    </tbody>
  </table>
  <h2>💪 Puntos Fuertes</h2>
  <ul style="margin-bottom: 16px;">{strengths_html}</ul>
  <h2>⚠️ Puntos Débiles y Riesgos</h2>
  <ul style="margin-bottom: 16px;">{weak_items}</ul>
  <h2>🚀 Propuestas de Mejora por Proceso</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 20px;">
    <thead>
      <tr style="background-color: #1e293b; color: #ffffff;">
        <th width="70" style="width: 70px; text-align: center;">ID</th>
        <th width="200" style="width: 200px; text-align: left;">Proceso</th>
        <th width="530" style="width: 530px; text-align: left;">Propuesta concreta</th>
        <th width="140" style="width: 140px; text-align: center;">Impacto</th>
        <th width="140" style="width: 140px; text-align: center;">Esfuerzo</th>
      </tr>
    </thead>
    <tbody>{imp_rows}
    </tbody>
  </table>
  </div>
</body>
</html>"""


def _is_recent_iso_timestamp(ts: Optional[str], max_age_sec: float = 120.0) -> bool:
    if not ts or max_age_sec <= 0:
        return False
    raw = str(ts).strip()
    if len(raw) <= 10:
        return False
    try:
        cleaned = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            age = (datetime.now() - dt).total_seconds()
        else:
            age = (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds()
        return 0 <= age < max_age_sec
    except Exception:
        return False


def cleanup_section_duplicates(
    api,
    section_id: str,
    min_untitled_age_sec: float = 120.0,
) -> Dict[str, int]:
    """
    Elimina páginas sin título y duplicados dentro de una sección de OneNote.
    Conserva como máximo 1 página por slot canónico (01, 02, 03) y 1 por título personalizado.
    No elimina páginas sin título creadas hace menos de `min_untitled_age_sec` segundos
    para evitar borrar páginas recién creadas cuyo <title> aún está siendo indexado por Graph API.
    """
    pages = api.get_pages(section_id)
    deleted_untitled = 0
    deleted_duplicates = 0
    seen_slots: set = set()
    seen_titles: set = set()

    # Conservar la más reciente cuando hay duplicados
    sorted_pages = sorted(
        pages,
        key=lambda p: p.get("lastModifiedDateTime") or p.get("createdDateTime") or "",
        reverse=True,
    )
    for page in sorted_pages:
        pid = page.get("id")
        raw_title = (page.get("title") or "").strip()
        if not raw_title:
            ts = page.get("createdDateTime") or page.get("lastModifiedDateTime")
            if _is_recent_iso_timestamp(ts, max_age_sec=min_untitled_age_sec):
                continue
            if pid and api.delete_page(pid):
                deleted_untitled += 1
            continue

        slot = _canonical_slot(raw_title)
        norm = _normalize_title(raw_title)
        if slot:
            if slot in seen_slots:
                if pid and api.delete_page(pid):
                    deleted_duplicates += 1
                continue
            seen_slots.add(slot)
        else:
            clean_subj_norm = _normalize_title(extract_clean_note_subject(raw_title))
            dedup_key = clean_subj_norm or norm
            if dedup_key in seen_titles:
                if pid and api.delete_page(pid):
                    deleted_duplicates += 1
                continue
            seen_titles.add(dedup_key)

    return {
        "deleted_untitled": deleted_untitled,
        "deleted_duplicates": deleted_duplicates,
        "total_before": len(pages),
    }


def normalize_section_extra_pages_as_notes(
    api,
    section_id: str,
    pages: Optional[Sequence[dict]] = None,
) -> Dict[str, Any]:
    """
    Revisa todas las páginas adicionales (fuera de 01, 02 y 03) de una sección de OneNote
    y las pasa a llamarse Notas numeradas correlativamente:
      04. Nota 01 — <Asunto>
      05. Nota 02 — <Asunto>
      ...
    """
    current_pages = list(pages) if pages is not None else list(api.get_pages(section_id))
    extra_pages = [
        p for p in current_pages
        if (p.get("title") or "").strip() and _canonical_slot(p.get("title")) is None
    ]
    ordered = sort_extra_pages_for_numbering(extra_pages)
    renamed: List[Dict[str, str]] = []
    normalized_notes: List[Dict[str, Any]] = []

    for idx, ep in enumerate(ordered, start=1):
        page_num = idx + 3
        pid = ep.get("id") or ""
        old_title = " ".join((ep.get("title") or "").strip().split())
        target_title = format_numbered_note_page_title(page_num, idx, old_title)
        clean_subj = extract_clean_note_subject(old_title)

        if old_title != target_title and pid:
            updated = False
            if hasattr(api, "update_page_title"):
                try:
                    api.update_page_title(pid, target_title)
                    updated = True
                except Exception as exc:
                    logger.warning("No se pudo renombrar página OneNote '%s' -> '%s': %s", old_title, target_title, exc)
            if updated or not hasattr(api, "update_page_title"):
                ep["title"] = target_title
                renamed.append({
                    "page_id": pid,
                    "old_title": old_title,
                    "new_title": target_title,
                })

        normalized_notes.append({
            "id": pid,
            "old_title": old_title,
            "title": ep.get("title") or target_title,
            "clean_subject": clean_subj,
            "page_num": page_num,
            "note_index": idx,
            "web_url": (ep.get("links") or {}).get("oneNoteWebUrl", {}).get("href", ""),
        })

    return {
        "renamed_count": len(renamed),
        "renamed": renamed,
        "extra_notes": normalized_notes,
    }


def extract_plain_excerpt_from_onenote_html(html_text: str, max_chars: int = 520) -> str:
    """Extrae un resumen legible en texto plano a partir del HTML de una página OneNote."""
    raw = (html_text or "").strip()
    if not raw:
        return ""
    body = re.sub(r"<head\b[^>]*>.*?</head>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
    body = re.sub(r"<style\b[^>]*>.*?</style>", " ", body, flags=re.IGNORECASE | re.DOTALL)
    body = re.sub(r"<script\b[^>]*>.*?</script>", " ", body, flags=re.IGNORECASE | re.DOTALL)
    body = re.sub(r"</?(?:p|div|li|tr|h[1-6]|br|hr)\b[^>]*>", "\n", body, flags=re.IGNORECASE)
    body = re.sub(r"<[^>]+>", " ", body)
    body = html.unescape(body)
    lines = []
    for ln in body.splitlines():
        clean_ln = " ".join(ln.split()).strip()
        if clean_ln:
            lines.append(clean_ln)
    joined = "\n".join(lines).strip()
    if len(joined) > max_chars:
        return joined[: max_chars - 1].rstrip() + "…"
    return joined


def _ensure_notes_table_sqlite(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS project_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            title TEXT DEFAULT '',
            content TEXT NOT NULL,
            source TEXT DEFAULT 'text',
            status TEXT DEFAULT 'active',
            converted_task_id INTEGER DEFAULT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )


def import_extra_onenote_pages_as_notes(
    conn: sqlite3.Connection,
    project_id: str,
    extra_notes: Sequence[dict],
    api=None,
    fetch_html_excerpt: bool = True,
    html_cache: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Sincroniza e importa las páginas adicionales (04. Nota 01 — ...) de OneNote en
    `project_notes` de JARVIS (source='onenote') para que se consideren mejoras propuestas
    del proyecto listas para convertirse en tareas, sin duplicar notas existentes.
    """
    _ensure_notes_table_sqlite(conn)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    existing_rows = [
        dict(r)
        for r in cur.execute(
            "SELECT id, title, content, source, status FROM project_notes WHERE project_id = ?",
            (project_id,),
        ).fetchall()
    ]

    by_subject: Dict[str, dict] = {}
    for row in existing_rows:
        subj_key = _normalize_title(extract_clean_note_subject(row.get("title")))
        if subj_key:
            by_subject[subj_key] = row

    imported: List[Dict[str, Any]] = []
    updated_titles: List[Dict[str, Any]] = []
    now = datetime.now().isoformat()

    for item in extra_notes:
        note_idx = int(item.get("note_index") or 1)
        clean_subj = extract_clean_note_subject(item.get("clean_subject") or item.get("title"))
        subj_key = _normalize_title(clean_subj)
        if not subj_key:
            continue

        canonical_note_title = f"Nota {note_idx:02d} — {clean_subj}"[:120]
        page_title = item.get("title") or format_numbered_note_page_title(note_idx + 3, note_idx, clean_subj)
        web_url = (item.get("web_url") or "").strip()

        if subj_key in by_subject:
            ex = by_subject[subj_key]
            if ex.get("source") == "onenote" and ex.get("title") != canonical_note_title:
                cur.execute(
                    "UPDATE project_notes SET title = ?, updated_at = ? WHERE id = ?",
                    (canonical_note_title, now, ex["id"]),
                )
                updated_titles.append({"id": ex["id"], "title": canonical_note_title})
            continue

        excerpt = ""
        pid = item.get("id") or ""
        if fetch_html_excerpt and api is not None and pid and hasattr(api, "get_page_content"):
            try:
                raw_html = html_cache[pid] if (html_cache is not None and pid in html_cache) else api.get_page_content(pid)
                if html_cache is not None and raw_html:
                    html_cache[pid] = raw_html
                excerpt = extract_plain_excerpt_from_onenote_html(raw_html, max_chars=480)
            except Exception as exc:
                logger.debug("No se pudo extraer contenido HTML de página OneNote %s: %s", pid, exc)

        parts = [f"Mejora propuesta importada de OneNote ({page_title})."]
        if excerpt:
            parts.append(excerpt)
        if web_url:
            parts.append(f"Enlace OneNote: {web_url}")
        content = "\n\n".join(parts)

        cur.execute(
            """
            INSERT INTO project_notes (project_id, title, content, source, status, converted_task_id, created_at, updated_at)
            VALUES (?, ?, ?, 'onenote', 'active', NULL, ?, ?)
            """,
            (project_id, canonical_note_title, content, now, now),
        )
        new_id = cur.lastrowid
        created_note = {
            "id": new_id,
            "project_id": project_id,
            "title": canonical_note_title,
            "content": content,
            "source": "onenote",
            "status": "active",
        }
        imported.append(created_note)
        by_subject[subj_key] = created_note

    if imported or updated_titles:
        conn.commit()

    return {
        "imported_count": len(imported),
        "updated_count": len(updated_titles),
        "imported": imported,
    }


def upsert_page_by_title(
    api,
    section_id: str,
    title: str,
    html_content: str,
    sleep_sec: float = 0.8,
    delete_untitled: bool = False,
) -> Dict[str, Any]:
    """
    Inserta o reemplaza de forma segura una página en OneNote sin generar duplicados:
      1. Asegura <title> explícito en el HTML.
      2. Busca páginas existentes con título coincidente (o mismo slot 01/02/03).
         Solo elimina páginas sin título si delete_untitled=True (para no borrar páginas recién creadas en indexación).
      3. Elimina las previas coincidentes antes de crear la nueva.
      4. Verifica/fuerza el título vía update_page_title si Graph API devolvió título vacío.
    """
    safe_html = ensure_explicit_title(html_content, title)
    target_norm = _normalize_title(title)
    target_slot = _canonical_slot(title)

    with _SYNC_LOCK:
        existing_pages = api.get_pages(section_id)
        deleted_ids: List[str] = []
        for ep in existing_pages:
            ep_id = ep.get("id")
            if not ep_id:
                continue
            ep_title = (ep.get("title") or "").strip()
            ep_norm = _normalize_title(ep_title)
            ep_slot = _canonical_slot(ep_title)

            is_untitled = not ep_title
            is_match = (ep_norm == target_norm) or (target_slot is not None and ep_slot == target_slot)
            if (delete_untitled and is_untitled) or is_match:
                try:
                    api.delete_page(ep_id)
                    deleted_ids.append(ep_id)
                except Exception as exc:
                    logger.warning("No se pudo eliminar página previa %s (%s): %s", ep_id, ep_title, exc)

        if deleted_ids and sleep_sec > 0:
            time.sleep(sleep_sec)

        created = api.create_page(section_id, safe_html)
        if created and created.get("id") and hasattr(api, "update_page_title"):
            try:
                api.update_page_title(created["id"], title)
                created["title"] = title
            except Exception as exc:
                logger.warning("No se pudo actualizar título de página %s: %s", created.get("id"), exc)
        return {
            "page": created,
            "deleted_previous": len(deleted_ids),
            "title": title,
        }


def _fetch_project_bundle(conn: sqlite3.Connection, project_id: str) -> Optional[Dict[str, Any]]:
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    p_row = cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not p_row:
        return None
    project = dict(p_row)

    raw_tasks = [
        dict(r)
        for r in cur.execute("SELECT * FROM tasks WHERE project_id = ?", (project_id,)).fetchall()
    ]
    completed_tasks = [t for t in raw_tasks if t.get("status") == "completed"]
    completed_tasks.sort(
        key=lambda t: (
            t.get("completed_at") or "1970-01-01",
            t.get("order_index") if t.get("order_index") is not None else 0,
            t.get("id") or 0,
        ),
        reverse=True,
    )
    in_progress_tasks = [t for t in raw_tasks if t.get("status") == "in_progress"]
    in_progress_tasks.sort(
        key=lambda t: (t.get("order_index") if t.get("order_index") is not None else 9999, t.get("id") or 0)
    )
    pending_tasks = [t for t in raw_tasks if t.get("status") not in ("completed", "in_progress")]
    pending_tasks.sort(
        key=lambda t: (t.get("order_index") if t.get("order_index") is not None else 9999, t.get("id") or 0)
    )

    notes: List[Dict[str, Any]] = []
    try:
        notes = [
            dict(r)
            for r in cur.execute(
                "SELECT * FROM project_notes WHERE project_id = ? ORDER BY created_at DESC, id DESC",
                (project_id,),
            ).fetchall()
        ]
    except sqlite3.OperationalError:
        notes = []

    return {
        "project": project,
        "raw_tasks": raw_tasks,
        "completed_tasks": completed_tasks,
        "in_progress_tasks": in_progress_tasks,
        "pending_tasks": pending_tasks,
        "notes": notes,
    }


SECTION_ALIASES = {
    "proyecto skills": "proyecto gestor de skills",
    "proyecto gestion": "proyecto gestión",
}


def _find_or_create_section(api, group_id: str, project_name: str, sec_map: Optional[Dict[str, dict]] = None) -> dict:
    if sec_map is None:
        secs = api.get_sections_in_group(group_id)
        sec_map = {s["displayName"].lower().strip(): s for s in secs}

    sec_name = format_project_section_name(project_name)
    raw_name = sanitize_section_name(project_name)
    alias_name = SECTION_ALIASES.get(sec_name.lower().strip(), "")
    sec_obj = (
        sec_map.get(sec_name.lower().strip())
        or sec_map.get(raw_name.lower().strip())
        or (sec_map.get(alias_name) if alias_name else None)
    )
    if not sec_obj:
        sec_obj = api.create_section_in_group(group_id, sec_name)
        sec_map[sec_name.lower().strip()] = sec_obj
    return sec_obj


def cleanup_orphan_project_sections(
    api,
    group_id: str,
    valid_projects: Sequence[dict],
) -> List[Dict[str, str]]:
    """
    Detecta y elimina secciones duplicadas/obsoletas de alias (ej. 'Proyecto Gestor de Skills'
    cuando ya existe la sección canónica 'Proyecto Skills') siempre que no contengan páginas
    adicionales exclusivas fuera de 01/02/03.
    """
    sections = api.get_sections_in_group(group_id)
    sec_by_norm = {s["displayName"].lower().strip(): s for s in sections}
    canonical_names = {
        format_project_section_name(p.get("name") or "").lower().strip()
        for p in valid_projects
    }

    deleted_sections: List[Dict[str, str]] = []
    for canonical_key, alias_key in SECTION_ALIASES.items():
        if canonical_key in canonical_names and canonical_key in sec_by_norm and alias_key in sec_by_norm:
            alias_sec = sec_by_norm[alias_key]
            alias_pages = api.get_pages(alias_sec["id"])
            has_custom_pages = any(
                (p.get("title") or "").strip() and _canonical_slot(p.get("title")) is None
                for p in alias_pages
            )
            if not has_custom_pages:
                removed = False
                if hasattr(api, "delete_section"):
                    try:
                        api.delete_section(alias_sec["id"])
                        removed = True
                        deleted_sections.append({
                            "id": alias_sec["id"],
                            "displayName": alias_sec["displayName"],
                            "replaced_by": sec_by_norm[canonical_key]["displayName"],
                            "action": "deleted_section",
                        })
                    except Exception as exc:
                        logger.info(
                            "Graph API no permite DELETE de sección '%s' (%s); vaciando páginas obsoletas.",
                            alias_sec["displayName"],
                            exc,
                        )
                if not removed:
                    emptied = 0
                    for ap in alias_pages:
                        if ap.get("id"):
                            try:
                                api.delete_page(ap["id"])
                                emptied += 1
                            except Exception:
                                pass
                    deleted_sections.append({
                        "id": alias_sec["id"],
                        "displayName": alias_sec["displayName"],
                        "replaced_by": sec_by_norm[canonical_key]["displayName"],
                        "action": f"emptied_{emptied}_pages",
                    })
    return deleted_sections


def sync_project_pages(
    project_id: str,
    db_path: str = DEFAULT_DB_PATH,
    api=None,
    pages_to_sync: Tuple[str, ...] = ("03", "02", "01"),
    sleep_sec: float = 0.8,
    normalize_extra_notes: bool = True,
    import_extra_notes: bool = True,
) -> Dict[str, Any]:
    """
    Sincroniza y garantiza la consistencia de la sección OneNote de un proyecto:
      1. Limpia duplicados/sin título antiguos.
      2. Normaliza y numera cualquier página adicional como Nota (`04. Nota 01 — ...`)
         y la importa en `project_notes` de JARVIS para considerarla mejora propuesta.
      3. Autocuración: si falta cualquiera de las 3 páginas base (`01`, `02`, `03`) o tiene
         título heredado no canónico, fuerza la sincronización completa (`03 -> 02 -> 01`)
         para mantener el orden visual 01 arriba, 02 en medio y 03 abajo.
    """
    if api is None:
        api = get_graph_api()

    with _SYNC_LOCK:
        conn = sqlite3.connect(db_path)
        try:
            bundle = _fetch_project_bundle(conn, project_id)
            if not bundle:
                return {"success": False, "error": f"Proyecto '{project_id}' no encontrado en BD"}

            project = bundle["project"]
            notebooks = api.get_notebooks()
            if not notebooks:
                return {"success": False, "error": "No se encontraron blocs de notas en OneNote"}
            nb_id = notebooks[0]["id"]

            groups = api.get_section_groups(nb_id)
            target_group = next((g for g in groups if "desarrollo" in g["displayName"].lower()), None)
            if not target_group:
                target_group = api.create_section_group(nb_id, "Desarrollo Proyectos")
            group_id = target_group["id"]

            sec_obj = _find_or_create_section(api, group_id, project["name"])
            sec_id = sec_obj["id"]

            cleanup_info = cleanup_section_duplicates(api, sec_id)
            current_pages = api.get_pages(sec_id)

            extra_norm_info: Dict[str, Any] = {"renamed_count": 0, "renamed": [], "extra_notes": []}
            imported_info: Dict[str, Any] = {"imported_count": 0, "updated_count": 0, "imported": []}
            html_cache: Dict[str, str] = {}
            if normalize_extra_notes:
                extra_norm_info = normalize_section_extra_pages_as_notes(api, sec_id, pages=current_pages)
                if import_extra_notes and extra_norm_info["extra_notes"]:
                    imported_info = import_extra_onenote_pages_as_notes(
                        conn,
                        project_id,
                        extra_norm_info["extra_notes"],
                        api=api,
                        fetch_html_excerpt=True,
                        html_cache=html_cache,
                    )
                    if imported_info["imported_count"] > 0 or imported_info["updated_count"] > 0:
                        refreshed = _fetch_project_bundle(conn, project_id)
                        if refreshed:
                            bundle = refreshed

            # Autocuración: comprobar si alguna de las 3 páginas base falta o tiene título antiguo
            pre_validation = validate_section_consistency(current_pages)
            effective_sync = set(pages_to_sync)
            expected_titles = {"01": TITLE_SUMMARY, "02": TITLE_ACTIVITIES, "03": TITLE_NEXT_STEPS}
            for slot_key, exp_title in expected_titles.items():
                if pre_validation["slots"].get(slot_key) != exp_title:
                    effective_sync.add(slot_key)
            # Si vamos a recrear 02 o 03 pero no 01, en OneNote la página recreada subiría arriba del todo;
            # si 01 existe, para mantener orden 01 -> 02 -> 03 o bien sincronizamos en cascada los superiores.
            if "03" in effective_sync and ("02" in effective_sync or pre_validation["slots"].get("01") != TITLE_SUMMARY):
                effective_sync.update(("03", "02", "01"))
            elif "02" in effective_sync and "01" not in effective_sync and pre_validation["slots"].get("01") == TITLE_SUMMARY:
                effective_sync.add("01")

            results: Dict[str, Any] = {
                "cleanup": cleanup_info,
                "extra_notes": extra_norm_info,
                "imported_notes": imported_info,
                "pages": {},
            }

            if "04" in effective_sync:
                from app.services.project_auditor import load_project_audit_report
                audit_report_data = load_project_audit_report(project_id)
                if audit_report_data:
                    html_04 = build_audit_page_html(project, audit_report_data, title=TITLE_AUDIT)
                    results["pages"]["04"] = upsert_page_by_title(api, sec_id, TITLE_AUDIT, html_04, sleep_sec=sleep_sec)

            if "03" in effective_sync:
                enriched_extra_notes = enrich_extra_onenote_notes(
                    extra_norm_info.get("extra_notes") or [],
                    notes=bundle["notes"],
                    api=api,
                    html_cache=html_cache,
                )
                extra_norm_info["extra_notes"] = enriched_extra_notes
                html_03 = build_next_steps_page_html(
                    project,
                    bundle["in_progress_tasks"],
                    bundle["pending_tasks"],
                    notes=bundle["notes"],
                    title=TITLE_NEXT_STEPS,
                    extra_onenote_notes=enriched_extra_notes,
                )
                results["pages"]["03"] = upsert_page_by_title(api, sec_id, TITLE_NEXT_STEPS, html_03, sleep_sec=sleep_sec)

            if "02" in effective_sync:
                html_02 = build_activities_page_html(
                    project,
                    bundle["completed_tasks"],
                    bundle["in_progress_tasks"],
                    bundle["pending_tasks"],
                )
                results["pages"]["02"] = upsert_page_by_title(api, sec_id, TITLE_ACTIVITIES, html_02, sleep_sec=sleep_sec)

            if "01" in effective_sync:
                links = collect_project_links(project)
                html_01 = build_summary_page_html(
                    project,
                    len(bundle["raw_tasks"]),
                    bundle["completed_tasks"],
                    links=links,
                )
                res_01 = upsert_page_by_title(api, sec_id, TITLE_SUMMARY, html_01, sleep_sec=sleep_sec)
                results["pages"]["01"] = res_01

                web_url = (
                    res_01.get("page", {}).get("links", {}).get("oneNoteWebUrl", {}).get("href", "")
                )
                if web_url:
                    conn.execute("UPDATE projects SET onenote_url = ? WHERE id = ?", (web_url, project_id))
                    conn.commit()

            return {"success": True, "project_id": project_id, "section_id": sec_id, "details": results}
        except Exception as exc:
            logger.error("Error sincronizando OneNote para %s: %s", project_id, exc)
            return {"success": False, "error": str(exc)}
        finally:
            conn.close()


def audit_all_projects_onenote_consistency(
    db_path: str = DEFAULT_DB_PATH,
    api=None,
    fix: bool = False,
    sleep_sec: float = 0.8,
) -> Dict[str, Any]:
    """
    Audita (y opcionalmente corrige con `fix=True`) la consistencia de OneNote en TODOS
    los proyectos registrados en JARVIS:
      - Limpia secciones duplicadas de alias obsoletos (ej. `Proyecto Gestor de Skills`).
      - Verifica las 3 fases obligatorias:
        `01. Resumen del Proyecto`, `02. Cambios Introducidos`, `03. Notas y Mejoras Propuestas`.
      - Renombra y numera el resto de páginas como Notas (`04. Nota 01 — ...`) y las
        registra en `project_notes` como mejoras propuestas del proyecto.
    """
    if api is None:
        api = get_graph_api()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        projects = [
            dict(r)
            for r in conn.execute("SELECT * FROM projects ORDER BY order_index ASC, id ASC").fetchall()
        ]
    finally:
        conn.close()

    notebooks = api.get_notebooks()
    if not notebooks:
        return {"success": False, "error": "No se encontraron blocs de notas en OneNote"}
    nb_id = notebooks[0]["id"]
    groups = api.get_section_groups(nb_id)
    target_group = next((g for g in groups if "desarrollo" in g["displayName"].lower()), None)
    if not target_group:
        if not fix:
            return {"success": False, "consistent": False, "error": "No existe el grupo 'Desarrollo Proyectos'"}
        target_group = api.create_section_group(nb_id, "Desarrollo Proyectos")
    group_id = target_group["id"]

    deleted_orphan_sections: List[Dict[str, str]] = []
    if fix:
        deleted_orphan_sections = cleanup_orphan_project_sections(api, group_id, projects)

    sections = api.get_sections_in_group(group_id)
    sec_map = {s["displayName"].lower().strip(): s for s in sections}

    project_reports: List[Dict[str, Any]] = []
    total_renamed_notes = 0
    total_imported_notes = 0

    resolved_sections: Dict[str, Optional[dict]] = {}
    for idx_p, proj in enumerate(projects):
        pid = proj["id"]
        pname = proj["name"]
        expected_sec_name = format_project_section_name(pname)
        raw_name = sanitize_section_name(pname)
        alias_name = SECTION_ALIASES.get(expected_sec_name.lower().strip(), "")
        sec_obj = (
            sec_map.get(expected_sec_name.lower().strip())
            or sec_map.get(raw_name.lower().strip())
            or (sec_map.get(alias_name) if alias_name else None)
        )
        if fix:
            if idx_p > 0 and sleep_sec > 0:
                time.sleep(min(sleep_sec, 1.2))
            sync_res = sync_project_pages(
                pid,
                db_path=db_path,
                api=api,
                pages_to_sync=("03", "02", "01"),
                sleep_sec=sleep_sec,
                normalize_extra_notes=True,
                import_extra_notes=True,
            )
            sync_details = sync_res.get("details") or {}
            total_renamed_notes += (sync_details.get("extra_notes") or {}).get("renamed_count", 0)
            total_imported_notes += (sync_details.get("imported_notes") or {}).get("imported_count", 0)
            if sync_res.get("section_id"):
                sec_obj = {"id": sync_res["section_id"], "displayName": expected_sec_name}
        resolved_sections[pid] = sec_obj

    if fix and sleep_sec > 0:
        time.sleep(max(2.0, sleep_sec))

    for proj in projects:
        pid = proj["id"]
        pname = proj["name"]
        expected_sec_name = format_project_section_name(pname)
        sec_obj = resolved_sections.get(pid)

        if not sec_obj:
            project_reports.append({
                "project_id": pid,
                "project_name": pname,
                "section_name": expected_sec_name,
                "consistent": False,
                "issues": [f"No existe la sección '{expected_sec_name}' en OneNote."],
                "slots": {"01": None, "02": None, "03": None},
                "extra_notes": [],
            })
            continue

        pages = api.get_pages(sec_obj["id"])
        val = validate_section_consistency(pages)
        if fix and not val["consistent"] and val["untitled_count"] > 0 and sleep_sec > 0:
            # Reintento breve por indexación asíncrona de títulos recién creados en Microsoft Graph
            for _ in range(3):
                time.sleep(2.5)
                pages = api.get_pages(sec_obj["id"])
                val = validate_section_consistency(pages)
                if val["consistent"] or val["untitled_count"] == 0:
                    break

        project_reports.append({
            "project_id": pid,
            "project_name": pname,
            "section_id": sec_obj["id"],
            "section_name": sec_obj.get("displayName", expected_sec_name),
            "consistent": val["consistent"],
            "issues": val["issues"],
            "slots": val["slots"],
            "extra_notes_count": val["extra_notes_count"],
            "extra_notes": val["extra_notes"],
            "proposed_renames": val["proposed_renames"],
        })

    # Comprobar si quedan secciones huérfanas con páginas obsoletas en el grupo
    final_sections = api.get_sections_in_group(group_id)
    expected_sec_names_lower = {format_project_section_name(p["name"]).lower().strip() for p in projects}
    known_legacy_aliases = {v.lower().strip() for k, v in SECTION_ALIASES.items() if k in expected_sec_names_lower}
    orphan_sections: List[str] = []
    emptied_legacy_sections: List[str] = []
    for s in final_sections:
        s_low = s["displayName"].lower().strip()
        if s_low in expected_sec_names_lower:
            continue
        if s_low in known_legacy_aliases:
            rem_pages = api.get_pages(s["id"])
            if len(rem_pages) == 0:
                emptied_legacy_sections.append(s["displayName"])
                continue
        orphan_sections.append(s["displayName"])

    all_consistent = all(r["consistent"] for r in project_reports) and len(orphan_sections) == 0
    return {
        "success": True,
        "consistent": all_consistent,
        "fix_applied": fix,
        "projects_count": len(project_reports),
        "consistent_projects_count": sum(1 for r in project_reports if r["consistent"]),
        "deleted_orphan_sections": deleted_orphan_sections,
        "emptied_legacy_sections": emptied_legacy_sections,
        "remaining_orphan_sections": orphan_sections,
        "total_renamed_notes": total_renamed_notes,
        "total_imported_notes": total_imported_notes,
        "projects": project_reports,
    }


def trigger_project_onenote_sync_async(
    project_id: Optional[str],
    pages_to_sync: Tuple[str, ...] = ("03", "02", "01"),
) -> None:
    """Dispara en segundo plano la sincronización OneNote de un proyecto sin bloquear HTTP."""
    if not project_id or os.environ.get("PYTEST_CURRENT_TEST"):
        return

    def _worker():
        try:
            sync_project_pages(project_id, pages_to_sync=pages_to_sync)
        except Exception as exc:
            logger.warning("Sync OneNote async falló para %s: %s", project_id, exc)

    t = threading.Thread(target=_worker, daemon=True, name=f"onenote-sync-{project_id}")
    t.start()
