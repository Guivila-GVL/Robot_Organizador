import json
import os
import re
from fastapi.testclient import TestClient

from app.main import app

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_phase1_launchers_bind_all_interfaces():
    for rel_path in [
        "arranque_unificado_pc.py",
        "lanzador_escritorio.py",
        "run_uvicorn_hidden.py",
    ]:
        full_path = os.path.join(BASE_DIR, rel_path)
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "0.0.0.0" in content, f"{rel_path} debe enlazar en 0.0.0.0 para acceso LAN/Tailscale"

    with open(os.path.join(BASE_DIR, "arranque_unificado_pc.py"), "r", encoding="utf-8") as f:
        assert '"--host", "127.0.0.1"' not in f.read()
    with open(os.path.join(BASE_DIR, "lanzador_escritorio.py"), "r", encoding="utf-8") as f:
        assert '"--host", "127.0.0.1"' not in f.read()


def test_phase2_mobile_route_renders_and_assets_exist():
    client = TestClient(app)
    resp = client.get("/mobile")
    assert resp.status_code == 200
    html = resp.text

    for expected in [
        "JARVIS Móvil",
        "/static/css/mobile.css",
        "/static/js/mobile.js",
        "/static/manifest-mobile.json",
        "apple-mobile-web-app-capable",
        "viewport-fit=cover",
        "btn-advance",
        "btn-pause",
        "btn-stop",
        "btn-smart-create",
        "panel-create",
        "panel-queue",
        "panel-progress",
    ]:
        assert expected in html, f"Falta '{expected}' en /mobile"

    for asset in [
        "app/templates/mobile.html",
        "app/static/css/mobile.css",
        "app/static/js/mobile.js",
        "app/static/manifest-mobile.json",
    ]:
        assert os.path.isfile(os.path.join(BASE_DIR, asset)), f"Debe existir {asset}"


def test_phase3_manifest_mobile_pwa_and_smart_polling():
    manifest_path = os.path.join(BASE_DIR, "app", "static", "manifest-mobile.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    assert manifest["start_url"] == "/mobile"
    assert manifest["display"] == "standalone"
    assert manifest["theme_color"] == "#0f172a"
    assert manifest["background_color"] == "#0f172a"
    assert manifest["icons"]

    js_path = os.path.join(BASE_DIR, "app", "static", "js", "mobile.js")
    with open(js_path, "r", encoding="utf-8") as f:
        js = f.read()

    assert "visibilitychange" in js and "document.hidden" in js
    for endpoint in [
        "/api/projects",
        "/api/tasks/smart-create",
        "/api/queue",
        "/api/queue/advance",
        "/api/queue/pause",
        "/api/queue/stop",
        "/api/watchdog/status",
    ]:
        assert endpoint in js, f"mobile.js debe usar el endpoint {endpoint}"
    assert "/api/tasks/analyze-decomposition" not in js
    assert "/api/tasks/decompose" not in js
