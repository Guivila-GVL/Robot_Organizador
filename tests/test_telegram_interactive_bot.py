from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.database import init_db, get_db_connection
from app.services import telegram_bot_listener as bot
from app.services import telegram_service

CHAT = bot.AUTHORIZED_CHAT_ID


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(tmp_path / "tg_interactive.db"))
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
    monkeypatch.setattr(bot, "send_telegram_message",
                        lambda text, parse_mode="HTML", reply_markup=None: sent.append((text, reply_markup)) or {"success": True})
    monkeypatch.setattr(bot, "_tg_api", lambda *a, **k: {"ok": True, "result": []})
    monkeypatch.setattr(bot, "generate_proposal", lambda text, pid: {
        "title": "Título IA", "description": "Desc " + text, "validation": "val", "priority": "media",
        "milestone_type": "manual", "milestone_target": "", "selected_model": "gemini-flash",
        "proposed_model": "gemini-flash", "ai_proposal": "1. Paso uno\n2. Paso dos", "original_text": text})
    return sent


def _msg(text=None, chat=CHAT, **extra):
    m = {"chat": {"id": chat}, "from": {"id": chat}}
    if text is not None:
        m["text"] = text
    m.update(extra)
    return {"update_id": 1, "message": m}


def _cb(data, chat=CHAT):
    return {"update_id": 2, "callback_query": {"id": "x", "data": data, "from": {"id": chat}, "message": {"chat": {"id": chat}}}}


def _count_tasks():
    conn = get_db_connection()
    n = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
    conn.close()
    return n


def test_unauthorized_chat_is_ignored(env):
    assert bot.process_update(_msg("/menu", chat=999)) is False
    assert bot.process_update(_cb("menu:new", chat=999)) is False
    assert env == []


def test_menu_has_three_buttons(env):
    assert bot.process_update(_msg("/menu")) is True
    _, markup = env[-1]
    texts = [b["text"] for row in markup["inline_keyboard"] for b in row]
    assert texts == [bot.BTN_NEW, bot.BTN_QUEUE, bot.BTN_STATUS]


def test_new_task_flow_text_and_save(env):
    bot.process_update(_cb("menu:new"))
    _, markup = env[-1]
    datas = [b["callback_data"] for row in markup["inline_keyboard"] for b in row]
    assert "proj:proj_tg" in datas
    bot.process_update(_cb("proj:proj_tg"))
    assert bot.get_session(CHAT)["state"] == "await_text"
    bot.process_update(_msg("Añadir exportación CSV"))
    text, markup = env[-1]
    assert "Título IA" in text and "gemini-flash" in text
    labels = [b["text"] for row in markup["inline_keyboard"] for b in row]
    assert labels == ["✅ Crear y lanzar", "📝 Solo guardar", "❌ Cancelar"]
    before = _count_tasks()
    bot.process_update(_cb("draft:save"))
    assert _count_tasks() == before + 1
    assert bot.get_session(CHAT)["state"] == "idle"


def test_voice_flow_with_mocked_whisper_and_launch(env, monkeypatch):
    monkeypatch.setattr(bot, "transcribe_voice", lambda fid: "crear informe semanal por voz")
    launched = {}
    from app import main as main_mod
    monkeypatch.setattr(main_mod, "launch_task", lambda tid, **kw: launched.setdefault("id", tid) and {"success": True})
    monkeypatch.setattr(main_mod, "start_queue_runner", lambda: {"success": True})
    bot.process_update(_cb("proj:proj_tg"))
    bot.process_update(_msg(voice={"file_id": "abc"}))
    assert any("crear informe semanal por voz" in t for t, _ in env)
    assert bot.get_session(CHAT)["state"] == "await_confirm"
    bot.process_update(_cb("draft:launch"))
    assert launched.get("id")
    assert _count_tasks() == 1


def test_voice_transcription_failure_falls_back(env, monkeypatch):
    monkeypatch.setattr(bot, "transcribe_voice", lambda fid: None)
    bot.process_update(_cb("proj:proj_tg"))
    bot.process_update(_msg(voice={"file_id": "abc"}))
    assert "texto" in env[-1][0]
    assert bot.get_session(CHAT)["state"] == "await_text"


def test_cancel_creates_nothing(env):
    bot.process_update(_cb("proj:proj_tg"))
    bot.process_update(_msg("Algo"))
    bot.process_update(_cb("draft:cancel"))
    assert _count_tasks() == 0
    assert bot.get_session(CHAT)["state"] == "idle"


def test_reply_markup_in_telegram_service(monkeypatch):
    captured = {}

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"ok": true}'

    def fake_open(req, timeout=0):
        captured["data"] = req.data
        return R()

    monkeypatch.setattr(telegram_service, "get_setting", lambda k, d="": d or "1")
    monkeypatch.setattr(telegram_service.urllib.request, "urlopen", fake_open)
    telegram_service.send_telegram_message("hi", reply_markup={"inline_keyboard": [[{"text": "A", "callback_data": "a"}]]})
    assert b"reply_markup" in captured["data"]
    telegram_service.send_telegram_message("hi")
    assert b"reply_markup" not in captured["data"]


def test_listener_status_endpoint(env):
    from app.main import app
    client = TestClient(app)
    r = client.get("/api/telegram/listener/status")
    assert r.status_code == 200
    assert r.json()["authorized_chat_id"] == CHAT
    assert r.json()["running"] is False
