import os
from datetime import datetime
from fastapi.testclient import TestClient

from app.database import init_db, get_db_connection
from app.main import app


def _setup_isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_notes_evo.db"
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(db_file))
    init_db()
    conn = get_db_connection()
    now = datetime.now().isoformat()
    for pid, name in [("proj_one", "Proyecto Uno"), ("proj_two", "Proyecto Dos")]:
        conn.execute(
            """
            INSERT OR IGNORE INTO projects (id, name, folder_name, folder_path, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (pid, name, f"2026_{pid}", str(tmp_path / pid), now, now),
        )
    conn.commit()
    conn.close()
    return db_file


def test_project_notes_crud_and_isolation(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    # Create voice & text notes in proj_one
    r1 = client.post(
        "/api/projects/proj_one/notes",
        json={"content": "Añadir filtro por fecha en el historial de notas", "source": "voice"},
    )
    assert r1.status_code == 200
    n1 = r1.json()["note"]
    assert n1["source"] == "voice"
    assert n1["status"] == "active"

    r2 = client.post(
        "/api/projects/proj_two/notes",
        json={"content": "Nota exclusiva de Proyecto Dos", "source": "text"},
    )
    assert r2.status_code == 200

    # List proj_one
    list_one = client.get("/api/projects/proj_one/notes")
    assert list_one.status_code == 200
    assert len(list_one.json()) == 1
    assert list_one.json()[0]["id"] == n1["id"]

    # Update
    upd = client.put(
        f"/api/notes/{n1['id']}",
        json={"title": "Filtro por fecha", "content": "Contenido editado"},
    )
    assert upd.status_code == 200
    assert upd.json()["note"]["title"] == "Filtro por fecha"
    assert upd.json()["note"]["content"] == "Contenido editado"

    # Delete
    d = client.delete(f"/api/notes/{n1['id']}")
    assert d.status_code == 200
    assert client.get("/api/projects/proj_one/notes").json() == []


def test_project_scoped_note_to_task_endpoint(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    create_res = client.post(
        "/api/projects/proj_one/notes",
        json={
            "title": "Exportar métricas a PDF",
            "content": "Generar informe mensual en PDF con resumen de tareas completadas.",
            "source": "voice",
        },
    )
    assert create_res.status_code == 200
    note_id = create_res.json()["id"]

    # Wrong project_id must return 404
    wrong_proj = client.post(f"/api/projects/proj_two/notes/{note_id}/to-task", json={})
    assert wrong_proj.status_code == 404

    # Convert in correct project_id (uses smart-create complexity + model selection)
    conv_res = client.post(
        f"/api/projects/proj_one/notes/{note_id}/to-task",
        json={"auto_launch": False},
    )
    assert conv_res.status_code == 200
    data = conv_res.json()
    assert data["success"] is True
    assert data["launched"] is False
    task_id = data["task_id"]
    assert task_id > 0
    assert data["note_deleted"] is True
    assert data["deleted_note_id"] == note_id
    assert data["task"]["project_id"] == "proj_one"
    assert data["task"]["status"] == "pending"
    assert all(n["id"] != note_id for n in client.get("/api/projects/proj_one/notes").json())

    # Also test auto_launch=True (mocking launch_task to avoid touching live queue)
    create_res2 = client.post(
        "/api/projects/proj_one/notes",
        json={"content": "Añadir botón de exportar CSV", "source": "text"},
    )
    note_id2 = create_res2.json()["id"]

    import app.main as main_mod
    called = {}

    def fake_launch(tid, selected_model=None):
        called["tid"] = tid
        return {"success": True, "queue_order": 99}

    monkeypatch.setattr(main_mod, "launch_task", fake_launch)
    conv_launch = client.post(
        f"/api/projects/proj_one/notes/{note_id2}/to-task",
        json={"auto_launch": True},
    )
    assert conv_launch.status_code == 200
    data2 = conv_launch.json()
    assert data2["launched"] is True
    assert data2["queue_order"] == 99
    assert called["tid"] == data2["task_id"]


def test_web_and_mobile_general_notes_voice_and_conversion_controls():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base_dir, "app", "templates", "index.html"), "r", encoding="utf-8") as f:
        index_html = f.read()
    with open(os.path.join(base_dir, "app", "static", "js", "app.js"), "r", encoding="utf-8") as f:
        app_js = f.read()
    with open(os.path.join(base_dir, "app", "templates", "mobile.html"), "r", encoding="utf-8") as f:
        mobile_html = f.read()
    with open(os.path.join(base_dir, "app", "static", "js", "mobile.js"), "r", encoding="utf-8") as f:
        mobile_js = f.read()

    # Web PC General section + voice + conversion
    assert 'id="generalNotesSection"' in index_html
    assert "Notas del Proyecto" in index_html
    assert 'id="btnGeneralVoiceNote"' in index_html
    assert "🎙️ Dictar nota" in index_html
    assert "SpeechRecognition" in app_js
    assert "es-ES" in app_js
    assert "➡️ Pasar a tarea" in app_js
    assert "🚀 Pasar y lanzar" in app_js
    assert "/notes/${noteId}/to-task" in app_js

    # Mobile (/mobile) General section + voice + conversion
    assert 'id="m-proj-notes-section"' in mobile_html
    assert "Notas del Proyecto" in mobile_html
    assert 'id="btn-m-voice-note"' in mobile_html
    assert "🎙️ Dictar nota" in mobile_html
    assert "SpeechRecognition" in mobile_js
    assert "es-ES" in mobile_js
    assert "➡️ Pasar a tarea" in mobile_js
    assert "🚀 Pasar y lanzar" in mobile_js
    assert "/notes/${noteId}/to-task" in mobile_js
