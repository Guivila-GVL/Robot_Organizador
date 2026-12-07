"""
Servicio de análisis y selección inteligente de motor IA para cada tarea.

Analiza en qué consiste cada nueva tarea de cualquier proyecto del ecosistema
(alcance técnico, capas afectadas, ficheros/módulos detectados, dominio del
proyecto, longitud de especificación, prioridad y validación) y propone el
motor específico óptimo para NO desaprovechar los motores más potentes
(Claude Opus 5.5 / Sonnet 5.5) en tareas que no los requieren, permitiendo
además consultar, seguir y modificar el motor asignado en cualquier momento.
"""

import re
from datetime import datetime
from typing import Dict, Any, List, Optional

from app.services.watchdog_service import (
    DEFAULT_MODELS_INFO,
    canonical_model_name,
    get_watchdog_status,
)
import importlib
import app.services.external_llm as _external_llm_mod
if not hasattr(_external_llm_mod, "ALL_EXTERNAL_MODELS"):
    _external_llm_mod = importlib.reload(_external_llm_mod)
ALL_EXTERNAL_MODELS = _external_llm_mod.ALL_EXTERNAL_MODELS
EXTERNAL_FREE_MODELS = _external_llm_mod.EXTERNAL_FREE_MODELS
get_available_external_models = _external_llm_mod.get_available_external_models

ENGINE_MODES = ("auto", "free", "antigravity")
FREE_ELIGIBLE_MAX_SCORE = 25
DEEPSEEK_ELIGIBLE_MAX_SCORE = 48


def normalize_engine_mode(mode: Optional[str]) -> str:
    raw = (mode or "auto").strip().lower()
    if raw in ("free", "gratuito", "externo", "external"):
        return "free"
    if raw in ("antigravity", "agy", "solo_antigravity", "gemini_claude"):
        return "antigravity"
    return "auto"

# Palabras clave de máxima complejidad (arquitectura profunda, concurrencia, seguridad crítica, cálculo nuclear)
MAX_COMPLEXITY_KEYWORDS = [
    "arquitectura", "refactor", "refactoriz",
    "concurrencia", "threading", "asyncio", "deadlock", "race condition",
    "autenticación", "autenticacion", "oauth", "jwt",
    "orquestador", "watchdog", "cola global", "queue_runner",
    "fallo grave", "corrupción", "corrupcion",
    "multiproyecto", "multi-proyecto",
    "neutrón", "neutron", "termohidrául", "termohidraul", "piroprocesado", "fbr",
]

# Palabras clave de complejidad media-alta / funcional (backend, APIs, BD, Docker, automatizaciones, multimedia)
HIGH_COMPLEXITY_KEYWORDS = [
    "endpoint", "api", "fastapi", "backend", "webhook",
    "base de datos", "sqlite", "sql", "schema", "esquema", "timescaledb", "postgres", "prisma",
    "migración", "migracion", "seguridad", "permisos", "algoritmo", "optimización", "optimizacion",
    "rendimiento", "performance", "depurar", "debug", "mcp", "n8n", "pipeline", "simulación", "simulacion",
    "scraping", "selenium", "playwright", "pdf", "excel", "csv", "parser",
    "modal", "formulario", "selector", "desplegable", "websocket", "sse", "cron",
    "ffmpeg", "video", "vídeo", "tts", "elevenlabs", "storyboard", "grafana", "esios",
    "docker", "docker-compose",
]

# Palabras clave de alcance moderado / ecosistema estándar (ajustes funcionales puntuales o integraciones habituales)
MEDIUM_SCOPE_KEYWORDS = [
    "botón", "boton", "filtro", "pestaña", "tab", "tabla", "listado", "historial",
    "tarjeta", "card", "panel", "consola", "resumen", "síntesis", "sintesis",
    "exportar", "importar", "descargar", "mostrar", "añadir", "implementar", "mejorar",
    "servicio", "service", "sincroniz", "automatiz", "tailscale", "rdp", "ssh",
    "telegram", "onenote", "notebooklm", "github", "git", "pytest", "motor", "propuesta",
    "alta oficial", "estructura base", "comprobar", "revisar", "instalar", "activar",
]

