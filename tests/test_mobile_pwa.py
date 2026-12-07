import json
import os
import re
import sys
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.main import app

client = TestClient(app)


def test_mobile_route_serves_pwa_html():
    resp = client.get("/mobile")
    assert resp.status_code == 200
    html = resp.text
    assert "JARVIS Móvil" in html
    assert "/static/manifest-mobile.json" in html
    assert "/static/css/mobile.css" in html
    assert "/static/js/mobile.js" in html
    for elem_id in (
        "panel-create",
        "panel-queue",
        "panel-progress",
        "panel-projects",
        "btn-smart-create",
        "btn-smart-save",
        "btn-m-voice-task",
        "m-projects-grid",
        "m-project-detail",
        "m-completed-history-list",
        "btn-advance",
        'data-tab="projects"',
    ):
        assert elem_id in html, f"Falta {elem_id} en /mobile"
    assert "btn-analyze-proposal" not in html
    assert "m-toggle-decompose" not in html
    assert "m-toggle-autolaunch" not in html


def test_mobile_static_assets_and_manifest_are_served():
    manifest_resp = client.get("/static/manifest-mobile.json")
    assert manifest_resp.status_code == 200
    manifest = json.loads(manifest_resp.text)
    assert manifest["start_url"] == "/mobile"
    assert manifest["scope"] == "/mobile"
    assert manifest["display"] == "standalone"

    sizes = {icon.get("sizes") for icon in manifest.get("icons", [])}
    assert "192x192" in sizes, "manifest-mobile.json debe incluir icono 192x192 para WebAPK"
    assert "512x512" in sizes, "manifest-mobile.json debe incluir icono 512x512 para WebAPK"

    for icon_url in ("/static/icons/icon-192.png", "/static/icons/icon-512.png"):
        icon_resp = client.get(icon_url)
        assert icon_resp.status_code == 200
        assert icon_resp.headers.get("content-type", "").startswith("image/png")

    sw_resp = client.get("/sw-mobile.js")
    assert sw_resp.status_code == 200
    assert "javascript" in sw_resp.headers.get("content-type", "")
    assert sw_resp.headers.get("service-worker-allowed") == "/mobile"
    assert "jarvis-mobile" in sw_resp.text

    css_resp = client.get("/static/css/mobile.css")
    assert css_resp.status_code == 200
    assert ".m-bottom-nav" in css_resp.text
    assert ".m-projects-grid" in css_resp.text

    js_resp = client.get("/static/js/mobile.js")
    assert js_resp.status_code == 200
    for expected_js in (
        "/api/tasks/smart-create",
        "/api/queue/run",
        "/api/queue/advance",
        "launchTaskToExecution",
        "ensureMobileRunnerStarted",
        "/api/tasks/completed-history",
        "status-doc",
        "isNoisyRunnerLog",
        "serviceWorker.register",
        "Pro. Gestión",
        "Pro. Automatización",
    ):
        assert expected_js in js_resp.text, f"Falta {expected_js} en mobile.js"


def test_mobile_js_references_real_api_routes():
    with open(os.path.join(BASE_DIR, "app", "static", "js", "mobile.js"), "r", encoding="utf-8") as f:
        js = f.read()
    with open(os.path.join(BASE_DIR, "app", "main.py"), "r", encoding="utf-8") as f:
        main_py = f.read()

    declared = set(re.findall(r'@app\.(?:get|post|put|patch|delete)\("(/api/[^"]+)"', main_py))
    # Normalize parameterized routes in JS template literals to check against declared routes
    static_endpoints = set(re.findall(r'"(/api/[a-zA-Z0-9_\-/]+)"', js))
    missing = static_endpoints - declared
    assert not missing, f"Endpoints en mobile.js no declarados en app/main.py: {missing}"


def test_launchers_bind_0_0_0_0_for_lan_and_tailscale():
    for filename in ("arranque_unificado_pc.py", "lanzador_escritorio.py", "run_uvicorn_hidden.py"):
        path = os.path.join(BASE_DIR, filename)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "0.0.0.0" in content, f"{filename} debe enlazar en 0.0.0.0 para acceso móvil LAN/Tailscale"
