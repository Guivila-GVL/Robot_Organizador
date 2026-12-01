from fastapi.testclient import TestClient
from app.main import app

def test_changes_endpoint_and_ui():
    c = TestClient(app)
    r = c.get("/api/projects/gestion_proyectos/changes?limit=5")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] == len(d["changes"]) <= 5
    for ch in d["changes"]:
        assert {"id", "title", "summary", "completed_at", "duration_min", "comments"} <= ch.keys()
    html = c.get("/").text
    assert "openProjectChangesModal()" in html and 'id="changesModal"' in html
    assert "openProjectChangesModal" in c.get("/static/js/app.js").text
