import os
import re
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from app.services import onenote_service as ons

EXPECTED_PROJECT_IDS = (
    "gestion_proyectos",
    "organizador",
    "automatizacion",
    "certificado_humano",
    "reactor",
    "energia_graficos",
    "videos",
    "comentarista",
    "remoto",
    "gestion_skills",
)


class TestOneNoteSummaryEcosystemTask442(unittest.TestCase):
    def _assert_1080_standard(self, html_doc: str):
        self.assertIn("width:1120px", html_doc.replace(" ", ""))
        tables = re.findall(r"<table\b[^>]*>", html_doc, flags=re.IGNORECASE)
        self.assertGreaterEqual(len(tables), 3)
        for tbl in tables:
            self.assertIn('width="1080"', tbl)
            self.assertIn("width: 1080px", tbl)

    def test_all_10_profiles_exist_and_are_complete(self):
        self.assertEqual(set(ons.PROJECT_ECOSYSTEM_PROFILES.keys()), set(EXPECTED_PROJECT_IDS))
        for pid in EXPECTED_PROJECT_IDS:
            profile = ons.PROJECT_ECOSYSTEM_PROFILES[pid]
            for field in ("objetivo", "proposito", "relaciones"):
                self.assertIn(field, profile)
                self.assertGreater(len(profile[field].strip()), 40, f"{pid}.{field} demasiado corto")

    def test_build_summary_page_html_for_all_10_projects(self):
        for pid in EXPECTED_PROJECT_IDS:
            with self.subTest(project_id=pid):
                project = {
                    "id": pid,
                    "name": f"Proyecto {pid}",
                    "icon": "📁",
                    "category": "Test",
                    "description": f"Descripción {pid}",
                    "folder_path": BASE_DIR,
                    "port": 8000,
                }
                links = {
                    "github_url": f"https://github.com/Guivila-GVL/{pid}",
                    "local_url": "http://localhost:8000",
                    "tailscale_url": "",
                    "onenote_url": "",
                    "notebooklm_url": "",
                    "associated_services": [],
                    "enlaces_resumen": [],
                }
                html_doc = ons.build_summary_page_html(project, 5, [], links=links)
                self._assert_1080_standard(html_doc)

                idx_narr = html_doc.find("🎯 Objetivo, Propósito y Relaciones en el Ecosistema")
                idx_ficha = html_doc.find("📌 Ficha Técnica del Proyecto")
                idx_links = html_doc.find("🔗 Enlaces del Ecosistema y Accesos")
                self.assertNotEqual(idx_narr, -1)
                self.assertLess(idx_narr, idx_ficha)
                self.assertLess(idx_ficha, idx_links)

                self.assertIn("Qué es y objetivo:", html_doc)
                self.assertIn("Por qué existe:", html_doc)
                self.assertIn("Relaciones en el ecosistema:", html_doc)

                profile = ons.PROJECT_ECOSYSTEM_PROFILES[pid]
                self.assertIn(profile["objetivo"][:40], html_doc)
                self.assertIn(profile["proposito"][:40], html_doc)
                self.assertIn(profile["relaciones"][:40], html_doc)

    def test_unknown_project_uses_fallback_narrative(self):
        project = {
            "id": "proyecto_nuevo_custom",
            "name": "Proyecto Nuevo",
            "description": "Descripción custom",
            "folder_path": BASE_DIR,
        }
        html_doc = ons.build_summary_page_html(project, 0, [], links={})
        self._assert_1080_standard(html_doc)
        self.assertIn("🎯 Objetivo, Propósito y Relaciones en el Ecosistema", html_doc)
        self.assertIn("Descripción custom", html_doc)


if __name__ == "__main__":
    unittest.main()
