import os
import tempfile
import unittest
from unittest.mock import patch

import app.database as db
import app.services.project_scanner as ps


class TestNoResurrectDeletedTasks(unittest.TestCase):
    def test_deleted_seed_tasks_do_not_reappear_on_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_db = os.path.join(tmp, "test_robot.db")
            with patch.object(db, "DB_PATH", tmp_db):
                db.init_db()
                # Primera siembra (crea proyectos y tareas iniciales)
                ps.scan_and_seed_projects()

                conn = db.get_db_connection()
                before = conn.execute("SELECT id, title FROM tasks WHERE project_id = 'remoto'").fetchall()
                self.assertGreater(len(before), 0)
                victim_id = before[0]["id"]
                victim_title = before[0]["title"]
                conn.execute("DELETE FROM tasks WHERE id = ?", (victim_id,))
                conn.commit()
                conn.close()

                # Simular reinicio del servidor (segunda llamada a scan_and_seed_projects)
                ps.scan_and_seed_projects()

                conn = db.get_db_connection()
                after_titles = [r["title"] for r in conn.execute("SELECT title FROM tasks WHERE project_id = 'remoto'").fetchall()]
                conn.close()
                self.assertNotIn(victim_title, after_titles)


if __name__ == "__main__":
    unittest.main(verbosity=2)
