import json
import os
import urllib.request

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_sidebar_watchdog_html_is_compact():
    index_path = os.path.join(BASE_DIR, "app", "templates", "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        html = f.read()

    assert 'id="watchdogModel"' in html
    assert 'id="watchdogQuotaPct"' in html
    assert 'id="watchdogQuotaBar"' in html
    assert "btn-watchdog-motors" in html
    assert 'id="watchdogOtherModels"' not in html


def test_sidebar_projects_and_watchdog_js():
    js_path = os.path.join(BASE_DIR, "app", "static", "js", "app.js")
    with open(js_path, "r", encoding="utf-8") as f:
        js = f.read()

    assert "pend." in js
    assert "card-pending-badge" in js
    assert "project-card-row" in js
    assert "cache: 'no-store'" in js
    assert "loadProjects();" in js
    # Ensure completed/total is not rendered in sidebar project cards
    assert "${p.completed_tasks}/${p.total_tasks} tareas" not in js


def test_sidebar_compact_css():
    css_path = os.path.join(BASE_DIR, "app", "static", "css", "style.css")
    with open(css_path, "r", encoding="utf-8") as f:
        css = f.read()

    for selector in (
        ".project-card-row",
        ".card-pending-badge",
        ".card-pending-badge.has-pending",
        ".card-pending-badge.no-pending",
        ".btn-watchdog-motors",
    ):
        assert selector in css


def test_live_server_8002_delivery():
    html = urllib.request.urlopen("http://127.0.0.1:8002/", timeout=5).read().decode("utf-8")
    assert 'id="watchdogModel"' in html
    assert 'id="watchdogQuotaPct"' in html
    assert 'id="watchdogOtherModels"' not in html

    js = urllib.request.urlopen("http://127.0.0.1:8002/static/js/app.js", timeout=5).read().decode("utf-8")
    assert "pend." in js
    assert "cache: 'no-store'" in js

    css = urllib.request.urlopen("http://127.0.0.1:8002/static/css/style.css", timeout=5).read().decode("utf-8")
    assert ".card-pending-badge" in css

    wd = json.loads(urllib.request.urlopen("http://127.0.0.1:8002/api/watchdog/status", timeout=5).read().decode("utf-8"))
    assert wd.get("active_model")
    assert isinstance(wd.get("quota_remaining_pct"), int)

    projs = json.loads(urllib.request.urlopen("http://127.0.0.1:8002/api/projects", timeout=5).read().decode("utf-8"))
    assert len(projs) >= 1
    assert all("total_tasks" in p and "completed_tasks" in p for p in projs)
