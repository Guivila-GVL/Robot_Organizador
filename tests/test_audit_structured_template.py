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
