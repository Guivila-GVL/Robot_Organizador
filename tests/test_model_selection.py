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
    assert simple["proposed_model"] in ("Gemini 4 Neon (Medium)", "Gemini 4 Hydrogen (Low)")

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

        # Si el modelo preferido ya fue intentado (p. ej. fallo 429), hace fallback al siguiente disponible
        fallback = _pick_next_available_model(["Gemini 4 Carbon (Medium)"], preferred_model="Gemini 4 Carbon (Medium)")
        assert fallback is not None
        assert fallback["name"] == "Claude Opus 5.5 (Medium)"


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
    assert created["proposed_model"] in ("Gemini 4 Neon (Medium)", "Gemini 4 Hydrogen (Low)")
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


def test_ui_has_launch_model_selector_controls():
    index_html = (PROJECT_ROOT / "app" / "templates" / "index.html").read_text(encoding="utf-8")
    app_js = (PROJECT_ROOT / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")

    assert 'id="launchTaskModel"' in index_html
    assert 'id="btnReevaluateModel"' in index_html
    assert 'id="launchModelReason"' in index_html

    assert "reevaluateLaunchModel" in app_js
    assert "/recommend-model" in app_js
    assert "selected_model" in app_js
