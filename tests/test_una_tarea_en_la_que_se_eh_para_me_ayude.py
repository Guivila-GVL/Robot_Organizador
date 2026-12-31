from datetime import datetime

import pytest

from app.database import init_db, get_db_connection
from app.services import telegram_bot_listener as bot

CHAT = bot.AUTHORIZED_CHAT_ID


@pytest.fixture()
def tg_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(tmp_path / "tg_task538.db"))
    init_db()
    conn = get_db_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "INSERT OR IGNORE INTO projects (id, name, folder_name, folder_path, created_at, updated_at) VALUES (?,?,?,?,?,?)",
        ("proj_tg", "Proyecto TG", "proj_tg", str(tmp_path), now, now),
    )
    conn.commit()
    conn.close()

    sent = []
    monkeypatch.setattr(
        bot,
        "send_telegram_message",
        lambda text, parse_mode="HTML", reply_markup=None: sent.append((text, reply_markup)) or {"success": True},
    )
    monkeypatch.setattr(bot, "_tg_api", lambda *a, **k: {"ok": True, "result": []})
    monkeypatch.setattr(
        bot,
        "generate_proposal",
        lambda text, pid: {
            "title": "Tarea desde Telegram",
            "description": "Desc " + text,
            "validation": "Validar ejecución",
            "priority": "media",
            "milestone_type": "manual",
            "milestone_target": "",
            "selected_model": "gemini-flash",
            "proposed_model": "gemini-flash",
            "ai_proposal": "1. Paso uno\n2. Paso dos",
            "original_text": text,
        },
    )
    return sent


def _msg(text=None, chat=CHAT, **extra):
    m = {"chat": {"id": chat}, "from": {"id": chat}}
    if text is not None:
        m["text"] = text
    m.update(extra)
    return {"update_id": 100, "message": m}


def _cb(data, chat=CHAT):
    return {
        "update_id": 101,
        "callback_query": {
            "id": "cb_538",
            "data": data,
            "from": {"id": chat},
            "message": {"chat": {"id": chat}},
        },
    }


def test_lanzar_tarea_desde_telegram(tg_env):
    assert bot.process_update(_msg("/menu")) is True
    _, markup = tg_env[-1]
    callbacks = [b["callback_data"] for row in markup["inline_keyboard"] for b in row]
    assert "menu:new" in callbacks

    assert bot.process_update(_cb("menu:new")) is True
    assert bot.process_update(_cb("proj:proj_tg")) is True
    assert bot.process_update(_msg("Probar flujo completo desde Telegram")) is True
    assert bot.process_update(_cb("draft:save")) is True

    conn = get_db_connection()
    row = conn.execute("SELECT title, project_id, status FROM tasks ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    assert row is not None
    assert row["project_id"] == "proj_tg"


def test_resumen_proyecto_desde_telegram(tg_env):
    assert bot.process_update(_msg("/menu")) is True
    _, markup = tg_env[-1]
    callbacks = [b["callback_data"] for row in markup["inline_keyboard"] for b in row]
    assert "menu:summary" in callbacks

    assert bot.process_update(_cb("menu:summary")) is True
    assert bot.process_update(_cb("sumproj:proj_tg")) is True
    assert len(tg_env) >= 2


def test_notas_proyecto_en_bd(tg_env):
    conn = get_db_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO project_notes (project_id, title, content, created_at, updated_at) VALUES (?,?,?,?,?)",
        ("proj_tg", "Nota Telegram", "Contenido de prueba", now, now),
    )
    conn.commit()
    note = conn.execute("SELECT id, title, content FROM project_notes WHERE project_id = ?", ("proj_tg",)).fetchone()
    conn.close()
    assert note is not None
    assert note["title"] == "Nota Telegram"
