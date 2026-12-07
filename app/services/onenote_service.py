"""
Servicio centralizado de sincronización OneNote (Microsoft Graph API) para JARVIS.

Garantiza:
  - Título explícito (<title>...</title>) en todas las páginas enviadas a Graph API.
  - Lógica anti-duplicados con lock de concurrencia y limpieza de páginas sin título o repetidas.
  - Estándar obligatorio de ancho 1080 px en todas las tablas y contenedores (1120 px).
  - Enlaces completos en `01. Resumen del Proyecto` (GitHub, local, Tailscale HTTPS, OneNote, NotebookLM, servicios).
  - Sincronización de `02. Listado de Actividades` al crear/completar tareas.
  - Sincronización de `03. Siguientes Pasos y Notas` con la tabla `project_notes` de JARVIS.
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
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger("onenote_service")

WORKSPACE_ROOT = r"D:\OneDrive\04_Desarrollo_proyectos"
ONENOTE_UTILS_DIR = os.path.join(WORKSPACE_ROOT, "0000_Utilidades", "03_OneNote")
DEFAULT_DB_PATH = os.path.join(
    WORKSPACE_ROOT, "2026_Proyecto_RobotOrganizador", "app", "robot_organizador.db"
)
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

TITLE_SUMMARY = "01. Resumen del Proyecto"
TITLE_ACTIVITIES = "02. Listado de Actividades"
TITLE_NEXT_STEPS = "03. Siguientes Pasos y Notas"

_SYNC_LOCK = threading.Lock()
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
    if "02. listado" in low or low.startswith("02."):
        return "02"
    if "siguientes pasos" in low or low.startswith("03."):
        return "03"
    return None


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
        associated_services.append({"name": "Grafana Dashboards", "url": local_url or "http://localhost:3000"})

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

    return f"""<!DOCTYPE html>
