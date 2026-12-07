"""
Tests unitarios e integración para la selección inteligente de motor IA por tarea
y su modificación previa al lanzamiento (Tarea #308).
"""
import os
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.database import init_db
from app.services.model_selector import recommend_model_for_task
from app.services.queue_runner import _pick_next_available_model

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _setup_isolated_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_model_sel.db"
    queue_file = tmp_path / "COLA_TEST.md"
    monkeypatch.setenv("ROBOT_ORGANIZADOR_DB_PATH", str(db_file))
    monkeypatch.setenv("ROBOT_ORGANIZADOR_QUEUE_FILE", str(queue_file))
    init_db()
    return db_file, queue_file


def test_recommend_model_scales_with_complexity():
    simple = recommend_model_for_task(
        title="Actualizar texto en README.md y color CSS de badge",
        description="Corregir errata en la documentación markdown y ajustar margen CSS del badge.",
        validation="Revisar visualmente el badge y el README.md.",
        priority="baja",
        milestone_type="manual",
    )
    assert simple["complexity_level"] in ("minima", "baja")
    assert simple["proposed_model"] in ("Gemini 4 Neon (Low)", "Gemini 4 Carbon (Low)", "Gemini 4 Hydrogen (Low)")

    medium = recommend_model_for_task(
        title="Añadir endpoint de exportación CSV y modal en UI",
        description="Crear un endpoint FastAPI para exportar el listado y conectarlo con un botón en el modal.",
        validation="Probar endpoint y descarga CSV.",
        priority="media",
        milestone_type="api",
    )
    assert medium["complexity_level"] in ("media", "media_alta", "alta")
    assert medium["proposed_model"] != "Claude Opus 5.5 (Medium)"

    complex_task = recommend_model_for_task(
        title="Refactorizar arquitectura de concurrencia y migración SQLite en Cola Global",
        description=(
            "Rediseñar la arquitectura de threading, deadlock prevention y migración de esquema SQLite "
            "para el orquestador watchdog, integración MCP y seguridad OAuth en múltiples servicios."
        ),
        validation="Ejecutar suite pytest completa de concurrencia y migraciones.",
        priority="urgente",
        milestone_type="test",
    )
    assert complex_task["complexity_level"] in ("alta", "maxima")
    assert complex_task["proposed_model"] in ("Claude Opus 5.5 (Medium)", "Claude Sonnet 5.5 (Medium)")


def test_recommend_model_prefer_available_fallback():
    mock_wd = {
        "models": [
            {"name": "Claude Opus 5.5 (Medium)", "is_exhausted": True, "quota_remaining_pct": 0},
            {"name": "Claude Sonnet 5.5 (Medium)", "is_exhausted": False, "quota_remaining_pct": 85},
            {"name": "Gemini 4 Carbon (Medium)", "is_exhausted": False, "quota_remaining_pct": 100},
        ]
    }
    with patch("app.services.model_selector.get_watchdog_status", return_value=mock_wd):
        rec = recommend_model_for_task(
            title="Refactorizar arquitectura de concurrencia, seguridad OAuth y migración SQLite",
            description="Rediseñar threading, deadlock, watchdog, cola global y esquema SQLite.",
            priority="urgente",
            prefer_available=True,
        )
        assert rec["ideal_model"] == "Claude Opus 5.5 (Medium)"
        assert rec["proposed_model"] == "Claude Sonnet 5.5 (Medium)"


def test_pick_next_available_model_respects_preferred_model():
    mock_wd = {
        "models": [
            {"name": "Claude Opus 5.5 (Medium)", "cli_id": "claude-opus-5-5-medium", "is_exhausted": False, "quota_remaining_pct": 100},
            {"name": "Gemini 4 Carbon (Medium)", "cli_id": "gemini-4-carbon-medium", "is_exhausted": False, "quota_remaining_pct": 90},
            {"name": "Gemini 4 Neon (Medium)", "cli_id": "gemini-4-neon-medium", "is_exhausted": False, "quota_remaining_pct": 100},
        ]
    }
    with patch("app.services.queue_runner.get_watchdog_status", return_value=mock_wd):
        # Aunque Opus sea el #1 de la secuencia, debe respetar Gemini 4 Carbon si fue seleccionado
        picked = _pick_next_available_model([], preferred_model="Gemini 4 Carbon (Medium)")
        assert picked is not None
        assert picked["name"] == "Gemini 4 Carbon (Medium)"

        # Si el modelo preferido ya fue intentado (p. ej. fallo 429), hace fallback al siguiente disponible (Gemini antes que Claude)
        fallback = _pick_next_available_model(["Gemini 4 Carbon (Medium)"], preferred_model="Gemini 4 Carbon (Medium)")
        assert fallback is not None
        assert fallback["name"] == "Gemini 4 Neon (Medium)"