# Palabras clave de baja complejidad (documentación, limpieza, textos, ajustes cosméticos/visuales rápidos)
LOW_COMPLEXITY_KEYWORDS = [
    "readme", "markdown", ".md", "documentación", "documentacion", "documental", "docs",
    "texto", "copy", "etiqueta", "label", "renombrar", "limpieza", "limpiar",
    "css", "estilo", "color", "margen", "padding", "fuente", "icono", "icon",
    "badge", "tooltip", "placeholder", "typo", "errata", "comentario",
    "registro_hitos", "changelog", "ordenar", "ocultar", "cosmético", "cosmetico",
]

# Escalones progresivos alineados con Antigravity (Gemini Low -> Medium -> High -> Claude Low -> Medium)
COMPLEXITY_TIERS = [
    {
        "min_score": 76,
        "level": "maxima",
        "label": "Máxima Complejidad",
        "model": "Claude Opus 5.5 (Medium)",
        "saving_hint": "Requiere razonamiento arquitectónico profundo",
    },
    {
        "min_score": 66,
        "level": "alta",
        "label": "Complejidad Alta",
        "model": "Claude Sonnet 5.5 (Medium)",
        "saving_hint": "Reserva Claude Opus 5.5 usando Sonnet 5.5 Medium para código multi-capa preciso",
    },
    {
        "min_score": 58,
        "level": "alta",
        "label": "Complejidad Media-Alta (Claude Low)",
        "model": "Claude Sonnet 5.5 (Low)",
        "saving_hint": "Prioriza Claude Sonnet Low antes de escalar a Medium",
    },
    {
        "min_score": 50,
        "level": "media_alta",
        "label": "Complejidad Media-Alta (Gemini High)",
        "model": "Gemini 4 Neon (High)",
        "saving_hint": "Reserva cuota Claude usando Gemini 4 Neon High",
    },
    {
        "min_score": 42,
        "level": "media_alta",
        "label": "Complejidad Media-Alta",
        "model": "Gemini 4 Hydrogen (Medium)",
        "saving_hint": "Ahorra cuota Claude resolviendo integración funcional con Hydrogen Medium",
    },
    {
        "min_score": 34,
        "level": "media",
        "label": "Complejidad Media",
        "model": "Gemini 4 Carbon (Medium)",
        "saving_hint": "Equilibrio ideal potencia/autonomía sin gastar motores tope de gama",
    },
    {
        "min_score": 26,
        "level": "media",
        "label": "Complejidad Media-Ágil",
        "model": "Gemini 4 Neon (Medium)",
        "saving_hint": "Alta capacidad ágil preservando Carbon/Hydrogen/Claude",
    },
    {
        "min_score": 18,
        "level": "baja",
        "label": "Complejidad Baja (Hydrogen Low)",
        "model": "Gemini 4 Hydrogen (Low)",
        "saving_hint": "Prioriza variante Low para máximo ahorro de cuota",
    },
    {
        "min_score": 10,
        "level": "baja",
        "label": "Complejidad Baja (Carbon Low)",
        "model": "Gemini 4 Carbon (Low)",
        "saving_hint": "Prioriza variante Low antes que Medium/High",
    },
    {
        "min_score": -999,
        "level": "minima",
        "label": "Tarea Ligera (Neon Low)",
        "model": "Gemini 4 Neon (Low)",
        "saving_hint": "Tarea rápida/cosmética: variante Low de máxima autonomía",
    },
]

# Dominios técnicos por proyecto para enriquecer el análisis cuando se conoce project_id (9 proyectos activos)
PROJECT_DOMAIN_HINTS: Dict[str, str] = {
    "gestion_proyectos": "orquestación JARVIS",
    "videos": "pipeline audiovisual",
    "comentarista": "asistente editorial/Grafana",
    "energia_graficos": "datos energéticos/TimescaleDB",
    "certificado_humano": "plataforma web Next.js/Prisma",
    "remoto": "infraestructura remota/VPN",
    "gestion_skills": "catálogo de skills/MCP",
    "reactor": "ingeniería y cálculo FBR",
    "automatizacion": "automatización n8n y robots",
}