<html>
<head><title>{TITLE_SUMMARY}</title></head>
<body style="font-family: Calibri, sans-serif; font-size: 11pt; color: #1e293b;">
  <div style="position:absolute;left:48px;top:48px;width:1120px;">
  <h1 style="color: #4f46e5;">{icon} {name} - Resumen General</h1>
  <p style="color: #64748b;"><em>Sincronizado desde JARVIS (Robot de Gestión de Proyectos): {now_str}</em></p>
  <hr />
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
  <h1 style="color: #4f46e5;">📋 Listado de Actividades y Tareas - {name}</h1>
  <p style="color: #64748b;"><em>Sincronizado con JARVIS ({now_str}) — Orden inverso: de última completada (#{comp_total}) a primera histórica (#1)</em></p>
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


def build_next_steps_page_html(
    project: dict,
    in_progress_tasks: Sequence[dict],
    pending_tasks: Sequence[dict],
    notes: Optional[Sequence[dict]] = None,
    title: str = TITLE_NEXT_STEPS,
) -> str:
    """Genera el HTML estándar 1080 px para `03. Siguientes Pasos y Notas` sincronizado con JARVIS."""
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    name = html.escape(project.get("name") or "Proyecto")
    icon = project.get("icon") or "🚀"
    desc = html.escape(project.get("description") or "Sin descripción definida.")
    cat = html.escape(project.get("category") or "General")

    active_tasks = list(in_progress_tasks) + list(pending_tasks)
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
        <td style="text-align: center; font-weight: bold; color: {color};">{st_badge}</td>
        <td><b>{t_title}</b><br /><span style="color: #64748b; font-size: 9.5pt;">{t_desc}</span></td>
        <td style="text-align: center; font-weight: bold;">{t_prio}</td>
      </tr>"""
    else:
        steps_rows = """
      <tr>
        <td colspan="3" style="text-align: center; color: #64748b; font-style: italic; padding: 12px;">
          Actualmente no hay tareas pendientes en la cola. ¡Espacio preparado para planificar los próximos hitos!
        </td>
      </tr>"""

    notes_list = list(notes or [])
    notes_rows = ""
    if notes_list:
        for idx_n, n in enumerate(notes_list):
            bg_n = "#ffffff" if idx_n % 2 == 0 else "#f8fafc"
            src = (n.get("source") or "text").lower()
            if src == "voice":
                src_badge = "🎤 Voz"
            elif src == "audit":
                src_badge = "🔍 Auditoría"
            else:
                src_badge = "📝 Texto"
            st = (n.get("status") or "active").lower()
            if st == "converted":
                st_label = "✅ Convertida en tarea"
            elif st == "archived":
                st_label = "📦 Archivada"
            else:
                st_label = "💡 Activa"
            n_title = html.escape(n.get("title") or "Nota")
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
        <td style="text-align: center;">{src_badge}<br /><span style="font-size: 8.5pt; color: #64748b;">{html.escape(n_date)}</span></td>
        <td><b>{n_title}</b></td>
        <td>{n_content}</td>
        <td style="text-align: center;">{st_label}</td>
      </tr>"""
    else:
        notes_rows = """
      <tr>
        <td colspan="4" style="text-align: center; color: #64748b; font-style: italic; padding: 12px;">
          No hay notas guardadas en JARVIS para este proyecto todavía.
        </td>
      </tr>"""

    return f"""<!DOCTYPE html>
<html>
<head><title>{html.escape(title)}</title></head>
<body style="font-family: Calibri, sans-serif; font-size: 11pt; color: #1e293b; line-height: 1.5;">
  <div style="position:absolute;left:48px;top:48px;width:1120px;">
  <h1 style="color: #4f46e5; margin-bottom: 4px;">{icon} {name} — Siguientes Pasos y Notas</h1>
  <p style="color: #64748b; margin-top: 0;"><em>Sincronizado con Backlog y Notas de JARVIS — {now_str}</em></p>
  <hr style="border: 0; border-top: 2px solid #e2e8f0; margin: 15px 0;" />

  <div style="background-color: #f8fafc; border-left: 4px solid #4f46e5; padding: 12px 16px; margin-bottom: 20px;">
    <h3 style="margin: 0 0 6px 0; color: #1e1b4b;">🎯 Propósito y Visión General</h3>
    <p style="margin: 0; color: #334155;"><b>Categoría:</b> {cat} | <b>Objetivo:</b> {desc}</p>
  </div>

  <h2>📋 1. Siguientes Pasos a Realizar (Backlog Activo)</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 20px;">
    <thead>
      <tr style="background-color: #e2e8f0; font-weight: bold;">
        <th width="140" style="width: 140px; text-align: center;">Estado</th>
        <th width="840" style="width: 840px;">Paso / Tarea Planificada</th>
        <th width="100" style="width: 100px; text-align: center;">Prioridad</th>
      </tr>
    </thead>
    <tbody>
      {steps_rows}
    </tbody>
  </table>

  <h2>📝 2. Notas de JARVIS (Voz / Texto y Análisis de Mejora)</h2>
  <table border="1" cellpadding="6" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 20px;">
    <thead>
      <tr style="background-color: #e2e8f0; font-weight: bold;">
        <th width="130" style="width: 130px; text-align: center;">Origen / Fecha</th>
        <th width="250" style="width: 250px;">Título / Resumen</th>
        <th width="540" style="width: 540px;">Contenido / Análisis</th>
        <th width="160" style="width: 160px; text-align: center;">Estado</th>
      </tr>
    </thead>
    <tbody>
      {notes_rows}
    </tbody>
  </table>

  <h2>🗺️ 3. Hoja de Ruta de Evolución (Horizontes de Trabajo)</h2>
  <table border="1" cellpadding="8" cellspacing="0" width="1080" style="border-collapse: collapse; width: 1080px; border-color: #cbd5e1; margin-bottom: 20px;">
    <thead>
      <tr style="background-color: #e2e8f0;">
        <th width="360" style="width: 360px; color: #0f766e; font-weight: bold;">🌱 Horizonte 1: Inmediato & Consolidación</th>
        <th width="360" style="width: 360px; color: #1d4ed8; font-weight: bold;">⚡ Horizonte 2: Nuevas Funciones & Automatización</th>
        <th width="360" style="width: 360px; color: #6d28d9; font-weight: bold;">🚀 Horizonte 3: Escalabilidad & Visión Futura</th>
      </tr>
    </thead>
    <tbody>
      <tr style="vertical-align: top;">
        <td style="background-color: #f0fdf4;">
          <p data-tag="to-do">Completar las tareas activas y verificar en /validacion</p>
          <p data-tag="to-do">Refinar la documentación técnica y bitácoras en /docs</p>
          <p data-tag="to-do">Optimizar la estabilidad operativa y rendimiento</p>
        </td>
        <td style="background-color: #eff6ff;">
          <p data-tag="to-do">Automatizar flujos periódicos o integraciones de fondo</p>
          <p data-tag="to-do">Conectar con otros servicios y herramientas del ecosistema</p>
          <p data-tag="to-do">Mejorar alertas de observabilidad y reportes en Telegram</p>
        </td>
        <td style="background-color: #faf5ff;">
          <p data-tag="to-do">Integrar agentes IA avanzados y herramientas MCP especializadas</p>
          <p data-tag="to-do">Apertura y accesibilidad multidispositivo (móvil, tablet, escritorio)</p>
          <p data-tag="to-do">Desarrollo de nuevas capacidades estratégicas de alto impacto</p>
        </td>
      </tr>
    </tbody>
  </table>

  <h2>💡 4. Banco de Ideas, Hipótesis y Mejoras Futuras</h2>
  <div style="background-color: #fffbeb; border: 1px solid #fef3c7; border-left: 4px solid #f59e0b; padding: 12px 16px; margin-bottom: 20px;">
    <p style="margin: 0 0 8px 0; font-weight: bold; color: #92400e;">Espacio de ideación abierta:</p>
    <p data-tag="to-do">Explorar sinergias con otros proyectos del workspace</p>
    <p data-tag="to-do">Evaluar métricas y retroalimentación de uso real</p>
  </div>
  </div>
</body>
</html>"""


def cleanup_section_duplicates(api, section_id: str) -> Dict[str, int]:
    """
    Elimina páginas sin título y duplicados dentro de una sección de OneNote.
    Conserva como máximo 1 página por slot canónico (01, 02, 03) y 1 por título personalizado.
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
            if norm in seen_titles:
                if pid and api.delete_page(pid):
                    deleted_duplicates += 1
                continue
            seen_titles.add(norm)

    return {
        "deleted_untitled": deleted_untitled,
        "deleted_duplicates": deleted_duplicates,
        "total_before": len(pages),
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


def sync_project_pages(
    project_id: str,
    db_path: str = DEFAULT_DB_PATH,
    api=None,
    pages_to_sync: Tuple[str, ...] = ("03", "02", "01"),
    sleep_sec: float = 0.8,
) -> Dict[str, Any]:
    """
    Sincroniza las páginas 01, 02 y 03 de un proyecto en OneNote (en orden 03 -> 02 -> 01
    para que queden ordenadas visualmente 01 arriba, 02 en medio, 03 abajo).
    """
    if api is None:
        api = get_graph_api()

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
        results: Dict[str, Any] = {"cleanup": cleanup_info, "pages": {}}

        if "03" in pages_to_sync:
            html_03 = build_next_steps_page_html(
                project,
                bundle["in_progress_tasks"],
                bundle["pending_tasks"],
                notes=bundle["notes"],
                title=TITLE_NEXT_STEPS,
            )
            results["pages"]["03"] = upsert_page_by_title(api, sec_id, TITLE_NEXT_STEPS, html_03, sleep_sec=sleep_sec)

        if "02" in pages_to_sync:
            html_02 = build_activities_page_html(
                project,
                bundle["completed_tasks"],
                bundle["in_progress_tasks"],
                bundle["pending_tasks"],
            )
            results["pages"]["02"] = upsert_page_by_title(api, sec_id, TITLE_ACTIVITIES, html_02, sleep_sec=sleep_sec)

        if "01" in pages_to_sync:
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
