import os
from datetime import datetime
from fastapi.testclient import TestClient

from app.database import init_db, get_db_connection
from app.main import app


def _setup_isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_notes.db"
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(db_file))
    init_db()
    conn = get_db_connection()
    now = datetime.now().isoformat()
    for pid, name in [("proj_alpha", "Proyecto Alpha"), ("proj_beta", "Proyecto Beta")]:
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


def test_notes_crud_voice_and_project_isolation(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    # Empty content must fail with 400
    bad_res = client.post("/api/projects/proj_alpha/notes", json={"content": "   "})
    assert bad_res.status_code == 400

    # Create a text note (auto-title)
    res_text = client.post(
        "/api/projects/proj_alpha/notes",
        json={"content": "Añadir exportación a CSV para los informes mensuales.\nCon filtro por fecha."},
    )
    assert res_text.status_code == 200
    data_text = res_text.json()
    assert data_text["success"] is True
    note_text = data_text["note"]
    assert note_text["source"] == "text"
    assert note_text["status"] == "active"
    assert "exportación a CSV" in note_text["title"]

    # Create a voice note
    res_voice = client.post(
        "/api/projects/proj_alpha/notes",
        json={
            "title": "Idea dictada por voz",
            "content": "Recordar añadir un botón rápido de voz para transcribir ideas al vuelo.",
            "source": "voice",
        },
    )
    assert res_voice.status_code == 200
    note_voice = res_voice.json()["note"]
    assert note_voice["source"] == "voice"
    assert note_voice["title"] == "Idea dictada por voz"

    # Create a note in a second project to verify isolation
    res_beta = client.post(
        "/api/projects/proj_beta/notes",
        json={"content": "Nota exclusiva de Beta", "source": "text"},
    )
    assert res_beta.status_code == 200

    # List Alpha notes (newest first, 2 items)
    list_alpha = client.get("/api/projects/proj_alpha/notes")
    assert list_alpha.status_code == 200
    alpha_notes = list_alpha.json()
    assert len(alpha_notes) == 2
    assert alpha_notes[0]["id"] == note_voice["id"]
    assert alpha_notes[1]["id"] == note_text["id"]

    # List Beta notes (only 1 item)
    list_beta = client.get("/api/projects/proj_beta/notes")
    assert list_beta.status_code == 200
    assert len(list_beta.json()) == 1

    # Edit note content & archive status
    upd = client.put(
        f"/api/notes/{note_text['id']}",
        json={"title": "Exportar CSV v2", "content": "Contenido actualizado", "status": "archived"},
    )
    assert upd.status_code == 200
    upd_note = upd.json()["note"]
    assert upd_note["title"] == "Exportar CSV v2"
    assert upd_note["content"] == "Contenido actualizado"
    assert upd_note["status"] == "archived"

    # Delete note
    del_res = client.delete(f"/api/notes/{note_text['id']}")
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # Deleting again returns 404
    del_again = client.delete(f"/api/notes/{note_text['id']}")
    assert del_again.status_code == 404


def test_convert_voice_note_to_task(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    create_res = client.post(
        "/api/projects/proj_alpha/notes",
        json={
            "content": "Crear un resumen automático semanal en PDF de las métricas del proyecto.",
            "source": "voice",
        },
    )
    assert create_res.status_code == 200
    note_id = create_res.json()["id"]

    conv_res = client.post(
        f"/api/notes/{note_id}/convert-to-task",
        json={"priority": "alta"},
    )
    assert conv_res.status_code == 200
    conv_data = conv_res.json()
    assert conv_data["success"] is True
    task_id = conv_data["task_id"]
    assert task_id > 0
    assert conv_data["note"]["status"] == "converted"
    assert conv_data["note"]["converted_task_id"] == task_id
    assert conv_data["task"]["status"] == "pending"
    assert conv_data["task"]["priority"] == "alta"
    assert "resumen automático semanal" in conv_data["task"]["description"]

    # Confirm the created task appears in the project's tasks list
    tasks_res = client.get("/api/projects/proj_alpha/tasks")
    assert tasks_res.status_code == 200
    tasks = tasks_res.json()
    assert any(t["id"] == task_id for t in tasks)


def test_notes_ui_assets_present():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    html_path = os.path.join(base_dir, "app", "templates", "index.html")
    js_path = os.path.join(base_dir, "app", "static", "js", "app.js")
    css_path = os.path.join(base_dir, "app", "static", "css", "style.css")

    with open(html_path, "r", encoding="utf-8") as f:
        html = f.read()
    with open(js_path, "r", encoding="utf-8") as f:
        js = f.read()
    with open(css_path, "r", encoding="utf-8") as f:
        css = f.read()

    # HTML checks
    assert 'data-filter="notes"' in html
    assert 'id="countNotes"' in html
    assert 'id="notesContainer"' in html
    assert 'id="btnRecordVoiceNote"' in html
    assert 'id="quickNoteInput"' in html
    assert 'id="notesList"' in html
    assert 'data-notes-filter="all"' in html
    assert 'data-notes-filter="converted"' in html

    # JS checks
    for fn_name in [
        "loadProjectNotes",
        "renderNotesList",
        "saveQuickNote",
        "toggleVoiceNoteRecording",
        "convertNoteToTask",
        "setNotesSubfilter",
    ]:
        assert fn_name in js

    # CSS checks
    for css_sel in [".notes-container", ".btn-voice-note", ".note-card", ".tab-btn-notes"]:
        assert css_sel in css
