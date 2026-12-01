import os
import re
import sys
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_HEX_RE = re.compile(r"^[0-9a-fA-F]{6,40}$")


def _normalize_text(text: str) -> str:
    if not text:
        return ""
    s = text.strip().lower().replace('"', "'")
    return re.sub(r"\s+", " ", s)


def _parse_iso_naive(dt_str: Optional[str]) -> Optional[datetime]:
    if not dt_str:
        return None
    try:
        s = dt_str.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except Exception:
        return None


def _normalize_git_base_url(git_url: Optional[str]) -> Optional[str]:
    if not git_url:
        return None
    base = git_url.strip().rstrip("/")
    if base.endswith(".git"):
        base = base[:-4]
    return base or None


def build_change_links(
    git_url: Optional[str],
    onenote_url: Optional[str],
    commit_hash: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    base = _normalize_git_base_url(git_url)
    clean_hash = (commit_hash or "").strip()
    if clean_hash and not _HEX_RE.match(clean_hash):
        clean_hash = ""
    return {
        "git_url": base,
        "commit_url": f"{base}/commit/{clean_hash}" if (base and clean_hash) else None,
        "commits_url": f"{base}/commits/main" if base else None,
        "docs_hitos_url": f"{base}/blob/main/docs/REGISTRO_HITOS.md" if base else None,
        "onenote_url": (onenote_url or "").strip() or None,
    }


def get_recent_git_commits(project_folder: Optional[str], max_count: int = 200) -> List[Dict[str, Any]]:
    if not project_folder or not os.path.isdir(os.path.join(project_folder, ".git")):
        return []
    try:
        res = subprocess.run(
            [
                "git",
                "log",
                f"-n{max(1, min(int(max_count), 500))}",
                "--date=iso-strict",
                "--numstat",
                "--format=__COMMIT__%n%H%x1f%h%x1f%aI%x1f%an%x1f%s",
            ],
            cwd=project_folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode != 0 or not res.stdout:
            return []

        commits: List[Dict[str, Any]] = []
        current: Optional[Dict[str, Any]] = None
        lines = res.stdout.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            if line == "__COMMIT__":
                if current is not None:
                    commits.append(current)
                i += 1
                if i >= len(lines):
                    break
                parts = lines[i].split("\x1f")
                if len(parts) >= 5:
                    current = {
                        "hash": parts[0].strip(),
                        "short_hash": parts[1].strip(),
                        "date": parts[2].strip(),
                        "author": parts[3].strip(),
                        "subject": parts[4].strip(),
                        "files": [],
                        "files_changed": 0,
                        "insertions": 0,
                        "deletions": 0,
                    }
                else:
                    current = None
            elif current is not None and "\t" in line:
                stat_parts = line.split("\t", 2)
                if len(stat_parts) == 3:
                    ins_raw, del_raw, path = stat_parts
                    ins = int(ins_raw) if ins_raw.isdigit() else 0
                    dels = int(del_raw) if del_raw.isdigit() else 0
                    current["files"].append({
                        "path": path.strip(),
                        "insertions": ins,
                        "deletions": dels,
                    })
                    current["files_changed"] += 1
                    current["insertions"] += ins
                    current["deletions"] += dels
            i += 1
        if current is not None:
            commits.append(current)
        return commits
    except Exception:
        return []


def match_task_to_commit(task: Dict[str, Any], commits: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    stored_hash = (task.get("commit_hash") or "").strip()
    if stored_hash:
        for c in commits:
            if c["hash"].startswith(stored_hash) or stored_hash.startswith(c["short_hash"]):
                return c
        return {
            "hash": stored_hash,
            "short_hash": stored_hash[:7],
            "date": task.get("completed_at") or "",
            "author": "",
            "subject": task.get("title") or "",
            "files": [],
            "files_changed": 0,
            "insertions": 0,
            "deletions": 0,
        }

    if not commits:
        return None

    norm_title = _normalize_text(task.get("title") or "")
    task_dt = _parse_iso_naive(task.get("completed_at"))

    if norm_title and len(norm_title) >= 6:
        title_matches = []
        for c in commits:
            norm_subj = _normalize_text(c.get("subject") or "")
            if norm_title in norm_subj:
                is_hito = "feat(hito):" in norm_subj or "[protocolo-completado]" in norm_subj
                c_dt = _parse_iso_naive(c.get("date"))
                delta = abs((c_dt - task_dt).total_seconds()) if (c_dt and task_dt) else 999999999
                title_matches.append((0 if is_hito else 1, delta, c))
        if title_matches:
            title_matches.sort(key=lambda item: (item[0], item[1]))
            return title_matches[0][2]

    # Fallback: closest protocol commit within ±20 minutes of completed_at
    if task_dt is not None:
        best_c = None
        best_delta = 1200.0  # 20 minutes
        for c in commits:
            norm_subj = _normalize_text(c.get("subject") or "")
            if "feat(hito):" not in norm_subj and "[protocolo-completado]" not in norm_subj:
                continue
            c_dt = _parse_iso_naive(c.get("date"))
            if c_dt is None:
                continue
            delta = abs((c_dt - task_dt).total_seconds())
            if delta <= best_delta:
                best_delta = delta
                best_c = c
        if best_c is not None:
            return best_c

    return None


def get_commit_diff_detail(
    project_folder: Optional[str],
    commit_hash: Optional[str],
    max_diff_lines: int = 260,
) -> Dict[str, Any]:
    clean_hash = (commit_hash or "").strip()
    if not project_folder or not clean_hash or not _HEX_RE.match(clean_hash):
        return {"has_commit": False, "error": "No hay commit Git asociado a este cambio."}
    if not os.path.isdir(os.path.join(project_folder, ".git")):
        return {"has_commit": False, "error": "El proyecto no tiene repositorio Git local."}

    try:
        meta_res = subprocess.run(
            ["git", "show", "--no-patch", "--date=iso-strict", "--format=%H%x1f%h%x1f%aI%x1f%an%x1f%s", clean_hash],
            cwd=project_folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        if meta_res.returncode != 0 or not meta_res.stdout.strip():
            return {"has_commit": False, "error": "Commit no encontrado en el repositorio local."}

        parts = meta_res.stdout.strip().splitlines()[0].split("\x1f")
        full_hash = parts[0] if len(parts) > 0 else clean_hash
        short_hash = parts[1] if len(parts) > 1 else clean_hash[:7]
        commit_date = parts[2] if len(parts) > 2 else ""
        commit_author = parts[3] if len(parts) > 3 else ""
        commit_subject = parts[4] if len(parts) > 4 else ""

        numstat_res = subprocess.run(
            ["git", "show", "--numstat", "--format=", full_hash],
            cwd=project_folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        files: List[Dict[str, Any]] = []
        total_ins = 0
        total_del = 0
        for line in (numstat_res.stdout or "").splitlines():
            if "\t" not in line:
                continue
            sp = line.split("\t", 2)
            if len(sp) == 3:
                ins = int(sp[0]) if sp[0].isdigit() else 0
                dels = int(sp[1]) if sp[1].isdigit() else 0
                files.append({"path": sp[2].strip(), "insertions": ins, "deletions": dels})
                total_ins += ins
                total_del += dels

        patch_res = subprocess.run(
            ["git", "show", "--format=", "--patch", "--no-color", full_hash],
            cwd=project_folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=CREATE_NO_WINDOW,
        )
        diff_lines = (patch_res.stdout or "").splitlines()
        total_diff_lines = len(diff_lines)
        truncated = total_diff_lines > max_diff_lines
        diff_text = "\n".join(diff_lines[:max_diff_lines])

        return {
            "has_commit": True,
            "commit_hash": full_hash,
            "commit_short": short_hash,
            "commit_date": commit_date,
            "commit_author": commit_author,
            "commit_subject": commit_subject,
            "files": files,
            "files_changed": len(files),
            "insertions": total_ins,
            "deletions": total_del,
            "diff_text": diff_text,
            "truncated": truncated,
            "total_diff_lines": total_diff_lines,
        }
    except Exception as e:
        return {"has_commit": False, "error": str(e)}
