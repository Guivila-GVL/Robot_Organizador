import os
import re
import json
import glob
import threading
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List
from app.database import get_db_connection
from app.services.telegram_service import send_telegram_message, get_setting, set_setting

BRAIN_DIR = os.path.expanduser(r"~\.gemini\antigravity\brain")

QUOTA_WINDOW_HOURS = 5

# Catálogo oficial de motores verificados en Antigravity (`agy models`)
# power_rank: 1 = máxima potencia/capacidad de razonamiento, mayor número = menor potencia / mayor autonomía
DEFAULT_MODELS_INFO = {
    "Claude Opus 5.5 (Medium)": {
        "cli_id": "claude-opus-5-5-medium",
        "budget": 100,
        "power_rank": 1,
        "category": "Suscripción",
        "level": "Medium",
        "tier": "Claude Opus · Máxima Profundidad"
    },
    "Claude Sonnet 5.5 (Medium)": {
        "cli_id": "claude-sonnet-5-5-medium",
        "budget": 160,
        "power_rank": 2,
        "category": "Suscripción",
        "level": "Medium",
        "tier": "Claude Sonnet · Arquitectura y Código Preciso"
    },
    "Claude Sonnet 5.5 (Low)": {
        "cli_id": "claude-sonnet-5-5-low",
        "budget": 200,
        "power_rank": 3,
        "category": "Suscripción",
        "level": "Low",
        "tier": "Claude Sonnet Low · Código Multi-capa Económico"
    },
    "Gemini 4 Hydrogen (Medium)": {
        "cli_id": "gemini-4-hydrogen-medium",
        "budget": 220,
        "power_rank": 4,
        "category": "Suscripción",
        "level": "Medium",
        "tier": "Gemini 4 Hydrogen · Razonamiento Complejo"
    },
    "Gemini 4 Carbon (Medium)": {
        "cli_id": "gemini-4-carbon-medium",
        "budget": 300,
        "power_rank": 5,
        "category": "Suscripción",
        "level": "Medium",
        "tier": "Gemini 4 Carbon · Equilibrio y Razonamiento"
    },
    "Gemini 4 Neon (High)": {
        "cli_id": "gemini-4-neon-high",
        "budget": 380,
        "power_rank": 6,
        "category": "Suscripción",
        "level": "High",
        "tier": "Gemini 4 Neon High · Alta Capacidad"
    },
    "Gemini 4 Neon (Medium)": {
        "cli_id": "gemini-4-neon-medium",
        "budget": 450,
        "power_rank": 7,
        "category": "Suscripción",
        "level": "Medium",
        "tier": "Gemini 4 Neon Med · Rápido y Alta Autonomía"
    },
    "Gemini 4 Hydrogen (Low)": {
        "cli_id": "gemini-4-hydrogen-low",
        "budget": 550,
        "power_rank": 8,
        "category": "Suscripción",
        "level": "Low",
        "tier": "Gemini 4 Hydrogen Low · Alta Autonomía"
    },
    "Gemini 4 Carbon (Low)": {
        "cli_id": "gemini-4-carbon-low",
        "budget": 580,
        "power_rank": 9,
        "category": "Suscripción",
        "level": "Low",
        "tier": "Gemini 4 Carbon Low · Equilibrio Económico"
    },
    "Gemini 4 Neon (Low)": {
        "cli_id": "gemini-4-neon-low",
        "budget": 620,
        "power_rank": 10,
        "category": "Suscripción",
        "level": "Low",
        "tier": "Gemini 4 Neon Low · Máxima Autonomía Gemini"
    }
}

CLI_TO_CANONICAL_MODEL = {
    "gemini-4-neon-medium": "Gemini 4 Neon (Medium)",
    "gemini-4-neon-low": "Gemini 4 Neon (Low)",
    "gemini-4-neon-high": "Gemini 4 Neon (High)",
    "gemini-4-neon-xhigh": "Gemini 4 Neon (High)",
    "gemini-4-carbon-medium": "Gemini 4 Carbon (Medium)",
    "gemini-4-carbon-high": "Gemini 4 Carbon (Medium)",
    "gemini-4-carbon-low": "Gemini 4 Carbon (Low)",
    "gemini-4-hydrogen-medium": "Gemini 4 Hydrogen (Medium)",
    "gemini-4-hydrogen-high": "Gemini 4 Hydrogen (Medium)",
    "gemini-4-hydrogen-xhigh": "Gemini 4 Hydrogen (Medium)",
    "gemini-4-hydrogen-low": "Gemini 4 Hydrogen (Low)",
    "claude-sonnet-5-5-medium": "Claude Sonnet 5.5 (Medium)",
    "claude-sonnet-5-5-high": "Claude Sonnet 5.5 (Medium)",
    "claude-sonnet-5-5-low": "Claude Sonnet 5.5 (Low)",
    "claude-opus-5-5-medium": "Claude Opus 5.5 (Medium)",
    "claude-opus-5-5-high": "Claude Opus 5.5 (Medium)",
    "claude-opus-5-5-low": "Claude Opus 5.5 (Medium)",
    # Aliases de migración automática de motores retirados por agy CLI
    "gemini-3.8-flash-high": "Gemini 4 Neon (High)",
    "gemini-3.8-flash-medium": "Gemini 4 Neon (Medium)",
    "gemini-3.8-flash-low": "Gemini 4 Hydrogen (Low)",
    "gemini-4-argon-medium": "Gemini 4 Carbon (Medium)",
    "gemini-4-argon-high": "Gemini 4 Carbon (Medium)",
    "gemini-4-argon-low": "Gemini 4 Carbon (Low)",
    "gpt-oss-120b-medium": "Gemini 4 Hydrogen (Medium)"
}

DEFAULT_FALLBACK_SEQUENCE = [
    "Claude Opus 5.5 (Medium)",
    "Claude Sonnet 5.5 (Medium)",
    "Claude Sonnet 5.5 (Low)",
    "Gemini 4 Hydrogen (Medium)",
    "Gemini 4 Carbon (Medium)",
    "Gemini 4 Neon (High)",
    "Gemini 4 Neon (Medium)",
    "Gemini 4 Hydrogen (Low)",
    "Gemini 4 Carbon (Low)",
    "Gemini 4 Neon (Low)"
]


def get_model_power_rank(model_name: str) -> int:
    """Devuelve el ranking de potencia del motor (1 = más potente)."""
    c_name = canonical_model_name(model_name)
    if c_name in DEFAULT_MODELS_INFO:
        return int(DEFAULT_MODELS_INFO[c_name].get("power_rank", 99))
    return 99


def canonical_model_name(model_name: str) -> str:
    """Normaliza cualquier identificador o variante de motor a su nombre canónico oficial activo en agy o externos."""
    if not model_name:
        return "Gemini 4 Neon (Medium)"
    raw = model_name.strip()
    lower = raw.lower()

    try:
        from app.services.external_llm import ALL_EXTERNAL_MODELS
        if raw in ALL_EXTERNAL_MODELS:
            return raw
        for ext_name, meta in ALL_EXTERNAL_MODELS.items():
            if lower == ext_name.lower() or lower == str(meta.get("cli_id", "")).lower():
                return ext_name
        if "qwen3-coder" in lower or "qwen/qwen" in lower:
            return "OpenRouter: Qwen3 Coder (:free)"
        if "deepseek-v4-pro" in lower or "deepseek: v4 pro" in lower:
            return "DeepSeek: V4 Pro"
        if "deepseek-flash" in lower or "deepseek: flash" in lower:
            return "DeepSeek: Flash"
        if "deepseek" in lower:
            return "OpenRouter: DeepSeek R1 (:free)"
        if "groq" in lower or "llama-3.3" in lower:
            return "Groq: Llama 3.3 70B"
    except Exception:
        pass

    if lower in CLI_TO_CANONICAL_MODEL:
        return CLI_TO_CANONICAL_MODEL[lower]
    if raw in DEFAULT_MODELS_INFO:
        return raw

    if "opus" in lower:
        return "Claude Opus 5.5 (Medium)"
    if "sonnet" in lower:
        if "low" in lower:
            return "Claude Sonnet 5.5 (Low)"
        return "Claude Sonnet 5.5 (Medium)"
    if "neon" in lower:
        if "high" in lower or "xhigh" in lower:
            return "Gemini 4 Neon (High)"
        if "low" in lower:
            return "Gemini 4 Neon (Low)"
        return "Gemini 4 Neon (Medium)"
    if "carbon" in lower or "argon" in lower:
        if "low" in lower:
            return "Gemini 4 Carbon (Low)"
        return "Gemini 4 Carbon (Medium)"
    if "hydrogen" in lower or "gpt" in lower:
        if "low" in lower:
            return "Gemini 4 Hydrogen (Low)"
        return "Gemini 4 Hydrogen (Medium)"
    if "low" in lower or "lite" in lower:
        return "Gemini 4 Hydrogen (Low)"
    if "high" in lower:
        return "Gemini 4 Neon (High)"
    if "flash" in lower:
        return "Gemini 4 Neon (Medium)"

    return raw


def _build_conv_to_model_map(window_hours: int = QUOTA_WINDOW_HOURS + 2) -> Dict[str, str]:
    """Asocia conversation_id con su model_id real analizando los encabezados de los logs de agy CLI e IDE."""
    log_dirs = [
        os.path.expanduser(r"~\.gemini\antigravity-cli\log"),
        os.path.expanduser(r"~\.gemini\antigravity\log")
    ]
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=window_hours + 1)).timestamp()
    conv_map: Dict[str, str] = {}
    for ldir in log_dirs:
        if not os.path.exists(ldir):
            continue
        for p in glob.glob(os.path.join(ldir, "cli-*.log")):
            try:
                if os.path.getmtime(p) < cutoff:
                    continue
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    head = f.read(4096)
                    m_model = re.search(r"Model ID\s+([a-zA-Z0-9\.\-_]+)", head)
                    if not m_model:
                        continue
                    cli_id = m_model.group(1).lower()
                    canonical = canonical_model_name(cli_id)
                    f.seek(0)
                    all_text = f.read()
                    for cid in re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", all_text):
                        conv_map[cid] = canonical
            except Exception:
                pass
    return conv_map


def get_cli_id_for_model(model_name: str) -> str:
    c_name = canonical_model_name(model_name)
    if c_name in DEFAULT_MODELS_INFO:
        return DEFAULT_MODELS_INFO[c_name]["cli_id"]
    try:
        from app.services.external_llm import ALL_EXTERNAL_MODELS
        if c_name in ALL_EXTERNAL_MODELS:
            return ALL_EXTERNAL_MODELS[c_name]["cli_id"]
    except Exception:
        pass
    return "gemini-4-neon-medium"


_last_alerted_quota_key: Optional[str] = None

QUOTA_KEYWORDS = [
    "resource_exhausted",
    "quota exceeded",
    "rate limit",
    "429 too many requests",
    "http 429",
    "exhausted your capacity"
]


