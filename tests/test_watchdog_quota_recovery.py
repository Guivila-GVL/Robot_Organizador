import json
import unittest
from datetime import datetime, timezone, timedelta
from unittest import mock

import app.services.watchdog_service as ws
import app.services.queue_runner as qr
import app.services.telegram_service as ts


class TestWatchdogQuotaRecovery(unittest.TestCase):
    def setUp(self):
        self._orig_settings = {}
        for key in (
            "model_exhausted_until",
            "model_exhausted_marked_at",
            "watchdog_known_exhausted_models",
            "queue_paused_by_quota",
        ):
            self._orig_settings[key] = ts.get_setting(key, "")
        self._orig_paused_flag = qr.RUNNER_STATE.get("paused_by_quota", False)
        self._orig_running_flag = qr.RUNNER_STATE.get("running", False)

    def tearDown(self):
        ws.stop_quota_monitor()
        for key, val in self._orig_settings.items():
            ts.set_setting(key, val)
        qr.RUNNER_STATE["paused_by_quota"] = self._orig_paused_flag
        qr.RUNNER_STATE["running"] = self._orig_running_flag

    def test_exhausted_to_recovered_transition_and_telegram_notification(self):
        test_model = "Claude Sonnet 5.5 (Medium)"
        ws.clear_model_exhausted(test_model)

        # Simular que el modelo estuvo agotado y su reset_at acaba de expirar
        expired_iso = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
        ts.set_setting("model_exhausted_until", json.dumps({test_model: expired_iso}))
        ts.set_setting("watchdog_known_exhausted_models", json.dumps([test_model]))
        ts.set_setting("queue_paused_by_quota", "0")
        qr.RUNNER_STATE["paused_by_quota"] = False

        fake_queued = [
            {"id": 101, "title": "Implementar feature X", "project_name": "Proyecto Alpha", "priority": "alta"}
        ]
        fake_pending = [
            {"id": 102, "title": "Revisar logs", "project_name": "Proyecto Beta", "priority": "media"}
        ]

        with mock.patch("app.services.execution_queue.get_launched_queue", return_value={"tasks": fake_queued}), \
             mock.patch.object(ws, "_list_pending_tasks_summary", return_value=fake_pending), \
             mock.patch.object(ts, "send_telegram_message", return_value={"success": True}) as mock_tg:
            res = ws.check_quota_recovery(trigger_notifications=True, auto_resume_queue=True)

        self.assertTrue(res["success"])
        recovered_names = [m["name"] for m in res["recovered_models"]]
        self.assertIn(test_model, recovered_names)
        rec_entry = next(m for m in res["recovered_models"] if m["name"] == test_model)
        self.assertFalse(rec_entry["is_exhausted"])
        self.assertGreater(rec_entry["quota_remaining_pct"], 0)
        self.assertTrue(res["notified"])
        self.assertFalse(res["queue_resumed"])

        mock_tg.assert_called_once()
        msg_html = mock_tg.call_args[0][0]
        self.assertIn(test_model, msg_html)
        self.assertIn(f"{rec_entry['quota_remaining_pct']}%", msg_html)
        self.assertIn("#101", msg_html)
        self.assertIn("Implementar feature X", msg_html)
        self.assertIn("#102", msg_html)
        self.assertIn("Revisar logs", msg_html)

    def test_false_positive_cleared_when_planner_response_after_marked_at(self):
        test_model = "Gemini 4 Neon (Medium)"
        ws.clear_model_exhausted(test_model)

        now_u = datetime.now(timezone.utc)
        future_reset = (now_u + timedelta(hours=4)).isoformat()
        marked_past = (now_u - timedelta(minutes=10)).isoformat()
        recent_resp = (now_u - timedelta(minutes=1)).isoformat()

        ts.set_setting("model_exhausted_until", json.dumps({test_model: future_reset}))
        ts.set_setting("model_exhausted_marked_at", json.dumps({test_model: marked_past}))
        ts.set_setting("watchdog_known_exhausted_models", json.dumps([test_model]))

        fake_transcript = r"C:\fake\conv-1234\.system_generated\logs\transcript.jsonl"
        fake_entries = [
            {
                "type": "USER_INPUT",
                "content": f"User changed setting Model Selection from None to {test_model}.",
                "created_at": marked_past,
            },
            {
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "created_at": recent_resp,
            },
        ]

        with mock.patch.object(ws, "_find_recent_transcripts", return_value=[fake_transcript]), \
             mock.patch.object(ws, "_read_jsonl_lines", return_value=fake_entries), \
             mock.patch("os.path.getmtime", return_value=now_u.timestamp()):
            status = ws.refresh_quota_snapshot(reason="test_false_positive", reprioritize=True)

        entry = next(m for m in status["models"] if m["name"] == test_model)
        self.assertFalse(entry["is_exhausted"])
        self.assertGreater(entry["quota_remaining_pct"], 0)
        self.assertNotIn(test_model, ws._get_exhausted_map())

    def test_auto_resume_queue_only_when_paused_by_quota(self):
        test_model = "Gemini 4 Carbon (Medium)"
        expired_iso = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()

        fake_queued = [
            {"id": 383, "title": "Tarea en cola", "project_name": "Proyecto Gestión", "priority": "alta"}
        ]

        # Caso A: pausada por 429 -> debe reanudar y notificar la tarea reanudada
        ts.set_setting("model_exhausted_until", json.dumps({test_model: expired_iso}))
        ts.set_setting("watchdog_known_exhausted_models", json.dumps([test_model]))
        qr._set_queue_paused_by_quota(True)
        qr.RUNNER_STATE["running"] = False

        with mock.patch("app.services.execution_queue.get_launched_queue", return_value={"tasks": fake_queued}), \
             mock.patch.object(ws, "_list_pending_tasks_summary", return_value=[]), \
             mock.patch.object(qr, "start_queue_runner", return_value={"success": True, "started": True}) as mock_start, \
             mock.patch.object(ts, "send_telegram_message", return_value={"success": True}) as mock_tg:
            res_a = ws.check_quota_recovery(trigger_notifications=True, auto_resume_queue=True)

        self.assertTrue(res_a["queue_resumed"])
        self.assertEqual(res_a["resumed_task_id"], 383)
        mock_start.assert_called_once()
        # 1 aviso de cuota recuperada + 1 aviso de cola reanudada
        self.assertEqual(mock_tg.call_count, 2)
        resumed_msg = mock_tg.call_args_list[1][0][0]
        self.assertIn("#383", resumed_msg)
        self.assertIn("Cola Global Reanudada", resumed_msg)

        # Caso B: pausada manualmente (paused_by_quota=False) -> NO debe reanudar
        ts.set_setting("model_exhausted_until", json.dumps({test_model: expired_iso}))
        ts.set_setting("watchdog_known_exhausted_models", json.dumps([test_model]))
        qr._set_queue_paused_by_quota(False)
        qr.RUNNER_STATE["running"] = False

        with mock.patch("app.services.execution_queue.get_launched_queue", return_value={"tasks": fake_queued}), \
             mock.patch.object(ws, "_list_pending_tasks_summary", return_value=[]), \
             mock.patch.object(qr, "start_queue_runner") as mock_start_b, \
             mock.patch.object(ts, "send_telegram_message", return_value={"success": True}):
            res_b = ws.check_quota_recovery(trigger_notifications=True, auto_resume_queue=True)

        self.assertFalse(res_b["queue_resumed"])
        mock_start_b.assert_not_called()

    def test_quota_monitor_singleton_start_stop(self):
        ws.stop_quota_monitor()
        st0 = ws.get_quota_monitor_status()
        self.assertFalse(st0["running"])

        res1 = ws.start_quota_monitor(interval_seconds=60)
        self.assertTrue(res1.get("started"))
        st1 = ws.get_quota_monitor_status()
        self.assertTrue(st1["running"])

        res2 = ws.start_quota_monitor(interval_seconds=60)
        self.assertTrue(res2.get("already_running"))

        res_stop = ws.stop_quota_monitor()
        self.assertTrue(res_stop.get("stopped"))
        self.assertFalse(ws.get_quota_monitor_status()["running"])


if __name__ == "__main__":
    unittest.main()
