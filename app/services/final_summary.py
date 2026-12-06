"""
Resumen Final de Implementación (ciclo de vida completo de la tarea).

- Extrae del repositorio los cambios reales de la tarea (commits desde su lanzamiento,
  commit del protocolo, `git show --numstat`, cambios pendientes en el árbol de trabajo).
- Construye un bloque Markdown con: petición original, propuesta/pasos/skills, trazabilidad
  de fases (20% → 50% → 80% → 100%), resumen implementado, ficheros con enlaces clicables
  (`file:///` + GitHub), commit, validación/tests y salida final del agente.
- Lo persiste en la tarea (columna `final_summary` + comentario «Resumen Final»).
"""
import os
import re
import sys
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import quote

FINAL_SUMMARY_AUTHOR = "Resumen Final"
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_NOISE_PATTERNS = [
    r"\.log$", r"\.db$", r"\.db-journal$", r"\.pyc$", r"(^|/)__pycache__/", r"^data/quota_refresh\.json$",
    r"(^|/)\.pytest_cache/", r"(^|/)node_modules/",
]


def _is_noise(path: str) -> bool:
    p = path.replace("\\", "/")
    return any(re.search(pat, p) for pat in _NOISE_PATTERNS)


def _git(args: List[str], cwd: str, timeout: int = 8) -> str:
    try:
        res = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, creationflags=CREATE_NO_WINDOW)
        return res.stdout if res.returncode == 0 else ""
    except Exception:
        return ""


def normalize_github_url(remote: str) -> str:
    r = (remote or "").strip()
    if not r:
        return ""
    m = re.match(r"^git@([^:]+):(.+?)(?:\.git)?$", r)
    if m:
        return f"https://{m.group(1)}/{m.group(2)}"
    r = re.sub(r"^https?://[^@/]+@", "https://", r)
    if r.endswith(".git"):
        r = r[:-4]
    return r.rstrip("/") if r.startswith("http") else ""


def file_uri(project_folder: str, rel_path: str) -> str:
    full = os.path.join(project_folder, rel_path).replace("\\", "/")
    return "file:///" + quote(full.lstrip("/"), safe="/:._-()")


def _parse_numstat(text: str) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {}
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        add, dele, path = parts
        if " => " in path:  # renombrados: quedarnos con el destino
            path = re.sub(r"\{[^}]*=> ([^}]*)\}", r"\1", path)
            path = path.split(" => ")[-1]
        try:
            a = int(add) if add != "-" else 0
            d = int(dele) if dele != "-" else 0
        except ValueError:
            continue
        cur = out.setdefault(path, {"additions": 0, "deletions": 0})
        cur["additions"] += a
        cur["deletions"] += d
    return out


def collect_task_changes(project_folder: str, since_iso: Optional[str] = None,
                         commit_hash: Optional[str] = None, max_commits: int = 15) -> Dict[str, Any]:
    """Obtiene los cambios reales asociados a la tarea desde el repositorio Git del proyecto."""
    result: Dict[str, Any] = {
        "has_git": False, "commit_hash": "", "commit_short": "", "commit_subject": "", "commit_url": "",
        "remote_url": "", "commits": [], "files": [], "pending_files": [],
    }
    if not project_folder or not os.path.isdir(os.path.join(project_folder, ".git")):
        return result
    result["has_git"] = True
    result["remote_url"] = normalize_github_url(_git(["remote", "get-url", "origin"], project_folder).strip())

    commits: List[Dict[str, str]] = []
    if since_iso:
        log_out = _git(["log", f"--since={since_iso[:19]}", f"-n{max_commits}", "--format=%H%x1f%s"], project_folder)
        for line in log_out.splitlines():
            if "\x1f" in line:
                h, s = line.split("\x1f", 1)
                commits.append({"hash": h.strip(), "subject": s.strip()})
    if commit_hash and commit_hash not in [c["hash"] for c in commits]:
        subj = _git(["log", "-1", "--format=%s", commit_hash], project_folder).strip()
        if subj:
            commits.insert(0, {"hash": commit_hash, "subject": subj})

    files: Dict[str, Dict[str, Any]] = {}
    for c in commits:
        stat = _parse_numstat(_git(["show", "--numstat", "--format=", c["hash"]], project_folder))
        c["files_changed"] = str(len(stat))
        for path, st in stat.items():
            if _is_noise(path):
                continue
            cur = files.setdefault(path, {"path": path, "additions": 0, "deletions": 0, "status": "M"})
            cur["additions"] += st["additions"]
            cur["deletions"] += st["deletions"]
        # Estado A (creado) / D (eliminado)
        for line in _git(["show", "--name-status", "--format=", c["hash"]], project_folder).splitlines():
            parts = line.split("\t")
            if len(parts) >= 2 and parts[-1] in files and parts[0][:1] in ("A", "D"):
                files[parts[-1]]["status"] = parts[0][:1]

    pending: List[Dict[str, Any]] = []
    for line in _git(["status", "--porcelain"], project_folder).splitlines():
        if len(line) < 4:
            continue
        code = line[:2].strip() or "M"
        path = line[3:].strip().strip('"')
        if " -> " in path:
            path = path.split(" -> ")[-1]
        if _is_noise(path) or path.endswith("/"):
            continue
        pending.append({"path": path, "status": "A" if code in ("??", "A") else code[:1]})

    result["commits"] = commits
    result["files"] = sorted(files.values(), key=lambda f: f["path"])
    result["pending_files"] = pending
    head = commits[0] if commits else None
    if head:
        result["commit_hash"] = head["hash"]
        result["commit_short"] = head["hash"][:7]
        result["commit_subject"] = head["subject"]
        if result["remote_url"]:
            result["commit_url"] = f"{result['remote_url']}/commit/{head['hash']}"
    return result


