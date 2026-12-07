import os
from datetime import datetime
from fastapi.testclient import TestClient

from app.database import init_db, get_db_connection
from app.main import app
from app.services.project_scanner import smart_breakdown_task, analyze_task_decomposition
from app.services.ai_proposal import build_task_proposal

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _setup_isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_task429_mobile_single_button.db"
    queue_file = tmp_path / "COLA_TEST_429.md"
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(db_file))
    monkeypatch.setenv("ROBOT_ORGANIZADOR_QUEUE_FILE", str(queue_file))
    init_db()
    conn = get_db_connection()
    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT OR IGNORE INTO projects (id, name, folder_name, folder_path, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            "gestion_proyectos",
            "Proyecto Gestión",
            "2026_Proyecto_RobotOrganizador",
            BASE_DIR,
            now,
            now,
        ),
    )
    conn.commit()
    conn.close()
    return db_file


def test_mobile_ui_has_single_create_button_and_no_multistep_decomposition():
    client = TestClient(app)
    resp = client.get("/mobile")
    assert resp.status_code == 200
    html = resp.text

    # Un único botón de creación + botón de dictado + toggle de puesta en ejecución activo por defecto
    assert 'id="btn-smart-create"' in html
    assert "Crear Tarea" in html
    assert 'id="btn-m-voice-task"' in html
    assert 'id="m-toggle-autolaunch" checked' in html

    # Eliminados el segundo botón "Analizar con IA" y el desglose multi-paso en subtareas
    for removed_id in (
        'id="btn-analyze-proposal"',
        'id="m-proposal-preview"',
        'id="m-toggle-decompose"',
        'id="m-decompose-preview"',
        'id="btn-confirm-decompose"',
        'id="btn-create-single"',
    ):
        assert removed_id not in html, f"{removed_id} debe haberse eliminado de /mobile"


def test_mobile_js_and_desktop_js_enforce_single_step_and_runner_launch():
    mobile_js_path = os.path.join(BASE_DIR, "app", "static", "js", "mobile.js")
    with open(mobile_js_path, "r", encoding="utf-8") as f:
        mobile_js = f.read()

    for removed_ep in (
        "/api/tasks/analyze-decomposition",
        "/api/tasks/decompose",
        "/api/tasks/analyze-proposal",
    ):
        assert removed_ep not in mobile_js, f"{removed_ep} no debe invocarse desde mobile.js"

    for required_hook in (
        "toggleMobileTaskVoice",
        "AbortController",
        "isCreatingMobileTask",
        "ensureMobileRunnerStarted",
        "launchTaskToExecution",
        "data-run-task-id",
        "data-pause-task-id",
        "res.success === false",
        "start_runner: Boolean(autoLaunch)",
    ):
        assert required_hook in mobile_js, f"Falta {required_hook} en mobile.js"

    app_js_path = os.path.join(BASE_DIR, "app", "static", "js", "app.js")
    with open(app_js_path, "r", encoding="utf-8") as f:
        app_js = f.read()
    assert "btnModalDecomp.style.display = 'none'" in app_js
    assert "start_runner: true" in app_js

    sw_path = os.path.join(BASE_DIR, "app", "static", "sw-mobile.js")
    with open(sw_path, "r", encoding="utf-8") as f:
        sw_js = f.read()
    assert "jarvis-mobile-v5" in sw_js


