import os
import shutil
import sqlite3
import sys
import tempfile
import time
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.main import app

client = TestClient(app)


def test_overview_endpoint_returns_complete_payload_fast():
    t0 = time.perf_counter()
    resp = client.get("/api/projects/gestion_proyectos/overview")
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert resp.status_code == 200
    assert elapsed_ms < 1500, f"Overview demasiado lento: {elapsed_ms:.1f} ms"

    data = resp.json()
    assert data["success"] is True
    assert data["project_id"] == "gestion_proyectos"
    assert data["project_name"]
    assert "links" in data
    links = data["links"]
    for key in ("onenote_url", "notebooklm_url", "git_url", "service_url", "port", "service_online", "service_id", "summary_links"):
        assert key in links
    # Seguridad crítica: gestion_proyectos (:8002) nunca debe exponer service_id arrancable/reiniciable
    assert links["service_id"] is None

    assert isinstance(data["infographics"], list)
    assert len(data["infographics"]) >= 1
    assert "architecture" in data
    assert isinstance(data["process_steps"], list) and len(data["process_steps"]) >= 5
    assert isinstance(data["skills"]["used"], list) and len(data["skills"]["used"]) >= 3
    assert isinstance(data["skills"]["catalog"], list) and len(data["skills"]["catalog"]) >= 4

    val = data["validation"]
    assert isinstance(val["protocols"], list) and len(val["protocols"]) >= 5
    assert isinstance(val["tests"]["files"], list) and val["tests"]["file_count"] >= 10
    assert "README.md" in val["ecosystem_checks"]
    assert "OneNote" in val["ecosystem_checks"]
    assert "NotebookLM" in val["ecosystem_checks"]
    assert isinstance(data["docs"], list) and len(data["docs"]) >= 5


def test_overview_discovers_diseno_infographics_for_reactor():
    resp = client.get("/api/projects/reactor/overview")
    if resp.status_code == 404:
        return
    assert resp.status_code == 200
    data = resp.json()
    paths = [i["path"] for i in data.get("infographics", [])]
    assert any(p.startswith("diseno/") for p in paths), f"Debería descubrir infografías en diseno/: {paths}"


def test_docs_file_endpoint_serves_allowed_and_blocks_traversal():
    ok_md = client.get("/api/projects/gestion_proyectos/docs-file", params={"path": "docs/PROCESO_PROYECTO.md"})
    assert ok_md.status_code == 200
    assert "Mapa de Proceso" in ok_md.text

    ok_readme = client.get("/api/projects/gestion_proyectos/docs-file", params={"path": "README.md"})
    assert ok_readme.status_code == 200

    for forbidden in ("../GEMINI.md", "docs/../../GEMINI.md", "app/main.py", "tasks.db", ".gitignore"):
        bad = client.get("/api/projects/gestion_proyectos/docs-file", params={"path": forbidden})
        assert bad.status_code == 404, f"Debió bloquear ruta no permitida: {forbidden}"


def test_skill_doc_endpoint_reads_index_and_skill_md():
    idx_resp = client.get("/api/skills/00_INDICE_SKILLS_Y_PATRONES.txt/doc")
    assert idx_resp.status_code == 200
    assert idx_resp.json()["success"] is True
    assert len(idx_resp.json()["content"]) > 50

    sk_resp = client.get("/api/skills/03_Gestion_Proyecto/doc")
    assert sk_resp.status_code == 200
    assert "Hito" in sk_resp.json()["content"]

    bad_resp = client.get("/api/skills/..%2F03_OneNote/doc")
    assert bad_resp.status_code in (400, 404)


