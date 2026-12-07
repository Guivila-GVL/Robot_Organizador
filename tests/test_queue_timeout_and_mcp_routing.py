import os
import sys
import tempfile
from unittest import mock

import app.database as db_mod
import app.services.queue_runner as qr
from app.services.model_selector import recommend_model_for_task, requires_mcp_tools


def _init_temp_db(tmp_path):
    db_file = os.path.join(str(tmp_path), "test_timeout_mcp.db")
    db_mod.DB_PATH = db_file
    db_mod.init_db()
    conn = db_mod.get_db_connection()
    conn.execute(
        "INSERT OR REPLACE INTO projects (id, name, folder_name, folder_path, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, datetime('now'), datetime('now'))",
        ("proj_test", "Proyecto Test Timeout", "Proyecto_Test_Timeout", str(tmp_path)),
    )
    conn.commit()
    conn.close()
    return db_file


def test_get_engine_timeouts_defaults_and_settings():
    with mock.patch.object(qr, "get_setting", return_value=""):
        ext_t = qr.get_engine_timeouts({"name": "DeepSeek: Flash", "provider": "deepseek", "is_external": True})
        agy_t = qr.get_engine_timeouts({"name": "Gemini 4 Neon (Low)", "provider": "antigravity", "is_external": False})
        assert ext_t["max_execution_s"] == 600
        assert ext_t["inactivity_s"] == 360
        assert agy_t["max_execution_s"] == 1500
        assert agy_t["inactivity_s"] == 360

    fake_settings = {
        "queue_timeout_external_min": "8",
        "queue_timeout_agy_min": "20",
        "queue_timeout_inactivity_min": "4",
    }
    with mock.patch.object(qr, "get_setting", side_effect=lambda k, d="": fake_settings.get(k, d)):
        ext_t = qr.get_engine_timeouts({"name": "DeepSeek: Flash", "provider": "deepseek", "is_external": True})
        agy_t = qr.get_engine_timeouts({"name": "Gemini 4 Neon (Low)", "provider": "antigravity", "is_external": False})
        assert ext_t["max_execution_s"] == 480
        assert agy_t["max_execution_s"] == 1200
        assert ext_t["inactivity_s"] == 240


def test_run_single_task_execution_timeout_terminates_process(tmp_path):
    _init_temp_db(tmp_path)
    conn = db_mod.get_db_connection()
    cur = conn.execute(
        "INSERT INTO tasks (project_id, title, description, status, queue_order, created_at) "
        "VALUES ('proj_test', 'Tarea lenta', 'Simular bloqueo', 'in_progress', 1, datetime('now'))"
    )
    task_id = cur.lastrowid
    conn.commit()
    conn.close()

    task = {
        "id": task_id,
        "project_id": "proj_test",
        "project_name": "Proyecto Test Timeout",
        "folder_path": str(tmp_path),
        "title": "Tarea lenta",
        "description": "Simular bloqueo",
    }
    model_info = {"name": "DeepSeek: Flash", "cli_id": "deepseek-flash", "provider": "deepseek", "is_external": True}

    class _FakeAdapter:
        def build_command(self, prompt, m_info, folder, t):
            return [sys.executable, "-c", "import time; print('trabajando', flush=True); time.sleep(30)"]

        def build_env(self, m_info):
            return os.environ.copy()

    with (
        mock.patch.object(qr, "get_runner_adapter", return_value=_FakeAdapter()),
        mock.patch("app.services.telegram_service.notify_task_started"),
        mock.patch.object(qr, "update_task_progress"),
    ):
        qr.RUNNER_STATE["stop_requested"] = False
        res = qr._run_single_task_with_model(task, model_info, max_execution_s=1, inactivity_s=15)

    assert res["timeout_error"] is True
    assert res["timeout_reason"] == "execution_timeout"
    assert res["returncode"] == -1
    assert qr._active_process is None