def test_api_create_recommend_and_override_on_launch(tmp_path, monkeypatch):
    _setup_isolated_env(tmp_path, monkeypatch)
    from app.main import app

    client = TestClient(app)
    proj_id = "test_proj_model_sel"
    from app.database import get_db_connection
    conn = get_db_connection()
    conn.execute(
        "INSERT OR REPLACE INTO projects (id, name, folder_name, folder_path, created_at, updated_at) VALUES (?, ?, ?, ?, datetime('now'), datetime('now'))",
        (proj_id, "Proyecto Test Model", "Proyecto_Test_Model", str(tmp_path)),
    )
    conn.commit()
    conn.close()

    # 1. Crear tarea ligera -> debe proponer modelo ligero
    res_create = client.post("/api/tasks", json={
        "project_id": proj_id,
        "title": "Ajustar texto en README.md",
        "description": "Corregir typo en markdown",
        "validation": "Revisar README.md",
        "priority": "baja",
    })
    assert res_create.status_code == 200
    created = res_create.json()
    task_id = created["task_id"]
    assert created["proposed_model"] in ("Gemini 4 Neon (Low)", "Gemini 4 Carbon (Low)", "Gemini 4 Hydrogen (Low)")
    assert created["selected_model"] == created["proposed_model"]

    # 2. Consultar recomendación para la tarea
    res_rec = client.get(f"/api/tasks/{task_id}/recommend-model")
    assert res_rec.status_code == 200
    rec_data = res_rec.json()
    assert rec_data["proposed_model"] == created["proposed_model"]
    assert isinstance(rec_data["available_models"], list)

    # 3. Re-evaluar con un prompt más complejo
    res_reeval = client.post("/api/tasks/recommend-model", json={
        "title": "Refactorizar arquitectura SQLite y concurrencia threading",
        "description": "Migración compleja de base de datos, seguridad y cola global.",
        "priority": "urgente",
    })
    assert res_reeval.status_code == 200
    assert res_reeval.json()["proposed_model"] in ("Claude Opus 5.5 (Medium)", "Claude Sonnet 5.5 (Medium)")

    # 4. Modificar el modelo antes de lanzar y lanzar la tarea
    res_launch = client.post(f"/api/tasks/{task_id}/launch", json={
        "title": "Ajustar texto en README.md",
        "description": "Corregir typo en markdown",
        "validation": "Revisar README.md",
        "priority": "media",
        "milestone_type": "manual",
        "selected_model": "Gemini 4 Hydrogen (Medium)",
    })
    assert res_launch.status_code == 200
    launched = res_launch.json()
    assert launched["success"] is True
    assert launched["selected_model"] == "Gemini 4 Hydrogen (Medium)"

    # 5. Verificar persistencia en GET /api/tasks/{task_id}
    res_get = client.get(f"/api/tasks/{task_id}")
    assert res_get.status_code == 200
    task_row = res_get.json()
    assert task_row["selected_model"] == "Gemini 4 Hydrogen (Medium)"
    assert task_row["proposed_model"] == created["proposed_model"]


