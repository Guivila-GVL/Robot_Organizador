"""
Servicio de selección inteligente de motor IA según la complejidad de la tarea.

Evita gastar cuota de los modelos más potentes (Claude Opus / Sonnet) en tareas
sencillas (documentación, ajustes visuales, textos, tareas menores) y reserva
la máxima potencia para arquitectura, depuración compleja o integraciones críticas.
"""

from typing import Dict, Any, List, Optional
from app.services.watchdog_service import (
    DEFAULT_MODELS_INFO,
    canonical_model_name,
    get_watchdog_status,
)

# Palabras clave por nivel de complejidad técnico
MAX_COMPLEXITY_KEYWORDS = [
    "arquitectura", "refactor", "refactoriz", "migración", "migracion",
    "concurrencia", "threading", "async", "asyncio", "deadlock", "race condition",
    "seguridad", "autenticación", "autenticacion", "oauth", "jwt", "permisos",
    "base de datos", "sqlite", "sql", "schema", "esquema", "integración", "integracion",
    "orquest", "watchdog", "cola global", "queue_runner", "mcp", "n8n",
    "algoritmo", "optimización", "optimizacion", "rendimiento", "performance",
    "depurar", "debug", "crítico", "critico", "fallo grave", "corrupción", "corrupcion",
    "multi-proyecto", "multiproyecto", "descomponer", "pipeline",
]

HIGH_COMPLEXITY_KEYWORDS = [
    "endpoint", "api", "fastapi", "backend", "servicio", "service",
    "webhook", "telegram", "onenote", "notebooklm", "github", "git",
    "test", "pytest", "validación", "validacion", "scraping", "selenium",
    "playwright", "pdf", "excel", "parser", "sincroniz", "automatiz",
    "modal", "formulario", "websocket", "sse", "cron",
]

LOW_COMPLEXITY_KEYWORDS = [
    "readme", "markdown", ".md", "documentación", "documentacion", "docs",
    "texto", "copy", "etiqueta", "label", "título", "titulo", "renombrar",
    "css", "estilo", "color", "margen", "padding", "fuente", "icono", "icon",
    "badge", "tooltip", "placeholder", "typo", "errata", "comentario",
    "registro_hitos", "changelog", "ordenar", "ocultar", "mostrar",
]

COMPLEXITY_TIERS = [
    {
        "min_score": 75,
        "level": "maxima",
        "label": "Máxima Complejidad",
        "model": "Claude Opus 5.5 (Medium)",
    },
    {
        "min_score": 52,
        "level": "alta",
        "label": "Complejidad Alta",
        "model": "Claude Sonnet 5.5 (Medium)",
    },
    {
        "min_score": 35,
        "level": "media_alta",
        "label": "Complejidad Media-Alta",
        "model": "Gemini 4 Hydrogen (Medium)",
    },
    {
        "min_score": 20,
        "level": "media",
        "label": "Complejidad Media",
        "model": "Gemini 4 Carbon (Medium)",
    },
    {
        "min_score": 8,
        "level": "baja",
        "label": "Complejidad Baja",
        "model": "Gemini 4 Neon (Medium)",
    },
    {
        "min_score": -999,
        "level": "minima",
        "label": "Tarea Ligera",
        "model": "Gemini 4 Hydrogen (Low)",
    },
]


def _score_task_complexity(
    title: str = "",
    description: str = "",
    validation: str = "",
    priority: str = "media",
    milestone_type: str = "manual",
    ai_proposal: str = "",
) -> Dict[str, Any]:
    """Calcula una puntuación determinista de complejidad (0..100) y sus motivos."""
    full_text = f"{title} {description} {validation} {ai_proposal}".lower()
    score = 22  # Base: complejidad media-baja por defecto
    reasons: List[str] = []

    max_hits = [k for k in MAX_COMPLEXITY_KEYWORDS if k in full_text]
    high_hits = [k for k in HIGH_COMPLEXITY_KEYWORDS if k in full_text]
    low_hits = [k for k in LOW_COMPLEXITY_KEYWORDS if k in full_text]

    if max_hits:
        pts = min(45, len(max_hits) * 14)
        score += pts
        reasons.append(f"alcance técnico profundo ({', '.join(max_hits[:3])})")

    if high_hits:
        pts = min(28, len(high_hits) * 8)
        score += pts
        reasons.append(f"implementación funcional ({', '.join(high_hits[:3])})")

    if low_hits and not max_hits:
        pts = min(24, len(low_hits) * 8)
        score -= pts
        reasons.append(f"tarea ligera/visual/docs ({', '.join(low_hits[:3])})")

    # Longitud del prompt / descripción como señal de múltiples requisitos
    desc_len = len((description or "").strip())
    if desc_len > 600:
        score += 14
        reasons.append("especificación extensa")
    elif desc_len > 280:
        score += 7
    elif desc_len < 80 and not max_hits:
        score -= 6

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
    if mtype in ("api", "test", "command"):
        score += 6

    score = max(0, min(100, score))
    return {"score": score, "reasons": reasons}


def recommend_model_for_task(
    task: Optional[Dict[str, Any]] = None,
    *,
    title: str = "",
    description: str = "",
    validation: str = "",
    priority: str = "media",
    milestone_type: str = "manual",
    ai_proposal: str = "",
    prefer_available: bool = False,
) -> Dict[str, Any]:
    """Evalúa una tarea y propone el motor IA más adecuado sin malgastar potencia."""
    if task:
        title = title or task.get("title") or ""
        description = description or task.get("description") or ""
        validation = validation or task.get("validation") or task.get("milestone_description") or ""
        priority = priority if priority != "media" else (task.get("priority") or "media")
        milestone_type = milestone_type if milestone_type != "manual" else (task.get("milestone_type") or "manual")
        ai_proposal = ai_proposal or task.get("ai_proposal") or ""

    eval_res = _score_task_complexity(
        title=title,
        description=description,
        validation=validation,
        priority=priority,
        milestone_type=milestone_type,
        ai_proposal=ai_proposal,
    )
    score = eval_res["score"]
    reasons = eval_res["reasons"]

    tier = COMPLEXITY_TIERS[-1]
    for candidate in COMPLEXITY_TIERS:
        if score >= candidate["min_score"]:
            tier = candidate
            break

    ideal_model = canonical_model_name(tier["model"])
    proposed_model = ideal_model
    availability_note = ""

    if prefer_available:
        try:
            wd = get_watchdog_status()
            models = wd.get("models", [])
            by_name = {canonical_model_name(m["name"]): m for m in models}
            ideal_info = by_name.get(ideal_model)
            if ideal_info and (ideal_info.get("is_exhausted") or ideal_info.get("quota_remaining_pct", 0) <= 0):
                # Buscar alternativa disponible más cercana en potencia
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
                    availability_note = f" ({ideal_model} agotado; alternativa disponible)"
        except Exception:
            pass

    reason_detail = "; ".join(reasons) if reasons else "evaluación estándar de complejidad"
    reason_text = f"{tier['label']} (score {score}/100): {reason_detail}{availability_note}"

    model_meta = DEFAULT_MODELS_INFO.get(proposed_model, {})
    return {
        "proposed_model": proposed_model,
        "ideal_model": ideal_model,
        "complexity_level": tier["level"],
        "complexity_label": tier["label"],
        "complexity_score": score,
        "power_rank": model_meta.get("power_rank", 4),
        "tier": model_meta.get("tier", ""),
        "reason": reason_text,
    }
