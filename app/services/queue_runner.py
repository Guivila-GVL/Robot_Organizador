import os
import sys
import json
import time
import queue
import shutil
import threading
import subprocess
from datetime import datetime
from typing import Dict, Any, Optional, List

from app.database import get_db_connection
from app.services.execution_queue import (
    get_launched_queue,
    update_task_progress,
    is_synthetic_test_task,
    enqueue_motor_switch_validation_task,
    is_motor_switch_validation_task,
)
from app.services.watchdog_service import (
    get_watchdog_status,
    mark_model_exhausted_hours,
    mark_model_exhausted_from_output,
    reprioritize_models_by_power,
    refresh_quota_snapshot,
    canonical_model_name,
    QUOTA_KEYWORDS
)
from app.services.milestone_checker import check_and_complete_task
from app.services.telegram_service import send_telegram_message, get_setting, set_setting
from app.services.activity_logger import log_activity

AGY_EXE = r"C:\Users\guill\.gemini\bin\agy.exe"
WORKSPACE_ROOT = r"D:\OneDrive\04_Desarrollo_proyectos"

# Timeouts por defecto (en segundos) para ejecución de motores y detección de inactividad
DEFAULT_EXTERNAL_ENGINE_TIMEOUT_S = 10 * 60   # 10 min para motores externos (aider/DeepSeek/OpenRouter/Groq)
DEFAULT_AGY_ENGINE_TIMEOUT_S = 25 * 60        # 25 min para agy.exe (Antigravity)
DEFAULT_INACTIVITY_TIMEOUT_S = 6 * 60         # 6 min sin salida ni cambio de hito/progreso
_PROGRESS_POLL_INTERVAL_S = 10.0              # Frecuencia de sondeo de progreso en DB


def _read_timeout_setting_seconds(setting_key: str, default_seconds: int) -> int:
    """Lee un timeout configurado en minutos desde settings y lo devuelve en segundos."""
    try:
        raw = get_setting(setting_key, "")
        if raw is not None and str(raw).strip() != "":
            mins = float(str(raw).strip().replace(",", "."))
            if mins > 0:
                return max(1, int(round(mins * 60)))
    except Exception:
        pass
    return default_seconds


def is_external_model(model_info: Optional[Dict[str, Any]]) -> bool:
    if not model_info:
        return False
    provider = (model_info.get("provider") or "").lower()
    return bool(model_info.get("is_external") or provider in ("openrouter", "groq", "deepseek", "ollama"))


