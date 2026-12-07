import os
from datetime import datetime

from app.services.onenote_service import (
    TITLE_AUDIT,
    TITLE_ACTIVITIES,
    TITLE_NEXT_STEPS,
    TITLE_SUMMARY,
    build_audit_page_html,
    normalize_section_extra_pages_as_notes,
    validate_section_consistency,
)
from app.services.project_auditor import (
    FIXED_AUDIT_DIMENSIONS,
    normalize_audit_report,
    render_audit_markdown,
    score_to_traffic_light,
)


def test_fixed_8_dimensions_and_traffic_light():
    assert len(FIXED_AUDIT_DIMENSIONS) == 8
    assert score_to_traffic_light(8.0) == "🟢 Bien"
    assert score_to_traffic_light(7.5) == "🟢 Bien"
    assert score_to_traffic_light(6.0) == "🟡 Regular"
    assert score_to_traffic_light(5.0) == "🟡 Regular"
    assert score_to_traffic_light(4.9) == "🔴 Mal"

    project = {
        "id": "demo",
        "name": "Proyecto Demo",
        "folder_path": "",
    }
    ctx = {
        "project_id": "demo",
        "name": "Proyecto Demo",
        "description": "Desc",
        "status_note": "OK",
        "folder_path": "",
        "has_folder": False,
        "top_entries": [],
        "docs_status": {"README.md": True, ".gitignore": True},
        "test_files": ["test_a.py"],
        "test_count": 1,
        "git_remote": "",
        "onenote_url": "",
        "notebooklm_url": "",
        "service_url": "",
        "port": None,
        "task_counts": {"completed": 2},
    }
    report = normalize_audit_report({}, project, ctx)
    assert len(report["dimensions"]) == 8
    assert [d["name"] for d in report["dimensions"]] == list(FIXED_AUDIT_DIMENSIONS)
    assert report["overall_status"] in ("🟢 Bien", "🟡 Regular", "🔴 Mal")
    assert 0.0 <= report["overall_score"] <= 10.0


def test_build_audit_page_html_1080px_and_sections():
    project = {"id": "demo", "name": "Proyecto Demo", "icon": "🚀"}
    report = {
        "overall_score": 7.8,
        "overall_status": "🟢 Bien",
        "audit_date": "07/12/2026 23:10",
        "dimensions": [
            {"name": dim, "status": "🟢 Bien", "score": 8.0, "evidence": f"Evidencia de {dim}"}
            for dim in FIXED_AUDIT_DIMENSIONS
        ],
        "strengths": ["Fuerte cobertura de tests en tests/."],
        "weaknesses": [{"severity": "Alto", "title": "Deuda técnica", "detail": "Archivo app.js muy grande."}],
        "improvements": [
            {"process": "Frontend", "proposal": "Modularizar app.js", "impact": "Alto", "effort": "Medio"}
        ],
    }

    html = build_audit_page_html(project, report)
    assert f"<title>{TITLE_AUDIT}</title>" in html
    assert 'width:1120px;' in html
    assert 'width="1080"' in html
    assert 'width: 1080px;' in html
    assert "7.8 / 10" in html
    assert "🟢 Bien" in html
    assert "8 Dimensiones Auditadas" in html
    for dim in FIXED_AUDIT_DIMENSIONS:
        assert dim in html
    assert "💪 Puntos Fuertes" in html
    assert "⚠️ Puntos Débiles y Riesgos" in html
    assert "🚀 Propuestas de Mejora por Proceso" in html
    assert "[Alto]" in html
    assert "Modularizar app.js" in html
    assert ">M1<" in html
    assert 'width="70"' in html
    assert 'width="200"' in html
    assert 'width="530"' in html


