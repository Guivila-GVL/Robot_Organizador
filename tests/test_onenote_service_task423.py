import os
import re
import sqlite3
import sys
import tempfile
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from app.services import onenote_service as ons


class FakeGraphAPI:
    def __init__(self, initial_pages=None):
        self.notebooks = [{"id": "nb-1", "displayName": "Bloc"}]
        self.groups = [{"id": "grp-1", "displayName": "Desarrollo Proyectos"}]
        self.sections = [{"id": "sec-1", "displayName": "Proyecto Prueba"}]
        self.pages = list(initial_pages or [])
        self.deleted_ids = []
        self.created_calls = []
        self._seq = 100

    def get_notebooks(self):
        return list(self.notebooks)

    def get_section_groups(self, nb_id):
        return list(self.groups)

    def create_section_group(self, nb_id, name):
        g = {"id": f"grp-{len(self.groups) + 1}", "displayName": name}
        self.groups.append(g)
        return g

    def get_sections_in_group(self, grp_id):
        return list(self.sections)

    def create_section_in_group(self, grp_id, name):
        s = {"id": f"sec-{len(self.sections) + 1}", "displayName": name}
        self.sections.append(s)
        return s

    def get_pages(self, sec_id):
        return [p for p in self.pages if p.get("section_id", "sec-1") == sec_id]

    def delete_page(self, page_id):
        self.deleted_ids.append(page_id)
        self.pages = [p for p in self.pages if p["id"] != page_id]
        return True

    def create_page(self, sec_id, html_content):
        self._seq += 1
        m = re.search(r"<title>(.*?)</title>", html_content, flags=re.IGNORECASE | re.DOTALL)
        title = m.group(1).strip() if m else ""
        page = {
            "id": f"page-{self._seq}",
            "section_id": sec_id,
            "title": title,
            "html": html_content,
            "links": {"oneNoteWebUrl": {"href": f"https://onenote.example/page-{self._seq}"}},
            "createdDateTime": f"2026-12-07T14:{self._seq % 60:02d}:00Z",
        }
        self.pages.append(page)
        self.created_calls.append(page)
        return page


