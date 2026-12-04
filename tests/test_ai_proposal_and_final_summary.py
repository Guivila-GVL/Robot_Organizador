"""
Tests unitarios para la tarea #307:
  a) «Analizar con IA» (propuesta + pasos + skills dinámicas + protocolo de cierre).
  b) Resumen Final de Implementación (ciclo completo + ficheros con enlaces clicables + persistencia DB).
  c) Mensaje enriquecido de Telegram al cierre (límite 4.096 chars + archivos + commit + validación).
  d) Integración en UI (index.html / app.js / style.css).
"""
import os
import sqlite3
from pathlib import Path
from unittest.mock import patch

from app.services.ai_proposal import (
    build_task_proposal,
    extract_proposal_sections,
    load_skills_catalog,
    recommend_skills,
)
from app.services.final_summary import (
    FINAL_SUMMARY_AUTHOR,
    build_final_summary_markdown,
    extract_test_results,
    generate_and_persist_final_summary,
    persist_final_summary,
)
from app.services.project_scanner import smart_breakdown_task
from app.services.telegram_service import (
    TELEGRAM_MAX_CHARS,
    build_rich_completion_message,
    format_changed_files_for_telegram,
    truncate_telegram_html,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _make_temp_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE projects (
            id TEXT PRIMARY KEY,
            name TEXT,
            folder_path TEXT
        );
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY,
            project_id TEXT,
            title TEXT,
            description TEXT,
            validation TEXT,
            status TEXT,
            notified_stages TEXT DEFAULT '',
            milestone_result TEXT DEFAULT '',
            ai_proposal TEXT DEFAULT '',
            final_summary TEXT DEFAULT '',
            agent_output TEXT DEFAULT '',
            commit_hash TEXT DEFAULT '',
            created_at TEXT,
            launched_at TEXT,
            completed_at TEXT
        );
        CREATE TABLE comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER,
            author TEXT,
            text TEXT,
            image_url TEXT DEFAULT '',
            created_at TEXT
        );
    """)
    return conn


# ---------------------------------------------------------------------------
# (a) Analizar con IA: propuesta + pasos + skills + protocolo
# ---------------------------------------------------------------------------
def test_load_skills_catalog_reads_real_index():
    catalog = load_skills_catalog()
    names = {s["name"] for s in catalog}
    assert len(catalog) >= 4
    assert "03_Gestion_Proyecto" in names
    assert "06_Alineacion_GitHub_OneNote" in names


def test_build_task_proposal_has_all_four_sections_and_skills():
    prompt = (
        "Actualizar la sincronización de OneNote y GitHub según la skill 06, "
        "añadir endpoint en app/main.py y botón en app/static/js/app.js con tests."
    )
    prop = build_task_proposal(prompt, project_folder=str(PROJECT_ROOT))
    md = prop["markdown"]

    assert "## 1. Propuesta y Estrategia Técnica" in md
    assert "## 2. Plan de Pasos Secuenciales" in md
    assert "## 3. Skills Globales Aplicables" in md
    assert "## 4. Protocolo Obligatorio de Actualización y Cierre" in md

    skill_names = [s["name"] for s in prop["skills"]]
    assert "03_Gestion_Proyecto" in skill_names
    assert "06_Alineacion_GitHub_OneNote" in skill_names

    assert len(prop["steps"]) >= 3
    assert "app/main.py" in prop["files"]
    assert "app/static/js/app.js" in prop["files"]
    assert "docs/PROCESO_PROYECTO.md" in md
    assert "OneNote" in md
    assert "NotebookLM" in md
    assert "origin main" in md

    sections = extract_proposal_sections(md)
    assert set(["strategy", "steps", "skills", "protocol"]).issubset(sections.keys())


def test_smart_breakdown_includes_ai_proposal():
    res = smart_breakdown_task("Añadir informe en Telegram y actualizar docs/PROCESO_PROYECTO.md")
    assert "proposal" in res
    assert "## 2. Plan de Pasos Secuenciales" in res["proposal"]["markdown"]


# ---------------------------------------------------------------------------
# (b) Resumen Final rico: generación, enlaces clicables y persistencia en DB
# ---------------------------------------------------------------------------
def test_build_and_persist_final_summary_with_clickable_links():
    conn = _make_temp_db()
    conn.execute(
        "INSERT INTO projects (id, name, folder_path) VALUES (?, ?, ?)",
        ("gestion_proyectos", "Proyecto Robot Gestion", str(PROJECT_ROOT)),
    )
    proposal = build_task_proposal("Mejorar resumen final y Telegram", project_folder=str(PROJECT_ROOT))["markdown"]
    conn.execute("""
        INSERT INTO tasks (
            id, project_id, title, description, status, notified_stages,
            milestone_result, ai_proposal, created_at, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        307, "gestion_proyectos", "Mejorar Analizar con IA y Resumen Final",
        "Evolucionar el flujo completo de creación, seguimiento y cierre.",
        "completed", "plan,development,validation",
        "Implementado flujo completo con 12 tests PASS.",
        proposal, "2026-12-04T18:00:00", "2026-12-04T19:00:00",
    ))
    conn.execute(
        "INSERT INTO comments (task_id, author, text, created_at) VALUES (?, 'Hito', ?, ?)",
        (307, "[20%] 💡 Plan: Estrategia definida", "2026-12-04T18:10:00"),
    )
    conn.execute(
        "INSERT INTO comments (task_id, author, text, created_at) VALUES (?, 'Hito', ?, ?)",
        (307, "[50%] ⚙️ Desarrollo: Cambios en backend y UI", "2026-12-04T18:30:00"),
    )
    conn.execute(
        "INSERT INTO comments (task_id, author, text, created_at) VALUES (?, 'Hito', ?, ?)",
        (307, "[80%] 🧪 Validación: Ejecutando pytest", "2026-12-04T18:50:00"),
    )
    conn.commit()

    fake_changes = {
        "has_git": True,
        "remote_url": "https://github.com/Guivila-GVL/Robot_Organizador",
        "commit_hash": "abcdef1234567890",
        "commit_short": "abcdef1",
        "commit_subject": "feat(hito): Mejorar Analizar con IA y Resumen Final",
        "commit_url": "https://github.com/Guivila-GVL/Robot_Organizador/commit/abcdef1234567890",
        "commits": [{"hash": "abcdef1234567890", "subject": "feat(hito): Mejorar Analizar con IA y Resumen Final"}],
        "files": [
            {"path": "app/services/ai_proposal.py", "additions": 120, "deletions": 0, "status": "A"},
            {"path": "app/static/js/app.js", "additions": 45, "deletions": 5, "status": "M"},
        ],
        "pending_files": [],
    }

    with patch("app.services.final_summary.collect_task_changes", return_value=fake_changes):
        res = generate_and_persist_final_summary(
            307,
            agent_output="12 passed in 0.85s",
            result_text="Implementado Analizar con IA y Resumen Final.",
            conn=conn,
        )

    assert res["success"] is True
    md = res["markdown"]
    assert "### 📝 Petición original" in md
    assert "### 🧠 Propuesta, pasos planificados y skills" in md
    assert "### 📊 Trazabilidad de fases" in md
    assert "20% 💡 Plan" in md
    assert "50% ⚙️ Desarrollo" in md
    assert "80% 🧪 Validación" in md
    assert "100% 🏁 Cierre" in md
    assert "file:///" in md
    assert "https://github.com/Guivila-GVL/Robot_Organizador/blob/abcdef1234567890/app/services/ai_proposal.py" in md
    assert "12 passed in 0.85s" in md

    row = conn.execute("SELECT final_summary FROM tasks WHERE id = 307").fetchone()
    assert row["final_summary"] == md
    comment = conn.execute(
        "SELECT text FROM comments WHERE task_id = 307 AND author = ?", (FINAL_SUMMARY_AUTHOR,)
    ).fetchone()
    assert comment is not None and comment["text"] == md

    # Idempotencia: persistir otra vez no duplica el comentario «Resumen Final»
    persist_final_summary(conn, 307, md + "\n")
    count = conn.execute(
        "SELECT COUNT(*) FROM comments WHERE task_id = 307 AND author = ?", (FINAL_SUMMARY_AUTHOR,)
    ).fetchone()[0]
    assert count == 1
    conn.close()