def test_run_single_task_inactivity_timeout_terminates_process(tmp_path):
    _init_temp_db(tmp_path)
    conn = db_mod.get_db_connection()
    cur = conn.execute(
        "INSERT INTO tasks (project_id, title, description, status, queue_order, created_at) "
        "VALUES ('proj_test', 'Tarea silenciosa', 'Sin salida', 'in_progress', 1, datetime('now'))"
    )
    task_id = cur.lastrowid
    conn.commit()
    conn.close()

    task = {
        "id": task_id,
        "project_id": "proj_test",
        "project_name": "Proyecto Test Timeout",
        "folder_path": str(tmp_path),
        "title": "Tarea silenciosa",
        "description": "Sin salida",
    }
    model_info = {"name": "Gemini 4 Neon (Low)", "cli_id": "gemini-4-neon-low", "provider": "antigravity", "is_external": False}

    class _SilentAdapter:
        def build_command(self, prompt, m_info, folder, t):
            return [sys.executable, "-c", "import time; time.sleep(30)"]

        def build_env(self, m_info):
            return os.environ.copy()

    with (
        mock.patch.object(qr, "get_runner_adapter", return_value=_SilentAdapter()),
        mock.patch("app.services.telegram_service.notify_task_started"),
        mock.patch.object(qr, "update_task_progress"),
    ):
        qr.RUNNER_STATE["stop_requested"] = False
        res = qr._run_single_task_with_model(task, model_info, max_execution_s=30, inactivity_s=1)

    assert res["timeout_error"] is True
    assert res["timeout_reason"] == "inactivity_timeout"
    assert res["returncode"] == -1
    assert qr._active_process is None


def test_runner_loop_escalates_on_timeout_and_notifies_telegram(tmp_path):
    _init_temp_db(tmp_path)
    conn = db_mod.get_db_connection()
    cur = conn.execute(
        "INSERT INTO tasks (project_id, title, description, status, queue_order, selected_model, engine_mode, created_at) "
        "VALUES ('proj_test', 'Tarea escalado timeout', 'Debe escalar', 'in_progress', 1, 'Gemini 4 Neon (Low)', 'auto', datetime('now'))"
    )
    task_id = cur.lastrowid
    conn.commit()
    conn.close()

    neon_model = {
        "name": "Gemini 4 Neon (Low)",
        "cli_id": "gemini-4-neon-low",
        "provider": "antigravity",
        "is_external": False,
        "is_exhausted": False,
        "quota_remaining_pct": 100,
        "level": "Low",
    }
    carbon_model = {
        "name": "Gemini 4 Carbon (Low)",
        "cli_id": "gemini-4-carbon-low",
        "provider": "antigravity",
        "is_external": False,
        "is_exhausted": False,
        "quota_remaining_pct": 100,
        "level": "Low",
    }
    wd_mock = {"models": [neon_model, carbon_model]}

    run_calls = []
    tg_messages = []

    def fake_run(task, model_info, switched_from_models=None):
        run_calls.append((model_info["name"], list(switched_from_models or [])))
        if model_info["name"] == "Gemini 4 Neon (Low)":
            return {
                "returncode": -1,
                "quota_error": False,
                "invalid_model": False,
                "timeout_error": True,
                "timeout_reason": "execution_timeout",
                "timeout_detail": "superó el tiempo máximo (10m 00s)",
                "elapsed_s": 600,
                "output": "",
            }
        return {
            "returncode": 0,
            "quota_error": False,
            "invalid_model": False,
            "timeout_error": False,
            "elapsed_s": 42,
            "output": "Completada tras escalado",
        }

    def fake_complete(task_id, comment="", force_status=None):
        c = db_mod.get_db_connection()
        c.execute("UPDATE tasks SET status = 'completed', queue_order = 0 WHERE id = ?", (task_id,))
        c.commit()
        c.close()
        return {"success": True}

    qr.RUNNER_STATE["stop_requested"] = False
    qr._loop_thread = None

    with (
        mock.patch("app.services.external_llm.get_available_external_models", return_value=[]),
        mock.patch.object(qr, "get_watchdog_status", return_value=wd_mock),
        mock.patch.object(qr, "_run_single_task_with_model", side_effect=fake_run),
        mock.patch.object(qr, "check_and_complete_task", side_effect=fake_complete),
        mock.patch.object(qr, "enqueue_motor_switch_validation_task", return_value={"success": False}),
        mock.patch.object(qr, "_attach_agent_output_to_summary"),
        mock.patch.object(qr, "send_telegram_message", side_effect=lambda msg, **kw: tg_messages.append(msg)),
        mock.patch.object(qr.time, "sleep"),
    ):
        qr._runner_loop()

    assert [c[0] for c in run_calls] == ["Gemini 4 Neon (Low)", "Gemini 4 Carbon (Low)"]
    assert len(run_calls[1][1]) == 1
    assert run_calls[1][1][0]["model"] == "Gemini 4 Neon (Low)"
    assert any(
        f"#{task_id}" in msg and "Gemini 4 Neon (Low)" in msg and "Gemini 4 Carbon (Low)" in msg
        for msg in tg_messages
    )


