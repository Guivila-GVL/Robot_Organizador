"""Tests Tarea #537: prueba integral de comentarios sobre una tarea realizada (Web, /mobile, /iterate y Telegram)."""
import subprocess
import urllib.error
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.database import init_db, get_db_connection
from app.services import execution_queue, queue_runner, task_iteration as ti
from app.services import telegram_bot_listener as bot
from app.services import telegram_service, video_reporter


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(tmp_path / "test_537.db"))
    monkeypatch.setenv("ROBOT_ORGANIZADOR_QUEUE_FILE", str(tmp_path / "queue_537.md"))
    init_db()

    repo = tmp_path / "repo_537"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "jarvis@test.local")
    _git(repo, "config", "user.name", "JARVIS Test")
    (repo / "service.py").write_text("def hello():\n    return 'ok'\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat: servicio inicial")
    commit_sha = _git(repo, "rev-parse", "HEAD")

    now = datetime.now().isoformat()
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO projects (id, name, folder_name, folder_path, created_at, updated_at) VALUES (?,?,?,?,?,?)",
        ("proj_537", "Proyecto Prueba Comentarios", "repo_537", str(repo), now, now),
    )
    cur = conn.execute(
        """INSERT INTO tasks (project_id, title, description, validation, priority, status, created_at,
               commit_hash, final_summary, selected_model, progress_pct, completed_at)
           VALUES (?,?,?,?,?,'completed',?,?,?,?,100,?)""",
        (
            "proj_537",
            "Tarea ya realizada de ejemplo",
            "Implementar servicio base en service.py",
            "pytest PASS",
            "media",
            now,
            commit_sha,
            "## Resumen\nSe implementó hello() en service.py.",
            "Gemini 4 Carbon (Low)",
            now,
        ),
    )
    tid = cur.lastrowid
    conn.commit()
    conn.close()

    sent = []
    monkeypatch.setattr(
        bot,
        "send_telegram_message",
        lambda text, parse_mode="HTML", reply_markup=None: sent.append((text, reply_markup)) or {"success": True},
    )
    monkeypatch.setattr(bot, "_tg_api", lambda *a, **k: {"ok": True, "result": []})
    monkeypatch.setattr(queue_runner, "start_queue_runner", lambda *a, **k: {"success": True})
    monkeypatch.setattr(execution_queue, "launch_task", lambda task_id, **kw: {"success": True, "task_id": task_id})

    return {"tid": tid, "commit": commit_sha, "sent": sent, "repo": repo}


def test_comment_and_iterate_on_completed_task_endpoints(isolated_env):
    """Permite tanto añadir comentarios directos como crear subtareas de iteración sobre una tarea realizada."""
    from app.main import app

    client = TestClient(app)
    tid = isolated_env["tid"]

    # 1. Comentario directo en bitácora de tarea realizada
    r_comment = client.post(
        f"/api/tasks/{tid}/comments",
        json={"text": "Probando comentario sobre tarea realizada", "author": "Guillermo"},
    )
    assert r_comment.status_code == 200
    assert r_comment.json()["success"] is True

    # 2. Iteración / pedir cambios sobre tarea realizada (subtarea hija con contexto real + comentario)
    r_iter = client.post(
        f"/api/tasks/{tid}/iterate",
        json={"comment": "Añadir soporte de idioma español en hello()", "launch": False},
    )
    assert r_iter.status_code == 200, r_iter.text
    iter_data = r_iter.json()
    assert iter_data["success"] is True
    assert iter_data["parent_task_id"] == tid

    conn = get_db_connection()
    sub = dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (iter_data["task_id"],)).fetchone())
    comments = [dict(r) for r in conn.execute("SELECT * FROM comments WHERE task_id = ? ORDER BY id", (tid,)).fetchall()]
    conn.close()

    assert sub["is_subtask"] == 1
    assert sub["parent_task_id"] == tid
    assert "Añadir soporte de idioma español en hello()" in sub["description"]
    assert isolated_env["commit"] in sub["description"]
    assert "service.py" in sub["description"]
    assert any("Probando comentario sobre tarea realizada" in c["text"] for c in comments)
    assert any(f"subtarea #{iter_data['task_id']}" in c["text"] for c in comments)


