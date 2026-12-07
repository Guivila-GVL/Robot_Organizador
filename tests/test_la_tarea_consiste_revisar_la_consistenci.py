import os
import re
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from app.main import app
from app.services import onenote_service as ons
from app.services.project_scanner import parse_and_validate_onenote_pages


class FakeGraphConsistencyAPI:
    def __init__(self, sections=None, initial_pages=None, html_by_page_id=None):
        self.notebooks = [{"id": "nb-1", "displayName": "Bloc de Guillermo"}]
        self.groups = [{"id": "grp-1", "displayName": "Desarrollo Proyectos"}]
        self.sections = list(sections or [{"id": "sec-1", "displayName": "Proyecto Prueba"}])
        self.pages = list(initial_pages or [])
        self.html_by_page_id = dict(html_by_page_id or {})
        self.renamed_calls = []
        self.deleted_sections = []
        self._seq = 200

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

    def delete_section(self, sec_id):
        self.deleted_sections.append(sec_id)
        self.sections = [s for s in self.sections if s["id"] != sec_id]
        self.pages = [p for p in self.pages if p.get("section_id") != sec_id]
        return True

    def get_pages(self, sec_id):
        return [p for p in self.pages if p.get("section_id", "sec-1") == sec_id]

    def get_page_content(self, page_id):
        return self.html_by_page_id.get(page_id, "<html><body><p>Detalle de mejora OneNote.</p></body></html>")

    def delete_page(self, page_id):
        self.pages = [p for p in self.pages if p["id"] != page_id]
        return True

    def update_page_title(self, page_id, new_title):
        self.renamed_calls.append((page_id, new_title))
        for p in self.pages:
            if p["id"] == page_id:
                p["title"] = new_title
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
            "createdDateTime": "2026-12-01T10:00:00Z",
        }
        self.pages.append(page)
        return page


