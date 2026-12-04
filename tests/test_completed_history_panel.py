import asyncio
import os
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestCompletedHistoryPanel(unittest.TestCase):
    def test_01_index_replaces_copy_order_with_history_button_and_modal(self):
        with open(os.path.join(BASE_DIR, "app", "templates", "index.html"), "r", encoding="utf-8") as f:
            html = f.read()

        self.assertNotIn('id="btnSidebarCopyQueue"', html)
        self.assertIn('id="btnSidebarCompletedHistory"', html)
        self.assertIn("openCompletedHistoryModal()", html)
        self.assertIn('id="completedHistoryModal"', html)
        self.assertIn('id="completedHistoryProjectFilter"', html)
        self.assertIn('id="completedHistorySearch"', html)
        self.assertIn('id="completedHistoryList"', html)

    def test_02_app_js_has_history_modal_navigation_and_fallback(self):
        with open(os.path.join(BASE_DIR, "app", "static", "js", "app.js"), "r", encoding="utf-8") as f:
            js = f.read()

        for fn in (
            "async function openCompletedHistoryModal()",
            "async function loadCompletedHistoryModal(",
            "function renderCompletedHistoryList()",
            "function toggleCompletedHistoryDetail(",
            "async function navigateToCompletedTask(",
            "/api/tasks/completed-history",
            "window.openCompletedHistoryModal = openCompletedHistoryModal;",
        ):
            self.assertIn(fn, js)

    def test_03_backend_completed_history_endpoint_returns_completed_tasks(self):
        from app.main import get_completed_tasks_history

        data = asyncio.run(get_completed_tasks_history(limit=20))
        self.assertTrue(data["success"])
        self.assertIsInstance(data["tasks"], list)
        self.assertGreater(data["count"], 0)
        first = data["tasks"][0]
        self.assertEqual(first["status"], "completed")
        self.assertIn("project_name", first)
        self.assertIn("comments", first)


if __name__ == "__main__":
    unittest.main(verbosity=2)