def get_engine_timeouts(model_info: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
    """Devuelve max_execution_s e inactivity_s aplicables al motor indicado."""
    if is_external_model(model_info):
        max_exec = _read_timeout_setting_seconds("queue_timeout_external_min", DEFAULT_EXTERNAL_ENGINE_TIMEOUT_S)
    else:
        max_exec = _read_timeout_setting_seconds("queue_timeout_agy_min", DEFAULT_AGY_ENGINE_TIMEOUT_S)
    inactivity = _read_timeout_setting_seconds("queue_timeout_inactivity_min", DEFAULT_INACTIVITY_TIMEOUT_S)
    return {
        "max_execution_s": max_exec,
        "inactivity_s": inactivity,
    }

# Preservar el estado singleton del runner entre recargas en caliente (importlib.reload)
# para evitar que un reload borre _loop_thread/_active_task_ids/RUNNER_STATE y permita
# arrancar un segundo hilo worker en paralelo sobre la misma cola.
_runner_lock = globals().get("_runner_lock") or threading.Lock()
_active_process: Optional[subprocess.Popen] = globals().get("_active_process", None)
_loop_thread: Optional[threading.Thread] = globals().get("_loop_thread", None)
_active_task_ids: set = globals().get("_active_task_ids") if isinstance(globals().get("_active_task_ids"), set) else set()


def _claim_task_execution(task_id: int) -> bool:
    with _runner_lock:
        if task_id in _active_task_ids:
            return False
        _active_task_ids.add(task_id)
        return True


def _release_task_execution(task_id: int) -> None:
    with _runner_lock:
        _active_task_ids.discard(task_id)


def _verify_task_runnable(task_id: int) -> Dict[str, Any]:
    """Verifica justo antes de lanzar el worker que la tarea exista, siga en progreso y no sea sintética de test."""
    conn = get_db_connection()
    row = conn.execute("SELECT id, title, status FROM tasks WHERE id = ?", (task_id,)).fetchone()
    conn.close()
    if not row:
        return {"runnable": False, "reason": "deleted"}
    if row["status"] != "in_progress":
        return {"runnable": False, "reason": f"status={row['status']}"}
    if is_synthetic_test_task(row["title"]):
        return {"runnable": False, "reason": "synthetic_test_task"}
    return {"runnable": True, "title": row["title"]}

if "RUNNER_STATE" not in globals() or not isinstance(globals().get("RUNNER_STATE"), dict):
    RUNNER_STATE: Dict[str, Any] = {
        "running": False,
        "stop_requested": False,
        "current_task_id": None,
        "current_task_title": "",
        "current_project_name": "",
        "current_model": "",
        "started_at": None,
        "last_log": "En espera (pulsa ▶️ Avanzar Secuencia para iniciar)",
        "history": [],
        "auto_advance": True,
        "mode": "continuous",
        "paused_by_quota": False
    }


def _set_queue_paused_by_quota(paused: bool) -> None:
    RUNNER_STATE["paused_by_quota"] = bool(paused)
    try:
        set_setting("queue_paused_by_quota", "1" if paused else "0")
    except Exception:
        pass


def is_queue_paused_by_quota() -> bool:
    if RUNNER_STATE.get("paused_by_quota"):
        return True
    try:
        return get_setting("queue_paused_by_quota", "0") == "1"
    except Exception:
        return False


def _format_duration(seconds: float) -> str:
    secs = max(0, int(round(seconds or 0)))
    if secs < 60:
        return f"{secs}s"
    mins, rem_s = divmod(secs, 60)
    if mins < 60:
        return f"{mins}m {rem_s:02d}s"
    hrs, rem_m = divmod(mins, 60)
    return f"{hrs}h {rem_m:02d}m"


_CLI_NOISE_PATTERNS = (
    "warning: --mode auto is not available",
    "root agent idle; waiting for",
)


def _is_cli_noise_line(line: str) -> bool:
    low = (line or "").lower()
    return any(p in low for p in _CLI_NOISE_PATTERNS)


def _log_event(msg: str) -> None:
    line = log_activity("RUNNER", msg)
    RUNNER_STATE["last_log"] = line
    RUNNER_STATE["history"].append(line)
    if len(RUNNER_STATE["history"]) > 60:
        RUNNER_STATE["history"] = RUNNER_STATE["history"][-60:]


def get_runner_status() -> Dict[str, Any]:
    return {
        "running": RUNNER_STATE["running"],
        "stop_requested": RUNNER_STATE["stop_requested"],
        "current_task_id": RUNNER_STATE["current_task_id"],
        "current_task_title": RUNNER_STATE["current_task_title"],
        "current_project_name": RUNNER_STATE["current_project_name"],
        "current_model": RUNNER_STATE["current_model"],
        "started_at": RUNNER_STATE["started_at"],
        "last_log": RUNNER_STATE["last_log"],
        "history": list(RUNNER_STATE["history"][-30:]),
        "agy_available": os.path.exists(AGY_EXE),
        "auto_advance": RUNNER_STATE.get("auto_advance", True),
        "mode": RUNNER_STATE.get("mode", "continuous"),
        "paused_by_quota": is_queue_paused_by_quota(),
        "timeouts_min": {
            "external": round(_read_timeout_setting_seconds("queue_timeout_external_min", DEFAULT_EXTERNAL_ENGINE_TIMEOUT_S) / 60, 1),
            "agy": round(_read_timeout_setting_seconds("queue_timeout_agy_min", DEFAULT_AGY_ENGINE_TIMEOUT_S) / 60, 1),
            "inactivity": round(_read_timeout_setting_seconds("queue_timeout_inactivity_min", DEFAULT_INACTIVITY_TIMEOUT_S) / 60, 1),
        },
    }


def _pick_next_available_model(
    tried_models: List[str],
    preferred_model: Optional[str] = None,
    engine_mode: str = "auto",
    allow_external: bool = True,
    prefer_antigravity: bool = False,
) -> Optional[Dict[str, Any]]:
    from app.services.external_llm import get_available_external_models
    from app.services.model_selector import normalize_engine_mode

    mode = normalize_engine_mode(engine_mode)
    canonical_tried = [canonical_model_name(t) for t in tried_models]
    wd = get_watchdog_status()
    models = wd.get("models", [])
    ext_models = (
        get_available_external_models(check_ollama_live=False)
        if (allow_external and mode in ("auto", "free"))
        else []
    )

    # 0. Si la tarea tiene un motor propuesto/seleccionado y está disponible, usarlo primero
    if preferred_model:
        c_pref = canonical_model_name(preferred_model)
        if c_pref not in canonical_tried:
            if allow_external and not prefer_antigravity and mode in ("auto", "free"):
                for em in ext_models:
                    if canonical_model_name(em["name"]) == c_pref:
                        return em
            if mode in ("auto", "antigravity") or not allow_external:
                for m in models:
                    if canonical_model_name(m["name"]) == c_pref:
                        if not m.get("is_exhausted") and m.get("quota_remaining_pct", 0) > 0:
                            return m
                        break

    # 0.5. En modo 'free', priorizar motores externos gratuitos (salvo si la tarea exige MCP)
    if mode == "free":
        if allow_external:
            for em in ext_models:
                if em.get("is_free", True) and canonical_model_name(em["name"]) not in canonical_tried:
                    return em
            return None

    # 1. En modo 'auto', si hay motores gratuitos o DeepSeek Directo disponibles y aún no probados, usarlos antes de subir si no hay preferido
    if allow_external and not prefer_antigravity and mode == "auto" and not preferred_model:
        for em in ext_models:
            if canonical_model_name(em["name"]) not in canonical_tried:
                return em

    # 2. Motores Antigravity no agotados con cuota razonable (> 10%), priorizando Gemini Low -> Medium -> High -> Claude
    def _agy_pick_order(m: Dict[str, Any]):
        c_name = canonical_model_name(m["name"])
        lvl = (m.get("level") or "Medium").lower()
        is_claude = "claude" in c_name.lower()
        lvl_w = {"low": 0, "medium": 1, "high": 2}.get(lvl, 1)
        return (1 if is_claude else 0, lvl_w, -int(m.get("quota_remaining_pct", 0) or 0))

    healthy_agy = [
        m for m in models
        if canonical_model_name(m["name"]) not in canonical_tried
        and not m.get("is_exhausted")
        and m.get("quota_remaining_pct", 0) > 10
    ]
    if healthy_agy:
        healthy_agy.sort(key=_agy_pick_order)
        return healthy_agy[0]

    # 3. Respaldo Antigravity: cualquier motor no agotado con algo de cuota
    low_agy = [
        m for m in models
        if canonical_model_name(m["name"]) not in canonical_tried
        and not m.get("is_exhausted")
        and m.get("quota_remaining_pct", 0) > 0
    ]
    if low_agy:
        low_agy.sort(key=_agy_pick_order)
        return low_agy[0]

    # 4. Fallback en modo 'auto': si Gemini/Claude están agotados, usar motor externo (gratis o DeepSeek)
    if allow_external and mode == "auto":
        for em in ext_models:
            if canonical_model_name(em["name"]) not in canonical_tried:
                return em
    return None


class RunnerAdapter:
    """Abstracción Multi-Runner para ejecutar una tarea con `agy.exe` o un runner externo CLI."""

    name = "base"

    def build_command(self, prompt: str, model_info: Dict[str, Any], project_folder: str, task: Dict[str, Any]) -> List[str]:
        raise NotImplementedError

    def build_env(self, model_info: Dict[str, Any]) -> Dict[str, str]:
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        return env


class AgyRunnerAdapter(RunnerAdapter):
    name = "agy"

    def build_command(self, prompt: str, model_info: Dict[str, Any], project_folder: str, task: Dict[str, Any]) -> List[str]:
        cli_id = model_info["cli_id"]
        return [
            AGY_EXE,
            "--mode", "auto",
            "--dangerously-skip-permissions",
            "--add-dir", WORKSPACE_ROOT,
            "--model", cli_id,
            f"--print={prompt}",
        ]


class ExternalCliRunnerAdapter(RunnerAdapter):
    """
    Ejecuta tareas de código con OpenRouter :free, Groq o DeepSeek Directo usando `aider` / `opencode`
    si están instalados en PATH, o el runner agéntico integrado `app.services.external_agent_runner`.
    """

    name = "external_cli"

    def __init__(self, cli_bin: Optional[str] = None):
        self.cli_bin = cli_bin or self._detect_external_cli()

    @staticmethod
    def _detect_external_cli() -> str:
        from app.services.external_llm import get_env_var
        custom = get_env_var("EXTERNAL_RUNNER_CMD")
        if custom and shutil.which(custom):
            return custom
        for candidate in ("aider", "opencode"):
            found = shutil.which(candidate)
            if found:
                return found
        return ""

    def build_command(self, prompt: str, model_info: Dict[str, Any], project_folder: str, task: Dict[str, Any]) -> List[str]:
        provider = model_info.get("provider", "openrouter")
        cli_id = model_info.get("cli_id", "qwen/qwen3-coder:free")
        if self.cli_bin:
            base = os.path.basename(self.cli_bin).lower()
            if "aider" in base:
                prefix_map = {
                    "openrouter": "openrouter/",
                    "groq": "groq/",
                    "deepseek": "deepseek/",
                }
                prefix = prefix_map.get(provider, "openrouter/")
                return [
                    self.cli_bin,
                    "--yes-always",
                    "--no-auto-commits",
                    "--model", f"{prefix}{cli_id}",
                    "--message", prompt,
                ]
            if "opencode" in base:
                return [self.cli_bin, "run", "--model", cli_id, prompt]

        return [
            sys.executable,
            "-m", "app.services.external_agent_runner",
            "--provider", provider,
            "--model", cli_id,
            "--workdir", project_folder,
            "--task-id", str(task.get("id") or 0),
            "--prompt", prompt,
        ]

    def build_env(self, model_info: Dict[str, Any]) -> Dict[str, str]:
        env = super().build_env(model_info)
        repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        existing_pp = env.get("PYTHONPATH", "")
        if repo_root not in existing_pp.split(os.pathsep):
            env["PYTHONPATH"] = f"{repo_root}{os.pathsep}{existing_pp}".rstrip(os.pathsep)
        from app.services.external_llm import get_env_var
        for key in ("OPENROUTER_API_KEY", "GROQ_API_KEY", "DEEPSEEK_API_KEY", "DEEPSEEK_MODEL"):
            val = get_env_var(key)
            if val and not env.get(key):
                env[key] = val
        # Aider usa OPENAI_API_BASE / OPENAI_API_KEY para OpenRouter/DeepSeek si procede
        if model_info.get("provider") == "openrouter" and env.get("OPENROUTER_API_KEY"):
            env.setdefault("OPENROUTER_API_KEY", env["OPENROUTER_API_KEY"])
        elif model_info.get("provider") == "deepseek" and env.get("DEEPSEEK_API_KEY"):
            env.setdefault("DEEPSEEK_API_KEY", env["DEEPSEEK_API_KEY"])
            env.setdefault("OPENAI_API_BASE", "https://api.deepseek.com/v1")
            env.setdefault("OPENAI_API_KEY", env["DEEPSEEK_API_KEY"])
        return env


def get_runner_adapter(model_info: Dict[str, Any], task: Optional[Dict[str, Any]] = None) -> RunnerAdapter:
    """Devuelve el RunnerAdapter adecuado según el tipo de motor (Antigravity agy.exe o CLI externo)."""
    provider = (model_info.get("provider") or "").lower()
    if model_info.get("is_external") or provider in ("openrouter", "groq", "deepseek"):
        return ExternalCliRunnerAdapter()
    return AgyRunnerAdapter()


def _attach_agent_output_to_summary(task_id: int, output: str) -> None:
    """Incorpora la salida final de `agy` al Resumen Final de Implementación de la tarea (DB + UI)."""
    if not output:
        return
    try:
        import importlib
        import app.services.final_summary as fs
        if not hasattr(fs, "attach_agent_output"):
            fs = importlib.reload(fs)
        res = fs.attach_agent_output(task_id, output)
        if res.get("success"):
            _log_event(f"📘 Resumen Final de la tarea #{task_id} actualizado con la salida final del agente.")
    except Exception as e:
        _log_event(f"⚠️ No se pudo adjuntar la salida del agente al Resumen Final de #{task_id}: {e}")


def _build_headless_prompt(
    task: Dict[str, Any],
    switched_from_models: Optional[List[Dict[str, str]]] = None,
) -> str:
    folder = task.get("folder_path") or WORKSPACE_ROOT
    val_text = task.get("validation") or task.get("milestone_description") or task.get("milestone_target") or "Funcionamiento técnico validado"
    target_info = f" (Objetivo técnico: `{task['milestone_target']}`)" if task.get("milestone_target") else ""
    proposal = (task.get("ai_proposal") or "").strip()
    proposal_info = (
        f"- Propuesta técnica aprobada (Analizar con IA: estrategia, pasos, skills y protocolo de cierre):\n{proposal[:3500]}\n"
        if proposal else ""
    )
    switch_block = ""
    if switched_from_models:
        prev_desc = ", ".join(
            f"{m.get('model', '?')} ({m.get('reason', 'cambio de motor')})"
            for m in switched_from_models
        )
        switch_block = (
            f"\n⚠️ ATENCIÓN — RELEVO DE MOTOR EN CURSO:\n"
            f"Esta tarea se inició previamente con: {prev_desc}, y ha cambiado a tu motor actual.\n"
            f"- ANTES de empezar a editar, revisa el estado actual del proyecto en `{folder}` (`git status`, `git diff` y archivos recientes) "
            f"para detectar cualquier cambio parcial o trabajo a medias del motor anterior.\n"
            f"- Asegúrate de completar TODO el alcance original sin omitir ningún requisito y valida el resultado completo.\n"
        )
    return (
        f"Ejecuta de principio a fin la siguiente tarea del proyecto '{task['project_name']}' "
        f"ubicado en `{folder}`:\n\n"
        f"- ID Tarea: {task['id']}\n"
        f"- Título: {task['title']}\n"
        f"- Descripción / Prompt: {task.get('description') or task['title']}\n"
        f"- Validación (Cómo se va a validar): {val_text}{target_info}\n"
        f"{proposal_info}"
        f"{switch_block}\n"
        f"Reglas de ejecución obligatorias:\n"
        f"1. Implementa los cambios necesarios en `{folder}` y valida el resultado ejecutando pruebas reales acordes a: `{val_text}`.\n"
        f"2. IMPORTANTE: NO detengas ni reinicies el servidor FastAPI del puerto 8002 (`pythonw.exe` / `uvicorn` de RobotOrganizador), "
        f"porque ese proceso aloja el ejecutor de la Cola Global que te está supervisando.\n"
        f"3. Durante la ejecución, reporta avances obligatorios por Telegram a `http://127.0.0.1:8002/api/tasks/{task['id']}/progress` (urllib PATCH):\n"
        f"   - Hito 1 (~20%): {{\"progress_pct\": 20, \"stage\": \"plan\", \"current_step\": \"Ya se ha pensado en cómo implementarlo: [diseño/estrategia]\"}}\n"
        f"   - Hito 2 (~50%): {{\"progress_pct\": 50, \"stage\": \"development\", \"current_step\": \"Comienza el desarrollo: [cambios en código]\"}}\n"
        f"   - Hito 3 (~80%): {{\"progress_pct\": 80, \"stage\": \"validation\", \"current_step\": \"Ha acabado el desarrollo y ahora comienza la validación: [pruebas]\"}}\n"
        f"4. Al terminar y verificar que todo funciona según la validación definida, CIERRA la tarea llamando por HTTP POST a "
        f"`http://127.0.0.1:8002/api/tasks/{task['id']}/check` con JSON `{{\"force_status\": \"completed\", \"comment\": \"Solución implementada: [qué se ha hecho y cómo funciona]. Qué se debería ver y cómo debería quedar: [qué debe comprobar el usuario para confirmarlo]. Validación: [pruebas ejecutadas y resultado].\"}}` "
        f"y devuelve un resumen conciso."
    )


def _terminate_process(proc: Any) -> None:
    """Termina limpiamente un subproceso y fuerza kill() si no responde en unos segundos."""
    if proc is None:
        return
    try:
        if proc.poll() is not None:
            return
    except Exception:
        return
    try:
        proc.terminate()
    except Exception:
        pass
    try:
        proc.wait(timeout=3)
        return
    except Exception:
        pass
    try:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=2)
    except Exception:
        pass


