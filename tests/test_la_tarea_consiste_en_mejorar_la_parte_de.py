from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def test_index_has_audit_points_and_notes_container():
    html = (ROOT / "app" / "templates" / "index.html").read_text(encoding="utf-8")
    assert 'data-audit-points-list="true"' in html
    assert 'data-audit-notes-container="true"' in html
    for point in (
        "arquitectura",
        "ux-flujos",
        "tests-seguridad",
        "propuestas",
        "notas-onenote",
        "conversion-tarea",
    ):
        assert f'data-audit-point="{point}"' in html


def test_app_js_has_client_audit_notes_logic():
    js = (ROOT / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "function collectProjectAuditPoints()" in js
    assert "function buildAuditImprovementNotes(points)" in js
    assert "function renderClientAuditNotes(notes, container)" in js
    assert "function handleAuditPointsClientNotes()" in js
    assert "addEventListener('click', handleAuditPointsClientNotes)" in js


def test_style_css_has_audit_improvement_note_styles():
    css = (ROOT / "app" / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert ".audit-improvement-notes-list" in css
    assert ".audit-improvement-note" in css
    assert ".audit-improvement-note-badge" in css
