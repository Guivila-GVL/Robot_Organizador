import io
import json
import os
from unittest.mock import patch

import app.services.external_llm as ext_llm
from app.services.ai_proposal import build_task_proposal
from app.services.final_summary import build_final_summary_markdown
from app.services.model_selector import recommend_model_for_task
from app.services.queue_runner import (
    ExternalCliRunnerAdapter,
    _pick_next_available_model,
    get_runner_adapter,
)
from app.services.watchdog_service import (
    DEFAULT_MODELS_INFO,
    canonical_model_name,
    get_watchdog_status,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _FakeHttpResp:
    def __init__(self, payload: dict):
        self._data = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_deepseek_direct_integration_and_aider_multirunner(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test-key")

    calls = []

    def fake_post(url, api_key, model, messages, **kwargs):
        calls.append((url, api_key, model))
        return {"content": "Propuesta generada con DeepSeek Directo", "raw": {}}

    with patch("app.services.external_llm._load_dotenv_dict", return_value={}), \
         patch("app.services.external_llm._post_openai_compatible", side_effect=fake_post):
        res = ext_llm.call_external_chat_completion(
            [{"role": "user", "content": "hola"}],
            preferred_provider="deepseek",
            preferred_model="deepseek-flash",
        )
        assert res["success"] is True
        assert res["provider"] == "deepseek"
        assert res["model"] == "deepseek-flash"
        assert calls[0][0] == "https://api.deepseek.com/v1/chat/completions"
        assert calls[0][1] == "ds-test-key"

    # Verificar ai_proposal.py y final_summary.py con DeepSeek Directo
    with patch("app.services.external_llm.call_external_chat_completion", return_value={
        "success": True,
        "content": "Plan con deepseek-v4-pro.",
        "provider": "deepseek",
        "model": "deepseek-v4-pro",
        "engine_label": "deepseek:deepseek-v4-pro",
    }):
        prop = build_task_proposal("Endpoint FastAPI", title="Nuevo endpoint")
        assert prop["proposal_engine"] == "deepseek:deepseek-v4-pro"
        md = build_final_summary_markdown({"id": 395, "title": "Test", "status": "completed"}, [], {"files": [], "pending_files": []})
        assert "motor resumen: deepseek:deepseek-v4-pro" in md

    # Verificar Multi-Runner (aider + fallback) para DeepSeek Directo
    ds_info = {
        "name": "DeepSeek: Flash",
        "cli_id": "deepseek-flash",
        "provider": "deepseek",
        "is_external": True,
    }
    adapter = get_runner_adapter(ds_info)
    assert isinstance(adapter, ExternalCliRunnerAdapter)
    aider_adapter = ExternalCliRunnerAdapter(cli_bin="/usr/local/bin/aider")
    cmd_aider = aider_adapter.build_command("Implementar X", ds_info, ROOT, {"id": 395})
    assert "deepseek/deepseek-flash" in cmd_aider
    env_ds = aider_adapter.build_env(ds_info)
    assert env_ds.get("DEEPSEEK_API_KEY") == "ds-test-key"
    assert env_ds.get("OPENAI_API_BASE") == "https://api.deepseek.com/v1"


def test_live_deepseek_balance_and_openrouter_daily_quota(monkeypatch):
    ext_llm._LIVE_QUOTA_CACHE.clear()
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-live-test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-live-test")

    def fake_urlopen(req, timeout=4.0):
        url = req.full_url
        if "api.deepseek.com/user/balance" in url:
            return _FakeHttpResp({
                "is_available": True,
                "balance_infos": [{"currency": "USD", "total_balance": "2.00"}],
            })
        if "openrouter.ai/api/v1/auth/key" in url:
            return _FakeHttpResp({
                "data": {"free_model_daily_requests": {"used": 5, "limit": 50, "remaining": 45}}
            })
        raise AssertionError(f"URL inesperada: {url}")

    with patch("app.services.external_llm._load_dotenv_dict", return_value={}), \
         patch("urllib.request.urlopen", side_effect=fake_urlopen):
        ds_bal = ext_llm.fetch_deepseek_balance(force_refresh=True)
        assert ds_bal["ok"] is True
        assert ds_bal["is_available"] is True
        assert ds_bal["display"] == "$2.00 USD"

        or_q = ext_llm.fetch_openrouter_quota(force_refresh=True)
        assert or_q["ok"] is True
        assert or_q["remaining"] == 45
        assert or_q["limit"] == 50
        assert or_q["display"] == "45/50 reqs/día"


def test_progressive_ladder_free_deepseek_gemini_low_med_high_claude():
    # Verificar canonical_model_name y variantes Low explícitas en catálogo
    for low_name in ("Gemini 4 Neon (Low)", "Gemini 4 Carbon (Low)", "Gemini 4 Hydrogen (Low)", "Claude Sonnet 5.5 (Low)"):
        assert low_name in DEFAULT_MODELS_INFO
    assert canonical_model_name("gemini-4-neon-low") == "Gemini 4 Neon (Low)"
    assert canonical_model_name("gemini-4-carbon-low") == "Gemini 4 Carbon (Low)"
    assert canonical_model_name("gemini-4-hydrogen-low") == "Gemini 4 Hydrogen (Low)"
    assert canonical_model_name("deepseek-flash") == "DeepSeek: Flash"
    assert canonical_model_name("deepseek-v4-pro") == "DeepSeek: V4 Pro"

    fake_ext_all = [
        {"name": "OpenRouter: Qwen3 Coder (:free)", "cli_id": "qwen/qwen3-coder:free", "provider": "openrouter", "is_external": True, "is_free": True, "is_exhausted": False, "quota_remaining_pct": 100},
        {"name": "DeepSeek: Flash", "cli_id": "deepseek-flash", "provider": "deepseek", "is_external": True, "is_free": False, "is_exhausted": False, "quota_remaining_pct": 100},
        {"name": "DeepSeek: V4 Pro", "cli_id": "deepseek-v4-pro", "provider": "deepseek", "is_external": True, "is_free": False, "is_exhausted": False, "quota_remaining_pct": 100},
    ]

    with patch("app.services.model_selector.get_available_external_models", return_value=fake_ext_all):
        # Nivel 1 en modo 'auto': empieza siempre por Gemini 4 Neon (Low) en agy.exe (nunca externos)
        r1 = recommend_model_for_task(
            title="Corregir typo en README.md",
            description="Ajustar texto CSS",
            priority="baja",
            engine_mode="auto",
        )
        assert r1["proposed_model"] == "Gemini 4 Neon (Low)"
        assert r1["is_external"] is False
        assert r1["provider"] == "antigravity"

        # Modo manual 'free': solo si el usuario lo fuerza explícitamente
        r1_free = recommend_model_for_task(
            title="Corregir typo en README.md",
            description="Ajustar texto CSS",
            priority="baja",
            engine_mode="free",
        )
        assert r1_free["proposed_model"] == "OpenRouter: Qwen3 Coder (:free)"
        assert r1_free["is_free"] is True

        # Nivel 2 en modo 'auto' para tarea moderada (25..47): Gemini 4 (nunca DeepSeek)
        r2 = recommend_model_for_task(
            title="Añadir botón y tabla en panel de historial",
            description="Implementar filtro por estado y endpoint rápido de consulta en FastAPI",
            priority="media",
            engine_mode="auto",
        )
        assert 25 <= r2["complexity_score"] < 48
        assert r2["proposed_model"].startswith("Gemini 4")
        assert r2["is_external"] is False
        assert r2["provider"] == "antigravity"

        # Nivel 3 (modo Antigravity): prioriza Gemini Low antes que Medium/High
        r3_low = recommend_model_for_task(
            title="Corregir typo en README.md",
            description="Ajustar texto CSS",
            priority="baja",
            engine_mode="antigravity",
        )
        assert "(Low)" in r3_low["proposed_model"]
        assert "Gemini" in r3_low["proposed_model"]

        # Complejidad máxima -> Claude Opus/Sonnet
        r4_max = recommend_model_for_task(
            title="Refactorizar arquitectura de concurrencia y watchdog multiproyecto",
            description="Corregir race condition, deadlock en asyncio, autenticación OAuth/JWT y migración de base de datos SQLite.",
            priority="urgente",
            milestone_type="test",
            engine_mode="auto",
        )
        assert "Claude" in r4_max["proposed_model"]

    # Verificar que _pick_next_available_model prioriza Gemini Low antes que Medium/High en Antigravity
    fake_wd = {
        "models": [
            {"name": "Claude Opus 5.5 (Medium)", "level": "Medium", "is_exhausted": False, "quota_remaining_pct": 100},
            {"name": "Gemini 4 Neon (High)", "level": "High", "is_exhausted": False, "quota_remaining_pct": 100},
            {"name": "Gemini 4 Neon (Medium)", "level": "Medium", "is_exhausted": False, "quota_remaining_pct": 100},
            {"name": "Gemini 4 Neon (Low)", "level": "Low", "is_exhausted": False, "quota_remaining_pct": 95},
        ]
    }
    with patch("app.services.external_llm.get_available_external_models", return_value=[]), \
         patch("app.services.queue_runner.get_watchdog_status", return_value=fake_wd):
        picked = _pick_next_available_model([], engine_mode="antigravity")
        assert picked["name"] == "Gemini 4 Neon (Low)"


def test_unified_watchdog_panel_active_task_and_completed_counts(tmp_path, monkeypatch):
    from app.database import init_db, get_db_connection
    db_file = str(tmp_path / "unified_panel.db")
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", db_file)
    init_db()

    conn = get_db_connection()
    conn.execute(
        "INSERT OR REPLACE INTO projects (id, name, folder_name, folder_path, created_at, updated_at) VALUES ('p1', 'Proyecto Test', '2026_Test', ?, datetime('now'), datetime('now'))",
        (str(tmp_path),),
    )
    conn.execute(
        "INSERT INTO tasks (id, project_id, title, status, selected_model, proposed_model, created_at) VALUES (901, 'p1', 'Tarea activa en DeepSeek', 'in_progress', 'DeepSeek: Flash', 'DeepSeek: Flash', datetime('now'))"
    )
    conn.execute(
        "INSERT INTO tasks (id, project_id, title, status, selected_model, proposed_model, created_at) VALUES (902, 'p1', 'Tarea completada 1', 'completed', 'Gemini 4 Neon (Low)', 'Gemini 4 Neon (Low)', datetime('now'))"
    )
    conn.execute(
        "INSERT INTO tasks (id, project_id, title, status, selected_model, proposed_model, created_at) VALUES (903, 'p1', 'Tarea completada 2', 'completed', 'Gemini 4 Neon (Low)', 'Gemini 4 Neon (Low)', datetime('now'))"
    )
    conn.commit()
    conn.close()

    with patch("app.services.external_llm.get_external_providers_status", return_value=[
        {"id": "openrouter", "name": "OpenRouter (:free)", "model": "qwen/qwen3-coder:free", "category": "Gratis", "configured": True, "available": True, "quota_display": "50/50 reqs/día", "quota_remaining_pct": 100, "free_daily_used": 0, "free_daily_limit": 50, "free_daily_remaining": 50},
        {"id": "groq", "name": "Groq", "model": "llama-3.3-70b-versatile", "category": "Gratis", "configured": True, "available": True, "quota_display": "Tier Gratuito (0€)", "quota_remaining_pct": 100},
        {"id": "deepseek", "name": "DeepSeek Directo", "model": "deepseek-flash", "category": "Tokens", "configured": True, "available": True, "quota_display": "$2.00 USD", "balance_display": "$2.00 USD", "balance_usd": 2.0, "quota_remaining_pct": 100},
    ]):
        wd = get_watchdog_status(check_quotas_live=False)

    unified = wd.get("unified_models", [])
    assert len(unified) >= 12
    assert all(m.get("provider") != "ollama" for m in unified)
    by_name = {m["name"]: m for m in unified}

    assert by_name["OpenRouter: Qwen3 Coder (:free)"]["category"] == "Gratis"
    assert by_name["OpenRouter: Qwen3 Coder (:free)"]["quota_display"] == "50/50 reqs/día"

    ds_entry = by_name["DeepSeek: Flash"]
    assert ds_entry["category"] == "Tokens"
    assert ds_entry["quota_display"] == "$2.00 USD"
    assert ds_entry["is_active"] is True
    assert ds_entry["active_task"]["id"] == 901

    neon_low = by_name["Gemini 4 Neon (Low)"]
    assert neon_low["category"] == "Suscripción"
    assert neon_low["level"] == "Low"
    assert neon_low["completed_tasks_count"] == 2

    # Verificar que el frontend contiene la tabla única unificada
    with open(os.path.join(ROOT, "app", "static", "js", "app.js"), "r", encoding="utf-8") as f:
        js = f.read()
    assert "unifiedModelsTable" in js
    assert "data.unified_models" in js
    assert "Tarea Activa" in js
    assert "Completadas" in js