def all_changed_files(changes: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Ficheros committeados de la tarea + pendientes (sin duplicados)."""
    seen = set()
    out: List[Dict[str, Any]] = []
    for f in (changes.get("files") or []) + (changes.get("pending_files") or []):
        if f["path"] in seen:
            continue
        seen.add(f["path"])
        out.append(f)
    return out


def extract_test_results(*texts: str) -> List[str]:
    """Detecta resultados de tests (pytest/unittest/PASS) en la salida del agente o el comentario de cierre."""
    found: List[str] = []
    joined = "\n".join(t for t in texts if t)
    patterns = [
        r"\b\d+\s+passed(?:,\s*\d+\s+\w+)*(?:\s+in\s+[\d\.]+s)?",
        r"Ran\s+\d+\s+tests?\s+in\s+[\d\.]+s",
        r"\b\d+\s*/\s*\d+\s+(?:tests?\s+)?PASS\w*",
        r"\btests?\s+(?:unitarios\s+)?(?:PASS|OK)\b[^\n\.]{0,60}",
    ]
    for pat in patterns:
        for m in re.finditer(pat, joined, re.IGNORECASE):
            val = m.group(0).strip()
            if val not in found:
                found.append(val)
    return found[:5]


_STATUS_LABEL = {"A": "🆕 creado", "M": "✏️ modificado", "D": "🗑️ eliminado", "R": "🔀 renombrado"}


def _phase_trace(task: Dict[str, Any], comments: List[Dict[str, Any]]) -> List[str]:
    stages = set(s.strip() for s in (task.get("notified_stages") or "").split(",") if s.strip())
    phases = [("plan", 20, "💡 Plan"), ("development", 50, "⚙️ Desarrollo"), ("validation", 80, "🧪 Validación")]
    lines: List[str] = []
    for key, pct, label in phases:
        detail, when = "", ""
        for c in comments:
            txt = c.get("text") or ""
            if txt.startswith(f"[{pct}%]") or (c.get("author") == "Hito" and label.split(" ")[1] in txt):
                detail = re.sub(r"^\[\d+%\]\s*", "", txt)
                detail = re.sub(r"^[^:]{0,20}:\s*", "", detail) if c.get("author") == "Hito" else detail
                when = (c.get("created_at") or "")[:16].replace("T", " ")
                break
        done = key in stages or bool(detail)
        mark = "✅" if done else "⬜"
        extra = f" · {when}" if when else ""
        body = f" — {detail[:220]}" if detail else ""
        lines.append(f"- {mark} **{pct}% {label}**{extra}{body}")
    closed = task.get("status") == "completed"
    when = (task.get("completed_at") or "")[:16].replace("T", " ")
    lines.append(f"- {'✅' if closed else '⬜'} **100% 🏁 Cierre**{(' · ' + when) if when else ''} — Protocolo (Docs, OneNote, NotebookLM, Git, Skills, Telegram)")
    return lines


def build_final_summary_markdown(task: Dict[str, Any], comments: List[Dict[str, Any]], changes: Dict[str, Any],
                                 agent_output: str = "", result_text: str = "") -> str:
    project_folder = task.get("project_folder") or ""
    remote = changes.get("remote_url") or ""
    ref = changes.get("commit_hash") or "main"
    md: List[str] = [f"## 📘 Resumen Final de Implementación — #{task.get('id')} {task.get('title', '')}", ""]

    md += ["### 📝 Petición original", (task.get("description") or task.get("title") or "").strip()[:1500], ""]

    prop_model = (task.get("proposed_model") or "").strip()
    sel_model = (task.get("selected_model") or prop_model).strip()
    model_reason = (task.get("model_selection_reason") or "").strip()
    if prop_model or sel_model:
        md.append("### 🤖 Motor IA (Propuesta y Selección)")
        if prop_model and sel_model and prop_model != sel_model:
            md.append(f"- **Motor seleccionado para ejecución:** `{sel_model}` _(✏️ modificado manualmente; motor propuesto por IA: `{prop_model}`)_")
        else:
            md.append(f"- **Motor propuesto y ejecutado:** `{sel_model or prop_model}` _(✨ propuesto automáticamente tras analizar la tarea)_")
        if model_reason:
            md.append(f"- **Análisis de complejidad y ahorro:** {model_reason}")
        md.append("")

    proposal = (task.get("ai_proposal") or "").strip()
    if proposal:
        try:
            from app.services.ai_proposal import extract_proposal_sections
            sec = extract_proposal_sections(proposal)
        except Exception:
            sec = {}
        md.append("### 🧠 Propuesta, pasos planificados y skills")
        if sec.get("strategy"):
            md += [sec["strategy"][:700], ""]
        if sec.get("steps"):
            md += ["**Pasos planificados:**", sec["steps"][:1200], ""]
        if sec.get("skills"):
            md += ["**Skills seleccionadas:**", sec["skills"][:800], ""]
        if not sec:
            md += [proposal[:1500], ""]

    md += ["### 📊 Trazabilidad de fases"] + _phase_trace(task, comments) + [""]

    implemented = (result_text or task.get("milestone_result") or "").strip()
    summary_engine = "gemini/local"
    files = all_changed_files(changes)
    try:
        from app.services.external_llm import call_external_chat_completion
        files_hint = ", ".join(f["path"] for f in files[:12]) or "sin archivos detectados"
        ext_res = call_external_chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": "Resume de forma técnica y concisa en español (máx 4 frases) qué se ha implementado, usando solo los datos proporcionados.",
                },
                {
                    "role": "user",
                    "content": (
                        f"Tarea: #{task.get('id')} {task.get('title', '')}\n"
                        f"Resultado base: {implemented[:1200]}\n"
                        f"Archivos modificados: {files_hint}\n"
                        f"Salida agente: {(agent_output or '')[-800:]}"
                    ),
                },
            ],
            temperature=0.2,
            max_tokens=300,
            timeout=15,
        )
        if ext_res.get("success") and (ext_res.get("content") or "").strip():
            ext_text = ext_res["content"].strip()
            summary_engine = ext_res.get("engine_label") or ext_res.get("provider") or "external"
            implemented = f"{ext_text}\n\n{implemented}" if implemented else ext_text
    except Exception:
        summary_engine = "gemini/local"

    md += ["### ✅ Qué se ha implementado", implemented[:2000] or "_Sin resumen técnico registrado._", ""]

    md.append(f"### 📂 Archivos creados / modificados ({len(files)})")
    if files:
        for f in files[:40]:
            label = _STATUS_LABEL.get(f.get("status", "M"), "✏️ modificado")
            stats = f" (+{f['additions']}/-{f['deletions']})" if "additions" in f else " (pendiente de commit)"
            local = f"[`{f['path']}`]({file_uri(project_folder, f['path'])})" if project_folder else f"`{f['path']}`"
            gh = f" · [GitHub ↗]({remote}/blob/{ref}/{quote(f['path'])})" if remote and f.get("status") != "D" else ""
            md.append(f"- {label} {local}{stats}{gh}")
        if len(files) > 40:
            md.append(f"- … y {len(files) - 40} archivos más")
    else:
        md.append("- _No se detectaron cambios de código en el repositorio para esta tarea._")
    md.append("")

    md.append("### 🔀 Commit")
    if changes.get("commit_hash"):
        c_link = f"[`{changes['commit_short']}`]({changes['commit_url']})" if changes.get("commit_url") else f"`{changes['commit_short']}`"
        md.append(f"- {c_link} · {changes.get('commit_subject', '')}")
        for c in (changes.get("commits") or [])[1:6]:
            link = f"[`{c['hash'][:7]}`]({remote}/commit/{c['hash']})" if remote else f"`{c['hash'][:7]}`"
            md.append(f"- {link} · {c.get('subject', '')}")
    else:
        md.append("- ⏳ Commit pendiente (lo genera el protocolo de cierre: `git commit` + `push origin main`).")
    md.append("")

    tests = extract_test_results(agent_output, implemented)
    md.append("### 🧪 Validación / tests")
    md += [f"- {t}" for t in tests] if tests else ["- Ver detalle de validación en el resumen implementado."]
    md.append("")

    if agent_output and agent_output.strip():
        tail = agent_output.strip()[-900:]
        md += ["### 🤖 Salida final del agente", "```", tail, "```", ""]

    md.append(f"_Generado automáticamente el {datetime.now().strftime('%d/%m/%Y %H:%M:%S')} (motor resumen: {summary_engine})_")
    return "\n".join(md)


def persist_final_summary(conn, task_id: int, markdown: str) -> None:
    """Guarda (upsert) el resumen en la columna final_summary y como comentario único «Resumen Final»."""
    try:
        conn.execute("ALTER TABLE tasks ADD COLUMN final_summary TEXT DEFAULT ''")
    except Exception:
        pass
    conn.execute("UPDATE tasks SET final_summary = ? WHERE id = ?", (markdown, task_id))
    conn.execute("DELETE FROM comments WHERE task_id = ? AND author = ?", (task_id, FINAL_SUMMARY_AUTHOR))
    conn.execute(
        "INSERT INTO comments (task_id, author, text, image_url, created_at) VALUES (?, ?, ?, '', ?)",
        (task_id, FINAL_SUMMARY_AUTHOR, markdown, datetime.now().isoformat()),
    )
    conn.commit()


def _load_task(conn, task_id: int) -> Optional[Dict[str, Any]]:
    row = conn.execute("""
        SELECT t.*, p.name as project_name, p.folder_path as project_folder
        FROM tasks t JOIN projects p ON t.project_id = p.id WHERE t.id = ?
    """, (task_id,)).fetchone()
    return dict(row) if row else None


def generate_and_persist_final_summary(task_id: int, commit_hash: Optional[str] = None, agent_output: str = "",
                                       result_text: str = "", conn=None) -> Dict[str, Any]:
    own_conn = conn is None
    if own_conn:
        from app.database import get_db_connection
        conn = get_db_connection()
    try:
        task = _load_task(conn, task_id)
        if not task:
            return {"success": False, "error": f"Tarea {task_id} no encontrada"}
        comments = [dict(c) for c in conn.execute(
            "SELECT * FROM comments WHERE task_id = ? AND author != ? ORDER BY id ASC", (task_id, FINAL_SUMMARY_AUTHOR)
        ).fetchall()]
        if not agent_output:
            agent_output = task.get("agent_output") or ""
        since = task.get("launched_at") or task.get("created_at")
        changes = collect_task_changes(task.get("project_folder") or "", since_iso=since,
                                       commit_hash=commit_hash or task.get("commit_hash") or None)
        md = build_final_summary_markdown(task, comments, changes, agent_output=agent_output, result_text=result_text)
        persist_final_summary(conn, task_id, md)
        return {"success": True, "task_id": task_id, "markdown": md, "changes": changes}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        if own_conn:
            conn.close()


def attach_agent_output(task_id: int, agent_output: str) -> Dict[str, Any]:
    """Tras terminar `agy` en la Cola Global, guarda su salida final y regenera el resumen final."""
    if not agent_output:
        return {"success": False, "error": "Sin salida del agente"}
    from app.database import get_db_connection
    conn = get_db_connection()
    try:
        try:
            conn.execute("ALTER TABLE tasks ADD COLUMN agent_output TEXT DEFAULT ''")
        except Exception:
            pass
        conn.execute("UPDATE tasks SET agent_output = ? WHERE id = ?", (agent_output[-4000:], task_id))
        conn.commit()
        return generate_and_persist_final_summary(task_id, agent_output=agent_output, conn=conn)
    finally:
        conn.close()