def test_smart_create_decompose_and_inline_model_modification(tmp_path, monkeypatch):
    _setup_isolated_env(tmp_path, monkeypatch)
    from app.main import app
    from app.database import get_db_connection
    from app.services.model_selector import backfill_missing_task_models

    client = TestClient(app)
    conn = get_db_connection()
    for pid, pname in (("videos", "Proyecto Videos"), ("reactor", "Proyecto Reactor")):
        conn.execute(
            "INSERT OR REPLACE INTO projects (id, name, folder_name, folder_path, created_at, updated_at) VALUES (?, ?, ?, ?, datetime('now'), datetime('now'))",
            (pid, pname, f"2026_{pid}", str(tmp_path)),
        )
    # Insertar una tarea antigua sin motor para comprobar el backfill retroactivo
    conn.execute(
        "INSERT INTO tasks (project_id, title, description, priority, status, created_at) VALUES (?, ?, ?, 'baja', 'pending', datetime('now'))",
        ("videos", "Corregir errata en README.md", "Ajustar texto markdown"),
    )
    legacy_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.commit()
    conn.close()

    updated_count = backfill_missing_task_models()
    assert updated_count >= 1
    legacy_task = client.get(f"/api/tasks/{legacy_id}").json()
    assert legacy_task["proposed_model"] in ("Gemini 4 Neon (Low)", "Gemini 4 Carbon (Low)", "Gemini 4 Hydrogen (Low)")
    assert legacy_task["selected_model"] == legacy_task["proposed_model"]

    # 1. Smart-create en otro proyecto (Videos) -> no desaprovecha Opus/Sonnet en tarea ligera
    res_smart = client.post("/api/tasks/smart-create", json={
        "project_id": "videos",
        "prompt": "Cambiar color CSS del icono en README.md y etiqueta visual",
    })
    assert res_smart.status_code == 200
    smart_data = res_smart.json()
    smart_id = smart_data["task_id"]
    assert smart_data["proposed_model"] not in ("Claude Opus 5.5 (Medium)", "Claude Sonnet 5.5 (Medium)")
    assert "Motor IA Propuesto" in smart_data["structured"]["proposal"]["markdown"]

    # 2. Modificar directamente el motor al ver la tarea (PATCH /api/tasks/{id}/model)
    res_mod = client.patch(f"/api/tasks/{smart_id}/model", json={
        "selected_model": "Gemini 4 Carbon (Medium)",
        "author": "Guillermo",
    })
    assert res_mod.status_code == 200
    mod_data = res_mod.json()
    assert mod_data["selected_model"] == "Gemini 4 Carbon (Medium)"
    assert mod_data["proposed_model"] == smart_data["proposed_model"]
    assert mod_data["is_overridden"] is True

    # 3. Restaurar al mejor motor propuesto por IA (reevaluate=True)
    res_auto = client.patch(f"/api/tasks/{smart_id}/model", json={
        "selected_model": "auto",
        "reevaluate": True,
    })
    assert res_auto.status_code == 200
    auto_data = res_auto.json()
    assert auto_data["selected_model"] == auto_data["proposed_model"]
    assert auto_data["is_overridden"] is False

    # 4. Desglose en subtareas asigna motor específico a cada subtarea según su complejidad
    res_dec = client.post("/api/tasks/decompose", json={
        "project_id": "reactor",
        "subtasks": [
            {
                "title": "Actualizar texto en README.md",
                "description": "Corregir errata simple en documentación markdown",
                "priority": "baja",
            },
            {
                "title": "Refactorizar arquitectura de simulación neutrónica y migración SQLite",
                "description": "Algoritmo crítico de concurrencia, esquema SQL y termohidráulica del reactor FBR.",
                "priority": "urgente",
            },
        ],
    })
    assert res_dec.status_code == 200
    dec_data = res_dec.json()
    assert len(dec_data["proposed_models"]) == 2
    light_m, deep_m = dec_data["proposed_models"]
    assert light_m != "Claude Opus 5.5 (Medium)"
    assert deep_m in ("Claude Opus 5.5 (Medium)", "Claude Sonnet 5.5 (Medium)")