def test_telegram_post_task_comment_and_cancel_flow(isolated_env):
    """Flujo interactivo de Telegram: pulsar ✏️ Pedir cambios sobre tarea completada -> comentar -> cancelar/confirmar."""
    tid = isolated_env["tid"]
    chat = bot.AUTHORIZED_CHAT_ID

    # Pulsar botón inline ✏️ Pedir cambios
    bot.process_update({
        "update_id": 10,
        "callback_query": {
            "id": "cb1",
            "data": f"task_iter:{tid}",
            "from": {"id": chat},
            "message": {"chat": {"id": chat}},
        },
    })
    assert bot.get_session(chat)["state"] == "await_iter_comment"
    assert "Modo comentario" in isolated_env["sent"][-1][0]

    # Enviar comentario por texto
    bot.process_update({
        "update_id": 11,
        "message": {"chat": {"id": chat}, "from": {"id": chat}, "text": "Ajusta el margen superior"},
    })
    sess = bot.get_session(chat)
    assert sess["state"] == "await_iter_confirm"
    sub_id = sess["draft"]["subtask_id"]
    reply_text, markup = isolated_env["sent"][-1]
    assert f"Subtarea #{sub_id}" in reply_text
    callbacks = [b["callback_data"] for b in markup["inline_keyboard"][0]]
    assert callbacks == [f"iter_launch:{sub_id}", f"iter_queue:{sub_id}", f"iter_cancel:{sub_id}"]

    # Cancelar la iteración de prueba para dejar limpia la cola
    bot.process_update({
        "update_id": 12,
        "callback_query": {
            "id": "cb2",
            "data": f"iter_cancel:{sub_id}",
            "from": {"id": chat},
            "message": {"chat": {"id": chat}},
        },
    })
    assert bot.get_session(chat)["state"] == "idle"


def test_poll_once_auto_clears_stale_webhook_on_409(isolated_env, monkeypatch):
    """Si Telegram devuelve HTTP 409 Conflict por un webhook antiguo, poll_once lo limpia automáticamente."""
    calls = []

    def fake_tg_api(method, params=None, timeout=35):
        calls.append(method)
        if method == "getUpdates" and calls.count("getUpdates") == 1:
            raise urllib.error.HTTPError("https://api.telegram.org/getUpdates", 409, "Conflict", {}, None)
        if method == "getWebhookInfo":
            return {"ok": True, "result": {"url": "https://stale.ngrok-free.dev/webhook"}}
        if method == "deleteWebhook":
            return {"ok": True, "result": True}
        return {"ok": True, "result": []}

    monkeypatch.setattr(bot, "_tg_api", fake_tg_api)
    assert bot.poll_once(timeout=1) == 0
    assert "getWebhookInfo" in calls
    assert "deleteWebhook" in calls
    assert calls.count("getUpdates") == 2


def test_video_reporter_reloads_telegram_service_if_needed(isolated_env, monkeypatch, tmp_path):
    """send_task_video_safe adjunta siempre los botones de comentario/revisión al vídeo o mensaje."""
    vid = tmp_path / "demo.mp4"
    vid.write_bytes(b"mp4")
    monkeypatch.setattr(video_reporter, "generate_task_video", lambda *a, **k: str(vid))
    captured = {}
    monkeypatch.setattr(
        telegram_service,
        "send_telegram_video",
        lambda path, caption="", parse_mode="HTML", reply_markup=None: captured.update(markup=reply_markup) or {"success": True},
    )
    ok = video_reporter.send_task_video_safe({"id": isolated_env["tid"], "title": "Demo"}, "Tarea lista")
    assert ok is True
    assert captured["markup"] == ti.task_review_markup(isolated_env["tid"])


def test_ui_exposes_comment_and_iterate_buttons_on_completed_tasks():
    """Verifica que tanto Web PC (app.js) como PWA móvil (mobile.js) exponen los controles de comentarios/iteración."""
    from pathlib import Path

    base = Path(__file__).resolve().parent.parent
    app_js = (base / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
    mobile_js = (base / "app" / "static" / "js" / "mobile.js").read_text(encoding="utf-8")

    assert "iterateCompletedTask(" in app_js
    assert "/api/tasks/${taskId}/iterate" in app_js
    assert "toggleCommentsDrawer(" in app_js
    assert "data-iter-task-id" in mobile_js
    assert "/api/tasks/${tid}/iterate" in mobile_js