def test_audit_proposals_numbered_m1_mn_and_no_duplicates(monkeypatch, tmp_path):
    import sqlite3
    from app.services import project_auditor

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE projects (
            id TEXT PRIMARY KEY,
            name TEXT,
            description TEXT,
            category TEXT,
            status_note TEXT,
            folder_path TEXT,
            git_remote TEXT,
            onenote_url TEXT,
            notebooklm_url TEXT,
            service_url TEXT,
            port INTEGER,
            icon TEXT
        );
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT,
            title TEXT,
            description TEXT,
            priority TEXT,
            status TEXT,
            created_at TEXT,
            completed_at TEXT
        );
        CREATE TABLE project_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT,
            title TEXT,
            content TEXT,
            source TEXT,
            status TEXT,
            converted_task_id INTEGER,
            created_at TEXT,
            updated_at TEXT
        );
        INSERT INTO projects (id, name, description, category, folder_path)
        VALUES ('demo', 'Proyecto Demo', 'Desc', 'General', '');
        """
    )

    monkeypatch.setattr(project_auditor, "AUDITS_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(
        project_auditor,
        "generate_project_audit_proposals",
        lambda proj, c: {
            "engine": "test-mock",
            "proposals": [
                {"id": "M1", "title": "Modularizar app", "description": "Dividir módulos", "category": "Arquitectura", "priority": "Alta"},
                {"id": "M2", "title": "Añadir tests", "description": "Cubrir endpoints", "category": "Calidad", "priority": "Media"},
            ],
            "audit_report": project_auditor.normalize_audit_report(
                {
                    "improvements": [
                        {"process": "Arquitectura", "proposal": "Modularizar app", "impact": "Alta", "effort": "Medio", "category": "Arquitectura", "priority": "Alta"},
                        {"process": "Calidad", "proposal": "Añadir tests", "impact": "Media", "effort": "Bajo", "category": "Calidad", "priority": "Media"},
                    ]
                },
                proj,
                project_auditor.collect_project_audit_context(proj, c),
            ),
        },
    )

    res1 = project_auditor.run_project_audit("demo", conn)
    assert res1["count"] == 2
    assert res1["notes"][0]["title"].startswith("[Auditoría M1]")
    assert res1["notes"][1]["title"].startswith("[Auditoría M2]")

    # Segunda ejecución: no debe duplicar
    res2 = project_auditor.run_project_audit("demo", conn)
    assert res2["count"] == 2
    rows = conn.execute("SELECT title FROM project_notes WHERE project_id='demo' AND source='audit' ORDER BY id").fetchall()
    assert len(rows) == 2
    assert rows[0]["title"].startswith("[Auditoría M1]")
    assert rows[1]["title"].startswith("[Auditoría M2]")
    conn.close()


def test_audit_page_slot_04_not_renamed_as_note():
    class FakeApi:
        def __init__(self):
            self.renamed = []

        def update_page_title(self, page_id, new_title):
            self.renamed.append((page_id, new_title))

    pages = [
        {"id": "p1", "title": TITLE_SUMMARY},
        {"id": "p2", "title": TITLE_ACTIVITIES},
        {"id": "p3", "title": TITLE_NEXT_STEPS},
        {"id": "p4", "title": TITLE_AUDIT},
        {"id": "p5", "title": "Idea suelta"},
    ]
    api = FakeApi()
    norm_res = normalize_section_extra_pages_as_notes(api, "sec1", pages=pages)
    assert all(r["page_id"] != "p4" for r in norm_res["renamed"])
    assert any(r["page_id"] == "p5" and r["new_title"] == "04. Nota 01 — Idea suelta" for r in norm_res["renamed"])

    val_res = validate_section_consistency(pages)
    assert not any("Auditoría" in iss for iss in val_res["issues"])


def test_render_audit_markdown_contains_all_8_dimensions():
    project = {"id": "demo", "name": "Proyecto Demo"}
    report = {
        "overall_score": 7.5,
        "overall_status": "🟢 Bien",
        "audit_date": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "dimensions": [
            {"name": dim, "status": "🟢 Bien", "score": 7.5, "evidence": "OK"}
            for dim in FIXED_AUDIT_DIMENSIONS
        ],
        "strengths": ["Todo bien"],
        "weaknesses": [{"severity": "Medio", "title": "Riesgo", "detail": "Detalle"}],
        "improvements": [{"process": "QA", "proposal": "Más tests", "impact": "Alto", "effort": "Bajo"}],
    }
    md = render_audit_markdown(project, report)
    assert "7.5 / 10" in md
    assert "🟢 Bien" in md
    for dim in FIXED_AUDIT_DIMENSIONS:
        assert dim in md