MCP_REQUIRED_KEYWORDS = ("onenote", "notebooklm", "mcp", "n8n")


def requires_mcp_tools(
    task: Optional[Dict[str, Any]] = None,
    *,
    title: str = "",
    description: str = "",
    validation: str = "",
    ai_proposal: str = "",
) -> bool:
    """Detecta si una tarea menciona herramientas MCP (OneNote, NotebookLM, n8n, MCP) que requieren agy.exe."""
    if task:
        title = title or task.get("title") or ""
        description = description or task.get("description") or ""
        validation = validation or task.get("validation") or task.get("milestone_description") or ""
        ai_proposal = ai_proposal or task.get("ai_proposal") or ""
    full_text = " ".join([title, description, validation, ai_proposal]).lower()
    return any(_keyword_matches(kw, full_text) for kw in MCP_REQUIRED_KEYWORDS)


def _keyword_matches(keyword: str, text: str) -> bool:
    kw = keyword.strip().lower()
    if not kw:
        return False
    # Tokens cortos o siglas exigen límite de palabra completo (evita 'ia' en 'cambiar' o 'git' en 'digitar')
    if len(kw) <= 4 and not kw.startswith("."):
        return bool(re.search(r"(?<![a-záéíóúñ0-9])" + re.escape(kw) + r"(?![a-záéíóúñ0-9])", text))
    # Raíces y palabras largas exigen inicio de palabra
    if kw[0].isalnum():
        return bool(re.search(r"(?<![a-záéíóúñ0-9])" + re.escape(kw), text))
    return kw in text


def _detect_task_scope_areas(full_text: str, project_folder: Optional[str] = None) -> List[str]:
    """Identifica qué capas funcionales toca la tarea para estimar su amplitud real."""
    scopes: List[str] = []
    if any(_keyword_matches(w, full_text) for w in ("ui", "interfaz", "frontend", "modal", "botón", "boton", "selector", "desplegable", "vista", "css", "html", "móvil", "movil", "tarjeta", "panel")):
        scopes.append("UI/Frontend")
    if any(_keyword_matches(w, full_text) for w in ("api", "endpoint", "fastapi", "backend", "servicio", "servidor", "ruta", "webhook")):
        scopes.append("Backend/API")
    if any(_keyword_matches(w, full_text) for w in ("base de datos", "sqlite", "sql", "timescaledb", "postgres", "prisma", "tabla", "columna", "persist")):
        scopes.append("Base de Datos")
    if any(_keyword_matches(w, full_text) for w in ("cola", "queue", "runner", "watchdog", "motor", "orquest", "subtarea", "desglos")):
        scopes.append("Orquestación/Motores")
    if any(_keyword_matches(w, full_text) for w in ("onenote", "notebooklm", "telegram", "github", "n8n", "grafana", "esios", "ffmpeg", "tts")):
        scopes.append("Integración Externa")
    if any(_keyword_matches(w, full_text) for w in ("readme", "documentación", "documentacion", "docs", ".md", "markdown")):
        scopes.append("Documentación")

    if project_folder:
        try:
            from app.services.ai_proposal import detect_project_files
            det = detect_project_files(full_text, project_folder)
            if len(det.get("files", [])) >= 5 and "Multi-fichero" not in scopes:
                scopes.append("Multi-fichero")
        except Exception:
            pass
    return scopes


