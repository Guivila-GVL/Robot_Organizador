"""
Cliente ligero para motores IA externos/gratuitos y económicos compatibles con OpenAI API:
  - OpenRouter (:free, ej. qwen/qwen3-coder:free, deepseek/deepseek-r1:free)
  - Groq (llama-3.3-70b-versatile, qwen-qwq-32b, etc.)
  - Ollama local (OLLAMA_BASE_URL, ej. http://127.0.0.1:11434)
  - DeepSeek Directo (DEEPSEEK_API_KEY -> deepseek-flash, deepseek-v4-pro)

No requiere dependencias externas (usa urllib.request) y lee variables de entorno
y el fichero `.env` del proyecto si existe.
"""

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOTENV_PATH = os.path.join(PROJECT_ROOT, ".env")

DEFAULT_OPENROUTER_MODELS = [
    "qwen/qwen3-coder:free",
    "deepseek/deepseek-r1:free",
]
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_OLLAMA_MODEL = "qwen2.5-coder:7b"
DEFAULT_DEEPSEEK_MODELS = [
    "deepseek-flash",
    "deepseek-v4-pro",
]

# Caché en memoria breve (60s) para consultas de saldo/cuota en vivo
_LIVE_QUOTA_CACHE: Dict[str, Dict[str, Any]] = {}
_LIVE_QUOTA_TTL_SECONDS = 60.0

# Catálogo canónico de motores gratuitos/externos para Watchdog, selector y Multi-Runner
EXTERNAL_FREE_MODELS: Dict[str, Dict[str, Any]] = {
    "OpenRouter: Qwen3 Coder (:free)": {
        "cli_id": "qwen/qwen3-coder:free",
        "provider": "openrouter",
        "env_key": "OPENROUTER_API_KEY",
        "power_rank": 12,
        "category": "Gratis",
        "level": "Free",
        "tier": "OpenRouter :free · Qwen3 Coder (0€)",
        "is_external": True,
        "is_free": True,
    },
    "OpenRouter: DeepSeek R1 (:free)": {
        "cli_id": "deepseek/deepseek-r1:free",
        "provider": "openrouter",
        "env_key": "OPENROUTER_API_KEY",
        "power_rank": 13,
        "category": "Gratis",
        "level": "Free",
        "tier": "OpenRouter :free · DeepSeek R1 (0€)",
        "is_external": True,
        "is_free": True,
    },
    "Groq: Llama 3.3 70B": {
        "cli_id": DEFAULT_GROQ_MODEL,
        "provider": "groq",
        "env_key": "GROQ_API_KEY",
        "power_rank": 14,
        "category": "Gratis",
        "level": "Free",
        "tier": "Groq Free Tier · Ultra-rápido (0€)",
        "is_external": True,
        "is_free": True,
    },
    "Ollama: Local": {
        "cli_id": DEFAULT_OLLAMA_MODEL,
        "provider": "ollama",
        "env_key": "OLLAMA_BASE_URL",
        "power_rank": 15,
        "category": "Gratis",
        "level": "Free",
        "tier": "Ollama Local · 100% Privado (0€)",
        "is_external": True,
        "is_free": True,
    },
}

DEEPSEEK_DIRECT_MODELS: Dict[str, Dict[str, Any]] = {
    "DeepSeek: Flash": {
        "cli_id": "deepseek-flash",
        "provider": "deepseek",
        "env_key": "DEEPSEEK_API_KEY",
        "power_rank": 10,
        "category": "Tokens",
        "level": "Low",
        "tier": "DeepSeek Directo · Ultra-económico (Tokens)",
        "is_external": True,
        "is_free": False,
    },
    "DeepSeek: V4 Pro": {
        "cli_id": "deepseek-v4-pro",
        "provider": "deepseek",
        "env_key": "DEEPSEEK_API_KEY",
        "power_rank": 9,
        "category": "Tokens",
        "level": "High",
        "tier": "DeepSeek V4 Pro · Razonamiento Económico (Tokens)",
        "is_external": True,
        "is_free": False,
    },
}

