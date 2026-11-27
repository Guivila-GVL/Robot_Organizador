import unittest
from unittest import mock

import app.services.watchdog_service as ws
import app.services.milestone_checker as mc


class TestQuotaRefreshAfterTask(unittest.TestCase):
    def test_refresh_snapshot_records_reason_and_time(self):
        res = ws.refresh_quota_snapshot(reason="tarea #999")
        self.assertEqual(res.get("quota_refresh_reason"), "tarea #999")
        self.assertTrue(res.get("quota_refreshed_at"))
        self.assertIn("models", res)

    def test_check_and_complete_task_triggers_refresh(self):
        with mock.patch.object(mc, "_check_and_complete_task_impl", return_value={"success": True}), \
             mock.patch.object(ws, "refresh_quota_snapshot") as m:
            out = mc.check_and_complete_task(123, "ok", force_status="completed")
        self.assertTrue(out["success"])
        m.assert_called_once_with(reason="tarea #123")


if __name__ == "__main__":
    unittest.main()
