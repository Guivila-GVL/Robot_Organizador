import importlib
import threading
import time
import unittest
from unittest.mock import patch

import app.services.queue_runner as qr
import app.services.task_protocol as tp


class TestQueueRunnerReloadSingleton(unittest.TestCase):
    def tearDown(self):
        with qr._runner_lock:
            qr._active_task_ids.clear()
            qr._loop_thread = None
            qr.RUNNER_STATE["running"] = False
            qr.RUNNER_STATE["stop_requested"] = False

    def test_01_reload_preserves_singleton_state_and_active_tasks(self):
        stop_ev = threading.Event()
        dummy_thread = threading.Thread(target=lambda: stop_ev.wait(5), daemon=True)
        dummy_thread.start()
        try:
            with qr._runner_lock:
                qr._loop_thread = dummy_thread
                qr._active_task_ids.add(999)
                qr.RUNNER_STATE["running"] = True
                qr.RUNNER_STATE["current_task_id"] = 999
                orig_lock = qr._runner_lock
                orig_state = qr.RUNNER_STATE

            reloaded = importlib.reload(qr)

            self.assertIs(reloaded._runner_lock, orig_lock)
            self.assertIs(reloaded.RUNNER_STATE, orig_state)
            self.assertIs(reloaded._loop_thread, dummy_thread)
            self.assertTrue(reloaded.RUNNER_STATE["running"])
            self.assertIn(999, reloaded._active_task_ids)

            # Llamar a start_queue_runner tras el reload NO debe arrancar un segundo hilo
            with patch("app.services.queue_runner.os.path.exists", return_value=True):
                res = reloaded.start_queue_runner()
            self.assertTrue(res.get("success"))
            self.assertTrue(res.get("already_running"))
            self.assertIs(reloaded._loop_thread, dummy_thread)
        finally:
            stop_ev.set()
            dummy_thread.join(timeout=2)

    def test_02_task_protocol_skips_reloading_queue_runner_while_active(self):
        stop_ev = threading.Event()
        dummy_thread = threading.Thread(target=lambda: stop_ev.wait(5), daemon=True)
        dummy_thread.start()
        try:
            with qr._runner_lock:
                qr._loop_thread = dummy_thread
                qr.RUNNER_STATE["running"] = True

            reloaded_modules = []
            real_reload = importlib.reload

            def spy_reload(mod):
                reloaded_modules.append(getattr(mod, "__name__", ""))
                if getattr(mod, "__name__", "") == "app.services.queue_runner":
                    return real_reload(mod)
                return mod

            with patch("importlib.reload", side_effect=spy_reload):
                res = tp.sync_onenote_project("reload")

            self.assertTrue(res.get("success"))
            self.assertNotIn("app.services.queue_runner", reloaded_modules)
        finally:
            stop_ev.set()
            dummy_thread.join(timeout=2)

    def test_03_duplicate_runner_thread_self_terminates_without_spam(self):
        stop_ev = threading.Event()
        primary_thread = threading.Thread(target=lambda: stop_ev.wait(5), daemon=True)
        primary_thread.start()
        try:
            with qr._runner_lock:
                qr._loop_thread = primary_thread
                qr.RUNNER_STATE["running"] = True
                qr.RUNNER_STATE["stop_requested"] = False

            logs = []
            with patch("app.services.queue_runner._log_event", side_effect=lambda m: logs.append(m)):
                dup = threading.Thread(target=qr._runner_loop, daemon=True)
                dup.start()
                dup.join(timeout=3)

            self.assertFalse(dup.is_alive(), "El hilo duplicado debería haber finalizado inmediatamente.")
            self.assertTrue(any("Worker duplicado" in m for m in logs))
            self.assertFalse(any("Deduplicación activa" in m for m in logs))
        finally:
            stop_ev.set()
            primary_thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