ALL_EXTERNAL_MODELS: Dict[str, Dict[str, Any]] = {
    **EXTERNAL_FREE_MODELS,
    **DEEPSEEK_DIRECT_MODELS,
}


def _load_dotenv_dict(dotenv_path: Optional[str] = None) -> Dict[str, str]:
    path = dotenv_path or DOTENV_PATH
    out: Dict[str, str] = {}
    if not path or not os.path.isfile(path):
        return out
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k:
                    out[k] = v
    except Exception:
        pass
    return out


def get_env_var(name: str, default: str = "") -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    dotenv = _load_dotenv_dict()
    return (dotenv.get(name, "") or default).strip()


def _check_ollama_reachable(base_url: str, timeout: float = 0.6) -> bool:
    if not base_url:
        return False
    url = base_url.rstrip("/") + "/api/tags"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= getattr(resp, "status", 200) < 300
    except Exception:
        return False


def fetch_deepseek_balance(
    api_key: Optional[str] = None,
    timeout: float = 3.5,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Consulta el saldo real en vivo de DeepSeek Directo (`GET https://api.deepseek.com/user/balance`)."""
    key = (api_key or get_env_var("DEEPSEEK_API_KEY")).strip()
    if not key:
        return {"ok": False, "is_available": False, "total_balance": 0.0, "currency": "USD", "display": "Sin API Key"}

    cache_key = f"deepseek:{key[-6:]}"
    cached = _LIVE_QUOTA_CACHE.get(cache_key)
    now = time.time()
    if not force_refresh and cached and (now - cached.get("_ts", 0)) < _LIVE_QUOTA_TTL_SECONDS:
        return dict(cached["data"])

    try:
        req = urllib.request.Request(
            "https://api.deepseek.com/user/balance",
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        is_avail = bool(data.get("is_available", False))
        infos = data.get("balance_infos") or []
        total = 0.0
        currency = "USD"
        if infos:
            first = infos[0]
            currency = str(first.get("currency") or "USD").upper()
            try:
                total = float(first.get("total_balance") or 0.0)
            except Exception:
                total = 0.0
        display = f"${total:.2f} {currency}" if currency == "USD" else f"{total:.2f} {currency}"
        out = {
            "ok": True,
            "is_available": is_avail and total > 0,
            "total_balance": total,
            "currency": currency,
            "display": display,
            "raw": data,
        }
        _LIVE_QUOTA_CACHE[cache_key] = {"_ts": now, "data": out}
        return out
    except Exception as e:
        return {
            "ok": False,
            "is_available": False,
            "total_balance": None,
            "currency": "USD",
            "display": "No disponible",
            "error": str(e),
        }


def fetch_openrouter_quota(
    api_key: Optional[str] = None,
    timeout: float = 3.5,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Consulta la cuota diaria gratuita real de OpenRouter (`GET https://openrouter.ai/api/v1/auth/key`)."""
    key = (api_key or get_env_var("OPENROUTER_API_KEY")).strip()
    if not key:
        return {"ok": False, "used": 0, "limit": 0, "remaining": 0, "display": "Sin API Key"}

    cache_key = f"openrouter:{key[-6:]}"
    cached = _LIVE_QUOTA_CACHE.get(cache_key)
    now = time.time()
    if not force_refresh and cached and (now - cached.get("_ts", 0)) < _LIVE_QUOTA_TTL_SECONDS:
        return dict(cached["data"])

    try:
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/auth/key",
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        payload = json.loads(raw)
        data = payload.get("data") if isinstance(payload, dict) and "data" in payload else payload
        daily = (data or {}).get("free_model_daily_requests") or {}
        used = int(daily.get("used", 0) or 0)
        limit = int(daily.get("limit", 50) or 50)
        remaining = int(daily.get("remaining", max(0, limit - used)) or 0)
        pct = int(round((remaining / float(limit)) * 100)) if limit > 0 else 0
        out = {
            "ok": True,
            "used": used,
            "limit": limit,
            "remaining": remaining,
            "quota_remaining_pct": max(0, min(100, pct)),
            "display": f"{remaining}/{limit} reqs/día",
            "raw": data,
        }
        _LIVE_QUOTA_CACHE[cache_key] = {"_ts": now, "data": out}
        return out
    except Exception as e:
        return {
            "ok": False,
            "used": None,
            "limit": None,
            "remaining": None,
            "quota_remaining_pct": 100,
            "display": "Cuota :free activa",
            "error": str(e),
        }


def get_external_providers_status(
    check_ollama_live: bool = False,
    check_quotas_live: bool = False,
) -> List[Dict[str, Any]]:
    """Devuelve el estado de configuración y disponibilidad de OpenRouter :free, Groq, Ollama y DeepSeek Directo."""
    or_key = get_env_var("OPENROUTER_API_KEY")
    or_model = get_env_var("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODELS[0])
    groq_key = get_env_var("GROQ_API_KEY")
    groq_model = get_env_var("GROQ_MODEL", DEFAULT_GROQ_MODEL)
    ollama_url = get_env_var("OLLAMA_BASE_URL")
    ollama_model = get_env_var("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    ds_key = get_env_var("DEEPSEEK_API_KEY")
    ds_model = get_env_var("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODELS[0])

    ollama_available = bool(ollama_url)
    if ollama_url and check_ollama_live:
        ollama_available = _check_ollama_reachable(ollama_url)

    or_quota: Dict[str, Any] = {}
    if or_key and check_quotas_live:
        or_quota = fetch_openrouter_quota(or_key)
    elif or_key:
        cached_or = _LIVE_QUOTA_CACHE.get(f"openrouter:{or_key[-6:]}")
        if cached_or:
            or_quota = dict(cached_or["data"])

    ds_balance: Dict[str, Any] = {}
    if ds_key and check_quotas_live:
        ds_balance = fetch_deepseek_balance(ds_key)
    elif ds_key:
        cached_ds = _LIVE_QUOTA_CACHE.get(f"deepseek:{ds_key[-6:]}")
        if cached_ds:
            ds_balance = dict(cached_ds["data"])

    or_display = or_quota.get("display") or ("Configurado (:free)" if or_key else "Sin API Key")
    or_pct = or_quota.get("quota_remaining_pct", 100 if or_key else 0)
    or_available = bool(or_key) and (or_quota.get("remaining", 1) > 0 if or_quota.get("ok") else True)

    ds_available = bool(ds_key) and (ds_balance.get("is_available", True) if ds_balance.get("ok") else True)
    ds_display = ds_balance.get("display") or ("Configurado (Tokens)" if ds_key else "Sin API Key")

    return [
        {
            "id": "openrouter",
            "name": "OpenRouter (:free)",
            "model": or_model,
            "category": "Gratis",
            "configured": bool(or_key),
            "available": or_available,
            "base_url": "https://openrouter.ai/api/v1",
            "status_label": or_display if or_key else "Sin API Key",
            "quota_display": or_display,
            "quota_remaining_pct": or_pct,
            "free_daily_used": or_quota.get("used"),
            "free_daily_limit": or_quota.get("limit"),
            "free_daily_remaining": or_quota.get("remaining"),
            "env_var": "OPENROUTER_API_KEY",
        },
        {
            "id": "groq",
            "name": "Groq",
            "model": groq_model,
            "category": "Gratis",
            "configured": bool(groq_key),
            "available": bool(groq_key),
            "base_url": "https://api.groq.com/openai/v1",
            "status_label": "Configurado (0€)" if groq_key else "Sin API Key",
            "quota_display": "Tier Gratuito (0€)" if groq_key else "Sin API Key",
            "quota_remaining_pct": 100 if groq_key else 0,
            "env_var": "GROQ_API_KEY",
        },
        {
            "id": "ollama",
            "name": "Ollama Local",
            "model": ollama_model,
            "category": "Gratis",
            "configured": bool(ollama_url),
            "available": ollama_available,
            "base_url": ollama_url or "http://127.0.0.1:11434",
            "status_label": (
                "Activo" if (ollama_url and ollama_available)
                else ("Configurado (offline)" if ollama_url else "Sin URL")
            ),
            "quota_display": "Local 100% (0€)" if ollama_available else ("Offline" if ollama_url else "Sin URL"),
            "quota_remaining_pct": 100 if ollama_available else 0,
            "env_var": "OLLAMA_BASE_URL",
        },
        {
            "id": "deepseek",
            "name": "DeepSeek Directo",
            "model": ds_model,
            "category": "Tokens",
            "configured": bool(ds_key),
            "available": ds_available,
            "base_url": "https://api.deepseek.com/v1",
            "status_label": ds_display if ds_key else "Sin API Key",
            "quota_display": ds_display,
            "balance_display": ds_display,
            "balance_usd": ds_balance.get("total_balance"),
            "quota_remaining_pct": 100 if ds_available else 0,
            "env_var": "DEEPSEEK_API_KEY",
        },
    ]


def get_available_external_models(
    check_ollama_live: bool = False,
    include_paid_tokens: bool = True,
    check_quotas_live: bool = False,
) -> List[Dict[str, Any]]:
    """Lista los modelos externos (gratuitos + DeepSeek Tokens) configurados y listos para usarse."""
    providers = {
        p["id"]: p
        for p in get_external_providers_status(
            check_ollama_live=check_ollama_live,
            check_quotas_live=check_quotas_live,
        )
    }
    out: List[Dict[str, Any]] = []
    catalog = ALL_EXTERNAL_MODELS if include_paid_tokens else EXTERNAL_FREE_MODELS
    for name, meta in catalog.items():
        prov = providers.get(meta["provider"], {})
        if not prov.get("available"):
            continue
        model_id = prov.get("model") or meta["cli_id"] if meta["provider"] in ("groq", "ollama") else meta["cli_id"]
        if meta["provider"] == "openrouter":
            custom_or = get_env_var("OPENROUTER_MODEL")
            if custom_or and name == "OpenRouter: Qwen3 Coder (:free)":
                model_id = custom_or
        out.append({
            "name": name,
            "cli_id": model_id,
            "provider": meta["provider"],
            "power_rank": meta["power_rank"],
            "category": meta.get("category", "Gratis" if meta.get("is_free") else "Tokens"),
            "level": meta.get("level", "Free" if meta.get("is_free") else "Low"),
            "tier": meta["tier"],
            "is_external": True,
            "is_free": bool(meta.get("is_free", False)),
            "is_exhausted": False,
            "quota_remaining_pct": prov.get("quota_remaining_pct", 100),
            "quota_display": prov.get("quota_display", ""),
            "balance_display": prov.get("balance_display"),
            "balance_usd": prov.get("balance_usd"),
        })
    return out


def has_any_external_provider() -> bool:
    return any(p.get("available") for p in get_external_providers_status(check_ollama_live=False))


def _post_openai_compatible(
    url: str,
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 1200,
    timeout: int = 25,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    headers = {
        "Content-Type": "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)

    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode("utf-8")

    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    data = json.loads(raw)
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("Respuesta sin choices del proveedor OpenAI-compatible")
    msg = choices[0].get("message") or {}
    content = (msg.get("content") or "").strip()
    if not content:
        raise ValueError("Respuesta vacía del modelo externo")
    return {"content": content, "raw": data}


def _build_provider_attempts(preferred_provider: Optional[str] = None, preferred_model: Optional[str] = None) -> List[Dict[str, Any]]:
    or_key = get_env_var("OPENROUTER_API_KEY")
    groq_key = get_env_var("GROQ_API_KEY")
    ollama_url = get_env_var("OLLAMA_BASE_URL")

    attempts: List[Dict[str, Any]] = []
    if or_key:
        or_models = []
        env_or = get_env_var("OPENROUTER_MODEL")
        if env_or:
            or_models.append(env_or)
        for m in DEFAULT_OPENROUTER_MODELS:
            if m not in or_models:
                or_models.append(m)
        if preferred_provider == "openrouter" and preferred_model:
            or_models = [preferred_model] + [m for m in or_models if m != preferred_model]
        for m in or_models:
            attempts.append({
                "provider": "openrouter",
                "model": m,
                "url": "https://openrouter.ai/api/v1/chat/completions",
                "api_key": or_key,
                "extra_headers": {
                    "HTTP-Referer": "https://github.com/Proyecto_RobotOrganizador",
                    "X-Title": "JARVIS RobotOrganizador",
                },
            })

    if groq_key:
        gm = preferred_model if (preferred_provider == "groq" and preferred_model) else get_env_var("GROQ_MODEL", DEFAULT_GROQ_MODEL)
        attempts.append({
            "provider": "groq",
            "model": gm,
            "url": "https://api.groq.com/openai/v1/chat/completions",
            "api_key": groq_key,
            "extra_headers": {},
        })

    if ollama_url:
        om = preferred_model if (preferred_provider == "ollama" and preferred_model) else get_env_var("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
        attempts.append({
            "provider": "ollama",
            "model": om,
            "url": ollama_url.rstrip("/") + "/v1/chat/completions",
            "api_key": get_env_var("OLLAMA_API_KEY", "ollama"),
            "extra_headers": {},
        })

    ds_key = get_env_var("DEEPSEEK_API_KEY")
    if ds_key:
        ds_models = []
        env_ds = get_env_var("DEEPSEEK_MODEL")
        if env_ds:
            ds_models.append(env_ds)
        for m in DEFAULT_DEEPSEEK_MODELS:
            if m not in ds_models:
                ds_models.append(m)
        if preferred_provider == "deepseek" and preferred_model:
            ds_models = [preferred_model] + [m for m in ds_models if m != preferred_model]
        for m in ds_models:
            attempts.append({
                "provider": "deepseek",
                "model": m,
                "url": "https://api.deepseek.com/v1/chat/completions",
                "api_key": ds_key,
                "extra_headers": {},
            })

    if preferred_provider:
        attempts.sort(key=lambda a: 0 if a["provider"] == preferred_provider else 1)
    return attempts


def call_external_chat_completion(
    messages: List[Dict[str, str]],
    *,
    preferred_provider: Optional[str] = None,
    preferred_model: Optional[str] = None,
    temperature: float = 0.2,
    max_tokens: int = 1200,
    timeout: int = 25,
) -> Dict[str, Any]:
    """
    Ejecuta una petición de chat completion priorizando OpenRouter (:free) -> Groq -> Ollama -> DeepSeek Directo.
    Devuelve {"success": True, "content": ..., "provider": ..., "model": ...}
    o {"success": False, "error": ..., "errors": [...]}.
    """
    attempts = _build_provider_attempts(preferred_provider=preferred_provider, preferred_model=preferred_model)
    if not attempts:
        return {"success": False, "error": "No hay motores externos configurados (OPENROUTER_API_KEY, GROQ_API_KEY, OLLAMA_BASE_URL, DEEPSEEK_API_KEY)"}

    errors: List[str] = []
    for att in attempts:
        try:
            res = _post_openai_compatible(
                url=att["url"],
                api_key=att["api_key"],
                model=att["model"],
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                extra_headers=att.get("extra_headers"),
            )
            return {
                "success": True,
                "content": res["content"],
                "provider": att["provider"],
                "model": att["model"],
                "engine_label": f"{att['provider']}:{att['model']}",
            }
        except Exception as e:
            errors.append(f"{att['provider']}:{att['model']} -> {e}")

    return {"success": False, "error": "; ".join(errors), "errors": errors}
