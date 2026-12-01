import os
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from unittest import mock

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.database import DB_PATH, get_db_connection, get_db_path, init_db
from app.services.execution_queue import (
    get_launched_queue,
    get_next_global_queue_tasks,
    is_synthetic_test_task,
    sync_execution_queue_file,
)
import app.services.queue_runner as qr


class TestQueueDeduplicationAndIsolation(unittest.TestCase):
    """
    Verifica que:
    1. ROBOT_ORGANIZADOR_DB_PATH aísla completamente SQLite respecto a la BD activa.
    2. Las tareas temporales sintéticas ('Tarea Temporal Test ...') nunca entran en la Cola Global.
    3. queue_runner bloquea ejecuciones duplicadas de una misma tarea y descarta tareas borradas o sintéticas en pre-flight.
    4. start_queue_runner impide levantar dos hilos _runner_loop concurrentes.
    """

    def setUp(self):
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._test_db = os.path.join(self._tmp_dir.name, "isolated.db")
        self._test_queue = os.path.join(self._tmp_dir.name, "COLA_ISOLATED.md")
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

    def tearDown(self):
        qr._active_task_ids.clear()
        self._env_patch.stop()
        self._tmp_dir.cleanup()

    def test_01_db_path_override_isolates_from_production_db(self):
        self.assertEqual(get_db_path(), self._test_db)
        self.assertNotEqual(get_db_path(), DB_PATH)

    def test_02_synthetic_test_tasks_excluded_from_global_queue(self):
        self.assertTrue(is_synthetic_test_task("Tarea Temporal Test Deduplicacion"))
        self.assertTrue(is_synthetic_test_task("  tarea temporal test no suppress "))
        self.assertFalse(is_synthetic_test_task("Implementar panel de métricas"))

        conn = get_db_connection()
        c = conn.cursor()
        c.execute(
            """
            INSERT INTO tasks (project_id, title, status, progress_pct, created_at)
            VALUES ('gestion_proyectos', 'Tarea Temporal Test Deduplicacion', 'in_progress', 10, datetime('now'))
            """
        )
        synth_id = c.lastrowid
        c.execute(
            """
            INSERT INTO tasks (project_id, title, status, progress_pct, created_at)
            VALUES ('gestion_proyectos', 'Tarea Real de Usuario', 'in_progress', 10, datetime('now'))
            """
        )
        real_id = c.lastrowid
        conn.commit()
        conn.close()

        with mock.patch("app.services.watchdog_service.get_watchdog_status", return_value={}):
            launched = get_launched_queue()
        queued_ids = [t["id"] for t in launched["tasks"]]
        self.assertIn(real_id, queued_ids)
        self.assertNotIn(synth_id, queued_ids)
        self.assertEqual(launched["count"], 1)

        next_q = get_next_global_queue_tasks()
        next_ids = [t["id"] for t in next_q["tasks"]]
        self.assertIn(real_id, next_ids)
        self.assertNotIn(synth_id, next_ids)

        qfile = sync_execution_queue_file()
        self.assertEqual(qfile, self._test_queue)
        with open(qfile, "r", encoding="utf-8") as f:
            qcontent = f.read()
        self.assertIn("Tarea Real de Usuario", qcontent)
        self.assertNotIn("Tarea Temporal Test Deduplicacion", qcontent)

    def test_03_runner_preflight_and_claim_deduplication(self):
        # Deleted task -> not runnable
        res_missing = qr._verify_task_runnable(999999)
        self.assertFalse(res_missing["runnable"])
        self.assertEqual(res_missing["reason"], "deleted")

        conn = get_db_connection()
        c = conn.cursor()
        c.execute(
            """
            INSERT INTO tasks (project_id, title, status, progress_pct, created_at)
            VALUES ('gestion_proyectos', 'Tarea Temporal Test Deduplicacion', 'in_progress', 10, datetime('now'))
            """
        )
        synth_id = c.lastrowid
        c.execute(
            """
            INSERT INTO tasks (project_id, title, status, progress_pct, created_at)
            VALUES ('gestion_proyectos', 'Tarea Ejecutable Real', 'in_progress', 10, datetime('now'))
            """
        )
        real_id = c.lastrowid
        conn.commit()
        conn.close()

        # Synthetic task -> rejected by preflight
        res_synth = qr._verify_task_runnable(synth_id)
        self.assertFalse(res_synth["runnable"])
        self.assertEqual(res_synth["reason"], "synthetic_test_task")

        # Real task -> runnable & claim deduplicates concurrent workers
        res_real = qr._verify_task_runnable(real_id)
        self.assertTrue(res_real["runnable"])
        self.assertTrue(qr._claim_task_execution(real_id))
        self.assertFalse(qr._claim_task_execution(real_id))
        qr._release_task_execution(real_id)
        self.assertTrue(qr._claim_task_execution(real_id))
        qr._release_task_execution(real_id)

    def test_04_start_queue_runner_prevents_duplicate_loop_threads(self):
        blocker = threading.Event()
        dummy_thread = threading.Thread(target=blocker.wait, daemon=True)
        dummy_thread.start()
        try:
            with mock.patch.object(qr.os.path, "exists", return_value=True), \
                 mock.patch.object(qr, "_loop_thread", dummy_thread), \
                 mock.patch.dict(qr.RUNNER_STATE, {"running": False}):
                res = qr.start_queue_runner()
                self.assertTrue(res["success"])
                self.assertTrue(res.get("already_running"))
        finally:
            blocker.set()
            dummy_thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