def _score_task_complexity(
    title: str = "",
    description: str = "",
    validation: str = "",
    priority: str = "media",
    milestone_type: str = "manual",
    ai_proposal: str = "",
    project_id: str = "",
    project_folder: Optional[str] = None,
) -> Dict[str, Any]:
    """Calcula una puntuación determinista de complejidad (0..100), áreas implicadas y motivos."""
    # No contaminar la complejidad con textos genéricos autogenerados (validación estándar o plantilla de cierre IA)
    clean_val = validation or ""
    if clean_val.lower().startswith("verificar que '") and "funciona correctamente y cumple con el objetivo" in clean_val.lower():
        clean_val = ""

    # Evaluar exclusivamente el contenido real de la tarea (sin el boilerplate universal de cierre de ai_proposal)
    full_text = f"{title} {description} {clean_val}".lower()
    score = 18  # Base equilibrada: prioriza motores ágiles salvo evidencia técnica de mayor complejidad
    reasons: List[str] = []

    max_hits = [k for k in MAX_COMPLEXITY_KEYWORDS if _keyword_matches(k, full_text)]
    high_hits = [k for k in HIGH_COMPLEXITY_KEYWORDS if _keyword_matches(k, full_text)]
    med_hits = [k for k in MEDIUM_SCOPE_KEYWORDS if _keyword_matches(k, full_text)]
    low_hits = [k for k in LOW_COMPLEXITY_KEYWORDS if _keyword_matches(k, full_text)]
    scopes = _detect_task_scope_areas(full_text, project_folder=project_folder)

    if max_hits:
        pts = min(44, len(max_hits) * 14)
        score += pts
        reasons.append(f"alcance técnico profundo ({', '.join(max_hits[:3])})")

    if high_hits:
        pts = min(26, len(high_hits) * 6)
        score += pts
        reasons.append(f"implementación funcional ({', '.join(high_hits[:3])})")
    elif med_hits and not low_hits:
        pts = min(12, len(med_hits) * 3)
        score += pts
        reasons.append(f"ajuste funcional ({', '.join(med_hits[:3])})")

    # Si toca 3 o más capas de código reales (excluyendo Documentación e Integración rutinaria de cierre), sube complejidad
    code_scopes = [s for s in scopes if s not in ("Documentación", "Multi-fichero", "Integración Externa")]
    non_doc_scopes = [s for s in scopes if s not in ("Documentación", "Multi-fichero")]
    if len(code_scopes) >= 3:
        score += 10
        reasons.append(f"cambio transversal ({' + '.join(code_scopes[:3])})")
    elif len(non_doc_scopes) >= 2 and not reasons:
        score += 5
        reasons.append(f"capas {' + '.join(non_doc_scopes[:2])}")
    elif len(non_doc_scopes) == 1 and not reasons:
        reasons.append(f"alcance en {non_doc_scopes[0]}")

    if low_hits and not max_hits:
        # Descontar en tareas de limpieza, documentación o ajustes cosméticos que no impliquen arquitectura multi-capa
        if len(code_scopes) <= 1:
            pts = min(24, len(low_hits) * 8)
            score -= pts
            reasons.append(f"tarea ligera/visual/docs ({', '.join(low_hits[:3])})")

    # Longitud de la descripción como señal de múltiples requisitos o matices
    desc_len = len((description or "").strip())
    if desc_len > 600:
        score += 13
        reasons.append("especificación extensa")
    elif desc_len > 280:
        score += 6
        if len(reasons) < 2:
            reasons.append("varios requisitos detallados")
    elif desc_len < 80 and not max_hits and len(non_doc_scopes) <= 1:
        score -= 6

    # Dominio de ingeniería nuclear/cálculo complejo suma rigor si no es pura doc
    if project_id == "reactor" and not (low_hits and not max_hits and not high_hits):
        score += 10
        reasons.append("dominio técnico FBR")

    # Prioridad
    prio = (priority or "media").strip().lower()
    if prio == "urgente":
        score += 14
        reasons.append("prioridad urgente")
    elif prio == "alta":
        score += 7
    elif prio == "baja":
        score -= 10
        reasons.append("prioridad baja")

    # Tipo de verificación
    mtype = (milestone_type or "manual").strip().lower()
    if mtype in ("api", "test", "command", "http_200", "command_exit_0"):
        score += 6

    score = max(0, min(100, score))
    if not reasons:
        dom = PROJECT_DOMAIN_HINTS.get(project_id, "alcance acotado")
        reasons.append(f"tarea focalizada ({dom})")

    return {"score": score, "reasons": reasons, "scopes": scopes}


