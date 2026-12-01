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


_GENERIC_VALIDATION_RE = re.compile(
    r"^verificar que\s+['\"].*?['\"]\s+funciona correctamente y cumple con el objetivo descrito\.?$",
    re.IGNORECASE,
)

_EXPECTED_SECTION_RE = re.compile(
    r"(?:^|\n|\.\s+)(?:qu[eé]\s+se\s+deber[ií]a\s+ver(?:\s+y\s+c[oó]mo\s+deber[ií]a\s+quedar)?|c[oó]mo\s+deber[ií]a\s+quedar|resultado\s+esperado)\s*:\s*(.+?)(?=(?:(?:\n|\.\s+)\s*(?:validaci[oó]n|pruebas|soluci[oó]n\s+implementada)\s*:|$))",
    re.IGNORECASE | re.DOTALL,
)

_SOLUTION_SECTION_RE = re.compile(
    r"(?:^|\n|\.\s+)(?:soluci[oó]n\s+implementada|lo\s+que\s+se\s+ha\s+implementado)\s*:\s*(.+?)(?=(?:(?:\n|\.\s+)\s*(?:qu[eé]\s+se\s+deber[ií]a\s+ver(?:\s+y\s+c[oó]mo\s+deber[ií]a\s+quedar)?|c[oó]mo\s+deber[ií]a\s+quedar|resultado\s+esperado|validaci[oó]n|pruebas)\s*:|$))",
    re.IGNORECASE | re.DOTALL,
)


def _infer_observable_cues(files: List[Dict[str, Any]]) -> List[str]:
    """Deriva pistas observables concretas a partir de los archivos tocados en el commit."""
    cues: List[str] = []
    paths = [str(f.get("path") or "").lower() for f in (files or [])]
    if any("templates/" in p or "static/js/" in p or "static/css/" in p or p.endswith((".html", ".jsx", ".tsx", ".vue")) for p in paths):
        cues.append("en la interfaz web se refleja el cambio visual e interactivo sin errores en consola")
    if any("main.py" in p or "routes" in p or "api" in p for p in paths):
        cues.append("los endpoints API responden con los datos actualizados y código HTTP 200")
    if any("services/" in p or "database.py" in p for p in paths):
        cues.append("la lógica de negocio/persistencia aplica el nuevo comportamiento de forma estable")
    if any("tests/" in p or "test_" in p for p in paths):
        cues.append("la batería de tests automatizados pasa sin regresiones")
    if any("docs/" in p or p.endswith(".md") for p in paths):
        cues.append("la documentación técnica del proyecto queda actualizada")
    return cues


def build_change_outcome(
    task: Dict[str, Any],
    matched_commit: Optional[Dict[str, Any]] = None,
    comments: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, str]:
    """Construye la descripción orientada a resultado: solución implementada y qué se debería ver."""
    raw_result = (task.get("milestone_result") or "").strip()
    if not raw_result and comments:
        raw_result = (comments[-1].get("text") or "").strip()

    # Limpiar posibles bloques de protocolo pegados al comentario final
    clean_result = re.split(r"\n\s*📋\s*<b>Protocolo Verificado", raw_result, maxsplit=1)[0].strip()

    solution_summary = ""
    expected_behavior = ""

    if clean_result:
        sol_match = _SOLUTION_SECTION_RE.search(clean_result)
        exp_match = _EXPECTED_SECTION_RE.search(clean_result)
        if sol_match:
            solution_summary = sol_match.group(1).strip()
        if exp_match:
            expected_behavior = exp_match.group(1).strip()

        if not solution_summary:
            # Quitar la sección de "Qué se debería ver..." si estaba embebida para no duplicar
            stripped = _EXPECTED_SECTION_RE.sub("", clean_result).strip().rstrip(".")
            solution_summary = stripped or clean_result

    if not solution_summary:
        files = (matched_commit or {}).get("files") or []
        if files:
            top_files = ", ".join(f.get("path", "") for f in files[:4] if f.get("path"))
            solution_summary = f"Cambios aplicados en {len(files)} archivo(s) ({top_files})."
        else:
            solution_summary = "Tarea completada según el protocolo técnico del proyecto."

    raw_validation = (task.get("validation") or task.get("milestone_description") or "").strip()
    has_specific_validation = bool(raw_validation) and not _GENERIC_VALIDATION_RE.match(raw_validation)

    if not expected_behavior:
        parts: List[str] = []
        if has_specific_validation:
            parts.append(raw_validation.rstrip(".") + ".")
        cues = _infer_observable_cues((matched_commit or {}).get("files") or [])
        if cues:
            parts.append("Deberías comprobar que " + "; ".join(cues) + ".")
        elif not parts:
            parts.append("Deberías comprobar en la aplicación y en el commit enlazado que el comportamiento descrito en la solución funciona y queda guardado correctamente.")
        expected_behavior = " ".join(parts)

    return {
        "solution_summary": solution_summary,
        "expected_behavior": expected_behavior,
    }
