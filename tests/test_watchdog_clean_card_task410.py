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


def test_unified_modal_models_ollama_excluded_and_active_external(monkeypatch):
    # Aunque exista OLLAMA_BASE_URL en entorno, Ollama queda completamente excluido de los motores activos
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")

    active_providers = [
        {"id": "openrouter", "name": "OpenRouter (:free)", "model": "qwen/qwen3-coder:free", "category": "Gratis", "configured": True, "available": True, "quota_display": "48/50 reqs/día", "quota_remaining_pct": 96, "free_daily_used": 2, "free_daily_limit": 50, "free_daily_remaining": 48},
        {"id": "groq", "name": "Groq", "model": "llama-3.3-70b-versatile", "category": "Gratis", "configured": True, "available": True, "quota_display": "Tier Gratuito (0€)", "quota_remaining_pct": 100},
        {"id": "deepseek", "name": "DeepSeek Directo", "model": "deepseek-flash", "category": "Tokens", "configured": True, "available": True, "quota_display": "$1.99 USD", "balance_display": "$1.99 USD", "balance_usd": 1.99, "quota_remaining_pct": 100},
    ]

    with patch("app.services.external_llm.get_external_providers_status", return_value=active_providers):
        wd = get_watchdog_status(check_quotas_live=False)

    names = [m["name"] for m in wd["unified_models"]]
    assert "Ollama: Local" not in names
    assert all(m.get("provider") != "ollama" for m in wd["unified_models"])
    assert all(p.get("id") != "ollama" for p in wd["external_providers"])
    assert "OpenRouter: Qwen3 Coder (:free)" in names
    assert "Groq: Llama 3.3 70B" in names
    assert "DeepSeek: Flash" in names
    assert "DeepSeek: V4 Pro" in names
    assert any("Gemini" in n and "(Low)" in n for n in names)
    assert any("Gemini" in n and "(Medium)" in n for n in names)
    assert any("Gemini" in n and "(High)" in n for n in names)
    assert any("Claude" in n for n in names)

    # Incluso si un proveedor ollama se inyectara manualmente, watchdog_service lo filtra
    providers_with_injected_ollama = active_providers + [
        {"id": "ollama", "name": "Ollama Local", "model": "qwen2.5-coder:7b", "category": "Gratis", "configured": True, "available": True, "quota_display": "Local Activo (0€)", "quota_remaining_pct": 100},
    ]
    with patch("app.services.external_llm.get_external_providers_status", return_value=providers_with_injected_ollama), \
         patch.dict("app.services.queue_runner.RUNNER_STATE", {"running": True, "current_model": "DeepSeek: Flash", "current_task_id": 412}, clear=False):
        wd_ext = get_watchdog_status(check_quotas_live=False)

    names_ext = [m["name"] for m in wd_ext["unified_models"]]
    assert "Ollama: Local" not in names_ext
    assert all(m.get("provider") != "ollama" for m in wd_ext["unified_models"])
    assert {p["id"] for p in wd_ext["external_providers"]} == {"openrouter", "groq", "deepseek"}
    assert wd_ext["active_model"] == "DeepSeek: Flash"
    assert wd_ext["active_is_external"] is True
    assert wd_ext["balance_display"] == "$1.99 USD"
    ds_active = next(m for m in wd_ext["unified_models"] if m["name"] == "DeepSeek: Flash")
    assert ds_active["is_active"] is True
    # Ningún motor Antigravity sin tarea activa propia queda marcado como activo cuando corre uno externo
    residual_agy_active = [
        m["name"] for m in wd_ext["unified_models"]
        if not m["is_external"] and m["is_active"] and not m.get("active_task")
    ]
    assert residual_agy_active == []


def test_live_8002_serves_clean_watchdog_and_unified_motors():
    html = urllib.request.urlopen("http://127.0.0.1:8002/", timeout=5).read().decode("utf-8")
    assert "watchdogExternalProviders" not in html
    assert "ollama" not in html.lower()
    assert 'id="watchdogModel"' in html
    assert "🔀 Motores" in html

    js = urllib.request.urlopen("http://127.0.0.1:8002/static/js/app.js", timeout=5).read().decode("utf-8")
    assert "watchdogExternalProviders" not in js
    assert "modelsModalProvidersSummary" in js
    assert "unifiedModelsTable" in js

    wd = json.loads(urllib.request.urlopen("http://127.0.0.1:8002/api/watchdog/status", timeout=8).read().decode("utf-8"))
    assert wd.get("active_model")
    ext_provider_ids = {p["id"] for p in wd.get("external_providers", [])}
    assert ext_provider_ids == {"openrouter", "groq", "deepseek"}
    assert "ollama" not in ext_provider_ids
    unified = wd.get("unified_models", [])
    assert len(unified) >= 12
    # Verificar presencia exclusiva de OpenRouter, Groq, DeepSeek, Gemini Low/Med/High y Claude (sin Ollama)
    providers = {m.get("provider") for m in unified}
    assert providers == {"openrouter", "groq", "deepseek", "antigravity"}
    assert all("ollama" not in (m.get("name") or "").lower() for m in unified)
    assert all(m.get("provider") != "ollama" for m in wd.get("external_models", []))
