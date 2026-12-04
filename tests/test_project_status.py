import os
import sqlite3
import tempfile
from fastapi.testclient import TestClient

from app.main import app
from app.services.project_status import build_project_status_document


def _setup_temp_db(folder_path: str):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            folder_name TEXT NOT NULL,
            folder_path TEXT NOT NULL,
            category TEXT DEFAULT 'Desarrollo',
            icon TEXT DEFAULT '📁',
            color TEXT DEFAULT '#3b82f6',
            port INTEGER DEFAULT NULL,
            url TEXT DEFAULT NULL,
            description TEXT DEFAULT '',
            onenote_url TEXT DEFAULT NULL,
            notebooklm_url TEXT DEFAULT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            priority TEXT DEFAULT 'media',
            status TEXT DEFAULT 'pending',
            milestone_result TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            completed_at TEXT DEFAULT NULL,
            launched_at TEXT DEFAULT NULL,
            progress_pct INTEGER DEFAULT 0,
            current_step TEXT DEFAULT ''
        )
    """)
    cur.execute(
        """
        INSERT INTO projects (id, name, folder_name, folder_path, category, description, url, onenote_url, notebooklm_url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "demo_proj",
            "Proyecto Demo",
            "2026_Proyecto_Demo",
            folder_path,
            "Automatización",
            "Sistema de automatización de flujos.",
            "http://localhost:8099",
            "https://onenote.example/demo",
            None,
        ),
    )
    cur.execute(
        """
        INSERT INTO tasks (project_id, title, description, priority, status, milestone_result, created_at, completed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ("demo_proj", "Integrar API inicial", "Conectar endpoints base", "alta", "completed", "Endpoints operativos", "2026-12-01T10:00:00", "2026-12-02T12:00:00"),
    )
    cur.execute(
        """
        INSERT INTO tasks (project_id, title, description, priority, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("demo_proj", "Añadir caché Redis", "Mejorar latencia de consultas", "alta", "pending", "2026-12-03T09:00:00"),
    )
    cur.execute(
        """
        INSERT INTO tasks (project_id, title, description, priority, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("demo_proj", "Panel de métricas", "Dashboard en tiempo real", "media", "in_progress", "2026-12-04T08:00:00"),
    )
    conn.commit()
    return conn


def test_build_project_status_document_generates_summary_and_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        docs_dir = os.path.join(tmpdir, "docs")
        os.makedirs(docs_dir, exist_ok=True)
        with open(os.path.join(tmpdir, "README.md"), "w", encoding="utf-8") as f:
            f.write("# Proyecto Demo\n\nPlataforma central para orquestar tareas y reportes automáticos.\n\n## Mejoras\n- Añadir alertas por correo\n")
        with open(os.path.join(docs_dir, "PROCESO_PROYECTO.md"), "w", encoding="utf-8") as f:
            f.write("# Proceso\n\n## Paso 1: Ingesta de datos\n## Paso 2: Procesamiento y salida\n")

        conn = _setup_temp_db(tmpdir)
        try:
            res = build_project_status_document("demo_proj", conn, refresh=True)
            assert res["success"] is True
            assert res["project_name"] == "Proyecto Demo"
            assert "orquestar tareas" in res["summary_scope"]["executive_summary"]
            assert len(res["summary_scope"]["process_steps"]) == 2
            assert res["status_metrics"]["total"] == 3
            assert res["status_metrics"]["completed"] == 1
            assert res["status_metrics"]["in_progress"] == 1
            assert res["status_metrics"]["pending"] == 1
            assert res["status_metrics"]["completion_pct"] == 33
            assert len(res["recent_milestones"]) == 1
            assert res["recent_milestones"][0]["title"] == "Integrar API inicial"

            proposal_titles = [p["title"] for p in res["improvement_proposals"]]
            assert "Panel de métricas" in proposal_titles
            assert "Añadir caché Redis" in proposal_titles
            assert "Añadir alertas por correo" in proposal_titles
            assert any("NotebookLM" in t for t in proposal_titles)

            md_path = os.path.join(docs_dir, "ESTADO_ACTUAL.md")
            assert os.path.isfile(md_path)
            with open(md_path, "r", encoding="utf-8") as f:
                content = f.read()
            assert "# Estado Actual — Proyecto Demo" in content
            assert "## 1. Descripción Resumida y Alcance" in content
            assert "## 2. Estado Actual" in content
            assert "## 3. Siguientes Propuestas de Mejora" in content
        finally:
            conn.close()


def test_status_doc_endpoint_and_ui_elements():
    client = TestClient(app)

    # 1. Endpoint con proyecto existente (robot_organizador / gestion_proyectos)
    projects_res = client.get("/api/projects")
    assert projects_res.status_code == 200
    projects = projects_res.json()
    assert len(projects) > 0
    first_id = projects[0]["id"]

    res = client.get(f"/api/projects/{first_id}/status-doc")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "summary_scope" in data
    assert "status_metrics" in data
    assert "improvement_proposals" in data
    assert "markdown" in data

    # 2. Proyecto inexistente -> 404
    res_404 = client.get("/api/projects/proyecto_que_no_existe_xyz/status-doc")
    assert res_404.status_code == 404

    # 3. Verificar UI HTML y JS
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base_dir, "app", "templates", "index.html"), "r", encoding="utf-8") as f:
        html = f.read()
    assert 'id="protocolStatusItem"' in html
    assert "openProjectStatusModal()" in html
    assert 'id="statusDocModal"' in html
    assert "Estado Actual" in html

    with open(os.path.join(base_dir, "app", "static", "js", "app.js"), "r", encoding="utf-8") as f:
        js = f.read()
    assert "function openProjectStatusModal" in js
    assert "function _renderProjectStatusModal" in js
    assert "function copyProjectStatusMarkdown" in js
    assert "/status-doc" in js