def test_extract_test_results():
    hits = extract_test_results("pytest: 14 passed, 1 warning in 1.12s", "tests unitarios PASS")
    assert any("14 passed" in h for h in hits)


# ---------------------------------------------------------------------------
# (c) Telegram enriquecido al cierre (4.096 chars max)
# ---------------------------------------------------------------------------
def test_telegram_rich_completion_message_and_limit():
    changes = {
        "has_git": True,
        "commit_hash": "1234567890abcdef",
        "commit_short": "1234567",
        "commit_subject": "feat(hito): Analizar con IA y Resumen Final",
        "commit_url": "https://github.com/Guivila-GVL/Robot_Organizador/commit/1234567890abcdef",
        "files": [
            {"path": f"app/mod_{i}.py", "additions": 10 + i, "deletions": 2, "status": "M"}
            for i in range(15)
        ],
    }
    msg = build_rich_completion_message(
        project_name="Proyecto Robot Gestion",
        task_title="Mejorar Analizar con IA",
        result_text="Se ha implementado la propuesta IA y el resumen final.\n" + ("Detalle técnico. " * 400),
        changes=changes,
        protocol_summary="📋 <b>Protocolo:</b> Docs ✅ · OneNote ✅ · Git ✅",
        task_id=307,
        tests=["12 passed in 0.90s"],
    )
    assert len(msg) <= TELEGRAM_MAX_CHARS
    assert "Proyecto Robot Gestion" in msg
    assert "1234567" in msg
    assert "app/mod_0.py" in msg
    assert "12 passed in 0.90s" in msg

    files_block = format_changed_files_for_telegram(changes, max_files=5)
    assert "5" not in files_block or "10 archivos más" in files_block
    assert len(truncate_telegram_html("<b>" + ("a" * 5000) + "</b>")) <= TELEGRAM_MAX_CHARS


# ---------------------------------------------------------------------------
# (d) Presencia de ganchos en UI (index.html, app.js, style.css)
# ---------------------------------------------------------------------------
def test_ui_hooks_for_ai_proposal_and_final_summary():
    index_html = (PROJECT_ROOT / "app" / "templates" / "index.html").read_text(encoding="utf-8")
    app_js = (PROJECT_ROOT / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
    style_css = (PROJECT_ROOT / "app" / "static" / "css" / "style.css").read_text(encoding="utf-8")

    assert 'id="btnAnalyzeWithAI"' in index_html
    assert 'id="formProposal"' in index_html
    assert 'id="proposalSkillsChips"' in index_html
    assert "analyzeTaskWithAI" in app_js
    assert "renderMarkdownLite" in app_js
    assert "task-final-summary" in style_css
