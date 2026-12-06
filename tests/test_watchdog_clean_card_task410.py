import json
import os
import re
import urllib.request
from unittest.mock import patch

from app.services.watchdog_service import get_watchdog_status

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_watchdog_sidebar_card_only_shows_active_motor_and_button():
    html_path = os.path.join(ROOT, "app", "templates", "index.html")
    js_path = os.path.join(ROOT, "app", "static", "js", "app.js")
    with open(html_path, "r", encoding="utf-8") as f:
        html = f.read()
    with open(js_path, "r", encoding="utf-8") as f:
        js = f.read()

    # 1. No existen pastillas inferiores en index.html ni en loadWatchdogStatus()
    assert "watchdogExternalProviders" not in html
    assert "watchdogOtherModels" not in html
    assert "watchdogExternalProviders" not in js
    assert "watchdogOtherModels" not in js

    # 2. Extraer el bloque #agentStatusCard y comprobar que contiene solo motor activo + barra + botón Motores
    m = re.search(r'<div class="agent-status-card" id="agentStatusCard">(.*?)</div>\s*</div>\s*</aside>', html, flags=re.S)
    assert m, "No se encontró #agentStatusCard en index.html"
    card_html = m.group(1)
    assert 'id="watchdogModel"' in card_html
    assert 'id="watchdogQuotaPct"' in card_html
    assert 'id="watchdogQuotaBar"' in card_html
    assert 'id="watchdogResetTime"' in card_html
    assert "openModelsModal()" in card_html
    assert "🔀 Motores" in card_html
    assert "quota-mini-chip" not in card_html


def test_unified_modal_models_ollama_conditional_and_active_external():
    providers_no_ollama = [
        {"id": "openrouter", "name": "OpenRouter (:free)", "model": "qwen/qwen3-coder:free", "category": "Gratis", "configured": True, "available": True, "quota_display": "48/50 reqs/día", "quota_remaining_pct": 96, "free_daily_used": 2, "free_daily_limit": 50, "free_daily_remaining": 48},
        {"id": "groq", "name": "Groq", "model": "llama-3.3-70b-versatile", "category": "Gratis", "configured": True, "available": True, "quota_display": "Tier Gratuito (0€)", "quota_remaining_pct": 100},
        {"id": "ollama", "name": "Ollama Local", "model": "qwen2.5-coder:7b", "category": "Gratis", "configured": False, "available": False, "quota_display": "Sin URL", "quota_remaining_pct": 0},
        {"id": "deepseek", "name": "DeepSeek Directo", "model": "deepseek-flash", "category": "Tokens", "configured": True, "available": True, "quota_display": "$1.99 USD", "balance_display": "$1.99 USD", "balance_usd": 1.99, "quota_remaining_pct": 100},
    ]

    with patch("app.services.external_llm.get_external_providers_status", return_value=providers_no_ollama):
        wd = get_watchdog_status(check_quotas_live=False)

    names_unconfigured = [m["name"] for m in wd["unified_models"]]
    assert "Ollama: Local" not in names_unconfigured
    assert "OpenRouter: Qwen3 Coder (:free)" in names_unconfigured
    assert "Groq: Llama 3.3 70B" in names_unconfigured
    assert "DeepSeek: Flash" in names_unconfigured
    assert "DeepSeek: V4 Pro" in names_unconfigured
    assert any("Gemini" in n and "(Low)" in n for n in names_unconfigured)
    assert any("Gemini" in n and "(Medium)" in n for n in names_unconfigured)
    assert any("Gemini" in n and "(High)" in n for n in names_unconfigured)
    assert any("Claude" in n for n in names_unconfigured)

    # Si Ollama está configurado, sí aparece en unified_models
    providers_with_ollama = [
        {**p, "configured": True, "available": True, "quota_display": "Local Activo (0€)", "quota_remaining_pct": 100}
        if p["id"] == "ollama" else p
        for p in providers_no_ollama
    ]
    with patch("app.services.external_llm.get_external_providers_status", return_value=providers_with_ollama), \
         patch.dict("app.services.queue_runner.RUNNER_STATE", {"running": True, "current_model": "DeepSeek: Flash", "current_task_id": 410}, clear=False):
        wd_ollama = get_watchdog_status(check_quotas_live=False)

    names_configured = [m["name"] for m in wd_ollama["unified_models"]]
    assert "Ollama: Local" in names_configured
    assert wd_ollama["active_model"] == "DeepSeek: Flash"
    assert wd_ollama["active_is_external"] is True
    assert wd_ollama["balance_display"] == "$1.99 USD"
    ds_active = next(m for m in wd_ollama["unified_models"] if m["name"] == "DeepSeek: Flash")
    assert ds_active["is_active"] is True
    # Ningún motor Antigravity sin tarea activa propia queda marcado como activo cuando corre uno externo
    residual_agy_active = [
        m["name"] for m in wd_ollama["unified_models"]
        if not m["is_external"] and m["is_active"] and not m.get("active_task")
    ]
    assert residual_agy_active == []


def test_live_8002_serves_clean_watchdog_and_unified_motors():
    html = urllib.request.urlopen("http://127.0.0.1:8002/", timeout=5).read().decode("utf-8")
    assert "watchdogExternalProviders" not in html
    assert 'id="watchdogModel"' in html
    assert "🔀 Motores" in html

    js = urllib.request.urlopen("http://127.0.0.1:8002/static/js/app.js", timeout=5).read().decode("utf-8")
    assert "watchdogExternalProviders" not in js
    assert "modelsModalProvidersSummary" in js
    assert "unifiedModelsTable" in js

    wd = json.loads(urllib.request.urlopen("http://127.0.0.1:8002/api/watchdog/status", timeout=8).read().decode("utf-8"))
    assert wd.get("active_model")
    unified = wd.get("unified_models", [])
    assert len(unified) >= 12
    # Verificar presencia de OpenRouter, Groq, DeepSeek, Gemini Low/Med/High y Claude
    providers = {m.get("provider") for m in unified}
    assert {"openrouter", "groq", "deepseek", "antigravity"}.issubset(providers)
    ollama_prov = next((p for p in wd.get("external_providers", []) if p["id"] == "ollama"), None)
    if ollama_prov and not ollama_prov.get("configured"):
        assert all(m.get("provider") != "ollama" for m in unified)
