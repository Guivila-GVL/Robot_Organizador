import json
import os
from datetime import datetime
from fastapi.testclient import TestClient

from app.database import get_db_connection, init_db
from app.main import app

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read_repo_file(rel_path: str) -> str:
    full_path = os.path.join(BASE_DIR, rel_path)
    with open(full_path, "r", encoding="utf-8") as f:
        return f.read()


def _setup_isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_validation_audit.db"
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(db_file))
    init_db()
    proj_dir = tmp_path / "proj_val_audit"
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "README.md").write_text("# Proyecto Validación Audit\n", encoding="utf-8")
    (proj_dir / "docs").mkdir(exist_ok=True)
    (proj_dir / "docs" / "REGISTRO_HITOS.md").write_text("# Hitos\n", encoding="utf-8")

    conn = get_db_connection()
    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT OR IGNORE INTO projects (id, name, description, category, folder_name, folder_path, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ("proj_val_audit", "Proyecto Val Audit", "Proyecto de prueba", "General", "2026_proj_val_audit", str(proj_dir), now, now),
    )
    conn.commit()
    conn.close()
    return db_file


def test_web_validation_modal_contains_audit_section_and_cache_busting(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text

    # Cache-busting en CSS y JS
    assert "/static/css/style.css?v=" in html
    assert "/static/js/app.js?v=" in html

    # Acceso rápido en General mantenido
    assert 'id="btnAuditProject"' in html
    assert "openProjectResource('validation')" in html

    # Modal de Validación Técnica con bloque de Auditoría de Mejora (6 pasos + botón)
    assert 'id="validationModal"' in html
    assert 'id="validationTechContent"' in html
    assert 'id="validationAuditSection"' in html
    assert "Auditoría de Mejora del Proyecto" in html
    assert 'id="btnValidationAuditProject"' in html
    assert "Lanzar Auditoría de Mejora" in html
    assert "03. Notas y Mejoras Propuestas" in html
    assert "Conversión 1-clic" in html


def test_app_js_wires_validation_modal_and_audit_flow():
    js = _read_repo_file(os.path.join("app", "static", "js", "app.js"))
    assert "if (resourceKey === 'validation' && typeof openProjectValidationModal === 'function')" in js
    assert "async function openProjectValidationModal()" in js
    assert "async function auditActiveProjectFromValidation()" in js
    assert "/audit" in js
    assert "convertNoteToTask(" in js
    assert "openProjectNotesModal()" in js


def test_mobile_validation_contains_audit_section_and_cache_busting(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    resp = client.get("/mobile")
    assert resp.status_code == 200
    html = resp.text

    # Cache-busting en CSS y JS móvil
    assert "/static/css/mobile.css?v=" in html
    assert "/static/js/mobile.js?v=" in html

    # Acceso rápido en General móvil mantenido
    assert 'id="btn-audit-project"' in html

    # Bloque de Auditoría de Mejora dentro de Validación Técnica en mobile.js
    mobile_js = _read_repo_file(os.path.join("app", "static", "js", "mobile.js"))
    assert 'id="m-val-audit-section"' in mobile_js
    assert "Auditoría de Mejora del Proyecto" in mobile_js
    assert 'id="btn-m-val-audit"' in mobile_js
    assert 'data-ov-action="launch-audit"' in mobile_js
    assert "Lanzar Auditoría de Mejora" in mobile_js
    assert "auditMobileProjectFromValidation" in mobile_js


def test_overview_validation_and_audit_endpoint_integration(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)

    fake_proposals = [
        {"title": "Mejorar validación", "description": "Validar entradas en endpoints.", "category": "Seguridad", "priority": "Alta"},
        {"title": "Ampliar tests", "description": "Añadir tests de regresión.", "category": "Calidad", "priority": "Alta"},
        {"title": "Pulir UX móvil", "description": "Mostrar feedback claro tras auditar.", "category": "UX", "priority": "Media"},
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

    ov_resp = client.get("/api/projects/proj_val_audit/overview")
    assert ov_resp.status_code == 200
    ov = ov_resp.json()
    assert "validation" in ov
    assert "ecosystem_checks" in ov["validation"]
    assert "protocols" in ov["validation"]
    assert "tests" in ov["validation"]

    audit_resp = client.post("/api/projects/proj_val_audit/audit")
    assert audit_resp.status_code == 200
    audit_data = audit_resp.json()
    assert audit_data["success"] is True
    assert audit_data["count"] == 3
    assert len(audit_data["notes"]) == 3
    assert all(n["id"] and n["title"] and n["content"] for n in audit_data["notes"])
    assert sync_calls == [("proj_val_audit", ("03",))]
