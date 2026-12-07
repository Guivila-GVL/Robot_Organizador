"""
Tests unitarios de la Tarea #422:
- En modo 'auto', ninguna tarea completa se asigna a DeepSeek/OpenRouter/Groq (ni por complejidad ni por fallback).
- Las tareas sencillas en modo 'auto' se asignan a Gemini 4 Neon/Carbon/Hydrogen (Low) vía agy.exe.
- La escalera de _pick_next_available_model en modo 'auto' sigue:
  Gemini 4 Neon (Low) -> Carbon (Low) -> Hydrogen (Low) -> Medium -> High -> Claude.
- El modo manual 'free' solo actúa si el usuario lo fuerza explícitamente (y la tarea no requiere MCP).
- ai_proposal y final_summary siguen usando motores externos (OpenRouter/Groq/DeepSeek).
"""
from unittest.mock import patch

from app.services.ai_proposal import build_task_proposal
from app.services.final_summary import build_final_summary_markdown
from app.services.model_selector import recommend_model_for_task
from app.services.queue_runner import _pick_next_available_model


FAKE_EXT_MODELS = [
    {
        "name": "OpenRouter: Qwen3 Coder (:free)",
        "cli_id": "qwen/qwen3-coder:free",
        "provider": "openrouter",
        "is_external": True,
        "is_free": True,
        "is_exhausted": False,
        "quota_remaining_pct": 100,
    },
    {
        "name": "Groq: Llama 3.3 70B",
        "cli_id": "llama-3.3-70b-versatile",
        "provider": "groq",
        "is_external": True,
        "is_free": True,
        "is_exhausted": False,
        "quota_remaining_pct": 100,
    },
    {
        "name": "DeepSeek: Flash",
        "cli_id": "deepseek-flash",
        "provider": "deepseek",
        "is_external": True,
        "is_free": False,
        "is_exhausted": False,
        "quota_remaining_pct": 100,
    },
]


def test_auto_mode_never_assigns_external_engines_for_full_tasks():
    samples = [
        {"title": "Corregir typo en README.md", "description": "Ajustar texto CSS", "priority": "baja"},
        {"title": "Añadir botón filtro en tabla", "description": "Mejorar listado de tareas en panel", "priority": "media"},
        {"title": "Implementar endpoint FastAPI y modal", "description": "Crear API REST y formulario", "priority": "alta"},
        {"title": "Refactorizar arquitectura concurrencia", "description": "Threading, deadlock y SQLite", "priority": "urgente"},
    ]
    with patch("app.services.model_selector.get_available_external_models", return_value=FAKE_EXT_MODELS):
        for t in samples:
            rec = recommend_model_for_task(**t, engine_mode="auto")
            assert rec["is_external"] is False
            assert rec["provider"] == "antigravity"
            assert not any(ext in rec["proposed_model"] for ext in ("DeepSeek", "OpenRouter", "Groq"))

        # Tarea sencilla -> Gemini 4 Neon/Carbon/Hydrogen (Low)
        simple = recommend_model_for_task(
            title="Corregir typo en README.md",
            description="Ajustar texto CSS",
            priority="baja",
            engine_mode="auto",
        )
        assert simple["proposed_model"] in (
            "Gemini 4 Neon (Low)",
            "Gemini 4 Carbon (Low)",
            "Gemini 4 Hydrogen (Low)",
        )


def test_auto_ladder_order_in_queue_runner_starts_with_gemini_low():
    wd_models = [
        {"name": "Claude Opus 5.5 (Medium)", "level": "Medium", "is_exhausted": False, "quota_remaining_pct": 100},
        {"name": "Gemini 4 Neon (High)", "level": "High", "is_exhausted": False, "quota_remaining_pct": 100},
        {"name": "Gemini 4 Neon (Medium)", "level": "Medium", "is_exhausted": False, "quota_remaining_pct": 100},
        {"name": "Gemini 4 Hydrogen (Low)", "level": "Low", "is_exhausted": False, "quota_remaining_pct": 100},
        {"name": "Gemini 4 Carbon (Low)", "level": "Low", "is_exhausted": False, "quota_remaining_pct": 90},
        {"name": "Gemini 4 Neon (Low)", "level": "Low", "is_exhausted": False, "quota_remaining_pct": 80},
    ]
    with patch("app.services.external_llm.get_available_external_models", return_value=FAKE_EXT_MODELS), \
         patch("app.services.queue_runner.get_watchdog_status", return_value={"models": wd_models}):
        tried = []
        order = []
        while True:
            picked = _pick_next_available_model(tried, engine_mode="auto")
            if not picked:
                break
            order.append(picked["name"])
            tried.append(picked["name"])

        assert order == [
            "Gemini 4 Neon (Low)",
            "Gemini 4 Carbon (Low)",
            "Gemini 4 Hydrogen (Low)",
            "Gemini 4 Neon (Medium)",
            "Gemini 4 Neon (High)",
            "Claude Opus 5.5 (Medium)",
        ]

        # Incluso si llega un preferred_model externo antiguo en modo 'auto', no lo usa
        legacy_pick = _pick_next_available_model([], preferred_model="DeepSeek: Flash", engine_mode="auto")
        assert legacy_pick is not None
        assert legacy_pick["name"] == "Gemini 4 Neon (Low)"


def test_manual_free_mode_and_fast_text_analysis_still_use_external_engines():
    with patch("app.services.model_selector.get_available_external_models", return_value=FAKE_EXT_MODELS):
        rec_free = recommend_model_for_task(
            title="Corregir typo en README.md",
            description="Ajustar texto CSS",
            priority="baja",
            engine_mode="free",
        )
        assert rec_free["is_external"] is True
        assert rec_free["proposed_model"] == "OpenRouter: Qwen3 Coder (:free)"

    with patch("app.services.external_llm.call_external_chat_completion", return_value={
        "success": True,
        "content": "Plan rápido con Groq.",
        "provider": "groq",
        "model": "llama-3.3-70b-versatile",
        "engine_label": "groq:llama-3.3-70b-versatile",
    }):
        prop = build_task_proposal("Ajustar botón", title="Botón CSS")
        assert prop["proposal_engine"] == "groq:llama-3.3-70b-versatile"

    with patch("app.services.external_llm.call_external_chat_completion", return_value={
        "success": True,
        "content": "Resumen rápido con OpenRouter.",
        "provider": "openrouter",
        "model": "qwen/qwen3-coder:free",
        "engine_label": "openrouter:qwen/qwen3-coder:free",
    }):
        md = build_final_summary_markdown({"id": 422, "title": "Test", "status": "completed"}, [], {"files": [], "pending_files": []})
        assert "motor resumen: openrouter:qwen/qwen3-coder:free" in md
