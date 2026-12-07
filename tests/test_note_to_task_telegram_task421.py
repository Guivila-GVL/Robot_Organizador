from datetime import datetime
from fastapi.testclient import TestClient

from app.database import init_db, get_db_connection
from app.main import app


def _setup_isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_note_to_task_telegram_421.db"
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(db_file))
    init_db()
    conn = get_db_connection()
    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT OR IGNORE INTO projects (id, name, folder_name, folder_path, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("proj_voice", "Proyecto Gestión", "2026_Proyecto_RobotOrganizador", str(tmp_path / "proj_voice"), now, now),
    )
    conn.commit()
    conn.close()
    return db_file


def _mock_breakdown(monkeypatch):
    import app.services.project_scanner as ps

    def fake_breakdown(prompt, project_id=None, with_proposal=True):
        return {
            "title": ps.synthesize_smart_title(prompt),
            "description": prompt,
            "validation": "Verificar que la idea convertida en tarea se implementa y valida correctamente.",
            "priority": "media",
            "milestone_type": "manual",
            "milestone_target": "",
            "proposed_model": "gemini-flash",
            "selected_model": "gemini-flash",
            "model_selection_reason": "Mock",
            "proposal": {"markdown": ""},
        }

    monkeypatch.setattr(ps, "smart_breakdown_task", fake_breakdown)


def test_voice_note_to_task_launch_notifies_telegram_and_deletes_note(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    _mock_breakdown(monkeypatch)
    client = TestClient(app)

    import app.main as main_mod

    sent_messages = []
    monkeypatch.setattr(
        main_mod,
        "send_telegram_message",
        lambda text: sent_messages.append(text) or {"success": True},
    )
    monkeypatch.setattr(
        main_mod,
        "launch_task",
        lambda tid, selected_model=None: {"success": True, "queue_order": 3},
    )

    n_res = client.post(
        "/api/projects/proj_voice/notes",
        json={
            "title": "Nota de pruebas",
            "content": "Probar que al lanzar una tarea desde nota de voz se avise por Telegram y se elimine la nota",
            "source": "voice",
        },
    )
    assert n_res.status_code == 200
    note_id = n_res.json()["id"]

    conv = client.post(
        f"/api/projects/proj_voice/notes/{note_id}/to-task",
        json={"auto_launch": True, "title": "Nota de pruebas"},
    )
    assert conv.status_code == 200
    data = conv.json()
    assert data["success"] is True
    assert data["launched"] is True
    assert data["queue_order"] == 3
    assert data["note_deleted"] is True
    assert data["telegram_notified"] is True
    assert data["task"]["title"] == "Nota de pruebas"

    # La nota debe haberse eliminado automáticamente
    notes_left = client.get("/api/projects/proj_voice/notes").json()
    assert all(n["id"] != note_id for n in notes_left)

    # Debe haberse enviado mensaje a Telegram indicando nota de voz y tarea lanzada
    assert len(sent_messages) == 1
    msg = sent_messages[0]
    assert "nota de voz" in msg.lower()
    assert "lanzado" in msg.lower()
    assert "Nota de pruebas" in msg
    assert "Proyecto Gestión" in msg


def test_text_note_to_task_pending_handles_telegram_error_gracefully(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    _mock_breakdown(monkeypatch)
    client = TestClient(app)

    import app.main as main_mod

    def fail_telegram(text):
        raise RuntimeError("Telegram unavailable")

    monkeypatch.setattr(main_mod, "send_telegram_message", fail_telegram)

    n_res = client.post(
        "/api/projects/proj_voice/notes",
        json={
            "content": "Añadir indicador visual en panel de notas",
            "source": "text",
        },
    )
    note_id = n_res.json()["id"]

    conv = client.post(
        f"/api/projects/proj_voice/notes/{note_id}/to-task",
        json={"auto_launch": False},
    )
    assert conv.status_code == 200
    data = conv.json()
    assert data["success"] is True
    assert data["launched"] is False
    assert data["note_deleted"] is True
    assert data["telegram_notified"] is False
