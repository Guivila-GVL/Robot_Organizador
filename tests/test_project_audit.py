import json
import os
from datetime import datetime
from fastapi.testclient import TestClient

from app.database import get_db_connection, init_db
from app.main import app
from app.services.onenote_service import build_next_steps_page_html

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _setup_isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_project_audit.db"
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(db_file))
    init_db()
    proj_dir = tmp_path / "proj_audit"
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "README.md").write_text("# Proyecto Audit\nDescripción de prueba.", encoding="utf-8")

    conn = get_db_connection()
    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT OR IGNORE INTO projects (id, name, description, category, folder_name, folder_path, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ("proj_audit", "Proyecto Audit", "Proyecto de prueba para auditoría", "General", "2026_proj_audit", str(proj_dir), now, now),
    )
    conn.commit()
    conn.close()
    return db_file


def test_audit_endpoint_creates_notes_and_triggers_onenote_sync(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)

    fake_proposals = [
        {"title": "Validar entradas API", "description": "Añadir validación Pydantic estricta en los endpoints POST.", "category": "Seguridad", "priority": "Alta"},
        {"title": "Cubrir flujo errores", "description": "Añadir tests para timeouts de red y respuestas 404/500.", "category": "Calidad", "priority": "Alta"},
        {"title": "Documentar arquitectura", "description": "Completar docs/PROCESO_PROYECTO.md con el mapa de pasos.", "category": "Docs", "priority": "Media"},
        {"title": "Feedback visual carga", "description": "Mostrar spinner y estado en el botón de auditoría móvil.", "category": "UX", "priority": "Baja"},
    ]

    monkeypatch.setattr(
        "app.services.external_llm.call_external_chat_completion",
        lambda *args, **kwargs: {
            "success": True,
            "content": json.dumps(fake_proposals, ensure_ascii=False),
            "engine_label": "groq:llama-3.3-70b-versatile",
        },
    )

    sync_calls = []
    monkeypatch.setattr(
        "app.services.onenote_service.trigger_project_onenote_sync_async",
        lambda project_id, pages_to_sync=("03",): sync_calls.append((project_id, tuple(pages_to_sync))),
    )

    client = TestClient(app)
    resp = client.post("/api/projects/proj_audit/audit")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["project_id"] == "proj_audit"
    assert data["engine"] == "groq:llama-3.3-70b-versatile"
    assert 3 <= data["count"] <= 6
    assert data["count"] == 4
    assert data["onenote_sync_triggered"] is True
    assert sync_calls == [("proj_audit", ("04", "03"))]

    # Verificar que se guardaron en project_notes con source='audit'
    notes_resp = client.get("/api/projects/proj_audit/notes")
    assert notes_resp.status_code == 200
    notes = notes_resp.json()
    assert len(notes) == 4
    assert all(n["source"] == "audit" for n in notes)
    assert all(n["status"] == "active" for n in notes)
    assert any("[Seguridad]" in n["title"] for n in notes)


def test_audit_endpoint_fallback_when_llms_unavailable(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)

    monkeypatch.setattr(
        "app.services.external_llm.call_external_chat_completion",
        lambda *args, **kwargs: {"success": False, "error": "No API keys"},
    )
    monkeypatch.setattr(
        "app.services.project_auditor._call_gemini_cli_fallback",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "app.services.onenote_service.trigger_project_onenote_sync_async",
        lambda *args, **kwargs: None,
    )

    client = TestClient(app)
    resp = client.post("/api/projects/proj_audit/audit")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["engine"] == "heuristic/local"
    assert 3 <= data["count"] <= 6


def test_audit_endpoint_404_for_missing_project(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)
    resp = client.post("/api/projects/no_existe_xyz/audit")
    assert resp.status_code == 404


def test_onenote_next_steps_renders_audit_badge():
    html = build_next_steps_page_html(
        project={"name": "Proyecto Audit", "icon": "🚀", "description": "Desc", "category": "General"},
        in_progress_tasks=[],
        pending_tasks=[],
        notes=[
            {
                "title": "[Calidad] Ampliar tests",
                "content": "Categoría: Calidad · Prioridad: Alta\n\nAñadir pruebas.",
                "source": "audit",
                "status": "active",
                "created_at": datetime.now().isoformat(),
            }
        ],
    )
    assert "🔍 Auditoría" in html
    assert "[Calidad] Ampliar tests" in html


def test_audit_button_present_in_web_and_mobile(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    web_resp = client.get("/")
    assert web_resp.status_code == 200
    assert 'id="btnAuditProject"' in web_resp.text
    assert "Auditar Proyecto" in web_resp.text
    assert "auditActiveProject()" in web_resp.text

    mob_resp = client.get("/mobile")
    assert mob_resp.status_code == 200
    assert 'id="btn-audit-project"' in mob_resp.text
    assert "Auditar Proyecto" in mob_resp.text

    app_js = open(os.path.join(BASE_DIR, "app", "static", "js", "app.js"), "r", encoding="utf-8").read()
    assert "async function auditActiveProject()" in app_js
    assert "/audit" in app_js
    assert "🔍 Auditoría" in app_js

    mob_js = open(os.path.join(BASE_DIR, "app", "static", "js", "mobile.js"), "r", encoding="utf-8").read()
    assert "async function auditMobileProject()" in mob_js
    assert "/audit" in mob_js
    assert "🔍 Auditoría" in mob_js
