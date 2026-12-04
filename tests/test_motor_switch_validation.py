import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from unittest import mock

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.database import get_db_connection, init_db
from app.services.execution_queue import (
    MOTOR_SWITCH_VALIDATION_MARKER,
    MOTOR_SWITCH_VALIDATION_PREFIX,
    enqueue_motor_switch_validation_task,
    get_launched_queue,
    is_motor_switch_validation_task,
)
import app.services.queue_runner as qr


class TestMotorSwitchValidation(unittest.TestCase):
    def setUp(self):
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._test_db = os.path.join(self._tmp_dir.name, "isolated_motor_switch.db")
        self._test_queue = os.path.join(self._tmp_dir.name, "COLA_MOTOR_SWITCH.md")
        self._env_patch = mock.patch.dict(
            os.environ,
            {
                "ROBOT_ORGANIZADOR_DB_PATH": self._test_db,
                "ROBOT_ORGANIZADOR_QUEUE_FILE": self._test_queue,
            },
        )
        self._env_patch.start()
        init_db()

        now = datetime.now().isoformat()
        conn = get_db_connection()
        conn.execute(
            """
            INSERT OR REPLACE INTO projects (
                id, name, folder_name, folder_path, created_at, updated_at
            ) VALUES (
                'gestion_proyectos', 'Proyecto Robot Gestion',
                '2026_Proyecto_RobotOrganizador', ?, ?, ?
            )
            """,
            (BASE_DIR, now, now),
        )
        conn.commit()
        conn.close()

        qr.RUNNER_STATE["stop_requested"] = False
        qr.RUNNER_STATE["running"] = False

    def tearDown(self):
        qr._active_task_ids.clear()
        qr.RUNNER_STATE["stop_requested"] = False
        qr.RUNNER_STATE["running"] = False
        self._env_patch.stop()
        self._tmp_dir.cleanup()

    def _insert_task(self, title: str, status: str = "in_progress", queue_order: int = 1, selected_model: str = "Claude Opus 5.5 (Medium)") -> int:
        now = datetime.now().isoformat()
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO tasks (
                project_id, title, description, validation, milestone_description,
                priority, status, queue_order, progress_pct, selected_model, proposed_model,
                launched_at, created_at
            ) VALUES (?, ?, ?, ?, ?, 'alta', ?, ?, 10, ?, ?, ?, ?)
            """,
            (
                "gestion_proyectos",
                title,
                f"Descripción de {title}",
                f"Validación de {title}",
                f"Validación de {title}",
                status,
                queue_order,
                selected_model,
                selected_model,
                now,
                now,
            ),
        )
        tid = cur.lastrowid
        conn.commit()
        conn.close()
        return tid

    def test_01_prompt_includes_switch_context_only_when_switched(self):
        task = {
            "id": 99,
            "project_name": "Proyecto Robot Gestion",
            "folder_path": BASE_DIR,
            "title": "Implementar feature X",
            "description": "Detalle completo",
            "validation": "Pruebas unitarias",
        }
        plain_prompt = qr._build_headless_prompt(task)
        self.assertNotIn("RELEVO DE MOTOR EN CURSO", plain_prompt)

        switched_prompt = qr._build_headless_prompt(
            task,
            switched_from_models=[{"model": "Claude Opus 5.5 (Medium)", "reason": "cuota agotada (429)"}],
        )
        self.assertIn("RELEVO DE MOTOR EN CURSO", switched_prompt)
        self.assertIn("Claude Opus 5.5 (Medium)", switched_prompt)
        self.assertIn("cuota agotada (429)", switched_prompt)

    def test_02_enqueue_validation_task_places_at_front_with_last_motor(self):
        orig_id = self._insert_task("Tarea Original", queue_order=1, selected_model="Claude Opus 5.5 (Medium)")
        other_id = self._insert_task("Otra Tarea en Cola", queue_order=2, selected_model="Gemini 4 Neon (Medium)")

        q_before = get_launched_queue()["tasks"]
        orig_task = next(t for t in q_before if t["id"] == orig_id)

        res = enqueue_motor_switch_validation_task(
            original_task=orig_task,
            switched_from_models=[{"model": "Claude Opus 5.5 (Medium)", "reason": "cuota agotada (429)"}],
            last_model_name="Gemini 4 Hydrogen (Medium)",
        )
        self.assertTrue(res["success"])
        val_id = res["validation_task_id"]

        q_after = get_launched_queue()["tasks"]
        self.assertEqual(q_after[0]["id"], val_id)
        self.assertTrue(q_after[0]["title"].startswith(MOTOR_SWITCH_VALIDATION_PREFIX))
        self.assertEqual(q_after[0]["selected_model"], "Gemini 4 Hydrogen (Medium)")
        self.assertIn(MOTOR_SWITCH_VALIDATION_MARKER, q_after[0]["description"])
        self.assertTrue(is_motor_switch_validation_task(q_after[0]))

        # La otra tarea en cola debe haber quedado después de la validación
        ids_order = [t["id"] for t in q_after]
        self.assertLess(ids_order.index(val_id), ids_order.index(other_id))

    def test_03_runner_loop_creates_and_executes_validation_task_after_quota_switch(self):
        orig_id = self._insert_task("Tarea con Salto de Cuota", queue_order=1, selected_model="Claude Opus 5.5 (Medium)")

        model_a = {"name": "Claude Opus 5.5 (Medium)", "cli_id": "claude-opus-5-5-medium", "quota_remaining_pct": 100, "is_exhausted": False}
        model_b = {"name": "Gemini 4 Hydrogen (Medium)", "cli_id": "gemini-4-hydrogen-medium", "quota_remaining_pct": 90, "is_exhausted": False}

        calls = []

        def fake_pick(tried_models, preferred_model=None):
            if preferred_model == model_b["name"] and model_b["name"] not in tried_models:
                return model_b
            if model_a["name"] not in tried_models and preferred_model == model_a["name"]:
                return model_a
            if model_b["name"] not in tried_models:
                return model_b
            return None

        def fake_run(task, model_info, switched_from_models=None):
            calls.append({
                "task_id": task["id"],
                "title": task["title"],
                "model": model_info["name"],
                "switched_from": list(switched_from_models or []),
            })
            # 1a llamada: Tarea original con Model A -> 429 cuota agotada
            if task["id"] == orig_id and model_info["name"] == model_a["name"]:
                return {"returncode": 1, "quota_error": True, "invalid_model": False, "output": "429 quota exceeded"}
            # 2a llamada: Tarea original con Model B -> éxito
            # 3a llamada: Tarea de validación con Model B -> éxito
            return {"returncode": 0, "quota_error": False, "invalid_model": False, "output": "Completado OK"}

        def fake_complete(task_id, comment="", force_status=None):
            conn = get_db_connection()
            conn.execute("UPDATE tasks SET status = 'completed', queue_order = 0 WHERE id = ?", (task_id,))
            conn.commit()
            conn.close()
            return {"success": True}

        with (
            mock.patch.object(qr, "_pick_next_available_model", side_effect=fake_pick),
            mock.patch.object(qr, "_run_single_task_with_model", side_effect=fake_run),
            mock.patch.object(qr, "mark_model_exhausted_from_output", return_value=datetime.now(timezone.utc) + timedelta(hours=1)),
            mock.patch.object(qr, "reprioritize_models_by_power"),
            mock.patch.object(qr, "check_and_complete_task", side_effect=fake_complete),
            mock.patch.object(qr, "send_telegram_message"),
            mock.patch.object(qr, "_attach_agent_output_to_summary"),
            mock.patch.object(qr.time, "sleep"),
        ):
            qr._runner_loop()

        # Deben haberse producido exactamente 3 ejecuciones:
        # 1. orig_id con Model A (429)
        # 2. orig_id con Model B (OK, con switched_from=[Model A]) -> crea tarea validación
        # 3. val_id con Model B (OK, sin bucle infinito)
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[0]["task_id"], orig_id)
        self.assertEqual(calls[0]["model"], model_a["name"])
        self.assertEqual(calls[1]["task_id"], orig_id)
        self.assertEqual(calls[1]["model"], model_b["name"])
        self.assertEqual(len(calls[1]["switched_from"]), 1)
        self.assertEqual(calls[1]["switched_from"][0]["model"], model_a["name"])

        self.assertNotEqual(calls[2]["task_id"], orig_id)
        self.assertTrue(calls[2]["title"].startswith(MOTOR_SWITCH_VALIDATION_PREFIX))
        self.assertEqual(calls[2]["model"], model_b["name"])


if __name__ == "__main__":
    unittest.main()