def _estimate_budget_for_model(model_name: str) -> int:
    c_name = canonical_model_name(model_name)
    if c_name in DEFAULT_MODELS_INFO:
        return DEFAULT_MODELS_INFO[c_name]["budget"]
    lower = c_name.lower()
    if "lite" in lower:
        return 600
    if "flash" in lower:
        return 450
    if any(k in lower for k in ["argon", "pro", "ultra", "opus", "sonnet", "gpt-5"]):
        return 180
    return 300


def _describe_tier_for_model(model_name: str) -> str:
    c_name = canonical_model_name(model_name)
    if c_name in DEFAULT_MODELS_INFO:
        return DEFAULT_MODELS_INFO[c_name]["tier"]
    return "Motor Antigravity"


def parse_reset_duration(text: str) -> Optional[timedelta]:
    """Extrae la duración exacta de renovación reportada por agy CLI o APIs (ej. 'Resets in 89h15m13s')."""
    if not text:
        return None
    m = re.search(
        r"resets?\s+in\s+(?:(\d+)\s*d(?:ays?)?\s*)?(?:(\d+)\s*h(?:ours?)?\s*)?(?:(\d+)\s*m(?:in(?:utes?)?)?\s*)?(?:(\d+)\s*s(?:ec(?:onds?)?)?)?",
        text,
        re.IGNORECASE
    )
    if m:
        days = int(m.group(1) or 0)
        hours = int(m.group(2) or 0)
        mins = int(m.group(3) or 0)
        secs = int(m.group(4) or 0)
        total_seconds = days * 86400 + hours * 3600 + mins * 60 + secs
        if total_seconds > 0:
            return timedelta(seconds=total_seconds)
    return None


def _find_recent_transcripts(max_files: int = 100, window_hours: int = QUOTA_WINDOW_HOURS) -> List[str]:
    search_dirs = [
        os.path.expanduser(r"~\.gemini\antigravity-cli\brain"),
        os.path.expanduser(r"~\.gemini\antigravity\brain")
    ]
    candidates = []
    cutoff_ts = (datetime.now(timezone.utc) - timedelta(hours=window_hours + 1)).timestamp()
    for sdir in search_dirs:
        if os.path.exists(sdir):
            pattern = os.path.join(sdir, "*", ".system_generated", "logs", "transcript.jsonl")
            for p in glob.glob(pattern):
                try:
                    if os.path.getmtime(p) >= cutoff_ts:
                        candidates.append(p)
                except Exception:
                    pass

    if not candidates:
        for sdir in search_dirs:
            if os.path.exists(sdir):
                pattern = os.path.join(sdir, "*", ".system_generated", "logs", "transcript.jsonl")
                candidates.extend(glob.glob(pattern))

    candidates.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return candidates[:max_files]


def _read_jsonl_lines(filepath: str, max_bytes: int = 600000) -> List[Dict[str, Any]]:
    try:
        with open(filepath, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            if size <= max_bytes:
                f.seek(0)
                data = f.read().decode("utf-8", errors="ignore")
                all_raw = data.splitlines()
            else:
                # Leer primeros 64KB para asegurar inclusión del paso 0 (Model Selection y metadatos)
                f.seek(0)
                head_data = f.read(65536).decode("utf-8", errors="ignore")
                head_lines = head_data.splitlines()
                # Leer el final para turnos recientes
                f.seek(size - max_bytes)
                tail_data = f.read().decode("utf-8", errors="ignore")
                tail_lines = tail_data.splitlines()
                all_raw = head_lines + tail_lines

        parsed = []
        seen_keys = set()
        for ln in all_raw:
            ln = ln.strip()
            if not ln:
                continue
            try:
                obj = json.loads(ln)
                k = (obj.get("step_index"), obj.get("type"), obj.get("created_at"))
                if k not in seen_keys:
                    seen_keys.add(k)
                    parsed.append(obj)
            except Exception:
                continue
        return parsed
    except Exception:
        return []


def _parse_iso_utc(ts_str: str) -> Optional[datetime]:
    if not ts_str:
        return None
    try:
        if ts_str.endswith("Z"):
            ts_str = ts_str[:-1] + "+00:00"
        return datetime.fromisoformat(ts_str).astimezone(timezone.utc)
    except Exception:
        return None


def _clean_model_name(raw: str) -> str:
    val = raw.strip()
    val = re.sub(r"\.\s*$", "", val).strip()
    return val


def get_model_sequence(discovered_models: Optional[List[str]] = None) -> List[str]:
    raw = get_setting("model_fallback_sequence", "")
    seq: List[str] = []
    if raw:
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, list):
                seq = [canonical_model_name(str(x).strip()) for x in loaded if str(x).strip()]
        except Exception:
            seq = []

    if not seq:
        seq = list(DEFAULT_FALLBACK_SEQUENCE)

    changed = False
    cleaned_discovered = [canonical_model_name(m) for m in (discovered_models or []) if m]

    for m in DEFAULT_FALLBACK_SEQUENCE + cleaned_discovered:
        c_m = canonical_model_name(m)
        if c_m and c_m.lower() != "none" and c_m not in seq:
            seq.append(c_m)
            changed = True

    # Deduplicar preservando orden
    seen = set()
    deduped = []
    for s in seq:
        c_s = canonical_model_name(s)
        if c_s not in seen:
            seen.add(c_s)
            deduped.append(c_s)
    if deduped != seq:
        seq = deduped
        changed = True

    if changed or not raw:
        set_setting("model_fallback_sequence", json.dumps(seq, ensure_ascii=False))
    return seq


def move_model_in_sequence(model_name: str, direction: str) -> Dict[str, Any]:
    if direction not in ("up", "down"):
        return {"success": False, "error": "Dirección inválida ('up' o 'down')"}

    c_name = canonical_model_name(model_name)
    seq = get_model_sequence()
    if c_name not in seq:
        return {"success": False, "error": f"Motor '{c_name}' no encontrado en la secuencia"}

    idx = seq.index(c_name)
    swap_idx = idx - 1 if direction == "up" else idx + 1
    if 0 <= swap_idx < len(seq):
        seq[idx], seq[swap_idx] = seq[swap_idx], seq[idx]
        set_setting("model_fallback_sequence", json.dumps(seq, ensure_ascii=False))

    return {"success": True, "sequence": seq}


def _get_exhausted_map() -> Dict[str, str]:
    raw = get_setting("model_exhausted_until", "")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            return {}
        now_utc = datetime.now(timezone.utc)
        cleaned: Dict[str, str] = {}
        for k, v in data.items():
            dt = _parse_iso_utc(v)
            if dt and dt > now_utc:
                canon_k = canonical_model_name(k)
                if canon_k in cleaned:
                    prev_dt = _parse_iso_utc(cleaned[canon_k])
                    if prev_dt and dt > prev_dt:
                        cleaned[canon_k] = v
                else:
                    cleaned[canon_k] = v
        if cleaned != data:
            set_setting("model_exhausted_until", json.dumps(cleaned, ensure_ascii=False))
        return cleaned
    except Exception:
        return {}


def _get_exhausted_marked_at_map() -> Dict[str, str]:
    raw = get_setting("model_exhausted_marked_at", "")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _get_known_exhausted_models() -> List[str]:
    raw = get_setting("watchdog_known_exhausted_models", "")
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [canonical_model_name(str(x)) for x in data if str(x).strip()]
    except Exception:
        pass
    return []


def _set_known_exhausted_models(models: List[str]) -> None:
    deduped = sorted({canonical_model_name(m) for m in models if m})
    set_setting("watchdog_known_exhausted_models", json.dumps(deduped, ensure_ascii=False))


def _mark_model_exhausted(model_name: str, reset_dt_utc: datetime) -> None:
    canon = canonical_model_name(model_name)
    ex_map = _get_exhausted_map()
    ex_map[canon] = reset_dt_utc.isoformat()
    set_setting("model_exhausted_until", json.dumps(ex_map, ensure_ascii=False))

    marked_map = _get_exhausted_marked_at_map()
    marked_map[canon] = datetime.now(timezone.utc).isoformat()
    set_setting("model_exhausted_marked_at", json.dumps(marked_map, ensure_ascii=False))

    known = set(_get_known_exhausted_models())
    known.add(canon)
    _set_known_exhausted_models(list(known))


def _clear_model_exhausted(model_name: str) -> None:
    canon = canonical_model_name(model_name)
    ex_map = _get_exhausted_map()
    keys_to_remove = [k for k in ex_map if canonical_model_name(k) == canon or k == model_name]
    if keys_to_remove:
        for k in keys_to_remove:
            del ex_map[k]
        set_setting("model_exhausted_until", json.dumps(ex_map, ensure_ascii=False))

    marked_map = _get_exhausted_marked_at_map()
    marked_keys = [k for k in marked_map if canonical_model_name(k) == canon or k == model_name]
    if marked_keys:
        for k in marked_keys:
            del marked_map[k]
        set_setting("model_exhausted_marked_at", json.dumps(marked_map, ensure_ascii=False))


def clear_model_exhausted(model_name: str) -> None:
    """Función pública para restablecer o desbloquear manualmente la cuota de un motor."""
    _clear_model_exhausted(model_name)


def mark_model_exhausted_hours(model_name: str, hours: int = QUOTA_WINDOW_HOURS) -> None:
    _mark_model_exhausted(model_name, datetime.now(timezone.utc) + timedelta(hours=hours))


def mark_model_exhausted_from_output(model_name: str, output_text: str, default_hours: int = QUOTA_WINDOW_HOURS) -> datetime:
    """Registra el agotamiento de un motor usando la duración exacta reportada por agy (ej. 89h15m) o el valor por defecto."""
    delta = parse_reset_duration(output_text)
    if delta is None:
        delta = timedelta(hours=default_hours)
    reset_dt = datetime.now(timezone.utc) + delta
    _mark_model_exhausted(model_name, reset_dt)
    return reset_dt


