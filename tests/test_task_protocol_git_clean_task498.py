import os
from unittest.mock import MagicMock, patch

from app.services import task_protocol


def test_execution_order_regenerates_status_before_git_push(tmp_path):
    """Verifica que refresh_project_status_safe se ejecute ANTES de commit_and_push_git."""
    call_order = []

    with (
        patch.object(task_protocol, "update_project_docs", return_value={"success": True}),
        patch.object(task_protocol, "sync_onenote_project", return_value={"success": True}),
        patch.object(task_protocol, "sync_notebooklm_project", return_value={"success": True}),
        patch(
            "app.services.project_status.refresh_project_status_safe",
            side_effect=lambda pid: call_order.append(("status", pid)) or {"ok": True},
        ),
        patch.object(
            task_protocol,
            "commit_and_push_git",
            side_effect=lambda folder, title: call_order.append(("git", folder))
            or {"success": True, "commit_done": True, "push_done": True},
        ),
        patch.object(
            task_protocol,
            "review_skills_adherence",
            return_value={"success": True, "skills_applied": []},
        ),
    ):
        res = task_protocol.execute_automated_task_completion_protocol(
            task={
                "project_folder": str(tmp_path),
                "project_name": "Demo",
                "project_id": "demo_proj",
                "title": "Tarea 498",
            },
            milestone_result="OK",
        )

    assert res["success"] is True
    assert call_order == [("status", "demo_proj"), ("git", str(tmp_path))]


def test_ensure_git_index_healthy_repairs_onedrive_dehydration(tmp_path):
    """Verifica que ensure_git_index_healthy repare .git/index si falla con unable to map index file."""
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    index_file = git_dir / "index"
    index_file.write_bytes(b"corrupt")

    commands_run = []

    def fake_run(cmd, **kwargs):
        commands_run.append(cmd)
        mock_res = MagicMock()
        if cmd[:2] == ["git", "status"]:
            mock_res.returncode = 128
            mock_res.stderr = "fatal: unable to map index file"
            mock_res.stdout = ""
        else:
            mock_res.returncode = 0
            mock_res.stderr = ""
            mock_res.stdout = ""
        return mock_res

    with (
        patch.object(task_protocol.subprocess, "run", side_effect=fake_run),
        patch.object(task_protocol.os, "name", "nt"),
    ):
        res = task_protocol.ensure_git_index_healthy(str(tmp_path))

    assert res["healthy"] is True
    assert res["repaired"] is True
    assert ["git", "status", "--short"] in commands_run
    assert ["attrib", "+P", "-U", os.path.join(str(git_dir), "index")] in commands_run
    assert ["git", "reset"] in commands_run


def test_standard_gitignore_includes_logs():
    """Verifica que la plantilla estándar de .gitignore ignore archivos *.log."""
    lines = [line.strip() for line in task_protocol.STANDARD_GITIGNORE_TEMPLATE.splitlines()]
    assert "*.log" in lines