class TestOneNoteServiceTask423(unittest.TestCase):
    def setUp(self):
        self.project = {
            "id": "gestion_proyectos",
            "name": "Proyecto Prueba",
            "icon": "🤖",
            "category": "Automatización",
            "description": "Proyecto de prueba integral",
            "folder_path": BASE_DIR,
            "port": 8002,
            "url": "http://localhost:8002",
            "onenote_url": "https://onenote.example/sec-1",
            "notebooklm_url": "https://notebook.google.com/notebook/test-123",
        }
        self.links = {
            "github_url": "https://github.com/gvidal/Proyecto_RobotOrganizador",
            "local_url": "http://localhost:8002",
            "tailscale_url": "https://desktop-jepf068.tail371773.ts.net",
            "onenote_url": "https://onenote.example/sec-1",
            "notebooklm_url": "https://notebook.google.com/notebook/test-123",
            "associated_services": [
                {"name": "JARVIS Móvil (PWA)", "url": "https://desktop-jepf068.tail371773.ts.net/mobile"},
            ],
            "enlaces_resumen": [],
        }
        self.completed = [
            {
                "id": 1,
                "title": "Hito completado",
                "description": "Detalle completado",
                "status": "completed",
                "priority": "alta",
                "milestone_description": "Tests PASS",
                "milestone_result": "OK",
                "completed_at": "2026-12-07T10:00:00",
            }
        ]
        self.in_progress = [
            {
                "id": 2,
                "title": "Hito en curso",
                "description": "Detalle en curso",
                "status": "in_progress",
                "priority": "alta",
                "milestone_description": "Validación",
                "milestone_result": "",
            }
        ]
        self.pending = [
            {
                "id": 3,
                "title": "Hito pendiente",
                "description": "Detalle pendiente",
                "status": "pending",
                "priority": "media",
                "milestone_description": "Validación",
                "milestone_result": "",
            }
        ]
        self.notes = [
            {
                "id": 10,
                "project_id": "gestion_proyectos",
                "title": "Idea de mejora voz",
                "content": "Añadir resumen diario por Telegram",
                "source": "voice",
                "status": "active",
                "created_at": "2026-12-07T11:30:00",
            },
            {
                "id": 11,
                "project_id": "gestion_proyectos",
                "title": "Análisis de rendimiento",
                "content": "Cachear respuestas de Graph API",
                "source": "text",
                "status": "converted",
                "created_at": "2026-12-07T12:00:00",
            },
        ]

    def _assert_1080_standard(self, html_doc: str):
        self.assertIn('width:1120px', html_doc.replace(" ", ""))
        tables = re.findall(r"<table\b[^>]*>", html_doc, flags=re.IGNORECASE)
        self.assertTrue(len(tables) >= 1, "Debe haber al menos una tabla")
        for tbl in tables:
            self.assertIn('width="1080"', tbl)
            self.assertIn("width: 1080px", tbl)

    def test_summary_html_has_all_links_and_1080px(self):
        html_01 = ons.build_summary_page_html(self.project, 3, self.completed, links=self.links)
        self.assertIn("<title>01. Resumen del Proyecto</title>", html_01)
        self._assert_1080_standard(html_01)
        self.assertIn("https://github.com/gvidal/Proyecto_RobotOrganizador", html_01)
        self.assertIn("http://localhost:8002", html_01)
        self.assertIn("https://desktop-jepf068.tail371773.ts.net", html_01)
        self.assertIn("https://onenote.example/sec-1", html_01)
        self.assertIn("https://notebook.google.com/notebook/test-123", html_01)
        self.assertIn("JARVIS Móvil (PWA)", html_01)

    def test_activities_html_1080px_and_title(self):
        html_02 = ons.build_activities_page_html(self.project, self.completed, self.in_progress, self.pending)
        self.assertIn("<title>02. Listado de Actividades</title>", html_02)
        self._assert_1080_standard(html_02)
        self.assertIn("Hito completado", html_02)
        self.assertIn("Hito en curso", html_02)
        self.assertIn("Hito pendiente", html_02)

    def test_next_steps_html_syncs_jarvis_notes_and_1080px(self):
        html_03 = ons.build_next_steps_page_html(
            self.project, self.in_progress, self.pending, notes=self.notes
        )
        self.assertIn("<title>03. Siguientes Pasos y Notas</title>", html_03)
        self._assert_1080_standard(html_03)
        self.assertIn("Idea de mejora voz", html_03)
        self.assertIn("Añadir resumen diario por Telegram", html_03)
        self.assertIn("🎤 Voz", html_03)
        self.assertIn("Análisis de rendimiento", html_03)
        self.assertIn("📝 Texto", html_03)
        self.assertIn("✅ Convertida en tarea", html_03)

    def test_ensure_explicit_title_injects_or_replaces(self):
        raw = "<html><head></head><body><p>Hola</p></body></html>"
        out = ons.ensure_explicit_title(raw, "01. Resumen del Proyecto")
        self.assertIn("<title>01. Resumen del Proyecto</title>", out)

        raw_no_head = "<div>Sin head</div>"
        out2 = ons.ensure_explicit_title(raw_no_head, "02. Listado de Actividades")
        self.assertIn("<title>02. Listado de Actividades</title>", out2)

        with self.assertRaises(ValueError):
            ons.ensure_explicit_title(raw, "   ")

    def test_cleanup_and_upsert_anti_duplicates(self):
        initial = [
            {"id": "u1", "section_id": "sec-1", "title": ""},
            {"id": "u2", "section_id": "sec-1", "title": "   "},
            {"id": "dup1", "section_id": "sec-1", "title": "01. Resumen del Proyecto", "createdDateTime": "2026-12-01"},
            {"id": "dup2", "section_id": "sec-1", "title": "01. Resumen del Proyecto", "createdDateTime": "2026-12-02"},
            {"id": "custom", "section_id": "sec-1", "title": "04. Fase 1"},
        ]
        api = FakeGraphAPI(initial)
        c_res = ons.cleanup_section_duplicates(api, "sec-1")
        self.assertEqual(c_res["deleted_untitled"], 2)
        self.assertEqual(c_res["deleted_duplicates"], 1)
        self.assertEqual(len(api.get_pages("sec-1")), 2)

        # Upsert repetido no debe crear duplicados
        html_02 = ons.build_activities_page_html(self.project, self.completed, self.in_progress, self.pending)
        ons.upsert_page_by_title(api, "sec-1", ons.TITLE_ACTIVITIES, html_02, sleep_sec=0)
        ons.upsert_page_by_title(api, "sec-1", ons.TITLE_ACTIVITIES, html_02, sleep_sec=0)
        titles_02 = [p["title"] for p in api.get_pages("sec-1") if "02. listado" in p["title"].lower()]
        self.assertEqual(len(titles_02), 1)

    def test_sync_project_pages_end_to_end_with_temp_db(self):
        fd, db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            conn = sqlite3.connect(db_path)
            conn.execute("""
                CREATE TABLE projects (
                    id TEXT PRIMARY KEY, name TEXT, folder_name TEXT, folder_path TEXT,
                    category TEXT, icon TEXT, color TEXT, port INTEGER, url TEXT,
                    description TEXT, order_index INTEGER, onenote_url TEXT, notebooklm_url TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE tasks (
                    id INTEGER PRIMARY KEY, project_id TEXT, title TEXT, description TEXT,
                    priority TEXT, status TEXT, milestone_type TEXT, milestone_target TEXT,
                    milestone_description TEXT, milestone_result TEXT, order_index INTEGER,
                    created_at TEXT, completed_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE project_notes (
                    id INTEGER PRIMARY KEY, project_id TEXT, title TEXT, content TEXT,
                    source TEXT, status TEXT, converted_task_id INTEGER, created_at TEXT, updated_at TEXT
                )
            """)
            conn.execute(
                "INSERT INTO projects VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("p1", "Proyecto Prueba", "p1", BASE_DIR, "Dev", "🚀", "#000", 8002,
                 "http://localhost:8002", "Desc", 1, "", "https://notebook.google.com/notebook/abc")
            )
            conn.execute(
                "INSERT INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (1, "p1", "Tarea 1", "Desc 1", "alta", "completed", "manual", "", "Val", "OK", 1, "2026-12-07", "2026-12-07T12:00:00")
            )
            conn.execute(
                "INSERT INTO project_notes VALUES (?,?,?,?,?,?,?,?,?)",
                (1, "p1", "Nota JARVIS", "Contenido de prueba", "voice", "active", None, "2026-12-07T12:10:00", "2026-12-07T12:10:00")
            )
            conn.commit()
            conn.close()

            api = FakeGraphAPI([{"id": "bad-untitled", "section_id": "sec-1", "title": ""}])
            res = ons.sync_project_pages("p1", db_path=db_path, api=api, sleep_sec=0)
            self.assertTrue(res["success"])

            pages = api.get_pages("sec-1")
            titles = [p["title"] for p in pages]
            self.assertEqual(titles, [
                "03. Siguientes Pasos y Notas",
                "02. Listado de Actividades",
                "01. Resumen del Proyecto",
            ])
            self.assertIn("Nota JARVIS", pages[0]["html"])
        finally:
            if os.path.exists(db_path):
                os.remove(db_path)

    def test_main_hooks_present(self):
        main_path = os.path.join(BASE_DIR, "app", "main.py")
        with open(main_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertGreaterEqual(src.count("trigger_project_onenote_sync_async"), 5)


if __name__ == "__main__":
    unittest.main()
