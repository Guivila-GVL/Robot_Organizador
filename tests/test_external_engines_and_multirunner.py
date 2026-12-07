import os
import json
from unittest.mock import patch

import app.services.external_llm as ext_llm
from app.services.ai_proposal import build_task_proposal
from app.services.final_summary import build_final_summary_markdown
from app.services.model_selector import recommend_model_for_task
from app.services.queue_runner import (
    AgyRunnerAdapter,
    ExternalCliRunnerAdapter,
    get_runner_adapter,
    _pick_next_available_model,
)
from app.services.watchdog_service import get_watchdog_status


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_external_llm_priority_and_fallback(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    # Sin claves configuradas -> fallo controlado sin red
    with patch("app.services.external_llm._load_dotenv_dict", return_value={}):
        res = ext_llm.call_external_chat_completion([{"role": "user", "content": "hola"}])
        assert res["success"] is False

    # Con OpenRouter y Groq configurados: si OpenRouter falla, salta a Groq
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-test")
    monkeypatch.setenv("GROQ_API_KEY", "groq-test")
    calls = []

    def fake_post(url, api_key, model, messages, **kwargs):
        calls.append((url, model))
        if "openrouter.ai" in url:
            raise RuntimeError("429 openrouter")
        return {"content": "Respuesta desde Groq", "raw": {}}

    with patch("app.services.external_llm._load_dotenv_dict", return_value={}), \
         patch("app.services.external_llm._post_openai_compatible", side_effect=fake_post):
        res = ext_llm.call_external_chat_completion([{"role": "user", "content": "hola"}])
        assert res["success"] is True
        assert res["provider"] == "groq"
        assert "Respuesta desde Groq" in res["content"]
        assert any("openrouter.ai" in c[0] for c in calls)
        assert any("api.groq.com" in c[0] for c in calls)


def test_ai_proposal_uses_external_with_gemini_fallback():
    with patch("app.services.external_llm.call_external_chat_completion", return_value={
        "success": True,
        "content": "Estrategia generada por Qwen3 Coder (:free).",
        "provider": "openrouter",
        "model": "qwen/qwen3-coder:free",
        "engine_label": "openrouter:qwen/qwen3-coder:free",
    }):
        prop = build_task_proposal("Corregir typo en README.md", title="Fix typo README")
        assert prop["proposal_engine"] == "openrouter:qwen/qwen3-coder:free"
        assert "Qwen3 Coder (:free)" in prop["strategy"]

    # Fallback a Gemini/local si falla o no hay clave
    with patch("app.services.external_llm.call_external_chat_completion", return_value={"success": False, "error": "no key"}):
        prop_fb = build_task_proposal("Corregir typo en README.md", title="Fix typo README")
        assert prop_fb["proposal_engine"] == "gemini/local"
        assert "Fix typo README" in prop_fb["strategy"]


def test_final_summary_uses_external_with_gemini_fallback():
    task = {"id": 999, "title": "Ajuste CSS", "description": "Cambiar color de botón", "status": "completed"}
    changes = {"files": [{"path": "app/static/css/style.css", "status": "M", "additions": 2, "deletions": 1}], "pending_files": []}

    with patch("app.services.external_llm.call_external_chat_completion", return_value={
        "success": True,
        "content": "Resumen sintetizado por DeepSeek R1 (:free).",
        "provider": "openrouter",
        "model": "deepseek/deepseek-r1:free",
        "engine_label": "openrouter:deepseek/deepseek-r1:free",
    }):
        md = build_final_summary_markdown(task, [], changes, result_text="OK")
        assert "DeepSeek R1 (:free)" in md
        assert "motor resumen: openrouter:deepseek/deepseek-r1:free" in md

    with patch("app.services.external_llm.call_external_chat_completion", return_value={"success": False, "error": "no key"}):
        md_fb = build_final_summary_markdown(task, [], changes, result_text="Ajuste aplicado")
        assert "Ajuste aplicado" in md_fb
        assert "motor resumen: gemini/local" in md_fb


def test_smart_model_selector_savings_and_modes():
    fake_ext = [{
        "name": "OpenRouter: Qwen3 Coder (:free)",
        "cli_id": "qwen/qwen3-coder:free",
        "provider": "openrouter",
        "power_rank": 8,
        "tier": "OpenRouter :free",
        "is_external": True,
        "is_free": True,
        "is_exhausted": False,
        "quota_remaining_pct": 100,
    }]
    fake_wd_ok = {
        "models": [
            {"name": "Gemini 4 Neon (Medium)", "is_exhausted": False, "quota_remaining_pct": 90},
            {"name": "Gemini 4 Hydrogen (Low)", "is_exhausted": False, "quota_remaining_pct": 90},
        ]
    }
    fake_wd_exhausted = {
        "models": [
            {"name": "Claude Opus 5.5 (Medium)", "is_exhausted": True, "quota_remaining_pct": 0},
            {"name": "Gemini 4 Neon (Medium)", "is_exhausted": True, "quota_remaining_pct": 0},
        ]
    }

    with patch("app.services.model_selector.get_available_external_models", return_value=fake_ext), \
         patch("app.services.model_selector.get_watchdog_status", return_value=fake_wd_ok):
        # 1. Tarea ligera (< 25/100) en modo Auto -> agy.exe (Gemini 4 Neon Low), NUNCA motor externo/aider
        rec_auto = recommend_model_for_task(
            title="Corregir typo en README",
            description="Ajustar texto de etiqueta CSS",
            priority="baja",
            engine_mode="auto",
        )
        assert rec_auto["complexity_score"] < 25
        assert rec_auto["proposed_model"] == "Gemini 4 Neon (Low)"
        assert rec_auto["is_external"] is False
        assert rec_auto["is_free"] is False
        assert rec_auto["provider"] == "antigravity"

        # 2. Misma tarea en modo Solo Antigravity -> NO elige motor externo
        rec_agy = recommend_model_for_task(
            title="Corregir typo en README",
            description="Ajustar texto de etiqueta CSS",
            priority="baja",
            engine_mode="antigravity",
        )
        assert rec_agy["is_external"] is False
        assert rec_agy["proposed_model"].startswith("Gemini")

        # 3. Tarea compleja en modo Motor Gratuito (forzado manualmente) -> usa motor gratuito
        rec_free = recommend_model_for_task(
            title="Refactorizar arquitectura FastAPI y concurrencia",
            description="Cambios profundos en backend y SQLite",
            priority="urgente",
            engine_mode="free",
        )
        assert rec_free["is_external"] is True
        assert rec_free["proposed_model"] == "OpenRouter: Qwen3 Coder (:free)"

    # 4. Cuando Gemini/Claude están agotados en modo Auto, NO hace fallback a motor externo (evita aider)
    with patch("app.services.model_selector.get_available_external_models", return_value=fake_ext), \
         patch("app.services.model_selector.get_watchdog_status", return_value=fake_wd_exhausted):
        rec_fb = recommend_model_for_task(
            title="Implementar endpoint FastAPI",
            description="Nuevo endpoint REST",
            prefer_available=True,
            engine_mode="auto",
        )
        assert rec_fb["is_external"] is False
        assert rec_fb["provider"] == "antigravity"


def test_multirunner_adapter_and_pick_model():
    agy_adapter = get_runner_adapter({"name": "Gemini 4 Carbon (Medium)", "cli_id": "gemini-4-carbon-medium"})
    assert isinstance(agy_adapter, AgyRunnerAdapter)
    cmd_agy = agy_adapter.build_command("hola", {"cli_id": "gemini-4-carbon-medium"}, ROOT, {"id": 1})
    assert "agy.exe" in cmd_agy[0].lower()

    ext_info = {
        "name": "OpenRouter: Qwen3 Coder (:free)",
        "cli_id": "qwen/qwen3-coder:free",
        "provider": "openrouter",
        "is_external": True,
    }
    ext_adapter = get_runner_adapter(ext_info)
    assert isinstance(ext_adapter, ExternalCliRunnerAdapter)
    with patch.object(ExternalCliRunnerAdapter, "_detect_external_cli", return_value=""):
        fallback_adapter = ExternalCliRunnerAdapter(cli_bin="")
        cmd_ext = fallback_adapter.build_command("hola", ext_info, ROOT, {"id": 386})
        assert "app.services.external_agent_runner" in cmd_ext
        env_ext = fallback_adapter.build_env(ext_info)
        assert ROOT in env_ext.get("PYTHONPATH", "").split(os.pathsep)

    fake_ext = [{**ext_info, "is_exhausted": False, "quota_remaining_pct": 100}]
    fake_wd = {"models": [{"name": "Gemini 4 Neon (Medium)", "cli_id": "gemini-4-neon-medium", "is_exhausted": False, "quota_remaining_pct": 80}]}
    with patch("app.services.external_llm.get_available_external_models", return_value=fake_ext), \
         patch("app.services.queue_runner.get_watchdog_status", return_value=fake_wd):
        picked_free = _pick_next_available_model([], engine_mode="free")
        assert picked_free["name"] == "OpenRouter: Qwen3 Coder (:free)"
        picked_agy = _pick_next_available_model([], engine_mode="antigravity")
        assert picked_agy["name"] == "Gemini 4 Neon (Medium)"


def test_watchdog_and_ui_contain_external_controls():
    wd = get_watchdog_status(check_quotas_live=False)
    assert "external_providers" in wd
    assert len(wd["external_providers"]) == 3
    ids = {p["id"] for p in wd["external_providers"]}
    assert ids == {"openrouter", "groq", "deepseek"}
    assert "ollama" not in ids
    assert "unified_models" in wd and len(wd["unified_models"]) >= 10
    assert all(m.get("provider") != "ollama" for m in wd["unified_models"])

    with open(os.path.join(ROOT, "app", "templates", "index.html"), "r", encoding="utf-8") as f:
        html = f.read()
    assert "watchdogExternalProviders" not in html
    assert "ollama" not in html.lower()
    assert "modelsListContainer" in html
    assert "Panel Único de Motores" in html
    assert "formTaskEngineMode" in html
    assert "launchTaskEngineMode" in html
    assert "Auto (Ahorro" in html
    assert "Motor Gratuito" in html
    assert "Solo Antigravity" in html