def _compute_all_models_metrics(transcripts: List[str], quota_error_active: bool, forced_active_model: Optional[str] = None) -> Dict[str, Any]:
    now_utc = datetime.now(timezone.utc)
    window_start_cutoff = now_utc - timedelta(hours=QUOTA_WINDOW_HOURS)

    conv_model_map = _build_conv_to_model_map(QUOTA_WINDOW_HOURS + 2)
    initial_seq = get_model_sequence()
    default_top_model = initial_seq[0] if initial_seq else DEFAULT_FALLBACK_SEQUENCE[0]
    active_model = canonical_model_name(forced_active_model or default_top_model)
    explicit_model_in_latest_transcript = False
    discovered: List[str] = []
    model_steps: Dict[str, List[datetime]] = {}
    last_response_dt_per_model: Dict[str, datetime] = {}

    # Recorrer del más antiguo al más reciente
    for idx in range(len(transcripts) - 1, -1, -1):
        tpath = transcripts[idx]
        parts = os.path.normpath(tpath).split(os.sep)
        cid = parts[-4] if len(parts) >= 4 else ""
        mtime_utc = datetime.fromtimestamp(os.path.getmtime(tpath), tz=timezone.utc)
        if idx > 0 and mtime_utc < window_start_cutoff:
            continue

        entries = _read_jsonl_lines(tpath, max_bytes=600000)
        # Identificar modelo base de la conversación usando el mapeo de logs agy o fallback activo
        current_conv_model = conv_model_map.get(cid, active_model)
        for e in entries:
            if e.get("type") == "USER_INPUT":
                content = e.get("content", "")
                m = re.search(
                    r"changed setting [`']?Model Selection[`']?\s+from\s+(.*?)\s+to\s+([^\n\r]+?)(?:\.\s+No need|\.$|$)",
                    content
                )
                if m:
                    prev_m = canonical_model_name(_clean_model_name(m.group(1)))
                    next_m = canonical_model_name(_clean_model_name(m.group(2)))
                    if prev_m and prev_m.lower() != "none":
                        discovered.append(prev_m)
                    if next_m and next_m.lower() != "none":
                        discovered.append(next_m)
                        current_conv_model = next_m
                        if idx == 0 and not forced_active_model:
                            active_model = next_m
                            explicit_model_in_latest_transcript = True

            if e.get("type") == "PLANNER_RESPONSE":
                dt = _parse_iso_utc(e.get("created_at", ""))
                if dt and dt >= window_start_cutoff:
                    c_m = canonical_model_name(current_conv_model)
                    model_steps.setdefault(c_m, []).append(dt)
                    if c_m not in last_response_dt_per_model or dt > last_response_dt_per_model[c_m]:
                        last_response_dt_per_model[c_m] = dt

    if forced_active_model:
        active_model = canonical_model_name(forced_active_model)
    elif transcripts and not explicit_model_in_latest_transcript:
        parts0 = os.path.normpath(transcripts[0]).split(os.sep)
        cid0 = parts0[-4] if len(parts0) >= 4 else ""
        if cid0 in conv_model_map:
            active_model = canonical_model_name(conv_model_map[cid0])

    active_model = canonical_model_name(active_model)

    if active_model not in discovered:
        discovered.append(active_model)

    sequence = get_model_sequence(discovered)
    exhausted_map = _get_exhausted_map()
    marked_at_map = _get_exhausted_marked_at_map()

    # Si hubo error 429 real en el último turno del modelo activo, registrarlo agotado
    if quota_error_active:
        ts_list = sorted(model_steps.get(active_model, []))
        reset_dt = (ts_list[0] + timedelta(hours=QUOTA_WINDOW_HOURS)) if ts_list else (now_utc + timedelta(hours=QUOTA_WINDOW_HOURS))
        _mark_model_exhausted(active_model, reset_dt)
        exhausted_map = _get_exhausted_map()
        marked_at_map = _get_exhausted_marked_at_map()

    models_status = []
    active_model_info = None
    recommended_fallback = None

    for seq_idx, m_name in enumerate(sequence, 1):
        c_name = canonical_model_name(m_name)
        ts_list = sorted(model_steps.get(c_name, []))
        steps_used = len(ts_list)
        budget = _estimate_budget_for_model(c_name)
        is_exhausted = c_name in exhausted_map

        # Limpiar falso positivo / recuperación anticipada si el motor respondió OK después de marcarse agotado
        if is_exhausted and c_name in last_response_dt_per_model:
            marked_dt = _parse_iso_utc(marked_at_map.get(c_name, ""))
            if marked_dt and last_response_dt_per_model[c_name] > marked_dt + timedelta(seconds=10):
                _clear_model_exhausted(c_name)
                exhausted_map.pop(c_name, None)
                is_exhausted = False

        if is_exhausted:
            remaining_pct = 0
            color = "red"
            reset_dt = _parse_iso_utc(exhausted_map[c_name]) or (now_utc + timedelta(hours=QUOTA_WINDOW_HOURS))
        elif steps_used == 0:
            remaining_pct = 100
            color = "green"
            reset_dt = None
        else:
            raw_pct = int(round((1.0 - (steps_used / float(budget))) * 100))
            if raw_pct <= 0:
                # Si ha superado el presupuesto empírico pero aún no reporta 429: cuota mínima crítica
                remaining_pct = 1
                color = "red"
                # El motor volverá a estar bajo presupuesto cuando los pasos sobrantes salgan de la ventana rodante de 5h
                freeing_idx = min(len(ts_list) - 1, len(ts_list) - budget)
                reset_dt = ts_list[freeing_idx] + timedelta(hours=QUOTA_WINDOW_HOURS)
            else:
                remaining_pct = min(100, max(1, raw_pct))
                if remaining_pct < 20:
                    color = "red"
                elif remaining_pct <= 50:
                    color = "orange"
                else:
                    color = "green"
                reset_dt = ts_list[0] + timedelta(hours=QUOTA_WINDOW_HOURS)

        if reset_dt and reset_dt > now_utc:
            remaining_secs = max(0, int((reset_dt - now_utc).total_seconds()))
            days = remaining_secs // 86400
            hours = (remaining_secs % 86400) // 3600
            mins = (remaining_secs % 3600) // 60
            reset_clock = reset_dt.astimezone().strftime("%H:%M")
            date_str = reset_dt.astimezone().strftime("%d/%m")
            if days > 0:
                reset_text = f"Renueva en {days}d {hours}h ({reset_clock} {date_str})"
            elif hours > 0:
                reset_text = f"Renueva en {hours}h {mins:02d}m ({reset_clock})"
            else:
                reset_text = f"Renueva en {mins}m ({reset_clock})"
        elif steps_used > 0 and (not reset_dt or reset_dt <= now_utc):
            remaining_secs = 0
            reset_text = "Renovando ahora · Ciclo cumplido"
        else:
            remaining_secs = 0
            reset_text = "100% libre · Sin espera"

        info_meta = DEFAULT_MODELS_INFO.get(c_name, {})
        item = {
            "order": seq_idx,
            "name": c_name,
            "cli_id": get_cli_id_for_model(c_name),
            "power_rank": get_model_power_rank(c_name),
            "category": info_meta.get("category", "Suscripción"),
            "level": info_meta.get("level", "Medium"),
            "provider": "antigravity",
            "tier": _describe_tier_for_model(c_name),
            "is_active": (c_name == active_model),
            "is_exhausted": is_exhausted,
            "available": (not is_exhausted and remaining_pct > 0),
            "steps_used": steps_used,
            "steps_budget": budget,
            "quota_remaining_pct": remaining_pct,
            "quota_display": "0% · Agotado 429" if is_exhausted else f"{remaining_pct}% ({steps_used}/{budget})",
            "quota_color": color,
            "reset_in_seconds": remaining_secs,
            "reset_text": reset_text,
            "active_task": None,
            "completed_tasks_count": 0,
        }
        models_status.append(item)

        if c_name == active_model:
            active_model_info = item

        if not is_exhausted and remaining_pct > 10 and c_name != active_model and recommended_fallback is None:
            recommended_fallback = item

    # Respaldo de recomendación: si ninguno tiene > 10%, tomar cualquier disponible no agotado
    if recommended_fallback is None and models_status:
        candidates = [m for m in models_status if m["name"] != active_model and not m["is_exhausted"] and m["quota_remaining_pct"] > 0]
        if candidates:
            recommended_fallback = candidates[0]
        else:
            candidates = [m for m in models_status if m["name"] != active_model]
            if candidates:
                candidates.sort(key=lambda x: x["reset_in_seconds"])
                recommended_fallback = candidates[0]

    if not active_model_info:
        active_model_info = models_status[0]

    return {
        "active_model": active_model_info["name"],
        "quota_remaining_pct": active_model_info["quota_remaining_pct"],
        "quota_color": active_model_info["quota_color"],
        "steps_used": active_model_info["steps_used"],
        "steps_budget": active_model_info["steps_budget"],
        "reset_in_seconds": active_model_info["reset_in_seconds"],
        "reset_text": active_model_info["reset_text"],
        "models": models_status,
        "recommended_fallback": recommended_fallback
    }


_QUOTA_REFRESH_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "quota_refresh.json")


def _read_quota_refresh() -> Dict[str, Any]:
    # Persistido en disco porque el endpoint recarga este módulo en cada petición
    try:
        with open(_QUOTA_REFRESH_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"at": None, "reason": None}


def reprioritize_models_by_power(reason: str = "auto") -> Dict[str, Any]:
    """Revisa la disponibilidad y cuota real de todos los modelos y coloca arriba los más potentes disponibles.

    Orden aplicado:
      1. Modelos disponibles con cuota saludable (> 10%), ordenados por power_rank (más potente arriba).
      2. Modelos disponibles con cuota baja (1% - 10%), ordenados por power_rank.
      3. Modelos agotados (429 / 0%), ordenados por power_rank.
    """
    current_seq = get_model_sequence()
    status = _get_watchdog_status_core()
    models = status.get("models", [])
    if not models:
        return {
            "success": True,
            "changed": False,
            "reason": reason,
            "sequence": current_seq,
            "top_model": current_seq[0] if current_seq else None,
        }

    def _sort_key(m: Dict[str, Any]):
        is_ex = bool(m.get("is_exhausted"))
        pct = int(m.get("quota_remaining_pct", 0) or 0)
        if not is_ex and pct > 10:
            availability_tier = 0
        elif not is_ex and pct > 0:
            availability_tier = 1
        else:
            availability_tier = 2
        return (
            availability_tier,
            get_model_power_rank(m["name"]),
            -pct,
            m["name"],
        )

    sorted_models = sorted(models, key=_sort_key)
    new_seq = [canonical_model_name(m["name"]) for m in sorted_models]
    changed = (new_seq != current_seq)
    if changed or not get_setting("model_fallback_sequence", ""):
        set_setting("model_fallback_sequence", json.dumps(new_seq, ensure_ascii=False))

    return {
        "success": True,
        "changed": changed,
        "reason": reason,
        "sequence": new_seq,
        "top_model": new_seq[0] if new_seq else None,
    }


