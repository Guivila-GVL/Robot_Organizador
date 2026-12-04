import os
import unittest

import app.services.queue_runner as qr

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestQueueRunnerCleanLogs(unittest.TestCase):
    def test_01_format_duration(self):
        self.assertEqual(qr._format_duration(0), "0s")
        self.assertEqual(qr._format_duration(45), "45s")
        self.assertEqual(qr._format_duration(125), "2m 05s")
        self.assertEqual(qr._format_duration(3665), "1h 01m")

    def test_02_cli_noise_filter(self):
        self.assertTrue(qr._is_cli_noise_line("warning: --mode auto is not available: sandboxing"))
        self.assertTrue(qr._is_cli_noise_line("root agent idle; waiting for 1 background task(s)"))
        self.assertFalse(qr._is_cli_noise_line("Ejecutando tests unitarios (7/7 PASS)"))

    def test_03_no_15s_heartbeat_spam_in_queue_runner_source(self):
        src_path = os.path.join(BASE_DIR, "app", "services", "queue_runner.py")
        with open(src_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("Procesando tarea #", src)
        self.assertIn("completada en {dur_str}", src)
        self.assertIn("Comienza la siguiente tarea:", src)

    def test_04_frontend_console_filters_legacy_heartbeat_spam(self):
        js_path = os.path.join(BASE_DIR, "app", "static", "js", "app.js")
        with open(js_path, "r", encoding="utf-8") as f:
            js = f.read()
        self.assertIn("procesando tarea #", js)
        self.assertIn("en segundo plano", js)


if __name__ == "__main__":
    unittest.main(verbosity=2)