def test_manage_general_protocols_and_validation_report_in_isolated_db(monkeypatch):
    tmpdir = tempfile.mkdtemp(prefix="jarvis_ov_test_")
    try:
        proj_dir = os.path.join(tmpdir, "2026_Proyecto_Demo")
        os.makedirs(os.path.join(proj_dir, "docs"), exist_ok=True)
        with open(os.path.join(proj_dir, "README.md"), "w", encoding="utf-8") as f:
            f.write("# Demo\n")
        with open(os.path.join(proj_dir, "docs", "PROCESO_PROYECTO.md"), "w", encoding="utf-8") as f:
            f.write("# Mapa\n\n## Paso 1: Inicio\n- **Descripción:** Demo\n- **Programas / Archivos:** `a.py`\n- **Skills utilizadas:** `03_Gestion_Proyecto`\n")

        db_path = os.path.join(tmpdir, "isolated.db")
        monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", db_path)
        import app.database as db_mod
        db_mod.init_db()

        conn = db_mod.get_db_connection()
        conn.execute(
            """INSERT INTO projects (id, name, folder_name, folder_path, description, category, port, url, onenote_url, notebooklm_url, created_at, updated_at)
               VALUES ('demo_proj', 'Proyecto Demo', '2026_Proyecto_Demo', ?, 'Desc inicial', 'Web', 8099, 'http://localhost:8099', '', '', '2026-12-06T11:30:00', '2026-12-06T11:30:00')""",
            (proj_dir,),
        )
        conn.execute(
            """INSERT INTO project_protocols (project_id, item_key, title, description, is_enabled, order_index)
               VALUES ('demo_proj', 'docs', 'Actualizar /docs', 'Revisar docs', 1, 1)"""
        )
        proto_id = conn.execute("SELECT id FROM project_protocols WHERE project_id='demo_proj'").fetchone()["id"]
        conn.execute(
            """INSERT INTO tasks (project_id, title, description, validation, status, priority, progress_pct, order_index, created_at)
               VALUES ('demo_proj', 'Tarea activa demo', 'Probar vista general', 'Validación inicial', 'pending', 'alta', 0, 1, '2026-12-06T11:30:00')"""
        )
        conn.commit()
        conn.close()

        # 1. PATCH /api/projects/{id}/general
        patch_gen = client.patch(
            "/api/projects/demo_proj/general",
            json={
                "description": "Descripción gestionada desde JARVIS Móvil",
                "category": "Plataforma Móvil",
                "onenote_url": "https://onedrive.live.com/demo",
                "notebooklm_url": "https://notebooklm.google.com/notebook/demo",
            },
        )
        assert patch_gen.status_code == 200
        assert patch_gen.json()["project"]["description"] == "Descripción gestionada desde JARVIS Móvil"
        assert patch_gen.json()["project"]["onenote_url"] == "https://onedrive.live.com/demo"

        bad_url = client.patch("/api/projects/demo_proj/general", json={"onenote_url": "javascript:alert(1)"})
        assert bad_url.status_code == 400

        # 2. PATCH /api/projects/{id}/protocols/{proto_id}
        tog = client.patch(f"/api/projects/demo_proj/protocols/{proto_id}", json={"is_enabled": False})
        assert tog.status_code == 200
        assert tog.json()["protocol"]["is_enabled"] == 0

        # 3. POST /api/projects/{id}/validation-report (sin abrir explorer.exe)
        rep = client.post("/api/projects/demo_proj/validation-report")
        assert rep.status_code == 200
        rep_data = rep.json()
        assert rep_data["success"] is True
        assert "PROYECTO DEMO" in rep_data["content"]
        assert os.path.isfile(os.path.join(proj_dir, "validacion", "ESTADO_VALIDACION.txt"))
        assert os.path.isfile(os.path.join(proj_dir, "validacion", "00_GUIA_REVISION_GENERAL_TAREA.md"))

        # 4. GET /api/projects/demo_proj/overview refleja todos los cambios
        ov = client.get("/api/projects/demo_proj/overview")
        assert ov.status_code == 200
        ov_data = ov.json()
        assert ov_data["description"] == "Descripción gestionada desde JARVIS Móvil"
        assert ov_data["links"]["onenote_url"] == "https://onedrive.live.com/demo"
        assert ov_data["links"]["notebooklm_url"] == "https://notebooklm.google.com/notebook/demo"
        assert ov_data["validation"]["protocols"][0]["is_enabled"] == 0
        assert len(ov_data["validation"]["guides"]) >= 2
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def test_mobile_ui_contains_general_project_controls():
    html = client.get("/mobile").text
    for elem in ("m-proj-overview", "m-ov-body", "btn-goto-proj-overview", "btn-refresh-overview", "m-viewer"):
        assert elem in html, f"Falta {elem} en mobile.html"

    js = client.get("/static/js/mobile.js").text
    for token in (
        "Pro. Organizador",
        "btn-ov-edit-general",
        "btn-ov-save-general",
        "data-ov-diff-task",
        "data-ov-subskill",
        "data-ov-edit-val",
        "data-ov-proto-id",
        "sync-onenote",
        "sync-notebooklm",
        "generate-infographic",
        "validation-report",
    ):
        assert token in js, f"Falta {token} en mobile.js"