def test_long_dictated_prompt_stays_single_step_without_fake_subtasks():
    dictated = (
        "La tarea consiste en mejorar el botón por lo menos en el tema de la aplicación móvil "
        "que cuando dicte una tarea los dos botones de analizar con IA y crear con IA no funcionan "
        "correctamente hay que revisarlos y dejar uno solo que sea crear la tarea siempre será con IA "
        "y en general que proponga siempre en crear en un solo paso y que lo pueda lanzar para ejecución"
    )
    assert len(dictated) > 250

    decomp = analyze_task_decomposition(dictated)
    assert decomp["is_complex"] is False
    assert decomp["should_decompose"] is False
    assert len(decomp["subtasks"]) == 1

    breakdown = smart_breakdown_task(dictated, project_id="gestion_proyectos", with_proposal=False)
    assert breakdown["single_step"] is True
    assert breakdown["should_decompose"] is False
    assert breakdown["is_complex"] is False
    assert breakdown["subtasks"] == []

    proposal = build_task_proposal(dictated, project_folder=BASE_DIR)
    assert "app/templates/mobile.html" in proposal["files"]
    assert "app/static/js/mobile.js" in proposal["files"]
    step_titles = [s["title"] if isinstance(s, dict) else str(s) for s in proposal["steps"]]
    assert not any("Planificación y arquitectura para" in t for t in step_titles)


def test_smart_create_and_launch_endpoints_start_runner_in_one_step(tmp_path, monkeypatch):
    _setup_isolated_db(tmp_path, monkeypatch)
    import app.main as main_mod
    import app.services.onenote_service as on_mod

    monkeypatch.setattr(on_mod, "trigger_project_onenote_sync_async", lambda *a, **kw: None)
    runner_calls = []

    def fake_start_runner():
        runner_calls.append("started")
        return {"success": True, "started": True, "status": {"running": True, "current_task_id": 1}}

    monkeypatch.setattr(main_mod, "start_queue_runner", fake_start_runner)

    client = TestClient(app)

    # 1. Crear tarea dictada y ponerla en ejecución en un solo paso
    res_create = client.post(
        "/api/tasks/smart-create",
        json={
            "project_id": "gestion_proyectos",
            "prompt": "Tarea temporal test dictada desde móvil para crear y ejecutar en un único paso",
            "auto_launch": True,
            "start_runner": True,
        },
    )
    assert res_create.status_code == 200
    data = res_create.json()
    assert data["success"] is True
    assert data["single_step"] is True
    assert data["launched"] is True
    assert data["runner_started"] is True
    assert len(runner_calls) == 1

    conn = get_db_connection()
    row = conn.execute("SELECT status, is_subtask, parent_task_id FROM tasks WHERE id = ?", (data["task_id"],)).fetchone()
    conn.close()
    assert row["status"] == "in_progress"
    assert row["is_subtask"] == 0
    assert row["parent_task_id"] is None

    # 2. Crear en Pendientes y luego pulsar el botón de Poner en Ejecución (/launch con start_runner=True)
    res_pending = client.post(
        "/api/tasks/smart-create",
        json={
            "project_id": "gestion_proyectos",
            "prompt": "Tarea temporal test guardada en pendientes para lanzar después",
            "auto_launch": False,
        },
    )
    assert res_pending.status_code == 200
    pending_id = res_pending.json()["task_id"]

    res_launch = client.post(
        f"/api/tasks/{pending_id}/launch",
        json={"start_runner": True},
    )
    assert res_launch.status_code == 200
    l_data = res_launch.json()
    assert l_data["success"] is True
    assert l_data["status"] == "in_progress"
    assert l_data["runner_started"] is True
    assert len(runner_calls) == 2


def test_start_queue_runner_clears_stop_requested_when_already_running(monkeypatch):
    import app.services.queue_runner as qr

    orig_running = qr.RUNNER_STATE["running"]
    orig_stop = qr.RUNNER_STATE["stop_requested"]
    monkeypatch.setattr(qr, "_set_queue_paused_by_quota", lambda val: None)
    try:
        qr.RUNNER_STATE["running"] = True
        qr.RUNNER_STATE["stop_requested"] = True
        res = qr.start_queue_runner()
        assert res["success"] is True
        assert res["already_running"] is True
        assert qr.RUNNER_STATE["stop_requested"] is False
    finally:
        qr.RUNNER_STATE["running"] = orig_running
        qr.RUNNER_STATE["stop_requested"] = orig_stop
