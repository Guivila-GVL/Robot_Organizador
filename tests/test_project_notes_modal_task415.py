import os
import re


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(rel_path: str) -> str:
    with open(os.path.join(BASE_DIR, rel_path), "r", encoding="utf-8") as f:
        return f.read()


def test_notes_not_inline_in_protocol_card_and_placed_in_protocol_grid():
    index_html = _read("app/templates/index.html")

    # Extract <section class="protocol-card" id="protocolCard">...</section>
    m_card = re.search(
        r'<section[^>]*id="protocolCard"[^>]*>(.*?)</section>',
        index_html,
        flags=re.DOTALL,
    )
    assert m_card is not None, "protocolCard section must exist"
    protocol_card_html = m_card.group(1)

    # The inline generalNotesSection must NOT be inside protocolCard on the main page
    assert 'id="generalNotesSection"' not in protocol_card_html
    assert 'id="generalNotesList"' not in protocol_card_html

    # Inside protocolGrid, there must be a tile for "Notas del Proyecto" next to OneNote / Validación / Estado Actual
    m_grid = re.search(
        r'<div[^>]*id="protocolGrid"[^>]*>(.*?)</div>\s*$',
        protocol_card_html,
        flags=re.DOTALL,
    )
    assert m_grid is not None, "protocolGrid must exist inside protocolCard"
    grid_html = m_grid.group(1)

    assert "OneNote / Bitácora" in grid_html
    assert "Validación Técnica" in grid_html
    assert "Estado Actual" in grid_html
    assert 'id="protocolNotesItem"' in grid_html
    assert 'onclick="openProjectNotesModal()"' in grid_html
    assert "Notas del Proyecto" in grid_html
    assert 'id="protocolNotesBadge"' in grid_html


def test_project_notes_modal_contains_full_designed_panel():
    index_html = _read("app/templates/index.html")

    m_modal = re.search(
        r'<div[^>]*class="modal-overlay"[^>]*id="projectNotesModal"[^>]*>(.*?)<div class="toast-container"',
        index_html,
        flags=re.DOTALL,
    )
    assert m_modal is not None, "projectNotesModal overlay must exist"
    modal_html = m_modal.group(1)

    # Full panel elements preserved inside the modal
    assert 'id="generalNotesSection"' in modal_html
    assert 'id="generalNotesCountActive"' in modal_html
    assert 'id="generalNotesCountAll"' in modal_html
    assert 'id="generalNotesCountConverted"' in modal_html
    assert 'id="generalNotesSearchInput"' in modal_html
    assert 'id="generalNoteTitle"' in modal_html
    assert 'id="generalNoteInput"' in modal_html
    assert 'id="btnGeneralVoiceNote"' in modal_html
    assert 'id="btnSaveGeneralNote"' in modal_html
    assert 'id="generalNotesList"' in modal_html
    assert "closeModal('projectNotesModal')" in modal_html


def test_app_js_wires_open_project_notes_modal_and_badge():
    app_js = _read("app/static/js/app.js")

    assert "async function openProjectNotesModal()" in app_js
    assert "window.openProjectNotesModal = openProjectNotesModal;" in app_js
    assert "document.getElementById('projectNotesModal')" in app_js
    assert "['protocolNotesBadge', activeCount]" in app_js
    assert "protocolNotesSubtitle" in app_js
    assert "closeModal('projectNotesModal'); switchFilterTab('pending')" in app_js