def refresh_quota_snapshot(reason: str = "manual", reprioritize: bool = True) -> Dict[str, Any]:
    """Fuerza recálculo de cuotas (transcripts), prioriza los modelos más potentes disponibles y registra instante/motivo."""
    from datetime import timezone as _tz
    reprio_info: Dict[str, Any] = {}
    if reprioritize:
        try:
            reprio_info = reprioritize_models_by_power(reason=reason)
        except Exception:
            reprio_info = {}
    try:
        os.makedirs(os.path.dirname(_QUOTA_REFRESH_FILE), exist_ok=True)
        payload = {
            "at": datetime.now(_tz.utc).isoformat(),
            "reason": reason,
            "reprioritized": bool(reprioritize),
            "top_model": reprio_info.get("top_model"),
        }
        with open(_QUOTA_REFRESH_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
    except Exception:
        pass
    return get_watchdog_status()


def _collect_task_stats_by_model() -> Dict[str, Any]:
    """Devuelve la tarea activa actual y el conteo de tareas completadas agrupados por motor canónico."""
    active_by_model: Dict[str, Dict[str, Any]] = {}
    completed_by_model: Dict[str, int] = {}

    runner_task_id = None
    runner_model = None
    try:
        from app.services.queue_runner import RUNNER_STATE
        if RUNNER_STATE.get("running"):
            runner_task_id = RUNNER_STATE.get("current_task_id")
            runner_model = RUNNER_STATE.get("current_model")
    except Exception:
        pass

    conn = None
    try:
        conn = get_db_connection()
        rows_active = conn.execute(
            """
            SELECT t.id, t.title, t.project_id, t.selected_model, t.proposed_model, p.name AS project_name
            FROM tasks t
            LEFT JOIN projects p ON p.id = t.project_id
            WHERE t.status = 'in_progress'
            ORDER BY t.id DESC
            """
        ).fetchall()
        for r in rows_active:
            d = dict(r)
            raw_m = (d.get("selected_model") or d.get("proposed_model") or "").strip()
            if runner_task_id and d["id"] == runner_task_id and runner_model:
                raw_m = runner_model
            if not raw_m:
                continue
            c_m = canonical_model_name(raw_m)
            if c_m not in active_by_model:
                active_by_model[c_m] = {
                    "id": d["id"],
                    "title": d["title"],
                    "project_id": d["project_id"],
                    "project_name": d.get("project_name") or d["project_id"],
                }

        if runner_task_id and runner_model:
            c_rm = canonical_model_name(runner_model)
            if c_rm not in active_by_model:
                row_r = conn.execute(
                    """
                    SELECT t.id, t.title, t.project_id, p.name AS project_name
                    FROM tasks t
                    LEFT JOIN projects p ON p.id = t.project_id
                    WHERE t.id = ?
                    """,
                    (runner_task_id,),
                ).fetchone()
                if row_r:
                    d_r = dict(row_r)
                    active_by_model[c_rm] = {
                        "id": d_r["id"],
                        "title": d_r["title"],
                        "project_id": d_r["project_id"],
                        "project_name": d_r.get("project_name") or d_r["project_id"],
                    }

        rows_done = conn.execute(
            """
            SELECT COALESCE(NULLIF(TRIM(selected_model), ''), NULLIF(TRIM(proposed_model), ''), '') AS m_name,
                   COUNT(*) AS cnt
            FROM tasks
            WHERE status = 'completed'
            GROUP BY m_name
            """
        ).fetchall()
        for r in rows_done:
            raw_m = (r["m_name"] or "").strip()
            if not raw_m:
                continue
            c_m = canonical_model_name(raw_m)
            completed_by_model[c_m] = completed_by_model.get(c_m, 0) + int(r["cnt"] or 0)
    except Exception:
        pass
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    return {"active_by_model": active_by_model, "completed_by_model": completed_by_model}


def _build_unified_models_list(
    agy_models: List[Dict[str, Any]],
    external_providers: List[Dict[str, Any]],
    task_stats: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Fusiona en una sola lista ordenada por escalera progresiva todos los motores (Gratis -> Tokens -> Gemini Low/Med/High -> Claude)."""
    from app.services.external_llm import ALL_EXTERNAL_MODELS

    active_by_model = task_stats.get("active_by_model", {})
    completed_by_model = task_stats.get("completed_by_model", {})
    prov_map = {p["id"]: p for p in (external_providers or [])}

    unified: List[Dict[str, Any]] = []

    # 1. Motores externos activos (Nivel 1: Gratis 0€ -> Nivel 2: DeepSeek Tokens)
    for ext_name, meta in ALL_EXTERNAL_MODELS.items():
        prov_id = meta["provider"]
        if prov_id == "ollama":
            continue
        prov = prov_map.get(prov_id, {})
        act_task = active_by_model.get(ext_name)
        done_cnt = completed_by_model.get(ext_name, 0)
        avail = bool(prov.get("available"))
        pct = int(prov.get("quota_remaining_pct", 100 if avail else 0) or 0)
        q_display = prov.get("quota_display") or ("Disponible" if avail else prov.get("status_label", "No configurado"))
        is_free = bool(meta.get("is_free", False))
        ladder_tier = 1 if is_free else 2
        unified.append({
            "name": ext_name,
            "cli_id": meta["cli_id"],
            "provider": prov_id,
            "category": meta.get("category", "Gratis" if is_free else "Tokens"),
            "level": meta.get("level", "Free" if is_free else "Low"),
            "tier": meta.get("tier", ""),
            "ladder_tier": ladder_tier,
            "power_rank": meta.get("power_rank", 12),
            "is_external": True,
            "is_free": is_free,
            "configured": bool(prov.get("configured")),
            "available": avail,
            "is_exhausted": (not avail) and bool(prov.get("configured")),
            "is_active": bool(act_task),
            "quota_remaining_pct": pct if avail else 0,
            "quota_color": "green" if (avail and pct > 50) else ("orange" if (avail and pct > 20) else "red"),
            "quota_display": q_display,
            "balance_display": prov.get("balance_display"),
            "balance_usd": prov.get("balance_usd"),
            "active_task": act_task,
            "completed_tasks_count": done_cnt,
            "reset_text": q_display,
            "steps_used": prov.get("free_daily_used") or 0,
            "steps_budget": prov.get("free_daily_limit") or 0,
        })

    # 2. Motores Antigravity (Nivel 3: Gemini Low -> Medium -> High -> Claude Low -> Medium)
    # Orden progresivo de menor a mayor coste/potencia para la escalera
    def _agy_ladder_sort_key(m: Dict[str, Any]):
        lvl = (m.get("level") or "Medium").lower()
        is_claude = "claude" in m.get("name", "").lower()
        lvl_weight = {"low": 0, "medium": 1, "high": 2}.get(lvl, 1)
        family_weight = 1 if is_claude else 0
        return (family_weight, lvl_weight, -int(m.get("power_rank", 99)))

    for m in sorted(agy_models, key=_agy_ladder_sort_key):
        c_name = canonical_model_name(m["name"])
        act_task = active_by_model.get(c_name) or m.get("active_task")
        done_cnt = completed_by_model.get(c_name, m.get("completed_tasks_count", 0))
        unified.append({
            **m,
            "is_external": False,
            "is_free": False,
            "configured": True,
            "ladder_tier": 4 if "claude" in c_name.lower() else 3,
            "is_active": bool(m.get("is_active") or act_task),
            "active_task": act_task,
            "completed_tasks_count": done_cnt,
        })

    for idx, item in enumerate(unified, 1):
        item["unified_order"] = idx
    return unified


def get_watchdog_status(check_quotas_live: bool = True) -> Dict[str, Any]:
    res = _get_watchdog_status_core()
    info = _read_quota_refresh()
    res["quota_refreshed_at"] = info.get("at")
    res["quota_refresh_reason"] = info.get("reason")

    task_stats = _collect_task_stats_by_model()
    active_by_model = task_stats["active_by_model"]
    completed_by_model = task_stats["completed_by_model"]
    for m in res.get("models", []):
        c_name = canonical_model_name(m["name"])
        if c_name in active_by_model:
            m["active_task"] = active_by_model[c_name]
            m["is_active"] = True
        m["completed_tasks_count"] = completed_by_model.get(c_name, 0)

    try:
        from app.services.external_llm import get_external_providers_status, get_available_external_models
        raw_providers = get_external_providers_status(
            check_ollama_live=False,
            check_quotas_live=check_quotas_live,
        )
        res["external_providers"] = [p for p in raw_providers if p.get("id") != "ollama"]
        raw_ext_models = get_available_external_models(
            check_ollama_live=False,
            include_paid_tokens=True,
            check_quotas_live=False,
        )
        res["external_models"] = [m for m in raw_ext_models if m.get("provider") != "ollama"]
    except Exception:
        res["external_providers"] = []
        res["external_models"] = []

    try:
        res["unified_models"] = _build_unified_models_list(
            res.get("models", []),
            res.get("external_providers", []),
            task_stats,
        )
    except Exception:
        res["unified_models"] = list(res.get("models", []))

    # Si el motor actualmente en ejecución (queue_runner o tarea activa externa) es externo,
    # reflejar ese motor y su cuota/saldo en la cabecera principal de la tarjeta Watchdog.
    runner_ext_model = None
    try:
        from app.services.queue_runner import RUNNER_STATE
        from app.services.external_llm import ALL_EXTERNAL_MODELS
        if RUNNER_STATE.get("running") and RUNNER_STATE.get("current_model"):
            cand = canonical_model_name(RUNNER_STATE.get("current_model"))
            if cand in ALL_EXTERNAL_MODELS:
                runner_ext_model = cand
    except Exception:
        pass

    if runner_ext_model:
        ext_entry = next((m for m in res.get("unified_models", []) if m.get("name") == runner_ext_model), None)
        if ext_entry:
            for um in res.get("unified_models", []):
                if um.get("name") != runner_ext_model and not um.get("active_task"):
                    um["is_active"] = False
            ext_entry["is_active"] = True
            res["active_model"] = ext_entry["name"]
            res["active_is_external"] = True
            res["quota_remaining_pct"] = int(ext_entry.get("quota_remaining_pct", 100) or 0)
            res["quota_color"] = ext_entry.get("quota_color", "green")
            res["quota_display"] = ext_entry.get("quota_display")
            res["balance_display"] = ext_entry.get("balance_display")
            res["reset_text"] = ext_entry.get("quota_display") or ext_entry.get("reset_text") or "En ejecución"
    else:
        res["active_is_external"] = False
        active_entry = next((m for m in res.get("models", []) if m.get("name") == res.get("active_model")), None)
        if active_entry:
            res["quota_display"] = active_entry.get("quota_display")

    return res


QUOTA_MONITOR_INTERVAL_SECONDS = 300  # 5 minutos

_quota_monitor_lock = globals().get("_quota_monitor_lock") or threading.Lock()
_quota_monitor_thread: Optional[threading.Thread] = globals().get("_quota_monitor_thread", None)
_quota_monitor_stop_event: threading.Event = globals().get("_quota_monitor_stop_event") or threading.Event()
_quota_monitor_last_check_at: Optional[str] = globals().get("_quota_monitor_last_check_at", None)


def _list_pending_tasks_summary(limit: int = 12) -> List[Dict[str, Any]]:
    """Devuelve las tareas pendientes reales (no sintéticas) ordenadas por prioridad y fecha."""
    try:
        from app.services.execution_queue import is_synthetic_test_task
        conn = get_db_connection()
        rows = conn.execute(
            """
            SELECT t.id, t.title, t.priority, t.status, p.name AS project_name
            FROM tasks t
            JOIN projects p ON t.project_id = p.id
            WHERE t.status = 'pending' AND COALESCE(t.is_subtask, 0) = 0
            ORDER BY
                CASE LOWER(COALESCE(t.priority, 'media'))
                    WHEN 'urgente' THEN 0
                    WHEN 'alta' THEN 1
                    WHEN 'media' THEN 2
                    ELSE 3
                END,
                t.id ASC
            LIMIT ?
            """,
            (limit * 2,),
        ).fetchall()
        conn.close()
        items = []
        for r in rows:
            d = dict(r)
            if not is_synthetic_test_task(d.get("title")):
                items.append(d)
            if len(items) >= limit:
                break
        return items
    except Exception:
        return []


def check_quota_recovery(
    trigger_notifications: bool = True,
    auto_resume_queue: bool = True,
) -> Dict[str, Any]:
    """Comprueba recuperación real de cuota, limpia falsos agotados, avisa por Telegram y reanuda la Cola Global si procede."""
    global _quota_monitor_last_check_at
    _quota_monitor_last_check_at = datetime.now(timezone.utc).isoformat()

    prev_exhausted = set(_get_known_exhausted_models()) | set(_get_exhausted_map().keys())
    status = refresh_quota_snapshot(reason="monitor_recuperacion_cuota", reprioritize=True)
    models = status.get("models", [])

    current_exhausted = {
        canonical_model_name(m["name"])
        for m in models
        if m.get("is_exhausted")
    }

    recovered_models = [
        m for m in models
        if canonical_model_name(m["name"]) in prev_exhausted
        and not m.get("is_exhausted")
        and int(m.get("quota_remaining_pct", 0) or 0) > 0
    ]

    _set_known_exhausted_models(sorted(current_exhausted))

    notified = False
    queue_resumed = False
    resumed_task_id = None

    if recovered_models:
        from app.services.execution_queue import get_launched_queue
        from app.services.queue_runner import RUNNER_STATE, is_queue_paused_by_quota, start_queue_runner
        from app.services.telegram_service import notify_quota_recovered, notify_queue_resumed_after_quota
        from app.services.activity_logger import log_activity

        queued_tasks = get_launched_queue().get("tasks", [])
        pending_tasks = _list_pending_tasks_summary()
        paused_by_quota = is_queue_paused_by_quota()
        all_were_exhausted = bool(models) and (len(prev_exhausted) >= len(models) or paused_by_quota)

        names_str = ", ".join(f"{m['name']} ({m['quota_remaining_pct']}%)" for m in recovered_models)
        log_activity("WATCHDOG", f"🟢 Cuota recuperada en motor(es): {names_str}.")

        if trigger_notifications:
            try:
                res_tg = notify_quota_recovered(
                    recovered_models=recovered_models,
                    queued_tasks=queued_tasks,
                    pending_tasks=pending_tasks,
                    all_were_exhausted=all_were_exhausted,
                )
                notified = bool(res_tg.get("success"))
            except Exception:
                notified = False

        if auto_resume_queue and paused_by_quota and queued_tasks and not RUNNER_STATE.get("running"):
            try:
                start_res = start_queue_runner()
                if start_res.get("success") and start_res.get("started"):
                    queue_resumed = True
                    resumed_task = queued_tasks[0]
                    resumed_task_id = resumed_task.get("id")
                    log_activity("WATCHDOG", f"▶️ Cola Global reanudada automáticamente con tarea #{resumed_task_id}.")
                    if trigger_notifications:
                        try:
                            notify_queue_resumed_after_quota(resumed_task, recovered_models=recovered_models)
                        except Exception:
                            pass
            except Exception:
                pass

    return {
        "success": True,
        "checked_at": _quota_monitor_last_check_at,
        "recovered_models": recovered_models,
        "still_exhausted": sorted(current_exhausted),
        "notified": notified,
        "queue_resumed": queue_resumed,
        "resumed_task_id": resumed_task_id,
        "status": status,
    }


def _quota_monitor_loop(interval_seconds: int) -> None:
    global _quota_monitor_thread
    this_thread = threading.current_thread()
    try:
        while not _quota_monitor_stop_event.is_set():
            if _quota_monitor_stop_event.wait(timeout=max(5, int(interval_seconds))):
                break
            if _quota_monitor_thread is not None and _quota_monitor_thread is not this_thread and _quota_monitor_thread.is_alive():
                break
            try:
                check_quota_recovery(trigger_notifications=True, auto_resume_queue=True)
            except Exception:
                pass
    finally:
        with _quota_monitor_lock:
            if _quota_monitor_thread is this_thread:
                _quota_monitor_thread = None


def start_quota_monitor(interval_seconds: int = QUOTA_MONITOR_INTERVAL_SECONDS) -> Dict[str, Any]:
    """Inicia el hilo singleton en segundo plano del Watchdog que vigila la recuperación de cuota."""
    global _quota_monitor_thread
    with _quota_monitor_lock:
        if _quota_monitor_thread is not None and _quota_monitor_thread.is_alive():
            return {"success": True, "already_running": True, "interval_seconds": interval_seconds}
        _quota_monitor_stop_event.clear()
        t = threading.Thread(
            target=_quota_monitor_loop,
            args=(interval_seconds,),
            name="watchdog-quota-monitor",
            daemon=True,
        )
        _quota_monitor_thread = t
        t.start()
        return {"success": True, "started": True, "interval_seconds": interval_seconds}


def stop_quota_monitor() -> Dict[str, Any]:
    """Detiene el hilo en segundo plano del monitor de recuperación de cuota."""
    global _quota_monitor_thread
    with _quota_monitor_lock:
        _quota_monitor_stop_event.set()
        t = _quota_monitor_thread
    if t is not None and t.is_alive():
        t.join(timeout=2.0)
    with _quota_monitor_lock:
        _quota_monitor_thread = None
    return {"success": True, "stopped": True}


def get_quota_monitor_status() -> Dict[str, Any]:
    running = _quota_monitor_thread is not None and _quota_monitor_thread.is_alive()
    return {
        "running": running,
        "interval_seconds": QUOTA_MONITOR_INTERVAL_SECONDS,
        "last_check_at": _quota_monitor_last_check_at,
        "known_exhausted_models": _get_known_exhausted_models(),
    }


def _get_watchdog_status_core() -> Dict[str, Any]:
    global _last_alerted_quota_key

    runner_model = None
    runner_agy_model = None
    runner_running = False
    runner_task_id = None
    try:
        from app.services.queue_runner import RUNNER_STATE
        from app.services.external_llm import ALL_EXTERNAL_MODELS
        if RUNNER_STATE.get("running"):
            runner_running = True
            runner_model = RUNNER_STATE.get("current_model")
            runner_task_id = RUNNER_STATE.get("current_task_id")
            if runner_model and canonical_model_name(runner_model) not in ALL_EXTERNAL_MODELS:
                runner_agy_model = runner_model
    except Exception:
        pass

    transcripts = _find_recent_transcripts()
    if not transcripts:
        models_info = _compute_all_models_metrics([], False, forced_active_model=runner_agy_model)
        return {
            "active": False,
            "state": "working" if runner_running else "idle",
            "label": f"⚡ Ejecutando Tarea #{runner_task_id} ({runner_model})" if runner_running else "Sin sesión detectada",
            "detail": "No se encontró transcript.jsonl",
            "conversation_id": None,
            "quota_alert": False,
            **models_info
        }

    transcript_path = transcripts[0]
    parts = os.path.normpath(transcript_path).split(os.sep)
    conv_id = parts[-4] if len(parts) >= 4 else "desconocido"

    mtime = os.path.getmtime(transcript_path)
    age_seconds = max(0, int(datetime.now().timestamp() - mtime))
    entries = _read_jsonl_lines(transcript_path, max_bytes=65536)

    if not entries:
        models_info = _compute_all_models_metrics(transcripts, False, forced_active_model=runner_agy_model)
        return {
            "active": True,
            "state": "working" if runner_running else "idle",
            "label": f"⚡ Ejecutando Tarea #{runner_task_id} ({runner_model})" if runner_running else "Esperando órdenes",
            "detail": f"Sesión {conv_id[:8]}...",
            "conversation_id": conv_id,
            "age_seconds": age_seconds,
            "quota_alert": False,
            **models_info
        }

    last_entry = entries[-1]
    step_index = last_entry.get("step_index", 0)
    step_type = last_entry.get("type", "")
    step_status = last_entry.get("status", "")

    # Comprobar si el último error real del sistema es 429 (solo si el turno más reciente no fue ya una respuesta exitosa)
    quota_detected = False
    for entry in reversed(entries[-2:]):
        if entry.get("type") == "PLANNER_RESPONSE" and entry.get("status") != "ERROR":
            break
        if entry.get("status") == "ERROR":
            raw_dump = json.dumps(entry, ensure_ascii=False).lower()
            if any(k in raw_dump for k in QUOTA_KEYWORDS):
                quota_detected = True
                break

    models_info = _compute_all_models_metrics(transcripts, quota_detected, forced_active_model=runner_agy_model)

    if quota_detected:
        alert_key = f"{conv_id}:{step_index}"
        fallback = models_info.get("recommended_fallback")
        fallback_msg = (
            f"\n➡️ <b>Siguiente motor disponible en tu secuencia:</b> {fallback['name']} ({fallback['quota_remaining_pct']}%)"
            if fallback else "\n⏳ Todos los motores en enfriamiento temporal."
        )
        if _last_alerted_quota_key != alert_key:
            _last_alerted_quota_key = alert_key
            try:
                send_telegram_message(
                    "⚠️ <b>Watchdog Antigravity: Motor Agotado (429)</b>\n\n"
                    f"🆔 <b>Sesión:</b> <code>{conv_id[:8]}</code>\n"
                    f"🤖 <b>Motor agotado:</b> {models_info['active_model']}\n"
                    f"⏳ <b>Recarga:</b> {models_info['reset_text']}"
                    f"{fallback_msg}\n\n"
                    "💡 Cambia al siguiente motor en Antigravity IDE para seguir avanzando sin parar."
                )
            except Exception:
                pass

        return {
            "active": True,
            "state": "quota_error",
            "label": "⚠️ Cuota del motor actual agotada (429)",
            "detail": f"Cambia a: {fallback['name']}" if fallback else "Esperando renovación de cuota",
            "conversation_id": conv_id,
            "step_index": step_index,
            "age_seconds": age_seconds,
            "quota_alert": True,
            **models_info
        }

    if runner_running:
        label = f"⚡ Trabajando #{runner_task_id} ({runner_model})"
        state = "working"
    elif age_seconds <= 25 and (step_status in ("IN_PROGRESS", "RUNNING") or step_type == "USER_INPUT"):
        label = f"⚡ Trabajando (Paso #{step_index})"
        state = "working"
    elif age_seconds <= 120:
        label = f"🟢 Activo · Esperando órdenes (#{step_index})"
        state = "ready"
    else:
        mins = age_seconds // 60
        label = f"🟢 En espera (hace {mins} min)"
        state = "idle"

    return {
        "active": True,
        "state": state,
        "label": label,
        "detail": f"Sesión {conv_id[:8]} · {models_info['active_model']} ({models_info['steps_used']}/{models_info['steps_budget']} pasos 5h)",
        "conversation_id": conv_id,
        "step_index": step_index,
        "age_seconds": age_seconds,
        "quota_alert": False,
        **models_info
    }


def build_agent_prompt_for_task(task_id: int) -> Dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT t.*, p.name as project_name, p.folder_name, p.folder_path
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        WHERE t.id = ?
    """, (task_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return {"success": False, "error": "Tarea no encontrada"}

    row_dict = dict(row)
    target_info = f"\n- Validación automática ({row_dict['milestone_type']}): `{row_dict['milestone_target']}`" if row_dict.get("milestone_target") else ""
    validation_text = row_dict.get("validation") or row_dict.get("milestone_description") or "Funcionamiento técnico validado y sin errores."

    proposed_m = (row_dict.get("proposed_model") or "").strip()
    selected_m = (row_dict.get("selected_model") or "").strip()
    reason_m = (row_dict.get("model_selection_reason") or "").strip()
    if not proposed_m:
        try:
            from app.services.model_selector import recommend_model_for_task
            rec = recommend_model_for_task(row_dict, prefer_available=True)
            proposed_m = rec["proposed_model"]
            selected_m = selected_m or proposed_m
            reason_m = reason_m or rec["reason"]
        except Exception:
            proposed_m = "Gemini 4 Carbon (Medium)"
            selected_m = selected_m or proposed_m

    motor_line = f"- **Motor IA recomendado/seleccionado:** `{selected_m or proposed_m}`"
    if reason_m:
        motor_line += f" _({reason_m})_"

    prompt = (
        f"Vamos a ejecutar la siguiente tarea del proyecto **{row_dict['project_name']}** (`{row_dict['folder_name']}`):\n\n"
        f"### 🎯 Tarea: {row_dict['title']}\n"
        f"- **Descripción / Prompt:** {row_dict.get('description') or 'Implementar y verificar la funcionalidad indicada.'}\n"
        f"- **Prioridad:** {(row_dict.get('priority') or 'media').upper()}\n"
        f"{motor_line}\n"
        f"- **Validación (Cómo se va a validar):** {validation_text}{target_info}\n\n"
        f"Al terminar, verifica el funcionamiento técnico siguiendo la validación definida y actualiza el estado de la tarea (ID `{row_dict['id']}`) en el Robot Organizador."
    )

    return {
        "success": True,
        "task_id": row_dict["id"],
        "title": row_dict["title"],
        "description": row_dict.get("description") or "",
        "validation": validation_text,
        "proposed_model": proposed_m,
        "selected_model": selected_m or proposed_m,
        "model_selection_reason": reason_m,
        "prompt": prompt
    }


_LIVE_MOTOR_PATCH_VER = 10


def _ensure_live_status_routes() -> None:
    """
    Asegura que tanto los endpoints de Estado Actual como el sistema completo de análisis,
    propuesta y modificación de motor IA por tarea estén activos en la instancia FastAPI
    en memoria (:8002) y en SQLite sin necesidad de reiniciar el servidor.
    """
    try:
        import sys
        import importlib
        from fastapi import Body, HTTPException
        from fastapi.routing import APIRoute
        main_mod = sys.modules.get("app.main")
        if not main_mod or not hasattr(main_mod, "app"):
            return
        live_app = main_mod.app
        existing_paths = {getattr(r, "path", "") for r in getattr(live_app, "routes", [])}
        changed = False

        if "/api/projects/{project_id}/status-doc" not in existing_paths:
            async def _hot_get_status_doc(project_id: str, refresh: bool = False):
                import app.services.project_status as ps
                ps = importlib.reload(ps)
                conn = get_db_connection()
                try:
                    res = ps.build_project_status_document(project_id, conn, refresh=refresh)
                    if not res.get("success"):
                        raise HTTPException(status_code=404, detail=res.get("detail", "Proyecto no encontrado"))
                    return res
                finally:
                    conn.close()

            live_app.add_api_route(
                "/api/projects/{project_id}/status-doc",
                _hot_get_status_doc,
                methods=["GET"],
            )
            changed = True

        if "/api/projects/{project_id}/status-note" not in existing_paths:
            async def _hot_save_status_note(project_id: str, payload: Dict[str, Any] = Body(default={})):
                import app.services.project_status as ps
                ps = importlib.reload(ps)
                conn = get_db_connection()
                try:
                    note_val = (payload or {}).get("note", "") if isinstance(payload, dict) else ""
                    res = ps.save_project_status_note(project_id, note_val or "", conn)
                    if not res.get("success"):
                        raise HTTPException(status_code=404, detail=res.get("detail", "Proyecto no encontrado"))
                    return res
                finally:
                    conn.close()

            live_app.add_api_route(
                "/api/projects/{project_id}/status-note",
                _hot_save_status_note,
                methods=["POST"],
            )
            changed = True

        if "/api/projects/status-doc/refresh-all" not in existing_paths:
            async def _hot_refresh_all_status_docs():
                import app.services.project_status as ps
                ps = importlib.reload(ps)
                conn = get_db_connection()
                try:
                    items = ps.refresh_all_projects_status_docs(conn=conn)
                    return {"success": True, "count": len(items), "projects": [i.get("project_id") for i in items]}
                finally:
                    conn.close()

            live_app.add_api_route(
                "/api/projects/status-doc/refresh-all",
                _hot_refresh_all_status_docs,
                methods=["POST"],
            )
            changed = True

        if "/api/onenote/consistency" not in existing_paths:
            async def _hot_get_onenote_consistency():
                import app.services.onenote_service as ons
                ons = importlib.reload(ons)
                return ons.audit_all_projects_onenote_consistency(fix=False)

            live_app.add_api_route(
                "/api/onenote/consistency",
                _hot_get_onenote_consistency,
                methods=["GET"],
            )
            changed = True

        if "/api/onenote/consistency/enforce" not in existing_paths:
            async def _hot_enforce_onenote_consistency():
                import app.services.onenote_service as ons
                ons = importlib.reload(ons)
                return ons.audit_all_projects_onenote_consistency(fix=True)

            live_app.add_api_route(
                "/api/onenote/consistency/enforce",
                _hot_enforce_onenote_consistency,
                methods=["POST"],
            )
            changed = True

        # Parche en caliente para selección/propuesta/modificación de motor IA sin necesidad de reiniciar :8002
        current_ver = getattr(getattr(live_app, "state", None), "_motor_patch_ver", 0)
        if current_ver < _LIVE_MOTOR_PATCH_VER:
            import app.database as db_mod
            import app.services.external_llm as ext_llm_mod
            import app.services.model_selector as ms_mod
            import app.services.ai_proposal as ap_mod
            import app.services.project_scanner as ps_mod
            import app.services.execution_queue as eq_mod
            import app.services.final_summary as fs_mod
            import app.services.telegram_service as tg_mod

            db_mod = importlib.reload(db_mod)
            ext_llm_mod = importlib.reload(ext_llm_mod)
            ms_mod = importlib.reload(ms_mod)
            ap_mod = importlib.reload(ap_mod)
            ps_mod = importlib.reload(ps_mod)
            eq_mod = importlib.reload(eq_mod)
            fs_mod = importlib.reload(fs_mod)
            tg_mod = importlib.reload(tg_mod)
            db_mod.init_db()
            ms_mod.recalibrate_pending_unmodified_models()

            # Actualizar referencias directas en main_mod
            main_mod.launch_task = eq_mod.launch_task
            main_mod.pause_task = eq_mod.pause_task
            main_mod.get_launched_queue = eq_mod.get_launched_queue
            main_mod.reorder_queue_task = eq_mod.reorder_queue_task
            main_mod.scan_and_seed_projects = ps_mod.scan_and_seed_projects

            def _upsert_route(path: str, endpoint, methods: List[str], before_dynamic_task: bool = False) -> None:
                mset = {m.upper() for m in methods}
                replaced = False
                for i, r in enumerate(list(live_app.routes)):
                    r_path = getattr(r, "path", "")
                    r_methods = set(getattr(r, "methods", set()) or set())
                    if r_path == path and (r_methods & mset):
                        live_app.routes[i] = APIRoute(path, endpoint, methods=list(mset))
                        replaced = True
                        break
                if not replaced:
                    new_route = APIRoute(path, endpoint, methods=list(mset))
                    if before_dynamic_task:
                        dyn_idx = next(
                            (i for i, r in enumerate(live_app.routes) if getattr(r, "path", "").startswith("/api/tasks/{")),
                            len(live_app.routes),
                        )
                        live_app.routes.insert(dyn_idx, new_route)
                    else:
                        live_app.routes.append(new_route)

            async def _hot_recommend_model(payload: Dict[str, Any] = Body(default={})):
                import app.services.model_selector as _ms
                _ms = importlib.reload(_ms)
                p = payload or {}
                proj_folder = None
                pid = p.get("project_id") or ""
                if pid:
                    c = get_db_connection()
                    pr = c.execute("SELECT folder_path FROM projects WHERE id = ?", (pid,)).fetchone()
                    c.close()
                    if pr:
                        proj_folder = pr["folder_path"]
                rec = _ms.recommend_model_for_task(
                    title=p.get("title") or "",
                    description=p.get("description") or "",
                    validation=p.get("validation") or "",
                    priority=p.get("priority") or "media",
                    milestone_type=p.get("milestone_type") or "manual",
                    ai_proposal=p.get("ai_proposal") or "",
                    project_id=pid,
                    project_folder=proj_folder,
                    prefer_available=True,
                )
                wd = get_watchdog_status()
                return {"success": True, **rec, "available_models": wd.get("models", [])}

            async def _hot_get_task_recommend(task_id: int):
                import app.services.model_selector as _ms
                _ms = importlib.reload(_ms)
                c = get_db_connection()
                row = c.execute(
                    "SELECT t.*, p.folder_path FROM tasks t LEFT JOIN projects p ON p.id = t.project_id WHERE t.id = ?",
                    (task_id,),
                ).fetchone()
                if not row:
                    c.close()
                    raise HTTPException(status_code=404, detail="Tarea no encontrada")
                t = dict(row)
                rec = _ms.recommend_model_for_task(t, prefer_available=True)
                wd = get_watchdog_status()
                prop = (t.get("proposed_model") or "").strip() or rec["proposed_model"]
                sel = (t.get("selected_model") or "").strip() or prop
                rsn = (t.get("model_selection_reason") or "").strip() or rec["reason"]
                if not (t.get("proposed_model") or "").strip() or not (t.get("selected_model") or "").strip():
                    c.execute(
                        "UPDATE tasks SET proposed_model = ?, selected_model = ?, model_selection_reason = ? WHERE id = ?",
                        (prop, sel, rsn, task_id),
                    )
                    c.commit()
                c.close()
                return {
                    "success": True,
                    "task_id": task_id,
                    "proposed_model": prop,
                    "selected_model": sel,
                    "is_overridden": (sel != prop),
                    "reason": rsn,
                    "complexity_level": rec["complexity_level"],
                    "complexity_label": rec["complexity_label"],
                    "complexity_score": rec["complexity_score"],
                    "scopes": rec.get("scopes", []),
                    "available_models": wd.get("models", []),
                }

            async def _hot_update_task_model(task_id: int, payload: Dict[str, Any] = Body(default={})):
                import app.services.model_selector as _ms
                _ms = importlib.reload(_ms)
                p = payload or {}
                res = _ms.update_task_model_selection(
                    task_id=task_id,
                    selected_model=p.get("selected_model", ""),
                    reevaluate=bool(p.get("reevaluate", False)),
                    author=p.get("author") or "Usuario",
                )
                if not res.get("success"):
                    raise HTTPException(status_code=404, detail=res.get("error", "Tarea no encontrada"))
                return res

            async def _hot_create_task(payload: Dict[str, Any] = Body(default={})):
                import app.services.model_selector as _ms
                from app.services.activity_logger import log_activity
                _ms = importlib.reload(_ms)
                p = payload or {}
                project_id = (p.get("project_id") or "").strip()
                title = (p.get("title") or "").strip()
                if not project_id or not title:
                    raise HTTPException(status_code=400, detail="project_id y title son obligatorios")
                c = get_db_connection()
                cur = c.cursor()
                now_iso = datetime.now().isoformat()
                next_order = cur.execute(
                    "SELECT COALESCE(MAX(order_index), 0) + 1 as next_order FROM tasks WHERE project_id = ?",
                    (project_id,),
                ).fetchone()["next_order"]
                pr = cur.execute("SELECT folder_path FROM projects WHERE id = ?", (project_id,)).fetchone()
                proj_folder = pr["folder_path"] if pr else None
                val_text = (p.get("validation") or p.get("milestone_description") or "").strip()
                m_desc = val_text if val_text else (p.get("milestone_description") or "")
                rec = _ms.recommend_model_for_task(
                    title=title,
                    description=p.get("description") or "",
                    validation=val_text,
                    priority=p.get("priority") or "media",
                    milestone_type=p.get("milestone_type") or "manual",
                    ai_proposal=p.get("ai_proposal") or "",
                    project_id=project_id,
                    project_folder=proj_folder,
                    prefer_available=True,
                )
                prop = canonical_model_name(p["proposed_model"]) if (p.get("proposed_model") or "").strip() else rec["proposed_model"]
                sel = canonical_model_name(p["selected_model"]) if (p.get("selected_model") or "").strip() else prop
                rsn = (p.get("model_selection_reason") or "").strip() or rec["reason"]
                cur.execute(
                    """
                    INSERT INTO tasks (
                        project_id, title, description, validation, priority, status,
                        milestone_type, milestone_target, milestone_description,
                        order_index, parent_task_id, is_subtask, created_at, ai_proposal,
                        proposed_model, selected_model, model_selection_reason
                    ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        project_id, title, p.get("description") or "", val_text,
                        p.get("priority") or "media", p.get("milestone_type") or "manual",
                        p.get("milestone_target") or "", m_desc, next_order,
                        p.get("parent_task_id"), 1 if p.get("is_subtask") else 0,
                        now_iso, p.get("ai_proposal") or "", prop, sel, rsn,
                    ),
                )
                new_id = cur.lastrowid
                if (p.get("ai_proposal") or "").strip():
                    cur.execute(
                        "INSERT INTO comments (task_id, author, text, created_at) VALUES (?, 'Propuesta IA', ?, ?)",
                        (new_id, p["ai_proposal"].strip(), now_iso),
                    )
                c.commit()
                c.close()
                log_activity("MOTOR", f"🧠 Tarea #{new_id} analizada -> Motor propuesto: {prop} ({rec['complexity_label']})")
                return {
                    "success": True,
                    "task_id": new_id,
                    "proposed_model": prop,
                    "selected_model": sel,
                    "is_overridden": (sel != prop),
                    "model_selection_reason": rsn,
                    "complexity_level": rec["complexity_level"],
                    "complexity_label": rec["complexity_label"],
                    "complexity_score": rec["complexity_score"],
                }

            async def _hot_smart_create(payload: Dict[str, Any] = Body(default={})):
                import app.services.project_scanner as _ps
                import app.services.execution_queue as _eq
                _ps = importlib.reload(_ps)
                _eq = importlib.reload(_eq)
                p = payload or {}
                prompt = (p.get("prompt") or "").strip()
                project_id = (p.get("project_id") or "").strip()
                structured = _ps.smart_breakdown_task(prompt, project_id=project_id)
                if not structured:
                    raise HTTPException(status_code=400, detail="La descripción no puede estar vacía")
                val_text = structured.get("validation") or structured.get("milestone_description") or ""
                proposal_md = (structured.get("proposal") or {}).get("markdown", "")
                raw_override = (p.get("selected_model") or "").strip()
                chosen_sel = (
                    raw_override
                    if (raw_override and raw_override.lower() not in ("auto", "automatico", "automático", "recommended"))
                    else (structured.get("selected_model") or "")
                )
                res = await _hot_create_task({
                    "project_id": project_id,
                    "title": structured["title"],
                    "description": structured["description"],
                    "validation": val_text,
                    "priority": structured["priority"],
                    "milestone_type": structured["milestone_type"],
                    "milestone_target": structured["milestone_target"],
                    "milestone_description": val_text,
                    "ai_proposal": proposal_md,
                    "proposed_model": structured.get("proposed_model") or "",
                    "selected_model": chosen_sel,
                    "model_selection_reason": structured.get("model_selection_reason") or "",
                })
                res["title"] = (p.get("title") or "").strip() or structured["title"]
                res["structured"] = structured
                res["single_step"] = True
                if p.get("auto_launch") and res.get("task_id"):
                    launch_res = _eq.launch_task(res["task_id"], selected_model=res.get("selected_model"))
                    res["launched"] = bool(launch_res.get("success"))
                    res["queue_order"] = launch_res.get("queue_order")
                    if p.get("start_runner") and res["launched"]:
                        import app.services.queue_runner as _qr
                        _qr.RUNNER_STATE["stop_requested"] = False
                        run_res = _qr.start_queue_runner()
                        res["runner_started"] = bool(run_res.get("success"))
                        res["runner"] = run_res
                return res

            async def _hot_models_tasks_overview(project_id: Optional[str] = None, recalibrate_pending: bool = False):
                import app.services.model_selector as _ms
                _ms = importlib.reload(_ms)
                recalibrated = _ms.recalibrate_pending_unmodified_models() if recalibrate_pending else 0
                overview = _ms.get_tasks_model_overview(project_id=project_id)
                overview["recalibrated_pending"] = recalibrated
                return overview

            async def _hot_analyze_proposal(payload: Dict[str, Any] = Body(default={})):
                import app.services.project_scanner as _ps
                _ps = importlib.reload(_ps)
                p = payload or {}
                structured = _ps.smart_breakdown_task(p.get("prompt") or "", project_id=p.get("project_id"))
                if not structured:
                    raise HTTPException(status_code=400, detail="La descripción no puede estar vacía")
                return structured

            async def _hot_decompose(payload: Dict[str, Any] = Body(default={})):
                import app.services.model_selector as _ms
                _ms = importlib.reload(_ms)
                p = payload or {}
                subtasks = p.get("subtasks") or []
                project_id = p.get("project_id") or ""
                if not subtasks:
                    raise HTTPException(status_code=400, detail="No se proporcionaron subtareas")
                c = get_db_connection()
                cur = c.cursor()
                now_iso = datetime.now().isoformat()
                current_order = cur.execute(
                    "SELECT COALESCE(MAX(order_index), 0) as max_order FROM tasks WHERE project_id = ?",
                    (project_id,),
                ).fetchone()["max_order"]
                pr = cur.execute("SELECT folder_path FROM projects WHERE id = ?", (project_id,)).fetchone()
                proj_folder = pr["folder_path"] if pr else None
                created_ids, created_titles, created_models = [], [], []
                for st in subtasks:
                    current_order += 1
                    st_title = st.get("title") or "Subtarea"
                    val_text = (st.get("validation") or st.get("milestone_description") or f"Verificar que '{st_title}' funciona correctamente y cumple con el objetivo descrito.").strip()
                    rec = _ms.recommend_model_for_task(
                        title=st_title,
                        description=st.get("description") or "",
                        validation=val_text,
                        priority=st.get("priority") or "media",
                        milestone_type=st.get("milestone_type") or "manual",
                        project_id=project_id,
                        project_folder=proj_folder,
                        prefer_available=True,
                    )
                    prop_m = canonical_model_name(st["proposed_model"]) if (st.get("proposed_model") or "").strip() else rec["proposed_model"]
                    sel_m = canonical_model_name(st["selected_model"]) if (st.get("selected_model") or "").strip() else prop_m
                    rsn_m = (st.get("model_selection_reason") or "").strip() or rec["reason"]
                    cur.execute(
                        """
                        INSERT INTO tasks (
                            project_id, title, description, validation, priority, status,
                            milestone_type, milestone_target, milestone_description,
                            order_index, parent_task_id, is_subtask, created_at,
                            proposed_model, selected_model, model_selection_reason
                        ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
                        """,
                        (
                            project_id, st_title, st.get("description") or "", val_text,
                            st.get("priority") or "media", st.get("milestone_type") or "manual",
                            st.get("milestone_target") or "", val_text, current_order,
                            p.get("parent_task_id"), now_iso, prop_m, sel_m, rsn_m,
                        ),
                    )
                    created_ids.append(cur.lastrowid)
                    created_titles.append(st_title)
                    created_models.append(sel_m)
                if p.get("parent_task_id") and p.get("archive_parent"):
                    cur.execute(
                        "UPDATE tasks SET status = 'completed', completed_at = ?, current_step = ?, milestone_result = ? WHERE id = ?",
                        (
                            now_iso,
                            f"Desglosada en {len(created_ids)} subtareas autónomas (IDs: {', '.join(map(str, created_ids))})",
                            f"Tarea dividida con éxito en {len(created_ids)} subtareas para ejecución granular.",
                            p["parent_task_id"],
                        ),
                    )
                c.commit()
                c.close()
                return {
                    "success": True,
                    "created_count": len(created_ids),
                    "created_ids": created_ids,
                    "task_ids": created_ids,
                    "titles": created_titles,
                    "proposed_models": created_models,
                    "parent_task_id": p.get("parent_task_id"),
                }

            async def _hot_update_task(task_id: int, payload: Dict[str, Any] = Body(default={})):
                import app.services.model_selector as _ms
                _ms = importlib.reload(_ms)
                allowed = {
                    "title", "description", "validation", "priority", "status",
                    "milestone_type", "milestone_target", "milestone_description",
                    "milestone_result", "ai_proposal", "proposed_model",
                    "selected_model", "model_selection_reason",
                }
                data = {k: v for k, v in (payload or {}).items() if k in allowed and v is not None}
                c = get_db_connection()
                cur = c.cursor()
                ex_row = cur.execute(
                    "SELECT t.*, p.folder_path FROM tasks t LEFT JOIN projects p ON p.id = t.project_id WHERE t.id = ?",
                    (task_id,),
                ).fetchone()
                existing = dict(ex_row) if ex_row else {}
                if "validation" in data and "milestone_description" not in data:
                    data["milestone_description"] = data["validation"]
                elif "milestone_description" in data and "validation" not in data:
                    data["validation"] = data["milestone_description"]
                raw_sel = (data.get("selected_model") or "").strip() if "selected_model" in data else None
                if raw_sel is not None:
                    if raw_sel.lower() in ("", "auto", "automatico", "automático", "recommended"):
                        data.pop("selected_model", None)
                        raw_sel = "auto"
                    else:
                        data["selected_model"] = canonical_model_name(raw_sel)
                if "proposed_model" in data and data["proposed_model"]:
                    data["proposed_model"] = canonical_model_name(data["proposed_model"])
                if (existing and any(k in data for k in ("title", "description", "validation", "priority", "milestone_type", "ai_proposal"))) or raw_sel == "auto":
                    rec = _ms.recommend_model_for_task({**existing, **data}, prefer_available=True)
                    if "proposed_model" not in data or not data["proposed_model"]:
                        data["proposed_model"] = rec["proposed_model"]
                    if "model_selection_reason" not in data or not data["model_selection_reason"]:
                        data["model_selection_reason"] = rec["reason"]
                    prev_prop = (existing.get("proposed_model") or "").strip()
                    prev_sel = (existing.get("selected_model") or "").strip()
                    was_overridden = bool(prev_sel and prev_prop and prev_sel != prev_prop)
                    if raw_sel == "auto" or ("selected_model" not in data and not was_overridden):
                        data["selected_model"] = data["proposed_model"]
                if not data:
                    c.close()
                    return {"success": True, "message": "Nada que actualizar"}
                fields = [f"{k} = ?" for k in data]
                vals = list(data.values()) + [task_id]
                cur.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?", tuple(vals))
                c.commit()
                upd = cur.execute("SELECT proposed_model, selected_model, model_selection_reason, status FROM tasks WHERE id = ?", (task_id,)).fetchone()
                c.close()
                if upd and upd["status"] == "in_progress":
                    try:
                        eq_mod.sync_execution_queue_file()
                    except Exception:
                        pass
                return {
                    "success": True,
                    "proposed_model": upd["proposed_model"] if upd else "",
                    "selected_model": upd["selected_model"] if upd else "",
                    "model_selection_reason": upd["model_selection_reason"] if upd else "",
                }

            async def _hot_launch_task(task_id: int, payload: Optional[Dict[str, Any]] = Body(default=None)):
                import app.services.execution_queue as _eq
                _eq = importlib.reload(_eq)
                p = payload or {}
                kwargs: Dict[str, Any] = {}
                if p.get("title") and str(p["title"]).strip():
                    kwargs["title"] = str(p["title"]).strip()
                if p.get("description") is not None:
                    kwargs["description"] = str(p["description"]).strip()
                if p.get("validation") is not None:
                    kwargs["validation"] = str(p["validation"]).strip()
                elif p.get("milestone_description") is not None:
                    kwargs["validation"] = str(p["milestone_description"]).strip()
                if p.get("milestone_type") is not None:
                    kwargs["milestone_type"] = p["milestone_type"]
                if p.get("milestone_target") is not None:
                    kwargs["milestone_target"] = str(p["milestone_target"]).strip()
                if p.get("priority") and str(p["priority"]).strip():
                    kwargs["priority"] = str(p["priority"]).strip()
                if p.get("selected_model") and str(p["selected_model"]).strip():
                    kwargs["selected_model"] = str(p["selected_model"]).strip()
                res = _eq.launch_task(task_id, **kwargs)
                if p.get("start_runner") and isinstance(res, dict) and res.get("success"):
                    import app.services.queue_runner as _qr
                    _qr.RUNNER_STATE["stop_requested"] = False
                    run_res = _qr.start_queue_runner()
                    res["runner_started"] = bool(run_res.get("success"))
                    res["runner"] = run_res
                return res

            async def _hot_project_overview(project_id: str):
                import app.services.project_overview as po
                po = importlib.reload(po)
                c = get_db_connection()
                try:
                    res = po.build_project_overview(project_id, c)
                finally:
                    c.close()
                if not res.get("success"):
                    raise HTTPException(status_code=404, detail=res.get("detail", "Proyecto no encontrado"))
                return res

            async def _hot_project_docs_file(project_id: str, path: str):
                from fastapi.responses import FileResponse
                import app.services.project_overview as po
                po = importlib.reload(po)
                c = get_db_connection()
                try:
                    row = c.execute("SELECT folder_path FROM projects WHERE id = ?", (project_id,)).fetchone()
                finally:
                    c.close()
                if not row:
                    raise HTTPException(status_code=404, detail="Proyecto no encontrado")
                target = po.resolve_project_file(row["folder_path"], path)
                if not target:
                    raise HTTPException(status_code=404, detail="Fichero no permitido o inexistente")
                media = po.media_type_for_file(target)
                return FileResponse(target, media_type=media, headers={"Cache-Control": "no-cache"})

            async def _hot_toggle_project_protocol(project_id: str, protocol_id: int, payload: Dict[str, Any] = Body(default={})):
                p = payload or {}
                enabled = 1 if bool(p.get("is_enabled", True)) else 0
                c = get_db_connection()
                try:
                    cur = c.cursor()
                    cur.execute(
                        "UPDATE project_protocols SET is_enabled = ? WHERE id = ? AND project_id = ?",
                        (enabled, protocol_id, project_id),
                    )
                    c.commit()
                    if cur.rowcount == 0:
                        raise HTTPException(status_code=404, detail="Paso de protocolo no encontrado")
                    row = cur.execute("SELECT * FROM project_protocols WHERE id = ?", (protocol_id,)).fetchone()
                    return {"success": True, "protocol": dict(row)}
                finally:
                    c.close()

            async def _hot_generate_validation_report(project_id: str):
                import app.services.project_overview as po
                po = importlib.reload(po)
                c = get_db_connection()
                try:
                    res = po.generate_project_validation_report(project_id, c)
                finally:
                    c.close()
                if not res.get("success"):
                    raise HTTPException(status_code=404, detail=res.get("detail", "Proyecto no encontrado"))
                return res

            async def _hot_update_project_general(project_id: str, payload: Dict[str, Any] = Body(default={})):
                import app.services.project_overview as po
                po = importlib.reload(po)
                c = get_db_connection()
                try:
                    res = po.update_project_general_info(project_id, payload or {}, c)
                finally:
                    c.close()
                if not res.get("success"):
                    detail = res.get("detail", "No se pudo actualizar")
                    code = 404 if "no encontrado" in detail.lower() else 400
                    raise HTTPException(status_code=code, detail=detail)
                return res

            async def _hot_get_skill_doc(folder: str, sub: Optional[str] = None):
                import app.services.project_overview as po
                po = importlib.reload(po)
                if not folder or "/" in folder or "\\" in folder or ".." in folder:
                    raise HTTPException(status_code=400, detail="Skill no válida")
                if sub and ("/" in sub or "\\" in sub or ".." in sub):
                    raise HTTPException(status_code=400, detail="Sub-skill no válida")
                res = po.read_skill_doc(folder, sub=sub)
                if not res:
                    raise HTTPException(status_code=404, detail="Skill sin SKILL.md ni README.md")
                return res

            async def _hot_iterate_task(task_id: int, payload: Dict[str, Any] = Body(default={})):
                import app.services.task_iteration as ti
                ti = importlib.reload(ti)
                p = payload or {}
                comment = str(p.get("comment") or "").strip()
                if not comment:
                    raise HTTPException(status_code=400, detail="El comentario es obligatorio")
                res = ti.create_iteration_subtask(
                    task_id,
                    comment,
                    launch=bool(p.get("launch")),
                    start_runner=bool(p.get("start_runner")),
                )
                if not res.get("success"):
                    raise HTTPException(status_code=404, detail=res.get("error", "Tarea no encontrada"))
                return res

            async def _hot_project_summary(project_id: str, use_llm: bool = True):
                import asyncio
                import app.services.project_summary_service as pss
                pss = importlib.reload(pss)
                res = await asyncio.to_thread(pss.build_project_summary, project_id, use_llm)
                if not res.get("success"):
                    raise HTTPException(status_code=404, detail=res.get("error", "Proyecto no encontrado"))
                return res

            async def _hot_tg_listener_status():
                from app.services.telegram_bot_listener import get_listener_status
                return get_listener_status()

            async def _hot_tg_listener_start():
                from app.services.telegram_bot_listener import start_listener
                return start_listener()

            async def _hot_tg_listener_stop():
                from app.services.telegram_bot_listener import stop_listener
                return stop_listener()

            _upsert_route("/api/projects/{project_id}/summary", _hot_project_summary, ["GET"])
            _upsert_route("/api/tasks/{task_id}/iterate", _hot_iterate_task, ["POST"])
            _upsert_route("/api/telegram/listener/status", _hot_tg_listener_status, ["GET"])
            _upsert_route("/api/telegram/listener/start", _hot_tg_listener_start, ["POST"])
            _upsert_route("/api/telegram/listener/stop", _hot_tg_listener_stop, ["POST"])
            _upsert_route("/api/projects/{project_id}/general", _hot_update_project_general, ["PATCH"])
            _upsert_route("/api/projects/{project_id}/overview", _hot_project_overview, ["GET"])
            _upsert_route("/api/projects/{project_id}/docs-file", _hot_project_docs_file, ["GET"])
            _upsert_route("/api/projects/{project_id}/protocols/{protocol_id}", _hot_toggle_project_protocol, ["PATCH"])
            _upsert_route("/api/projects/{project_id}/validation-report", _hot_generate_validation_report, ["POST"])
            _upsert_route("/api/skills/{folder}/doc", _hot_get_skill_doc, ["GET"])
            _upsert_route("/api/models/tasks-overview", _hot_models_tasks_overview, ["GET"])
            _upsert_route("/api/tasks/recommend-model", _hot_recommend_model, ["POST"], before_dynamic_task=True)
            _upsert_route("/api/tasks/analyze-proposal", _hot_analyze_proposal, ["POST"], before_dynamic_task=True)
            _upsert_route("/api/tasks", _hot_create_task, ["POST"])
            _upsert_route("/api/tasks/smart-create", _hot_smart_create, ["POST"], before_dynamic_task=True)
            _upsert_route("/api/tasks/intake", _hot_smart_create, ["POST"], before_dynamic_task=True)
            _upsert_route("/api/tasks/decompose", _hot_decompose, ["POST"], before_dynamic_task=True)
            _upsert_route("/api/tasks/{task_id}/recommend-model", _hot_get_task_recommend, ["GET"])
            _upsert_route("/api/tasks/{task_id}/model", _hot_update_task_model, ["PATCH", "POST"])
            _upsert_route("/api/tasks/{task_id}", _hot_update_task, ["PUT"])
            _upsert_route("/api/tasks/{task_id}/launch", _hot_launch_task, ["POST"])

            live_app.state._motor_patch_ver = _LIVE_MOTOR_PATCH_VER
            changed = True
            try:
                if not os.environ.get("PYTEST_CURRENT_TEST"):
                    import app.services.telegram_bot_listener as _tg_bot
                    _tg_bot = importlib.reload(_tg_bot)
                    _tg_bot.start_listener()
            except Exception:
                pass

        if changed:
            live_app.openapi_schema = None
    except Exception:
        pass


_ensure_live_status_routes()