def test_ui_has_launch_model_selector_controls():
    index_html = (PROJECT_ROOT / "app" / "templates" / "index.html").read_text(encoding="utf-8")
    mobile_html = (PROJECT_ROOT / "app" / "templates" / "mobile.html").read_text(encoding="utf-8")
    app_js = (PROJECT_ROOT / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
    mobile_js = (PROJECT_ROOT / "app" / "static" / "js" / "mobile.js").read_text(encoding="utf-8")

    assert 'id="launchTaskModel"' in index_html
    assert 'id="btnReevaluateModel"' in index_html
    assert 'id="launchModelReason"' in index_html
    assert 'id="formTaskModel"' in index_html
    assert 'id="btnFormRecommendModel"' in index_html
    assert 'id="quickMotorPreviewBar"' in index_html
    assert 'id="quickTaskModelSelect"' in index_html
    assert 'id="btnSmartCreateAndLaunch"' in index_html

    assert 'id="m-create-model-select"' in mobile_html
    assert 'id="m-create-model-reason"' in mobile_html

    assert "reevaluateLaunchModel" in app_js
    assert "reevaluateFormTaskModel" in app_js
    assert "scheduleQuickMotorPreview" in app_js
    assert "changeTaskModelInline" in app_js
    assert "task-inline-model-select" in app_js
    assert "gq-model-select" in app_js
    assert "history-motor-badge" in app_js
    assert "/recommend-model" in app_js
    assert "selected_model" in app_js
    assert "m-model-select-inline" in mobile_js
    assert "refreshMobileCreateModelPreview" in mobile_js


def test_routine_tasks_preserve_top_motors_across_all_projects(tmp_path, monkeypatch):
    _setup_isolated_env(tmp_path, monkeypatch)
    from app.main import app
    from app.services.project_scanner import scan_and_seed_projects, DEFAULT_PROJECTS
    from app.services.final_summary import build_final_summary_markdown
    from app.services.telegram_service import format_queue_for_telegram

    # 1. Al sembrar todos los proyectos (incluidos Remoto y Automatización), ninguna tarea queda sin motor propuesto
    scan_and_seed_projects()
    assert len(DEFAULT_PROJECTS) >= 9

    client = TestClient(app)
    overview_res = client.get("/api/models/tasks-overview?recalibrate_pending=true")
    assert overview_res.status_code == 200
    ov = overview_res.json()
    assert ov["success"] is True
    assert ov["total_tasks"] > 0
    assert "" not in ov["by_proposed_model"]
    assert "" not in ov["by_selected_model"]
    # El grueso de tareas del ecosistema no malgasta Claude Opus 5.5
    opus_count = ov["by_selected_model"].get("Claude Opus 5.5 (Medium)", 0)
    assert opus_count < ov["total_tasks"] // 2

    # 2. Tarea de limpieza documental mencionando n8n/OneNote/GitHub NO desaprovecha Opus ni Sonnet
    cleanup_rec = recommend_model_for_task(
        title="Limpieza final de carpeta 03_Automatizacion_n8n y actualización documental",
        description="Eliminar carpeta antigua tras verificar flujos y actualizar README y OneNote.",
        priority="media",
        project_id="automatizacion",
    )
    assert cleanup_rec["proposed_model"] not in ("Claude Opus 5.5 (Medium)", "Claude Sonnet 5.5 (Medium)")

    # 3. Ingesta / lanzamiento directo con /api/tasks/intake respetando override o propuesta y auto_launch
    intake_res = client.post("/api/tasks/intake", json={
        "project_id": "automatizacion",
        "prompt": "Actualizar comentario descriptivo en README.md de automatización",
        "auto_launch": True,
    })
    assert intake_res.status_code == 200
    intake_data = intake_res.json()
    assert intake_data["launched"] is True
    assert intake_data["proposed_model"] not in ("Claude Opus 5.5 (Medium)", "Claude Sonnet 5.5 (Medium)")
    t_id = intake_data["task_id"]

    # 4. Modificar motor de tarea en progreso al verla en el gestor o la cola
    mod_res = client.patch(f"/api/tasks/{t_id}/model", json={
        "selected_model": "Gemini 4 Carbon (Medium)",
        "author": "Guillermo",
    })
    assert mod_res.status_code == 200
    assert mod_res.json()["selected_model"] == "Gemini 4 Carbon (Medium)"
    assert mod_res.json()["is_overridden"] is True

    # 5. Seguimiento en Resumen Final y en formato de Cola Telegram
    task_full = client.get(f"/api/tasks/{t_id}").json()
    md_summary = build_final_summary_markdown(
        task={**task_full, "project_folder": str(tmp_path)},
        comments=[],
        changes={"has_git": False, "files": [], "pending_files": []},
        result_text="README actualizado correctamente.",
    )
    assert "### 🤖 Motor IA (Propuesta y Selección)" in md_summary
    assert "Gemini 4 Carbon (Medium)" in md_summary

    tg_queue_html = format_queue_for_telegram({
        "tasks": [{
            "id": t_id,
            "project_name": "Proyecto Automatización",
            "title": task_full["title"],
            "priority": "media",
            "selected_model": "Gemini 4 Carbon (Medium)",
        }],
        "total_in_queue": 1,
        "total_pending": 0,
    })
    assert "Gemini 4 Carbon (Medium)" in tg_queue_html