def _get_task_progress_marker(task_id: int) -> Optional[tuple]:
    """Lee un marcador ligero del progreso/hito actual de la tarea en DB para detectar actividad."""
    try:
        conn = get_db_connection()
        row = conn.execute(
            "SELECT progress_pct, current_step, stage FROM tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        conn.close()
        if row:
            return (row["progress_pct"], row["current_step"], row["stage"])
    except Exception:
        pass
    return None


def _run_single_task_with_model(
    task: Dict[str, Any],
    model_info: Dict[str, Any],
    switched_from_models: Optional[List[Dict[str, str]]] = None,
    max_execution_s: Optional[int] = None,
    inactivity_s: Optional[int] = None,
) -> Dict[str, Any]:
    global _active_process

    task_id = task["id"]
    preflight = _verify_task_runnable(task_id)
    if not preflight.get("runnable"):
        _log_event(f"⏭️ Omitiendo tarea #{task_id} en pre-flight ({preflight.get('reason')}).")
        return {
            "returncode": 0,
            "skipped": True,
            "skip_reason": preflight.get("reason"),
            "quota_error": False,
            "invalid_model": False,
            "output": ""
        }

    model_name = canonical_model_name(model_info["name"])
    cli_id = model_info["cli_id"]
    project_folder = task.get("folder_path") or WORKSPACE_ROOT
    if not os.path.exists(project_folder):
        project_folder = WORKSPACE_ROOT

    RUNNER_STATE["current_model"] = model_name
    _log_event(f"🚀 Ejecutando tarea #{task_id} con motor: {model_name} ({cli_id})")

    # Notificar por Telegram el arranque de la nueva tarea con hora exacta y motor
    start_time_str = datetime.now().strftime("%H:%M:%S (%d/%m/%Y)")
    try:
        from app.services.telegram_service import notify_task_started
        notify_task_started(
            project_name=task["project_name"],
            task_title=task["title"],
            task_id=task_id,
            model_name=model_name,
            started_at=start_time_str
        )
        conn = get_db_connection()
        conn.execute("""
            UPDATE tasks
            SET notified_stages = CASE
                WHEN notified_stages IS NULL OR notified_stages = '' THEN 'started'
                WHEN notified_stages NOT LIKE '%started%' THEN notified_stages || ',started'
                ELSE notified_stages
            END
            WHERE id = ?
        """, (task_id,))
        conn.commit()
        conn.close()
    except Exception as _e_tg:
        _log_event(f"Aviso Telegram al arrancar tarea #{task_id}: {_e_tg}")

    update_task_progress(
        task_id=task_id,
        progress_pct=max(10, task.get("progress_pct") or 10),
        current_step=f"⚡ Ejecutando con {model_name}...",
        note=f"Worker autónomo iniciado con motor {model_name}.",
        author="Cola Global",
        stage="started",
        notify_telegram=False
    )

    prompt = _build_headless_prompt(task, switched_from_models=switched_from_models)
    adapter = get_runner_adapter(model_info, task)
    cmd = adapter.build_command(prompt, model_info, project_folder, task)

    try:
        timeouts = get_engine_timeouts(model_info)
        eff_max_exec_s = max_execution_s if max_execution_s is not None else timeouts["max_execution_s"]
        eff_inactivity_s = inactivity_s if inactivity_s is not None else timeouts["inactivity_s"]

        creation_flags = 0x08000000  # CREATE_NO_WINDOW
        sub_env = adapter.build_env(model_info)
        proc = subprocess.Popen(
            cmd,
            cwd=project_folder,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=creation_flags,
            env=sub_env
        )
        _active_process = proc
        output_lines: List[str] = []
        start_ts = time.time()
        last_activity_ts = start_ts
        last_progress_poll_ts = start_ts
        last_progress_marker = _get_task_progress_marker(task_id)
        RUNNER_STATE["task_started_at"] = datetime.now().isoformat()

        line_q: "queue.Queue[Optional[str]]" = queue.Queue()

        def _stdout_reader() -> None:
            try:
                if proc.stdout:
                    for raw_line in proc.stdout:
                        line_q.put(raw_line)
            except Exception:
                pass
            finally:
                line_q.put(None)

        reader_thread = threading.Thread(target=_stdout_reader, daemon=True)
        reader_thread.start()

        stream_eof = False
        timeout_reason: Optional[str] = None
        timeout_detail: str = ""

        while True:
            try:
                item = line_q.get(timeout=0.5)
                if item is None:
                    stream_eof = True
                else:
                    clean_ln = item.strip()
                    if clean_ln:
                        last_activity_ts = time.time()
                        output_lines.append(clean_ln)
                        if not _is_cli_noise_line(clean_ln):
                            _log_event(f"[{model_name}] {clean_ln[:140]}")
            except queue.Empty:
                pass

            if RUNNER_STATE["stop_requested"]:
                _terminate_process(proc)
                break

            now_ts = time.time()
            if now_ts - last_progress_poll_ts >= _PROGRESS_POLL_INTERVAL_S:
                last_progress_poll_ts = now_ts
                cur_marker = _get_task_progress_marker(task_id)
                if cur_marker is not None and cur_marker != last_progress_marker:
                    last_progress_marker = cur_marker
                    last_activity_ts = now_ts

            elapsed_now = now_ts - start_ts
            if eff_max_exec_s and elapsed_now > eff_max_exec_s:
                timeout_reason = "execution_timeout"
                timeout_detail = f"superó el tiempo máximo ({_format_duration(eff_max_exec_s)})"
                _log_event(
                    f"⏱️ Timeout máximo de ejecución ({_format_duration(eff_max_exec_s)}) superado en tarea #{task_id} "
                    f"con {model_name}. Terminando subproceso..."
                )
                _terminate_process(proc)
                break

            inactivity_now = now_ts - last_activity_ts
            if eff_inactivity_s and inactivity_now > eff_inactivity_s:
                timeout_reason = "inactivity_timeout"
                timeout_detail = f"inactividad sin cambios ni salida durante {_format_duration(eff_inactivity_s)}"
                _log_event(
                    f"💤 Timeout de inactividad ({_format_duration(eff_inactivity_s)}) en tarea #{task_id} "
                    f"con {model_name}. Terminando subproceso..."
                )
                _terminate_process(proc)
                break

            if stream_eof and line_q.empty():
                break
            if proc.poll() is not None and stream_eof and line_q.empty():
                break

        if timeout_reason is not None:
            elapsed_s = int(time.time() - start_ts)
            _active_process = None
            full_output = "\n".join(output_lines)
            return {
                "returncode": -1,
                "quota_error": False,
                "invalid_model": False,
                "timeout_error": True,
                "timeout_reason": timeout_reason,
                "timeout_detail": timeout_detail,
                "elapsed_s": elapsed_s,
                "output": full_output[-1200:] if full_output else timeout_detail,
            }

        rc = proc.wait(timeout=30)
        elapsed_s = int(time.time() - start_ts)
        _active_process = None
        full_output = "\n".join(output_lines)
        lower_out = full_output.lower()

        # Solo es error de cuota si el proceso falló (rc != 0) Y la salida contiene indicadores reales de error de cuota
        is_quota_err = (rc != 0) and any(k in lower_out for k in QUOTA_KEYWORDS)
        is_invalid_model = (rc != 0) and (
            "invalid model selection" in lower_out or "not recognized as a known model" in lower_out
        )
        return {
            "returncode": rc,
            "quota_error": is_quota_err,
            "invalid_model": is_invalid_model,
            "timeout_error": False,
            "elapsed_s": elapsed_s,
            "output": full_output[-1200:] if full_output else ""
        }
    except Exception as e:
        _active_process = None
        return {
            "returncode": -1,
            "quota_error": False,
            "output": str(e)
        }


def _runner_loop() -> None:
    global _loop_thread
    this_thread = threading.current_thread()
    last_dedup_logged_task_id: Optional[int] = None
    try:
        _log_event("🔄 Worker Autónomo de Cola Global iniciado (Modo Continuo activo).")
        while not RUNNER_STATE["stop_requested"]:
            # Si otro hilo tomó el rol de worker oficial, salir limpiamente sin duplicar ejecución ni spamear logs
            if _loop_thread is not None and _loop_thread is not this_thread and _loop_thread.is_alive():
                _log_event("🧹 Worker duplicado detectado: cerrando hilo redundante de forma limpia.")
                break

            queue_data = get_launched_queue()
            tasks = queue_data.get("tasks", [])
            if not tasks:
                _log_event("🏁 Todas las tareas de la Cola Global han finalizado con éxito.")
                try:
                    send_telegram_message("🏁 <b>Cola Global Completada:</b> Se han ejecutado con éxito todas las tareas de la secuencia.")
                except Exception:
                    pass
                break

            task = tasks[0]
            task_id = task["id"]

            preflight = _verify_task_runnable(task_id)
            if not preflight.get("runnable"):
                _log_event(f"⏭️ Tarea #{task_id} descartada antes de arrancar ({preflight.get('reason')}).")
                time.sleep(0.5)
                continue

            if not _claim_task_execution(task_id):
                # Si este hilo no es el worker principal, terminar inmediatamente para no quedarse en bucle
                if _loop_thread is not this_thread:
                    _log_event(f"🧹 Hilo secundario detenido: la tarea #{task_id} ya pertenece al worker activo.")
                    break
                # Si sí es el hilo principal pero la tarea ya está reclamada, avisar solo 1 vez por tarea (sin spam)
                if last_dedup_logged_task_id != task_id:
                    _log_event(f"⏭️ Deduplicación activa: la tarea #{task_id} ya está siendo ejecutada por otro worker.")
                    last_dedup_logged_task_id = task_id
                time.sleep(2.0)
                continue
            last_dedup_logged_task_id = None

            RUNNER_STATE["current_task_id"] = task_id
            RUNNER_STATE["current_task_title"] = task["title"]
            RUNNER_STATE["current_project_name"] = task["project_name"]

            tried_models: List[str] = []
            switched_from_models: List[Dict[str, str]] = []
            task_finished = False

            try:
                # Determinar motor adecuado para esta tarea (seleccionado por usuario o propuesto por complejidad)
                from app.services.model_selector import recommend_model_for_task, requires_mcp_tools
                needs_mcp = requires_mcp_tools(task)
                engine_mode = (task.get("engine_mode") or "auto").strip().lower()
                raw_selected = (task.get("selected_model") or task.get("proposed_model") or "").strip()
                if raw_selected:
                    preferred_model = canonical_model_name(raw_selected)
                    _log_event(f"🎯 Motor asignado para tarea #{task_id}: {preferred_model} (modo: {engine_mode}).")
                else:
                    rec = recommend_model_for_task(task, prefer_available=True, engine_mode=engine_mode)
                    preferred_model = rec["proposed_model"]
                    _log_event(f"🧠 Motor propuesto automáticamente para tarea #{task_id}: {preferred_model} ({rec['reason']}).")

                prefer_antigravity_next = False
                while not RUNNER_STATE["stop_requested"]:
                    pick_kwargs: Dict[str, Any] = {
                        "preferred_model": preferred_model,
                        "engine_mode": engine_mode,
                    }
                    if needs_mcp:
                        pick_kwargs["allow_external"] = False
                    if prefer_antigravity_next:
                        pick_kwargs["prefer_antigravity"] = True
                    model_info = _pick_next_available_model(tried_models, **pick_kwargs)
                    if not model_info:
                        _log_event("⏳ Todos los motores disponibles están agotados (429). Deteniendo cola.")
                        update_task_progress(
                            task_id,
                            current_step="⏳ Pausada: todos los motores agotados temporalmente",
                            note="Todos los motores configurados alcanzaron límite 429.",
                            author="Cola Global"
                        )
                        try:
                            send_telegram_message("⚠️ <b>Cola Global Pausada:</b> Todos los motores configurados están temporalmente sin cuota (429).")
                        except Exception:
                            pass
                        _set_queue_paused_by_quota(True)
                        RUNNER_STATE["stop_requested"] = True
                        break

                    tried_models.append(model_info["name"])
                    res = _run_single_task_with_model(
                        task,
                        model_info,
                        switched_from_models=switched_from_models,
                    )

                    if res.get("skipped"):
                        task_finished = True
                        break

                    if RUNNER_STATE["stop_requested"]:
                        _log_event("⏹️ Ejecución detenida manualmente por el usuario.")
                        break

                    if res.get("quota_error"):
                        switched_from_models.append({
                            "model": model_info["name"],
                            "reason": "cuota agotada (429)",
                        })
                        _log_event(f"⚠️ {model_info['name']} alcanzó límite de cuota (429). Saltando al siguiente motor...")
                        reset_dt = mark_model_exhausted_from_output(model_info["name"], res.get("output", ""))
                        try:
                            reprioritize_models_by_power(reason=f"429 {model_info['name']}")
                        except Exception:
                            pass
                        from datetime import timezone
                        now_u = datetime.now(timezone.utc)
                        rem_secs = max(0, int((reset_dt - now_u).total_seconds()))
                        days = rem_secs // 86400
                        hrs = (rem_secs % 86400) // 3600
                        mins = (rem_secs % 3600) // 60
                        reset_desc = f"{days}d {hrs}h" if days > 0 else (f"{hrs}h {mins:02d}m" if hrs > 0 else f"{mins}m")
                        next_m = _pick_next_available_model(tried_models)
                        if next_m:
                            try:
                                send_telegram_message(
                                    f"🔀 <b>Salto Automático de Motor:</b>\n"
                                    f"• Agotado: <b>{model_info['name']}</b> (⏳ Renueva en {reset_desc})\n"
                                    f"• Continuando con: <b>{next_m['name']}</b> ({next_m['quota_remaining_pct']}%)"
                                )
                            except Exception:
                                pass
                        continue

                    if res.get("invalid_model"):
                        _log_event(f"⚠️ Motor {model_info['name']} retirado/inválido en agy CLI. Saltando automáticamente al siguiente motor...")
                        continue

                    if res.get("timeout_error"):
                        t_detail = res.get("timeout_detail") or "tiempo máximo superado"
                        was_external = is_external_model(model_info)
                        if was_external:
                            prefer_antigravity_next = True
                        switched_from_models.append({
                            "model": model_info["name"],
                            "reason": t_detail,
                        })
                        next_pick_kwargs: Dict[str, Any] = {
                            "preferred_model": None,
                            "engine_mode": engine_mode,
                        }
                        if needs_mcp:
                            next_pick_kwargs["allow_external"] = False
                        if prefer_antigravity_next:
                            next_pick_kwargs["prefer_antigravity"] = True
                        next_m = _pick_next_available_model(tried_models, **next_pick_kwargs)
                        if next_m:
                            _log_event(
                                f"⏱️ Escalado automático por timeout en tarea #{task_id}: "
                                f"{model_info['name']} ({t_detail}) → {next_m['name']}."
                            )
                            try:
                                send_telegram_message(
                                    f"⏱️ <b>Escalado Automático por Timeout:</b>\n"
                                    f"• Tarea: <b>#{task_id}</b> {task['title']}\n"
                                    f"• Superó el tiempo máximo con: <b>{model_info['name']}</b> ({t_detail})\n"
                                    f"• Reintentando automáticamente con: <b>{next_m['name']}</b>"
                                )
                            except Exception:
                                pass
                            preferred_model = None
                            continue

                        from app.services.execution_queue import pause_task
                        _log_event(
                            f"⚠️ Tarea #{task_id} superó el tiempo máximo con {model_info['name']} y no quedan más motores disponibles. "
                            f"Apartando tarea para revisión..."
                        )
                        update_task_progress(
                            task_id,
                            current_step=f"⏱️ Pausada por timeout ({model_info['name']})",
                            note=f"Superó el tiempo máximo ({t_detail}) y no hay otro motor disponible.",
                            author="Cola Global"
                        )
                        pause_task(task_id)
                        try:
                            send_telegram_message(
                                f"⏱️ <b>Tarea #{task_id} Pausada por Timeout:</b>\n"
                                f"• Proyecto: {task['project_name']}\n"
                                f"• Tarea: {task['title']}\n"
                                f"• Motor: <b>{model_info['name']}</b> ({t_detail})\n"
                                f"• Sin motores alternativos disponibles."
                            )
                        except Exception:
                            pass
                        task_finished = True
                        break

                    if res.get("returncode") == 0:
                        # Comprobar si la tarea sigue abierta; si sí, cerrarla con el protocolo oficial
                        conn = get_db_connection()
                        row = conn.execute("SELECT status FROM tasks WHERE id = ?", (task_id,)).fetchone()
                        conn.close()

                        if row and row["status"] != "completed":
                            summary = res.get("output") or f"Tarea completada automáticamente por {model_info['name']}."
                            _log_event(f"📋 Ejecutando protocolo de cierre para tarea #{task_id}...")
                            update_task_progress(task_id, 95, "📋 Ejecutando protocolo de cierre (Docs, OneNote, Git, Telegram)...")
                            check_and_complete_task(
                                task_id=task_id,
                                comment=f"Completada automáticamente vía Cola Global ({model_info['name']}):\n{summary[-500:]}",
                                force_status="completed"
                            )
                        else:
                            try:
                                refresh_quota_snapshot(reason=f"fin tarea #{task_id}", reprioritize=True)
                            except Exception:
                                pass
                        # Guardar la salida final del agente en el Resumen Final de Implementación de la tarea
                        _attach_agent_output_to_summary(task_id, res.get("output") or "")
                        dur_str = _format_duration(res.get("elapsed_s", 0))
                        _log_event(f"✅ Tarea #{task_id} completada en {dur_str} ({model_info['name']}).")

                        # Si hubo cambio de motor durante la ejecución, añadir tarea de validación integral con el último motor
                        if switched_from_models and not is_motor_switch_validation_task(task):
                            try:
                                val_res = enqueue_motor_switch_validation_task(
                                    original_task=task,
                                    switched_from_models=switched_from_models,
                                    last_model_name=model_info["name"],
                                )
                                if val_res.get("success"):
                                    val_id = val_res["validation_task_id"]
                                    _log_event(
                                        f"🔍 Cambio de motor en #{task_id}: añadida tarea de validación #{val_id} "
                                        f"al frente de la Cola Global con {val_res['selected_model']}."
                                    )
                                    try:
                                        send_telegram_message(
                                            f"🔍 <b>Validación Post-Cambio de Motor Añadida:</b>\n"
                                            f"• Tarea original: <b>#{task_id}</b> {task['title']}\n"
                                            f"• Motores: <code>{val_res['engine_chain']}</code>\n"
                                            f"• Nueva tarea de revisión: <b>#{val_id}</b> asignada a <b>{val_res['selected_model']}</b> "
                                            f"al frente de la Cola Global."
                                        )
                                    except Exception:
                                        pass
                            except Exception as _e_val:
                                _log_event(f"⚠️ No se pudo crear tarea de validación post-cambio de motor para #{task_id}: {_e_val}")
                        
                        # Verificación inmediata de siguientes tareas para avance continuo sin pausas
                        next_q = get_launched_queue()
                        remaining = next_q.get("tasks", [])
                        if remaining:
                            nxt = remaining[0]
                            nxt_model = nxt.get("selected_model") or nxt.get("proposed_model") or model_info["name"]
                            _log_event(f"🔄 Comienza la siguiente tarea: #{nxt['id']} [{nxt['project_name']}] {nxt['title'][:55]} (motor: {nxt_model})...")
                        task_finished = True
                        break
                    else:
                        _log_event(f"⚠️ Motor {model_info['name']} devolvió código {res.get('returncode')}. Probando respaldo...")
                        # Si falló por error de modelo/red distinto de 429, intentar con el siguiente motor una vez
                        if len(tried_models) < 2:
                            switched_from_models.append({
                                "model": model_info["name"],
                                "reason": f"fallo de ejecución (rc={res.get('returncode')})",
                            })
                            continue

                        # Para evitar bloquear la cola completa, apartar esta tarea a pendientes y continuar con la siguiente
                        from app.services.execution_queue import pause_task
                        _log_event(f"⚠️ Tarea #{task_id} apartada para revisión tras fallar motor {model_info['name']}. Continuando con la siguiente tarea de la cola...")
                        update_task_progress(
                            task_id,
                            current_step=f"⚠️ Revisión manual requerida ({model_info['name']})",
                            note=f"Error en ejecución automática: {res.get('output', '')[:250]}",
                            author="Cola Global"
                        )
                        pause_task(task_id)
                        try:
                            send_telegram_message(
                                f"⚠️ <b>Tarea #{task_id} Pausada por Incidencia:</b>\n"
                                f"• Proyecto: {task['project_name']}\n"
                                f"• Tarea: {task['title']}\n"
                                f"• Detalle: Fallo en motor {model_info['name']}.\n"
                                f"🔄 <b>Continuando automáticamente</b> con la siguiente tarea de la cola..."
                            )
                        except Exception:
                            pass
                        task_finished = True
                        break
            finally:
                _release_task_execution(task_id)

            if not task_finished and RUNNER_STATE["stop_requested"]:
                break
            time.sleep(1)

    finally:
        with _runner_lock:
            if _loop_thread is None or threading.current_thread() is _loop_thread:
                _loop_thread = None
                RUNNER_STATE["running"] = False
                RUNNER_STATE["stop_requested"] = False
                RUNNER_STATE["current_task_id"] = None
                RUNNER_STATE["current_task_title"] = ""
                RUNNER_STATE["current_project_name"] = ""
                RUNNER_STATE["current_model"] = ""


def start_queue_runner() -> Dict[str, Any]:
    global _loop_thread
    with _runner_lock:
        from app.services.external_llm import has_any_external_provider
        if not os.path.exists(AGY_EXE) and not has_any_external_provider():
            return {"success": False, "error": f"No se encontró el CLI de Antigravity en {AGY_EXE} ni motores externos configurados"}

        if RUNNER_STATE["running"] or (_loop_thread is not None and _loop_thread.is_alive()):
            RUNNER_STATE["running"] = True
            return {"success": True, "already_running": True, "status": get_runner_status()}

        q = get_launched_queue()
        if not q.get("tasks"):
            return {"success": False, "error": "No hay tareas 'En Progreso' en la Cola Global para ejecutar."}

        RUNNER_STATE["running"] = True
        RUNNER_STATE["stop_requested"] = False
        _set_queue_paused_by_quota(False)
        RUNNER_STATE["started_at"] = datetime.now().isoformat()
        RUNNER_STATE["history"] = []
        _log_event(f"▶️ Lanzando ejecución automática de {len(q['tasks'])} tarea(s) en secuencia...")

        t = threading.Thread(target=_runner_loop, daemon=True)
        _loop_thread = t
        t.start()

        return {"success": True, "started": True, "status": get_runner_status()}


def stop_queue_runner() -> Dict[str, Any]:
    global _active_process
    with _runner_lock:
        if not RUNNER_STATE["running"]:
            return {"success": True, "was_running": False, "status": get_runner_status()}

        RUNNER_STATE["stop_requested"] = True
        _set_queue_paused_by_quota(False)
        _log_event("⏸️ Cola Global puesta en pausa por el usuario.")
        try:
            send_telegram_message("⏸️ <b>Cola Global Pausada:</b> Ejecución detenida manualmente. Las tareas restantes quedan en cola a la espera de que pulses ▶️ Avanzar.")
        except Exception:
            pass

        if _active_process and _active_process.poll() is None:
            try:
                _active_process.terminate()
            except Exception:
                pass
        return {"success": True, "stopping": True, "status": get_runner_status()}

