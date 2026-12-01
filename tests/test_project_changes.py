from fastapi.testclient import TestClient
from app.main import app
from app.services.change_tracker import build_change_links, build_change_outcome, match_task_to_commit


def test_build_change_links():
    links = build_change_links(
        "https://github.com/Guivila-GVL/Robot_Organizador.git",
        "https://onedrive.live.com/onenote/test",
        "d78015276fae7c31445d77c02439bf952f77068b",
    )
    assert links["commit_url"] == "https://github.com/Guivila-GVL/Robot_Organizador/commit/d78015276fae7c31445d77c02439bf952f77068b"
    assert links["commits_url"] == "https://github.com/Guivila-GVL/Robot_Organizador/commits/main"
    assert links["docs_hitos_url"] == "https://github.com/Guivila-GVL/Robot_Organizador/blob/main/docs/REGISTRO_HITOS.md"
    assert links["onenote_url"] == "https://onedrive.live.com/onenote/test"


def test_match_task_to_commit_by_title():
    commits = [
        {
            "hash": "d78015276fae7c31445d77c02439bf952f77068b",
            "short_hash": "d780152",
            "date": "2026-12-01T16:42:36+01:00",
            "author": "Guivila-GVL",
            "subject": "feat(hito): Ahí podemos añadir una que sea un seguimiento de cambios o algo así, [protocolo-completado]",
            "files": [{"path": "app/main.py", "insertions": 47, "deletions": 0}],
            "files_changed": 1,
            "insertions": 47,
            "deletions": 0,
        }
    ]
    matched = match_task_to_commit(
        {"title": "Ahí podemos añadir una que sea un seguimiento de cambios o algo así,", "completed_at": "2026-12-01T16:41:27"},
        commits,
    )
    assert matched is not None
    assert matched["short_hash"] == "d780152"


def test_changes_endpoint_links_diff_and_ui():
    c = TestClient(app)
    r = c.get("/api/projects/gestion_proyectos/changes?limit=5")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] == len(d["changes"]) <= 5
    assert d["commits_url"] and "/commits/main" in d["commits_url"]
    assert d["docs_hitos_url"] and "REGISTRO_HITOS.md" in d["docs_hitos_url"]

    matched_task_id = None
    for ch in d["changes"]:
        assert {
            "id", "title", "summary", "solution_summary", "expected_behavior", "user_confirmed",
            "completed_at", "duration_min", "comments",
            "commit_hash", "commit_short", "commit_url", "commits_url", "docs_hitos_url",
            "files_changed", "insertions", "deletions", "files",
        } <= ch.keys()
        assert ch["solution_summary"]
        assert ch["expected_behavior"]
        if ch["commit_url"] and "/commit/" in ch["commit_url"]:
            matched_task_id = ch["id"]

    assert matched_task_id is not None, "Se esperaba al menos una tarea vinculada a su commit real en GitHub"

    r_diff = c.get(f"/api/projects/gestion_proyectos/changes/{matched_task_id}/diff?max_lines=120")
    assert r_diff.status_code == 200
    diff_data = r_diff.json()
    assert diff_data["commit_url"] and "/commit/" in diff_data["commit_url"]
    assert diff_data["git"]["has_commit"] is True
    assert diff_data["git"]["files_changed"] >= 1
    assert "diff --git" in diff_data["git"]["diff_text"]
    assert diff_data["solution_summary"]
    assert diff_data["expected_behavior"]

    # Probar confirmación de cambio (y restaurar estado previo para no ensuciar la BD real)
    prev_confirmed = bool(diff_data.get("user_confirmed"))
    r_conf = c.post(f"/api/projects/gestion_proyectos/changes/{matched_task_id}/confirm", json={"confirmed": True})
    assert r_conf.status_code == 200
    assert r_conf.json()["user_confirmed"] is True
    r_restore = c.post(f"/api/projects/gestion_proyectos/changes/{matched_task_id}/confirm", json={"confirmed": prev_confirmed})
    assert r_restore.status_code == 200
    assert r_restore.json()["user_confirmed"] is prev_confirmed

    html = c.get("/").text
    assert "openProjectChangesModal()" in html and 'id="changesModal"' in html
    assert 'id="changesFilterBar"' in html and "setChangesFilter('pending')" in html
    js = c.get("/static/js/app.js").text
    assert "openProjectChangesModal" in js
    assert "toggleChangeDetail" in js
    assert "confirmProjectChange" in js
    assert "setChangesFilter" in js
    assert "_buildClientChangeOutcome" in js
    assert "Solución implementada" in js
    assert "Qué se debería ver" in js
    assert "_renderColorizedDiff" in js


def test_build_change_outcome_explicit_and_fallback():
    explicit = build_change_outcome(
        {
            "title": "Mi petición",
            "milestone_result": (
                "Solución implementada: Se añadió el botón de confirmar en Seguimiento de Cambios.\n"
                "Qué se debería ver y cómo debería quedar: Al abrir el modal debe verse la solución y el botón Confirmar resultado."
            ),
            "validation": "Verificar que 'Mi petición' funciona correctamente y cumple con el objetivo descrito.",
        }
    )
    assert "botón de confirmar" in explicit["solution_summary"]
    assert "Al abrir el modal debe verse la solución" in explicit["expected_behavior"]

    fallback = build_change_outcome(
        {
            "title": "Mejora UI",
            "milestone_result": "Actualizado el modal de cambios.",
            "validation": "Verificar que 'Mejora UI' funciona correctamente y cumple con el objetivo descrito.",
        },
        matched_commit={"files": [{"path": "app/static/js/app.js", "insertions": 10, "deletions": 2}]},
    )
    assert fallback["solution_summary"] == "Actualizado el modal de cambios"
    assert "interfaz web" in fallback["expected_behavior"]

    single_line = build_change_outcome(
        {
            "title": "Filtro y confirmación",
            "milestone_result": (
                "Solución implementada: Añadido filtro de pendientes y botón de confirmación. "
                "Qué se debería ver y cómo debería quedar: En Seguimiento de Cambios aparecen los bloques de solución y qué se debería ver. "
                "Validación: 4 tests pasando."
            ),
            "validation": "Verificar que 'Filtro y confirmación' funciona correctamente y cumple con el objetivo descrito.",
        }
    )
    assert single_line["solution_summary"] == "Añadido filtro de pendientes y botón de confirmación"
    assert "En Seguimiento de Cambios aparecen" in single_line["expected_behavior"]
    assert "Validación:" not in single_line["expected_behavior"]