def recommend_model_for_task(
    task: Optional[Dict[str, Any]] = None,
    *,
    title: str = "",
    description: str = "",
    validation: str = "",
    priority: str = "media",
    milestone_type: str = "manual",
    ai_proposal: str = "",
    project_id: str = "",
    project_folder: Optional[str] = None,
    prefer_available: bool = False,
    engine_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Evalúa en qué consiste una tarea y propone el mejor motor IA sin desaprovechar los más potentes."""
    if task:
        title = title or task.get("title") or ""
        description = description or task.get("description") or ""
        validation = validation or task.get("validation") or task.get("milestone_description") or ""
        priority = priority if priority != "media" else (task.get("priority") or "media")
        milestone_type = milestone_type if milestone_type != "manual" else (task.get("milestone_type") or "manual")
        ai_proposal = ai_proposal or task.get("ai_proposal") or ""
        project_id = project_id or task.get("project_id") or ""
        project_folder = project_folder or task.get("folder_path") or None
        if engine_mode is None:
            engine_mode = task.get("engine_mode")

    mode = normalize_engine_mode(engine_mode)

    eval_res = _score_task_complexity(
        title=title,
        description=description,
        validation=validation,
        priority=priority,
        milestone_type=milestone_type,
        ai_proposal=ai_proposal,
        project_id=project_id,
        project_folder=project_folder,
    )
    score = eval_res["score"]
    reasons = eval_res["reasons"]
    scopes = eval_res["scopes"]

    tier = COMPLEXITY_TIERS[-1]
    for candidate in COMPLEXITY_TIERS:
        if score >= candidate["min_score"]:
            tier = candidate
            break

    ideal_model = canonical_model_name(tier["model"])
    proposed_model = ideal_model
    saving_hint = tier.get("saving_hint", "")
    availability_note = ""
    is_external = False
    is_free = False
    provider = "antigravity"

    ext_models: List[Dict[str, Any]] = []
    if mode in ("auto", "free"):
        try:
            ext_models = get_available_external_models(check_ollama_live=False)
        except Exception:
            ext_models = []

    free_ext_models = [m for m in ext_models if m.get("is_free", True)]
    deepseek_ext_models = [m for m in ext_models if m.get("provider") == "deepseek"]
    needs_mcp = requires_mcp_tools(
        title=title,
        description=description,
        validation=validation,
        ai_proposal=ai_proposal,
    )

    if needs_mcp:
        # Tareas con OneNote / NotebookLM / n8n / MCP requieren herramientas MCP nativas de agy.exe (no aider externo)
        is_external = False
        is_free = False
        provider = "antigravity"
        if ideal_model not in DEFAULT_MODELS_INFO:
            proposed_model = canonical_model_name("Gemini 4 Neon (Low)")
        saving_hint = "Requiere herramientas MCP (OneNote/NotebookLM/n8n) → asignado directamente a agy.exe (sin aider externo)"
        if mode == "free":
            availability_note = " [Modo Gratuito omitido: tarea MCP requiere agy.exe]"
    elif mode == "free":
        if free_ext_models:
            chosen_ext = free_ext_models[0]
            proposed_model = chosen_ext["name"]
            is_external = True
            is_free = True
            provider = chosen_ext.get("provider", "external")
            saving_hint = "Modo Motor Gratuito: 0% consumo de cuota Gemini/Claude"
        elif ext_models:
            chosen_ext = ext_models[0]
            proposed_model = chosen_ext["name"]
            is_external = True
            is_free = bool(chosen_ext.get("is_free", False))
            provider = chosen_ext.get("provider", "external")
            saving_hint = "Modo Motor Externo: 0% consumo de cuota Gemini/Claude"
        else:
            availability_note = " [Modo Gratuito solicitado pero sin motores externos configurados → Antigravity]"
    elif mode == "auto" and score < FREE_ELIGIBLE_MAX_SCORE and free_ext_models:
        chosen_ext = free_ext_models[0]
        proposed_model = chosen_ext["name"]
        is_external = True
        is_free = True
        provider = chosen_ext.get("provider", "external")
        saving_hint = f"Nivel 1 Gratuito (complejidad {score}/100 < {FREE_ELIGIBLE_MAX_SCORE}): 0€ sin gastar tokens ni Gemini/Claude"
    elif mode == "auto" and score < DEEPSEEK_ELIGIBLE_MAX_SCORE and deepseek_ext_models:
        # Nivel 2: DeepSeek Directo ultra-económico (deepseek-flash para <38, deepseek-v4-pro para 38..47)
        target_cli = "deepseek-flash" if score < 38 else "deepseek-v4-pro"
        chosen_ds = next((m for m in deepseek_ext_models if m.get("cli_id") == target_cli), deepseek_ext_models[0])
        proposed_model = chosen_ds["name"]
        is_external = True
        is_free = False
        provider = "deepseek"
        saving_hint = f"Nivel 2 Tokens DeepSeek ({chosen_ds['cli_id']}, complejidad {score}/100): reserva cuota Antigravity"

    if not is_external and prefer_available:
        try:
            wd = get_watchdog_status()
            models = wd.get("models", [])
            by_name = {canonical_model_name(m["name"]): m for m in models}
            ideal_info = by_name.get(ideal_model)
            if ideal_info and (ideal_info.get("is_exhausted") or ideal_info.get("quota_remaining_pct", 0) <= 0):
                # Buscar alternativa disponible más cercana en potencia (priorizando Low antes que Medium/High si es posible)
                ideal_rank = DEFAULT_MODELS_INFO.get(ideal_model, {}).get("power_rank", 4)
                available = [
                    m for m in models
                    if not m.get("is_exhausted") and m.get("quota_remaining_pct", 0) > 0
                ]
                if available:
                    available.sort(
                        key=lambda m: (
                            abs(DEFAULT_MODELS_INFO.get(canonical_model_name(m["name"]), {}).get("power_rank", 99) - ideal_rank),
                            -m.get("quota_remaining_pct", 0),
                        )
                    )
                    proposed_model = canonical_model_name(available[0]["name"])
                    availability_note = f" [{ideal_model} sin cuota → alternativa disponible]"
                elif not needs_mcp and mode == "auto" and (deepseek_ext_models or free_ext_models):
                    chosen_ext = (deepseek_ext_models or free_ext_models)[0]
                    proposed_model = chosen_ext["name"]
                    is_external = True
                    is_free = bool(chosen_ext.get("is_free", False))
                    provider = chosen_ext.get("provider", "external")
                    availability_note = " [Gemini/Claude agotados → fallback automático a motor externo]"
        except Exception:
            pass

    reason_detail = "; ".join(reasons)
    saving_suffix = f" · {saving_hint}" if saving_hint else ""
    reason_text = f"{tier['label']} ({score}/100): {reason_detail}{saving_suffix}{availability_note}"

    model_meta = ALL_EXTERNAL_MODELS.get(proposed_model) or DEFAULT_MODELS_INFO.get(proposed_model, {})
    return {
        "proposed_model": proposed_model,
        "ideal_model": ideal_model,
        "complexity_level": tier["level"],
        "complexity_label": tier["label"],
        "complexity_score": score,
        "scopes": scopes,
        "saving_hint": saving_hint,
        "power_rank": model_meta.get("power_rank", 4),
        "tier": model_meta.get("tier", ""),
        "engine_mode": mode,
        "is_external": is_external,
        "is_free": is_free,
        "provider": provider,
        "requires_mcp": needs_mcp,
        "reason": reason_text,
    }


def backfill_missing_task_models(conn=None) -> int:
    """Analiza y rellena `proposed_model`, `selected_model` y `model_selection_reason` en tareas existentes sin motor."""
    from app.database import get_db_connection
    own_conn = conn is None
    db = conn or get_db_connection()
    try:
        cur = db.cursor()
        for col_def in (
            "proposed_model TEXT DEFAULT ''",
            "selected_model TEXT DEFAULT ''",
            "model_selection_reason TEXT DEFAULT ''",
            "engine_mode TEXT DEFAULT 'auto'",
        ):
            try:
                cur.execute(f"ALTER TABLE tasks ADD COLUMN {col_def}")
            except Exception:
                pass

        rows = cur.execute("""
            SELECT t.*, p.folder_path
            FROM tasks t
            LEFT JOIN projects p ON p.id = t.project_id
            WHERE COALESCE(TRIM(t.proposed_model), '') = ''
               OR COALESCE(TRIM(t.selected_model), '') = ''
        """).fetchall()

        updated = 0
        for r in rows:
            t = dict(r)
            rec = recommend_model_for_task(t, prefer_available=False)
            prop = (t.get("proposed_model") or "").strip() or rec["proposed_model"]
            sel = (t.get("selected_model") or "").strip() or prop
            rsn = (t.get("model_selection_reason") or "").strip() or rec["reason"]
            cur.execute(
                """
                UPDATE tasks
                SET proposed_model = ?, selected_model = ?, model_selection_reason = ?
                WHERE id = ?
                """,
                (prop, sel, rsn, t["id"]),
            )
            updated += 1
        if updated:
            db.commit()
        return updated
    finally:
        if own_conn:
            db.close()


def update_task_model_selection(
    task_id: int,
    selected_model: Optional[str] = None,
    reevaluate: bool = False,
    author: str = "Usuario",
    engine_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Permite modificar directamente el motor IA de una tarea (pendiente o en cola)
    o re-evaluar automáticamente el mejor motor propuesto según su contenido actual.
    """
    from app.database import get_db_connection
    from app.services.activity_logger import log_activity

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute("ALTER TABLE tasks ADD COLUMN engine_mode TEXT DEFAULT 'auto'")
        except Exception:
            pass
        row = cur.execute(
            """
            SELECT t.*, p.name as project_name, p.folder_path
            FROM tasks t
            LEFT JOIN projects p ON p.id = t.project_id
            WHERE t.id = ?
            """,
            (task_id,),
        ).fetchone()
        if not row:
            return {"success": False, "error": f"Tarea {task_id} no encontrada"}

        task = dict(row)
        new_mode = normalize_engine_mode(engine_mode if engine_mode is not None else task.get("engine_mode"))
        rec = recommend_model_for_task(task, prefer_available=True, engine_mode=new_mode)

        prev_selected = (task.get("selected_model") or task.get("proposed_model") or "").strip()
        existing_proposed = (task.get("proposed_model") or "").strip()
        existing_reason = (task.get("model_selection_reason") or "").strip()

        raw_sel = (selected_model or "").strip()
        is_auto = reevaluate or (raw_sel.lower() in ("", "auto", "automatico", "automático", "recommended"))

        if is_auto:
            new_proposed = rec["proposed_model"]
            new_selected = new_proposed
            new_reason = rec["reason"]
        else:
            new_proposed = existing_proposed or rec["proposed_model"]
            new_selected = canonical_model_name(raw_sel)
            new_reason = existing_reason or rec["reason"]

        cur.execute(
            """
            UPDATE tasks
            SET proposed_model = ?, selected_model = ?, model_selection_reason = ?, engine_mode = ?
            WHERE id = ?
            """,
            (new_proposed, new_selected, new_reason, new_mode, task_id),
        )

        now = datetime.now().isoformat()
        if prev_selected != new_selected:
            mode_note = (
                f"re-evaluado automáticamente ({new_selected}, modo {new_mode})"
                if is_auto
                else f"ajustado manualmente a {new_selected} (propuesto IA: {new_proposed})"
            )
            cur.execute(
                "INSERT INTO comments (task_id, author, text, created_at) VALUES (?, ?, ?, ?)",
                (task_id, author, f"🤖 Motor IA {mode_note}.", now),
            )
            log_activity("MOTOR", f"🤖 Tarea #{task_id}: motor {mode_note}")

        conn.commit()
    finally:
        conn.close()

    if task.get("status") == "in_progress":
        try:
            from app.services.execution_queue import sync_execution_queue_file
            sync_execution_queue_file()
        except Exception:
            pass

    wd = get_watchdog_status()
    return {
        "success": True,
        "task_id": task_id,
        "proposed_model": new_proposed,
        "selected_model": new_selected,
        "engine_mode": new_mode,
        "is_overridden": (new_selected != new_proposed),
        "model_selection_reason": new_reason,
        "reason": new_reason,
        "complexity_level": rec["complexity_level"],
        "complexity_label": rec["complexity_label"],
        "complexity_score": rec["complexity_score"],
        "scopes": rec.get("scopes", []),
        "available_models": wd.get("models", []),
        "external_models": wd.get("external_models", []),
    }


def recalibrate_pending_unmodified_models(conn=None) -> int:
    """
    Re-evalúa las tareas en estado 'pending' cuyo motor no haya sido modificado manualmente
    (`selected_model == proposed_model` o vacío), aplicando la calibración actual para no
    desaprovechar motores tope de gama en el backlog pendiente.
    """
    from app.database import get_db_connection
    own_conn = conn is None
    db = conn or get_db_connection()
    try:
        backfill_missing_task_models(db)
        cur = db.cursor()
        rows = cur.execute("""
            SELECT t.*, p.folder_path
            FROM tasks t
            LEFT JOIN projects p ON p.id = t.project_id
            WHERE t.status = 'pending'
              AND (
                  COALESCE(TRIM(t.selected_model), '') = ''
                  OR COALESCE(TRIM(t.proposed_model), '') = ''
                  OR TRIM(t.selected_model) = TRIM(t.proposed_model)
              )
        """).fetchall()
        updated = 0
        for r in rows:
            t = dict(r)
            rec = recommend_model_for_task(t, prefer_available=False)
            new_prop = rec["proposed_model"]
            new_rsn = rec["reason"]
            if (t.get("proposed_model") or "").strip() != new_prop or (t.get("model_selection_reason") or "").strip() != new_rsn:
                cur.execute(
                    """
                    UPDATE tasks
                    SET proposed_model = ?, selected_model = ?, model_selection_reason = ?
                    WHERE id = ?
                    """,
                    (new_prop, new_prop, new_rsn, t["id"]),
                )
                updated += 1
        if updated:
            db.commit()
        return updated
    finally:
        if own_conn:
            db.close()


def get_tasks_model_overview(project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Devuelve el resumen de seguimiento de motores propuestos vs seleccionados en las tareas
    de uno o todos los proyectos, cuantificando el ahorro de motores tope de gama (Opus/Sonnet).
    """
    from app.database import get_db_connection
    conn = get_db_connection()
    try:
        backfill_missing_task_models(conn)
        cur = conn.cursor()
        params: List[Any] = []
        where_sql = ""
        if project_id and project_id != "all":
            where_sql = "WHERE t.project_id = ?"
            params.append(project_id)

        rows = cur.execute(f"""
            SELECT t.id, t.project_id, p.name AS project_name, p.icon AS project_icon,
                   t.title, t.status, t.priority,
                   t.proposed_model, t.selected_model, t.model_selection_reason
            FROM tasks t
            LEFT JOIN projects p ON p.id = t.project_id
            {where_sql}
            ORDER BY
                CASE t.status WHEN 'in_progress' THEN 0 WHEN 'pending' THEN 1 ELSE 2 END ASC,
                t.id DESC
        """, tuple(params)).fetchall()

        top_models = {"Claude Opus 5.5 (Medium)", "Claude Sonnet 5.5 (Medium)"}
        by_selected: Dict[str, int] = {}
        by_proposed: Dict[str, int] = {}
        overridden_count = 0
        non_top_count = 0
        active_tasks: List[Dict[str, Any]] = []

        for r in rows:
            d = dict(r)
            prop = canonical_model_name(d.get("proposed_model") or "")
            sel = canonical_model_name(d.get("selected_model") or prop)
            is_overridden = bool(prop and sel and prop != sel)
            if is_overridden:
                overridden_count += 1
            if sel not in top_models:
                non_top_count += 1
            by_proposed[prop] = by_proposed.get(prop, 0) + 1
            by_selected[sel] = by_selected.get(sel, 0) + 1
            if d.get("status") in ("in_progress", "pending"):
                active_tasks.append({
                    **d,
                    "proposed_model": prop,
                    "selected_model": sel,
                    "is_overridden": is_overridden,
                })

        total = len(rows)
        saved_pct = int(round((non_top_count / total) * 100)) if total > 0 else 0
        wd = get_watchdog_status()
        return {
            "success": True,
            "project_id": project_id or "all",
            "total_tasks": total,
            "active_tasks_count": len(active_tasks),
            "overridden_count": overridden_count,
            "top_tier_saved_count": non_top_count,
            "top_tier_saved_pct": saved_pct,
            "by_proposed_model": by_proposed,
            "by_selected_model": by_selected,
            "active_tasks": active_tasks[:80],
            "available_models": wd.get("models", []),
        }
    finally:
        conn.close()