def test_model_selector_mcp_rule_skips_aider_and_uses_agy():
    fake_ext = [
        {"name": "OpenRouter: Qwen3 Coder (:free)", "cli_id": "qwen/qwen3-coder:free", "provider": "openrouter", "is_free": True, "is_external": True},
        {"name": "DeepSeek: Flash", "cli_id": "deepseek-flash", "provider": "deepseek", "is_free": False, "is_external": True},
    ]

    with mock.patch("app.services.model_selector.get_available_external_models", return_value=fake_ext):
        # 1. Tarea ligera SIN MCP en modo 'auto' tampoco va a motor externo -> agy.exe (Gemini 4 Neon Low)
        non_mcp = recommend_model_for_task(
            title="Corregir typo en README.md",
            description="Ajustar texto en documentación",
            priority="baja",
            engine_mode="auto",
        )
        assert non_mcp["requires_mcp"] is False
        assert non_mcp["is_external"] is False
        assert non_mcp["proposed_model"] == "Gemini 4 Neon (Low)"

        # 2. Tareas con OneNote / NotebookLM / MCP / n8n NUNCA van a aider/externos -> agy.exe (empezando por Gemini 4 Neon Low)
        for keyword in ("OneNote", "NotebookLM", "MCP", "n8n"):
            rec = recommend_model_for_task(
                title=f"Nota {keyword}",
                description=f"Leer {keyword}",
                priority="baja",
                engine_mode="auto",
            )
            assert rec["requires_mcp"] is True
            assert rec["is_external"] is False
            assert rec["provider"] == "antigravity"
            assert rec["proposed_model"] == "Gemini 4 Neon (Low)"

        # 3. Incluso en modo 'free', si requiere MCP, debe asignarse a agy.exe
        rec_free = recommend_model_for_task(
            title="Leer página de OneNote",
            description="Usar MCP de OneNote",
            priority="baja",
            engine_mode="free",
        )
        assert rec_free["requires_mcp"] is True
        assert rec_free["is_external"] is False
        assert rec_free["proposed_model"] == "Gemini 4 Neon (Low)"

    assert requires_mcp_tools(title="Subir fuentes a NotebookLM") is True
    assert requires_mcp_tools(title="Crear flujo n8n") is True
    assert requires_mcp_tools(title="Refactorizar CSS") is False


def test_pick_next_available_model_respects_allow_external_and_prefer_antigravity():
    ext_models = [
        {"name": "DeepSeek: Flash", "cli_id": "deepseek-flash", "provider": "deepseek", "is_external": True, "is_free": False},
    ]
    wd_mock = {
        "models": [
            {"name": "Gemini 4 Neon (Low)", "cli_id": "gemini-4-neon-low", "is_exhausted": False, "quota_remaining_pct": 100, "level": "Low"},
        ]
    }
    with (
        mock.patch("app.services.external_llm.get_available_external_models", return_value=ext_models),
        mock.patch.object(qr, "get_watchdog_status", return_value=wd_mock),
    ):
        picked_mcp = qr._pick_next_available_model([], allow_external=False)
        assert picked_mcp is not None
        assert picked_mcp["name"] == "Gemini 4 Neon (Low)"

        picked_escalate = qr._pick_next_available_model([], prefer_antigravity=True)
        assert picked_escalate is not None
        assert picked_escalate["name"] == "Gemini 4 Neon (Low)"
