"""Tests Tarea #535: botones post-vídeo + iteración de tareas desde Telegram y endpoint /iterate."""
import json
import subprocess
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.database import init_db, get_db_connection
from app.services import execution_queue, queue_runner, task_iteration as ti
from app.services import telegram_bot_listener as bot
from app.services import telegram_service, video_reporter

CHAT = bot.AUTHORIZED_CHAT_ID


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(tmp_path / "iter.db"))
    init_db()
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    (repo / "app.py").write_text("print('hola')\n", encoding="utf-8")
    (repo / "README.md").write_text("doc\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat inicial")
    commit = _git(repo, "rev-parse", "HEAD")
    now = datetime.now().isoformat()
    conn = get_db_connection()
    conn.execute("INSERT INTO projects (id, name, folder_name, folder_path, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                 ("proj_it", "Proyecto IT", "repo", str(repo), now, now))
    cur = conn.execute(
        """INSERT INTO tasks (project_id, title, description, validation, priority, status, created_at,
               commit_hash, final_summary, selected_model, progress_pct, completed_at)
           VALUES (?,?,?,?,?,'completed',?,?,?,?,100,?)""",
        ("proj_it", "Pantalla login", "Crear pantalla de login", "pytest PASS", "alta", now, commit,
         "## Resumen\nSe creó app.py con el login.", "gemini-flash", now))
    tid = cur.lastrowid
    conn.commit()
    conn.close()
    sent = []
    monkeypatch.setattr(bot, "send_telegram_message",
                        lambda text, parse_mode="HTML", reply_markup=None: sent.append((text, reply_markup)) or {"success": True})
    monkeypatch.setattr(bot, "_tg_api", lambda *a, **k: {"ok": True, "result": []})
    runner_calls = []
    monkeypatch.setattr(queue_runner, "start_queue_runner", lambda *a, **k: runner_calls.append(1) or {"success": True})
    launched = []

    def fake_launch(task_id, **kw):
        launched.append(task_id)
        c = get_db_connection()
        c.execute("UPDATE tasks SET status='in_progress', queue_order=1 WHERE id=?", (task_id,))
        c.commit()
        c.close()
        return {"success": True, "task_id": task_id}
    monkeypatch.setattr(execution_queue, "launch_task", fake_launch)
    return {"tid": tid, "commit": commit, "sent": sent, "runner": runner_calls, "launched": launched}


def _task(tid):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
    conn.close()
    return dict(row) if row else None


def _cb(data):
    return {"update_id": 2, "callback_query": {"id": "x", "data": data, "from": {"id": CHAT}, "message": {"chat": {"id": CHAT}}}}


def _msg(text=None, **extra):
    m = {"chat": {"id": CHAT}, "from": {"id": CHAT}}
    if text is not None:
        m["text"] = text
    m.update(extra)
    return {"update_id": 1, "message": m}


# --------------------------------------------------------------------------- botones post-vídeo
def test_review_markup_callbacks():
    kb = ti.task_review_markup(42)["inline_keyboard"]
    datas = [b["callback_data"] for row in kb for b in row]
    assert datas == ["task_ok:42", "task_iter:42", "task_retry:42"]
    assert all(len(d) <= 64 for d in datas)


def test_send_task_video_safe_attaches_buttons(monkeypatch, tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x")
    monkeypatch.setattr(video_reporter, "generate_task_video", lambda *a, **k: str(f))
    captured = {}
    monkeypatch.setattr(telegram_service, "send_telegram_video",
                        lambda path, caption="", parse_mode="HTML", reply_markup=None: captured.update(markup=reply_markup) or {"success": True})
    assert video_reporter.send_task_video_safe({"id": 7, "title": "t"}, "cap") is True
    assert captured["markup"] == ti.task_review_markup(7)


def test_send_telegram_video_multipart_includes_markup(monkeypatch, tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"VIDEO")
    body = {}

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"ok": true}'
    monkeypatch.setattr(telegram_service.urllib.request, "urlopen", lambda req, timeout=60: body.update(data=req.data) or R())
    r = telegram_service.send_telegram_video(str(f), "hola", reply_markup=ti.task_review_markup(9))
    assert r["success"]
    assert b"task_iter:9" in body["data"] and b'name="reply_markup"' in body["data"]


def test_video_send_does_not_block_or_touch_queue(monkeypatch, env):
    monkeypatch.setattr(video_reporter, "generate_task_video", lambda *a, **k: None)
    sent = []
    monkeypatch.setattr(telegram_service, "send_telegram_message",
                        lambda text, parse_mode="HTML", reply_markup=None: sent.append(reply_markup) or {"success": True})
    assert video_reporter.send_task_video_safe({"id": env["tid"]}, "cap") is False
    assert sent and sent[0] == ti.task_review_markup(env["tid"])  # fallback con botones
    assert env["runner"] == [] and env["launched"] == []  # no espera ni toca la cola


# --------------------------------------------------------------------------- contexto + subtarea
def test_build_context_reads_real_task(env):
    ctx = ti.build_task_context(env["tid"])
    assert ctx["commit_hash"] == env["commit"]
    assert set(ctx["files"]) == {"app.py", "README.md"}
    assert "login" in ctx["final_summary"]


def test_create_iteration_subtask(env):
    res = ti.create_iteration_subtask(env["tid"], "Cambia el botón a azul")
    assert res["success"]
    sub = _task(res["task_id"])
    assert sub["parent_task_id"] == env["tid"] and sub["is_subtask"] == 1 and sub["status"] == "pending"
    for frag in ("Cambia el botón a azul", "Crear pantalla de login", "Se creó app.py", env["commit"], "app.py"):
        assert frag in sub["description"]
    assert sub["selected_model"] == "gemini-flash"
    assert env["launched"] == []


def test_create_iteration_errors(env):
    assert not ti.create_iteration_subtask(env["tid"], "  ")["success"]
    assert not ti.create_iteration_subtask(99999, "x")["success"]


# --------------------------------------------------------------------------- callbacks Telegram
def test_task_ok_callback(env):
    bot.process_update(_cb(f"task_ok:{env['tid']}"))
    t = _task(env["tid"])
    assert t["user_confirmed"] == 1 and t["user_confirmed_at"]
    assert "dada por buena" in env["sent"][-1][0]


def test_task_retry_callback(env):
    bot.process_update(_cb(f"task_retry:{env['tid']}"))
    assert env["launched"] == [env["tid"]] and env["runner"]
    t = _task(env["tid"])
    assert t["status"] == "in_progress" and t["progress_pct"] == 0


def test_iter_flow_text_then_queue(env):
    bot.process_update(_cb(f"task_iter:{env['tid']}"))
    assert bot.get_session(CHAT)["state"] == "await_iter_comment"
    bot.process_update(_msg("Añade validación de email"))
    sess = bot.get_session(CHAT)
    assert sess["state"] == "await_iter_confirm"
    sub_id = sess["draft"]["subtask_id"]
    text, markup = env["sent"][-1]
    assert f"#{sub_id}" in text
    assert [b["callback_data"] for b in markup["inline_keyboard"][0]] == [
        f"iter_launch:{sub_id}", f"iter_queue:{sub_id}", f"iter_cancel:{sub_id}"]
    assert "Añade validación de email" in _task(sub_id)["description"]
    bot.process_update(_cb(f"iter_queue:{sub_id}"))
    assert env["launched"] == [sub_id] and env["runner"] == []
    assert bot.get_session(CHAT)["state"] == "idle"


def test_iter_flow_voice_then_launch(env, monkeypatch):
    monkeypatch.setattr(bot, "transcribe_voice", lambda fid: "Pon el logo arriba")
    bot.process_update(_cb(f"task_iter:{env['tid']}"))
    bot.process_update(_msg(voice={"file_id": "abc"}))
    sub_id = bot.get_session(CHAT)["draft"]["subtask_id"]
    assert "Pon el logo arriba" in _task(sub_id)["description"]
    bot.process_update(_cb(f"iter_launch:{sub_id}"))
    assert env["launched"] == [sub_id] and env["runner"]


def test_iter_cancel(env):
    bot.process_update(_cb(f"task_iter:{env['tid']}"))
    bot.process_update(_msg("algo"))
    sub_id = bot.get_session(CHAT)["draft"]["subtask_id"]
    bot.process_update(_cb(f"iter_cancel:{sub_id}"))
    assert _task(sub_id) is None and _task(env["tid"]) is not None


# --------------------------------------------------------------------------- endpoint
def test_iterate_endpoint(env):
    from app.main import app
    client = TestClient(app)
    r = client.post(f"/api/tasks/{env['tid']}/iterate", json={"comment": "Mejora el contraste"})
    assert r.status_code == 200, r.text
    data = r.json()
    sub = _task(data["task_id"])
    assert sub["parent_task_id"] == env["tid"] and sub["is_subtask"] == 1
    assert env["commit"] in sub["description"] and "Se creó app.py" in sub["description"]
    r2 = client.post(f"/api/tasks/{env['tid']}/iterate", json={"comment": "Encolar", "launch": True})
    assert r2.json()["status"] == "in_progress"
    assert client.post("/api/tasks/99999/iterate", json={"comment": "x"}).status_code == 404
    assert client.post(f"/api/tasks/{env['tid']}/iterate", json={"comment": " "}).status_code == 400
