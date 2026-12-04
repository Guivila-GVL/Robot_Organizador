import os
import sqlite3
import tempfile
from fastapi.testclient import TestClient

from app.main import app
from app.services.project_status import (
    build_project_status_document,
    save_project_status_note,
)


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
            notebooklm_url TEXT DEFAULT NULL,
            status_note TEXT DEFAULT ''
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
        INSERT INTO projects (id, name, folder_name, folder_path, category, port, description, url, onenote_url, notebooklm_url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "demo_proj",
            "Proyecto Demo",
            "2026_Proyecto_Demo",
            folder_path,
            "Automatización",
            8099,
            "Sistema central de automatización de flujos",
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
        (
            "demo_proj",
            "Integrar API inicial",
            "Conectar endpoints base",
            "alta",
            "completed",
            "Solución implementada: Endpoints REST operativos y conectados a SQLite. Validación: pytest OK.",
            "2026-12-01T10:00:00",
            "2026-12-02T12:00:00",
        ),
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


def test_build_project_status_document_detailed_inventory_and_evolution():
    with tempfile.TemporaryDirectory() as tmpdir:
        docs_dir = os.path.join(tmpdir, "docs")
        app_dir = os.path.join(tmpdir, "app")
        tpl_dir = os.path.join(app_dir, "templates")
        tests_dir = os.path.join(tmpdir, "tests")
        os.makedirs(docs_dir, exist_ok=True)
        os.makedirs(tpl_dir, exist_ok=True)
        os.makedirs(tests_dir, exist_ok=True)

        with open(os.path.join(tmpdir, "README.md"), "w", encoding="utf-8") as f:
            f.write(
                "# Proyecto Demo\n\n"
                "## 🇺🇸 English\nEnglish intro ignored when Spanish exists.\n\n"
                "## 🇪🇸 Español\n\n"
                "Plataforma central para orquestar tareas, inventario vivo y reportes automáticos de extremo a extremo.\n\n"
                "Permite revisar exactamente qué módulos están desplegados hoy y cuál es el siguiente paso operativo.\n\n"
                "### Ficha Técnica\n"
                "| Campo | Valor |\n"
                "|---|---|\n"
                "| **Motor** | FastAPI + SQLite |\n"
                "| **Cobertura** | 100% automatizada |\n\n"
                "## Próximos Pasos\n"
                "- Añadir alertas por correo\n"
            )
        with open(os.path.join(docs_dir, "PROCESO_PROYECTO.md"), "w", encoding="utf-8") as f:
            f.write(
                "# Proceso\n\n"
                "## Paso 1: Ingesta de datos\n"
                "- **Descripción:** Captura eventos entrantes y los valida.\n"
                "- **Programas / Archivos:** `app/main.py`\n"
                "- **Skills utilizadas:** `03_Gestion_Proyecto`\n\n"
                "## Paso 2: Mejorar procesamiento y salida\n"
                "- **Descripción:** Transforma registros y publica métricas.\n"
                "- **Programas / Archivos:** `app/worker.py`\n"
                "- **Skills utilizadas:** `06_Alineacion_GitHub_OneNote`\n"
            )
        with open(os.path.join(app_dir, "main.py"), "w", encoding="utf-8") as f:
            f.write(
                '"""Servidor principal de orquestación Demo."""\n'
                'from fastapi import FastAPI\napp = FastAPI()\n'
                '@app.get("/api/health")\ndef health(): return {"ok": True}\n'
                '@app.post("/api/run")\ndef run_job(): return {"ok": True}\n'
            )
        with open(os.path.join(tpl_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write("<html><body>Demo UI</body></html>\n")
        with open(os.path.join(tests_dir, "test_demo.py"), "w", encoding="utf-8") as f:
            f.write("def test_one(): assert True\ndef test_two(): assert True\n")

        conn = _setup_temp_db(tmpdir)
        try:
            res = build_project_status_document("demo_proj", conn, refresh=True)
            assert res["success"] is True
            scope = res["summary_scope"]

            # 1. Prioriza español y extrae narrativa + highlights + pasos detallados + inventario vivo
            assert "English intro ignored" not in scope["executive_summary"]
            assert "orquestar tareas" in scope["executive_summary"]
            assert len(scope["objective_paragraphs"]) >= 2
            assert any("Motor: FastAPI + SQLite" in h for h in scope["key_highlights"])
            assert len(scope["detailed_process_steps"]) == 2
            assert "Captura eventos" in scope["detailed_process_steps"][0]["description"]
            assert scope["detailed_process_steps"][0]["files"] == "app/main.py"

            inv = scope["content_inventory"]
            assert inv["counts"]["code_files"] >= 1
            assert inv["counts"]["api_endpoints"] == 2
            assert inv["counts"]["ui_views"] >= 1
            assert inv["counts"]["test_files"] == 1
            assert inv["counts"]["test_cases"] == 2

            # 2. Diagnóstico qué tenemos ahora vs siguiente paso
            diag = scope["executive_diagnosis"]
            assert "1 de 3 tareas completadas" in diag["what_we_have_now"]
            assert "Panel de métricas" in diag["recommended_next_step"]

            # 3. Propuestas limpias (no contamina con "**Descripción:**" de PROCESO_PROYECTO.md)
            proposal_titles = [p["title"] for p in res["improvement_proposals"]]
            assert "Panel de métricas" in proposal_titles
            assert "Añadir caché Redis" in proposal_titles
            assert "Añadir alertas por correo" in proposal_titles
            assert not any(t.startswith("Descripción:") for t in proposal_titles)

            # 4. Guardar nota/comentario ejecutivo editable y comprobar que avanza al completar otra tarea
            note_res = save_project_status_note("demo_proj", "Priorizar latencia sub-50ms en esta iteración.", conn)
            assert note_res["summary_scope"]["custom_note"] == "Priorizar latencia sub-50ms en esta iteración."
            assert "Priorizar latencia sub-50ms" in note_res["markdown"]

            conn.execute(
                "UPDATE tasks SET status = 'completed', completed_at = '2026-12-04T19:00:00', "
                "milestone_result = 'Dashboard desplegado en vivo' WHERE title = 'Panel de métricas'"
            )
            conn.commit()

            evolved = build_project_status_document("demo_proj", conn, refresh=True)
            assert evolved["status_metrics"]["completed"] == 2
            assert evolved["status_metrics"]["completion_pct"] == 67
            assert evolved["summary_scope"]["living_evolution"][0]["title"] == "Panel de métricas"
            assert "Añadir caché Redis" in evolved["summary_scope"]["executive_diagnosis"]["recommended_next_step"]

            md_path = os.path.join(docs_dir, "ESTADO_ACTUAL.md")
            assert os.path.isfile(md_path)
            with open(md_path, "r", encoding="utf-8") as f:
                content = f.read()
            assert "# Estado Actual — Proyecto Demo" in content
            assert "## 1. Descripción Resumida y Alcance" in content
            assert "### 1.4 Todo lo que Contiene Hoy el Proyecto" in content
            assert "### 1.6 Evolución Incorporada con las Últimas Modificaciones" in content
            assert "## 2. Estado Actual" in content
            assert "## 3. Siguientes Propuestas de Mejora" in content
        finally:
            conn.close()


def test_status_doc_endpoints_and_all_projects_coverage():
    client = TestClient(app)

    projects_res = client.get("/api/projects")
    assert projects_res.status_code == 200
    projects = projects_res.json()
    assert len(projects) >= 8

    for proj in projects:
        pid = proj["id"]
        res = client.get(f"/api/projects/{pid}/status-doc")
        assert res.status_code == 200, f"Fallo en status-doc de {pid}"
        data = res.json()
        assert data["success"] is True
        sc = data["summary_scope"]
        assert sc.get("headline")
        assert len(sc.get("objective_paragraphs") or []) >= 1
        assert "content_inventory" in sc
        assert "detailed_process_steps" in sc
        assert "executive_diagnosis" in sc
        assert len(data.get("markdown") or "") > 2000, f"Descripción demasiado corta para {pid}"

    res_404 = client.get("/api/projects/proyecto_que_no_existe_xyz/status-doc")
    assert res_404.status_code == 404

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base_dir, "app", "templates", "index.html"), "r", encoding="utf-8") as f:
        html = f.read()
    assert 'id="protocolStatusItem"' in html
    assert 'id="statusDocModal"' in html
    assert 'id="statusNoteEditorBox"' in html
    assert "saveProjectStatusNote()" in html

    with open(os.path.join(base_dir, "app", "static", "js", "app.js"), "r", encoding="utf-8") as f:
        js = f.read()
    assert "function openProjectStatusModal" in js
    assert "function _renderProjectStatusModal" in js
    assert "function saveProjectStatusNote" in js
    assert "_mergeLiveTasksIntoStatusDoc" in js
