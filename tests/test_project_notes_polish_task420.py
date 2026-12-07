import os
from datetime import datetime
from fastapi.testclient import TestClient

from app.database import init_db, get_db_connection
from app.main import app
from app.services.project_scanner import synthesize_note_title


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _setup_isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_notes_polish_420.db"
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(db_file))
    init_db()
    conn = get_db_connection()
    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT OR IGNORE INTO projects (id, name, folder_name, folder_path, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("proj_alpha", "Proyecto Alpha", "2026_proj_alpha", str(tmp_path / "proj_alpha"), now, now),
    )
    conn.commit()
    conn.close()
    return db_file


def test_synthesize_note_title_returns_2_to_4_keywords():
    samples = [
        "Quiero que me añadas un filtro por fecha en el historial de notas para encontrar ideas rápido",
        "Necesito generar un informe mensual en PDF con el resumen de tareas completadas",
        "Hay que corregir el fallo en el puerto 8002 cuando se reinicia el servidor",
        "Oye pues estaría bien implementar un botón de exportar CSV en la tabla principal",
    ]
    for text in samples:
        title = synthesize_note_title(text)
        words = title.split()
        assert 2 <= len(words) <= 4, f"Expected 2-4 words for '{text}', got '{title}' ({len(words)})"
        assert "..." not in title
        assert title != "Idea sin título"
        assert title != "Nueva Tarea"


def test_create_note_auto_synthesizes_2_to_4_word_title_and_preserves_manual(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    # Sin título manual (voz) -> título automático de 2-4 palabras
    r_voice = client.post(
        "/api/projects/proj_alpha/notes",
        json={
            "content": "Me gustaría añadir un botón para exportar métricas mensuales en PDF desde el panel",
            "source": "voice",
            "title": "",
        },
    )
    assert r_voice.status_code == 200
    note_voice = r_voice.json()["note"]
    words = note_voice["title"].split()
    assert 2 <= len(words) <= 4
    assert "..." not in note_voice["title"]

    # Con título manual -> se respeta el título manual
    r_manual = client.post(
        "/api/projects/proj_alpha/notes",
        json={
            "title": "Mi título manual personalizado",
            "content": "Contenido largo que no debería sobrescribir el título manual",
            "source": "text",
        },
    )
    assert r_manual.status_code == 200
    assert r_manual.json()["note"]["title"] == "Mi título manual personalizado"


def test_convert_note_to_task_pending_and_launch_deletes_note(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    client = TestClient(app)

    # Mock smart_breakdown_task to keep test fast and deterministic
    import app.services.project_scanner as ps

    def fake_breakdown(prompt, project_id=None, with_proposal=True):
        return {
            "title": ps.synthesize_smart_title(prompt),
            "description": prompt,
            "validation": "Verificar funcionalidad",
            "priority": "media",
            "milestone_type": "manual",
            "milestone_target": "",
            "proposed_model": "gemini-flash",
            "selected_model": "gemini-flash",
            "model_selection_reason": "Mock",
            "proposal": {"markdown": ""},
        }

    monkeypatch.setattr(ps, "smart_breakdown_task", fake_breakdown)

    # 1. Pasar a tarea (pendiente) y verificar borrado automático de la nota
    n1_res = client.post(
        "/api/projects/proj_alpha/notes",
        json={"content": "Añadir filtro por fecha en historial de notas", "source": "text"},
    )
    note1_id = n1_res.json()["id"]

    conv1 = client.post(
        f"/api/projects/proj_alpha/notes/{note1_id}/to-task",
        json={"auto_launch": False},
    )
    assert conv1.status_code == 200
    d1 = conv1.json()
    assert d1["success"] is True
    assert d1["launched"] is False
    assert d1["note_deleted"] is True
    assert d1["deleted_note_id"] == note1_id
    assert d1["task"]["status"] == "pending"
    assert d1["task"]["project_id"] == "proj_alpha"

    # La nota ya no debe existir en DB ni en el listado
    assert all(n["id"] != note1_id for n in client.get("/api/projects/proj_alpha/notes").json())
    assert client.delete(f"/api/notes/{note1_id}").status_code == 404

    # 2. Pasar y lanzar (auto_launch=True) y verificar borrado automático de la nota
    n2_res = client.post(
        "/api/projects/proj_alpha/notes",
        json={"content": "Corregir sincronización de OneNote en proyecto", "source": "voice"},
    )
    note2_id = n2_res.json()["id"]

    import app.main as main_mod
    launched_calls = []

    def fake_launch(tid, selected_model=None):
        launched_calls.append((tid, selected_model))
        return {"success": True, "queue_order": 7}

    monkeypatch.setattr(main_mod, "launch_task", fake_launch)

    conv2 = client.post(
        f"/api/projects/proj_alpha/notes/{note2_id}/to-task",
        json={"auto_launch": True},
    )
    assert conv2.status_code == 200
    d2 = conv2.json()
    assert d2["success"] is True
    assert d2["launched"] is True
    assert d2["queue_order"] == 7
    assert d2["note_deleted"] is True
    assert d2["deleted_note_id"] == note2_id
    assert launched_calls and launched_calls[0][0] == d2["task_id"]
    assert all(n["id"] != note2_id for n in client.get("/api/projects/proj_alpha/notes").json())


def test_web_and_mobile_js_handle_to_task_launch_and_delete_fallback():
    with open(os.path.join(BASE_DIR, "app", "static", "js", "app.js"), "r", encoding="utf-8") as f:
        app_js = f.read()
    with open(os.path.join(BASE_DIR, "app", "static", "js", "mobile.js"), "r", encoding="utf-8") as f:
        mobile_js = f.read()

    for js_code in (app_js, mobile_js):
        assert "/notes/${noteId}/to-task" in js_code
        assert "/notes/${noteId}/convert-to-task" in js_code
        assert "note_deleted" in js_code
        assert "method: 'DELETE'" in js_code or 'method: "DELETE"' in js_code
        assert "task_id" in js_code