def _create_temp_db(projects, tasks=None, notes=None):
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE projects (
            id TEXT PRIMARY KEY, name TEXT, folder_name TEXT, folder_path TEXT,
            category TEXT, icon TEXT, color TEXT, port INTEGER, url TEXT,
            description TEXT, order_index INTEGER, onenote_url TEXT, notebooklm_url TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY, project_id TEXT, title TEXT, description TEXT,
            priority TEXT, status TEXT, milestone_type TEXT, milestone_target TEXT,
            milestone_description TEXT, milestone_result TEXT, order_index INTEGER,
            created_at TEXT, completed_at TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE project_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, title TEXT, content TEXT,
            source TEXT, status TEXT, converted_task_id INTEGER, created_at TEXT, updated_at TEXT
        )
        """
    )
    for p in projects:
        conn.execute("INSERT INTO projects VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", p)
    for t in tasks or []:
        conn.execute("INSERT INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", t)
    for n in notes or []:
        conn.execute(
            "INSERT INTO project_notes (project_id, title, content, source, status, converted_task_id, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            n,
        )
    conn.commit()
    conn.close()
    return db_path


def test_canonical_titles_and_idempotent_numbered_note_formatting():
    assert ons.TITLE_SUMMARY == "01. Resumen del Proyecto"
    assert ons.TITLE_ACTIVITIES == "02. Cambios Introducidos"
    assert ons.TITLE_NEXT_STEPS == "03. Notas y Mejoras Propuestas"

    t1 = ons.format_numbered_note_page_title(4, 1, "04. Estrategia de Integración IA y Servidor MCP")
    assert t1 == "04. Nota 01 — Estrategia de Integración IA y Servidor MCP"
    # Idempotente si se vuelve a pasar por el normalizador
    assert ons.format_numbered_note_page_title(4, 1, t1) == t1
    assert ons.is_canonical_numbered_note_title(t1, expected_page_num=4, expected_note_index=1)

    t_unnumbered = ons.format_numbered_note_page_title(
        8, 5, "Estrategia: Automatización Capa Genérica desde Telegram (Móvil)"
    )
    assert t_unnumbered == "08. Nota 05 — Estrategia: Automatización Capa Genérica desde Telegram (Móvil)"
    assert ons.is_canonical_numbered_note_title(t_unnumbered, expected_page_num=8, expected_note_index=5)


def test_project_scanner_parse_and_validate_onenote_pages_detects_inconsistencies():
    inconsistent_pages = [
        {"id": "p1", "title": "01. Resumen del Proyecto"},
        {"id": "p2", "title": "02. Listado de Actividades"},
        {"id": "p3", "title": "03. Siguientes Pasos y Evolución"},
        {"id": "p4", "title": "04. Catalogo Grafana y Power BI"},
        {"id": "p5", "title": "Estrategia Telegram Móvil"},
    ]
    res = parse_and_validate_onenote_pages(inconsistent_pages)
    assert res["consistent"] is False
    assert len(res["proposed_renames"]) == 2
    assert res["proposed_renames"][0]["new_title"] == "04. Nota 01 — Catalogo Grafana y Power BI"
    assert res["proposed_renames"][1]["new_title"] == "05. Nota 02 — Estrategia Telegram Móvil"

    consistent_pages = [
        {"id": "p1", "title": "01. Resumen del Proyecto"},
        {"id": "p2", "title": "02. Cambios Introducidos"},
        {"id": "p3", "title": "03. Notas y Mejoras Propuestas"},
        {"id": "p4", "title": "04. Nota 01 — Catalogo Grafana y Power BI"},
        {"id": "p5", "title": "05. Nota 02 — Estrategia Telegram Móvil"},
    ]
    res_ok = parse_and_validate_onenote_pages(consistent_pages)
    assert res_ok["consistent"] is True
    assert res_ok["issues"] == []
    assert res_ok["extra_notes_count"] == 2


def test_sync_renames_extra_pages_imports_into_project_notes_and_self_heals_missing_slots():
    db_path = _create_temp_db(
        projects=[
            (
                "videos",
                "Proyecto Videos",
                "2026_Proyecto_Videos",
                BASE_DIR,
                "Audiovisual",
                "🎬",
                "#ec4899",
                8001,
                "http://localhost:8001",
                "Videos cortos",
                1,
                "",
                "",
            )
        ],
        tasks=[
            (
                1,
                "videos",
                "Render FFmpeg",
                "Montaje vertical",
                "alta",
                "completed",
                "manual",
                "",
                "MP4 generado",
                "OK",
                1,
                "2026-12-01",
                "2026-12-07T10:00:00",
            )
        ],
    )
    try:
        # Simula sección incompleta (solo tenía 03 antiguo) + 2 páginas adicionales de OneNote
        initial_pages = [
            {"id": "old-03", "section_id": "sec-vid", "title": "03. Siguientes Pasos y Notas"},
            {
                "id": "extra-04",
                "section_id": "sec-vid",
                "title": "04. Estrategia de Consistencia de Personajes",
                "links": {"oneNoteWebUrl": {"href": "https://onenote.example/extra-04"}},
                "createdDateTime": "2026-11-10T10:00:00Z",
            },
            {
                "id": "extra-raw",
                "section_id": "sec-vid",
                "title": "Estrategia: Automatización desde Telegram",
                "links": {"oneNoteWebUrl": {"href": "https://onenote.example/extra-raw"}},
                "createdDateTime": "2026-11-15T10:00:00Z",
            },
        ]
        api = FakeGraphConsistencyAPI(
            sections=[{"id": "sec-vid", "displayName": "Proyecto Videos"}],
            initial_pages=initial_pages,
            html_by_page_id={
                "extra-04": "<html><body><h1>Personajes</h1><p>Usar hojas LoRA y semillas fijas.</p></body></html>",
                "extra-raw": "<html><body><p>Aprobar clips desde móvil con webhook Telegram.</p></body></html>",
            },
        )

        # Aunque se pida sincronizar solo ("03",), debe autocurar 01 y 02 faltantes
        res = ons.sync_project_pages("videos", db_path=db_path, api=api, pages_to_sync=("03",), sleep_sec=0)
        assert res["success"] is True

        final_pages = api.get_pages("sec-vid")
        validation = ons.validate_section_consistency(final_pages)
        assert validation["consistent"] is True, f"Issues: {validation['issues']}"

        titles = [p["title"] for p in final_pages]
        assert "01. Resumen del Proyecto" in titles
        assert "02. Cambios Introducidos" in titles
        assert "03. Notas y Mejoras Propuestas" in titles
        assert "04. Nota 01 — Estrategia de Consistencia de Personajes" in titles
        assert "05. Nota 02 — Estrategia: Automatización desde Telegram" in titles

        # Las páginas adicionales de OneNote deben haberse registrado como Notas en project_notes
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        db_notes = [dict(r) for r in conn.execute("SELECT * FROM project_notes WHERE project_id = 'videos' ORDER BY id").fetchall()]
        conn.close()
        assert len(db_notes) == 2
        assert db_notes[0]["source"] == "onenote"
        assert db_notes[0]["title"] == "Nota 01 — Estrategia de Consistencia de Personajes"
        assert "Usar hojas LoRA y semillas fijas." in db_notes[0]["content"]
        assert db_notes[1]["title"] == "Nota 02 — Estrategia: Automatización desde Telegram"

        # Segunda ejecución idempotente: no duplica notas ni vuelve a renombrar
        res2 = ons.sync_project_pages("videos", db_path=db_path, api=api, sleep_sec=0)
        assert res2["success"] is True
        assert res2["details"]["extra_notes"]["renamed_count"] == 0
        assert res2["details"]["imported_notes"]["imported_count"] == 0

        conn = sqlite3.connect(db_path)
        count_after = conn.execute("SELECT COUNT(*) FROM project_notes WHERE project_id = 'videos'").fetchone()[0]
        conn.close()
        assert count_after == 2

        # Verificar que 03. Notas y Mejoras Propuestas incluye las notas y cumple 1080 px
        page_03 = next(p for p in api.get_pages("sec-vid") if p["title"] == ons.TITLE_NEXT_STEPS)
        assert "📓 OneNote" in page_03["html"]
        assert "04. Nota 01 — Estrategia de Consistencia de Personajes" in page_03["html"]
        for tbl in re.findall(r"<table\b[^>]*>", page_03["html"], flags=re.IGNORECASE):
            assert 'width="1080"' in tbl and "width: 1080px" in tbl
    finally:
        if os.path.exists(db_path):
            os.remove(db_path)


def test_cleanup_preserves_fresh_indexing_page_and_audit_removes_orphan_alias_section(monkeypatch):
    fresh_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    db_path = _create_temp_db(
        projects=[
            (
                "gestion_skills",
                "Proyecto Skills",
                "2026_Proyecto_Gestion_Skills",
                BASE_DIR,
                "IA",
                "🧠",
                "#3b82f6",
                8005,
                "http://localhost:8005",
                "Catálogo Skills",
                1,
                "",
                "",
            )
        ]
    )
    try:
        api = FakeGraphConsistencyAPI(
            sections=[
                {"id": "sec-skills", "displayName": "Proyecto Skills"},
                {"id": "sec-old-alias", "displayName": "Proyecto Gestor de Skills"},
            ],
            initial_pages=[
                {"id": "fresh-indexing", "section_id": "sec-skills", "title": "", "createdDateTime": fresh_iso},
                {"id": "old-empty", "section_id": "sec-skills", "title": "", "createdDateTime": "2026-01-01T00:00:00Z"},
                {"id": "alias-01", "section_id": "sec-old-alias", "title": "01. Resumen del Proyecto"},
                {"id": "alias-03", "section_id": "sec-old-alias", "title": "03. Siguientes Pasos y Evolución"},
            ],
        )

        # cleanup_section_duplicates borra la vacía antigua pero respeta la recién creada en indexación
        clean_res = ons.cleanup_section_duplicates(api, "sec-skills", min_untitled_age_sec=120.0)
        assert clean_res["deleted_untitled"] == 1
        remaining_ids = [p["id"] for p in api.get_pages("sec-skills")]
        assert "fresh-indexing" in remaining_ids
        assert "old-empty" not in remaining_ids

        # Quitar la página temporal de indexación y probar el auditor global + endpoints REST
        api.delete_page("fresh-indexing")

        _orig_audit = ons.audit_all_projects_onenote_consistency
        monkeypatch.setattr(
            ons,
            "audit_all_projects_onenote_consistency",
            lambda fix=False, db_path=db_path, api=api, sleep_sec=0: _orig_audit(
                db_path=db_path, api=api, fix=fix, sleep_sec=0
            ),
        )
    finally:
        pass

    try:
        # Verificar auditor directo antes y después de fix=True
        pre_rep = _orig_audit(db_path=db_path, api=api, fix=False, sleep_sec=0)
        assert pre_rep["consistent"] is False
        assert "Proyecto Gestor de Skills" in pre_rep["remaining_orphan_sections"]

        post_rep = _orig_audit(db_path=db_path, api=api, fix=True, sleep_sec=0)
        assert post_rep["consistent"] is True
        assert post_rep["remaining_orphan_sections"] == []
        assert any(d["displayName"] == "Proyecto Gestor de Skills" for d in post_rep["deleted_orphan_sections"])

        # Probar también los endpoints FastAPI
        client = TestClient(app)
        r_get = client.get("/api/onenote/consistency")
        assert r_get.status_code == 200
        assert r_get.json()["consistent"] is True

        r_post = client.post("/api/onenote/consistency/enforce")
        assert r_post.status_code == 200
        assert r_post.json()["consistent"] is True
    finally:
        if os.path.exists(db_path):
            os.remove(db_path)
