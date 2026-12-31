from unittest.mock import patch

from app.services import project_summary_service as pss
from app.services import telegram_bot_listener as tbl


def test_summary_real_project_has_all_sections():
    s = pss.build_project_summary("certificado_humano", use_llm=False)
    assert s["success"]
    for k in ("tasks", "milestones", "state_excerpt", "last_commit", "docs", "notes", "next_steps"):
        assert k in s
    assert len(s["docs"]) == 5
    assert s["next_steps"] and s["next_steps_source"] == "deterministic"
    assert len(s["telegram_html"]) < 4000


def test_summary_unknown_project():
    assert not pss.build_project_summary("no_existe_xyz")["success"]


def test_llm_failure_falls_back_to_deterministic():
    with patch("app.services.external_llm.call_external_chat_completion", side_effect=RuntimeError("boom")):
        s = pss.build_project_summary("certificado_humano", use_llm=True)
    assert s["next_steps_source"] == "deterministic" and s["next_steps"]


def test_llm_steps_used_when_available():
    fake = {"success": True, "content": "1. Paso A\n2. Paso B\n- Paso C"}
    with patch("app.services.external_llm.call_external_chat_completion", return_value=fake):
        s = pss.build_project_summary("certificado_humano", use_llm=True)
    assert s["next_steps"] == ["Paso A", "Paso B", "Paso C"] and s["next_steps_source"] == "llm"


def test_html_truncated_under_limit():
    s = pss.build_project_summary("certificado_humano", use_llm=False)
    s["next_steps"] = ["x" * 500] * 400
    assert len(pss.format_summary_html(s)) < 4000


def test_menu_has_summary_button_and_markups():
    flat = [b for row in tbl.main_menu_markup()["inline_keyboard"] for b in row]
    assert any(b["callback_data"] == "menu:summary" and "Resumen" in b["text"] for b in flat)
    texts = [b["text"] for b in tbl.summary_markup("certificado_humano")["inline_keyboard"][0]]
    assert texts == ["➕ Nueva tarea aquí", "📋 Ver tareas", "🔄 Actualizar"]


def test_resumen_command_and_callbacks_send_replies():
    sent = []
    with patch.object(tbl, "_reply", lambda t, m=None: sent.append((t, m))), \
         patch.object(tbl, "get_session", return_value={"state": "idle", "project_id": "", "draft": {}}):
        tbl._handle_message(tbl.AUTHORIZED_CHAT_ID, {"text": "/resumen"})
        assert "Elige el proyecto" in sent[-1][0]
        assert any(b["callback_data"] == "sum:certificado_humano" for r in sent[-1][1]["inline_keyboard"] for b in r)
        with patch("app.services.project_summary_service.llm_next_steps", return_value=[]):
            tbl._handle_callback(tbl.AUTHORIZED_CHAT_ID, "sum:certificado_humano")
        assert "Resumen" in sent[-1][0] and len(sent[-1][0]) < 4000
        tbl._handle_callback(tbl.AUTHORIZED_CHAT_ID, "sumtasks:certificado_humano")
        assert "Tareas" in sent[-1][0] or "Sin tareas" in sent[-1][0]
