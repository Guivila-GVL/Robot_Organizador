import os
import re
import sys
from unittest.mock import patch
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.main import app

client = TestClient(app)


def test_mobile_html_has_two_simple_buttons_and_no_subtasks_or_stages():
    resp = client.get("/mobile")
    assert resp.status_code == 200
    html = resp.text

    # Dos botones simples y directos
    assert 'id="btn-smart-create"' in html
    assert "Crear y Lanzar" in html
    assert 'id="btn-smart-save"' in html
    assert "Solo guardar" in html

    # Sin controles de subtareas, etapas ni toggle intermedio
    low = html.lower()
    for forbidden in (
        "desglosar en subtareas",
        "crear subtareas",
        "propuesta multi-etapa",
        "m-toggle-decompose",
        "btn-analyze-proposal",
        "m-toggle-autolaunch",
        "subtareas",
        "multi-etapa",
    ):
        assert forbidden not in low, f"/mobile no debe contener '{forbidden}'"


def test_mobile_js_has_double_click_guard_spinner_and_queue_run():
    js_path = os.path.join(BASE_DIR, "app", "static", "js", "mobile.js")
    with open(js_path, "r", encoding="utf-8") as f:
        js = f.read()

    assert "isCreatingMobileTask" in js
    assert "setCreateButtonsBusy" in js
    assert "m-spinner" in js
    assert "launchBtn.disabled = busy" in js
    assert "saveBtn.disabled = busy" in js
    assert '"/api/tasks/smart-create"' in js
    assert '"/api/queue/run"' in js
    assert 'addEventListener("click", () => handleSmartCreate(true))' in js
    assert 'addEventListener("click", () => handleSmartCreate(false))' in js
    assert "m-toggle-autolaunch" not in js


def test_mobile_css_has_save_only_and_spinner_styles():
    css_path = os.path.join(BASE_DIR, "app", "static", "css", "mobile.css")
    with open(css_path, "r", encoding="utf-8") as f:
        css = f.read()

    assert ".m-btn-save-only" in css
    assert ".m-spinner" in css
    assert "@keyframes m-spin" in css


def test_smart_create_atomic_task_and_queue_run_endpoint():
    async def fake_create_task(task_obj):
        return {
            "success": True,
            "task_id": 9999,
            "title": task_obj.title,
            "selected_model": task_obj.selected_model or task_obj.proposed_model or "Gemini 4 Neon (Low)",
            "proposed_model": task_obj.proposed_model or "Gemini 4 Neon (Low)",
        }

    with (
        patch("app.main.create_task", side_effect=fake_create_task),
        patch("app.main.launch_task", return_value={"success": True, "queue_order": 1}) as mock_launch,
        patch("app.main.start_queue_runner", return_value={"success": True, "started": True}) as mock_runner,
    ):
        resp = client.post(
            "/api/tasks/smart-create",
            json={
                "project_id": "organizador",
                "prompt": "Añadir botón rápido en móvil",
                "selected_model": "",
                "auto_launch": True,
                "start_runner": True,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["single_step"] is True
        assert data["launched"] is True
        assert data["runner_started"] is True
        assert "Gemini" in (data.get("selected_model") or "")
        mock_launch.assert_called_once()
        mock_runner.assert_called_once()

        # Solo guardar (sin lanzar)
        mock_launch.reset_mock()
        mock_runner.reset_mock()
        resp_save = client.post(
            "/api/tasks/smart-create",
            json={
                "project_id": "organizador",
                "prompt": "Revisar estilos de botón guardar",
                "selected_model": "",
                "auto_launch": False,
                "start_runner": False,
            },
        )
        assert resp_save.status_code == 200
        data_save = resp_save.json()
        assert data_save["success"] is True
        assert data_save["single_step"] is True
        assert "launched" not in data_save
        mock_launch.assert_not_called()
        mock_runner.assert_not_called()

        # Endpoint POST /api/queue/run
        run_resp = client.post("/api/queue/run", json={})
        assert run_resp.status_code == 200
        assert run_resp.json().get("success") is True
