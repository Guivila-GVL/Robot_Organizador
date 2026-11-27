import os
import sys
from fastapi.testclient import TestClient

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.main import app
from app.services.project_scanner import DEFAULT_PROTOCOL_ITEMS

client = TestClient(app)


def test_protocol_includes_notebooklm_six_steps():
    keys = [item["item_key"] for item in DEFAULT_PROTOCOL_ITEMS]
    assert len(DEFAULT_PROTOCOL_ITEMS) == 6
    assert "notebooklm" in keys
    assert keys == ["docs", "onenote", "notebooklm", "git", "skills", "telegram"]


def test_architecture_endpoint_and_mermaid_generation():
    res = client.get("/api/projects/gestion_proyectos/architecture?refresh=true")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "flowchart TD" in data["mermaid"]
    assert "Arquitectura del Proceso" in data["markdown"]
    assert os.path.exists(data["arch_path"])


def test_sync_notebooklm_architecture_only_endpoint():
    res = client.post("/api/projects/gestion_proyectos/sync-notebooklm?architecture_only=true")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["architecture_updated"] is True
    assert data["steps_count"] >= 4


def test_open_notebooklm_resource_endpoint():
    res = client.post("/api/projects/gestion_proyectos/open-resource/notebooklm?open_browser=false")
    assert res.status_code == 200
    data = res.json()
    # Solo abre URL directa de cuaderno del proyecto; si no está enlazado aún, informa claramente
    if data["success"]:
        assert "notebooklm.google.com/notebook/" in data["target"]
    else:
        assert "error" in data and "notebooklm" in data["error"].lower()


def test_architecture_image_endpoint_serves_infographic():
    res = client.get("/api/projects/gestion_proyectos/architecture?refresh=true")
    assert res.status_code == 200
    data = res.json()
    assert data["image_url"] is not None
    img_res = client.get(data["image_url"])
    assert img_res.status_code == 200
    assert len(img_res.content) > 10000


def test_ui_renders_notebooklm_and_architecture_modal():
    res = client.get("/")
    assert res.status_code == 200
    html = res.text
    assert "openProjectResource('notebooklm')" in html
    assert "openProjectArchitectureModal()" in html
    assert 'id="architectureModal"' in html
    assert "btnSyncNotebookLM" in html
    assert "mermaid.min.js" in html
