"""
Cliente ligero para motores IA externos/gratuitos compatibles con OpenAI API:
  - OpenRouter (:free, ej. qwen/qwen3-coder:free, deepseek/deepseek-r1:free)
  - Groq (llama-3.3-70b-versatile, qwen-qwq-32b, etc.)
  - Ollama local (OLLAMA_BASE_URL, ej. http://127.0.0.1:11434)

No requiere dependencias externas (usa urllib.request) y lee variables de entorno
y el fichero `.env` del proyecto si existe.
"""

import json
import os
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

# Catálogo canónico de motores gratuitos/externos para Watchdog, selector y Multi-Runner
EXTERNAL_FREE_MODELS: Dict[str, Dict[str, Any]] = {
    "OpenRouter: Qwen3 Coder (:free)": {
        "cli_id": "qwen/qwen3-coder:free",
        "provider": "openrouter",
        "env_key": "OPENROUTER_API_KEY",
        "power_rank": 8,
        "tier": "OpenRouter :free · Qwen3 Coder (0€)",
        "is_external": True,
        "is_free": True,
    },
    "OpenRouter: DeepSeek R1 (:free)": {
        "cli_id": "deepseek/deepseek-r1:free",
        "provider": "openrouter",
        "env_key": "OPENROUTER_API_KEY",
        "power_rank": 9,
        "tier": "OpenRouter :free · DeepSeek R1 (0€)",
        "is_external": True,
        "is_free": True,
    },
    "Groq: Llama 3.3 70B": {
        "cli_id": DEFAULT_GROQ_MODEL,
        "provider": "groq",
        "env_key": "GROQ_API_KEY",
        "power_rank": 10,
        "tier": "Groq Free Tier · Ultra-rápido (0€)",
        "is_external": True,
        "is_free": True,
    },
    "Ollama: Local": {
        "cli_id": DEFAULT_OLLAMA_MODEL,
        "provider": "ollama",
        "env_key": "OLLAMA_BASE_URL",
        "power_rank": 11,
        "tier": "Ollama Local · 100% Privado (0€)",
        "is_external": True,
        "is_free": True,
    },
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


def get_external_providers_status(check_ollama_live: bool = False) -> List[Dict[str, Any]]:
    """Devuelve el estado de configuración y disponibilidad de OpenRouter :free, Groq y Ollama."""
    or_key = get_env_var("OPENROUTER_API_KEY")
    or_model = get_env_var("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODELS[0])
    groq_key = get_env_var("GROQ_API_KEY")
    groq_model = get_env_var("GROQ_MODEL", DEFAULT_GROQ_MODEL)
    ollama_url = get_env_var("OLLAMA_BASE_URL")
    ollama_model = get_env_var("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)

    ollama_available = bool(ollama_url)
    if ollama_url and check_ollama_live:
        ollama_available = _check_ollama_reachable(ollama_url)

    return [
        {
            "id": "openrouter",
            "name": "OpenRouter (:free)",
            "model": or_model,
            "configured": bool(or_key),
            "available": bool(or_key),
            "base_url": "https://openrouter.ai/api/v1",
            "status_label": "Configurado" if or_key else "Sin API Key",
            "env_var": "OPENROUTER_API_KEY",
        },
        {
            "id": "groq",
            "name": "Groq",
            "model": groq_model,
            "configured": bool(groq_key),
            "available": bool(groq_key),
            "base_url": "https://api.groq.com/openai/v1",
            "status_label": "Configurado" if groq_key else "Sin API Key",
            "env_var": "GROQ_API_KEY",
        },
        {
            "id": "ollama",
            "name": "Ollama Local",
            "model": ollama_model,
            "configured": bool(ollama_url),
            "available": ollama_available,
            "base_url": ollama_url or "http://127.0.0.1:11434",
            "status_label": (
                "Activo" if (ollama_url and ollama_available)
                else ("Configurado (offline)" if ollama_url else "Sin URL")
            ),
            "env_var": "OLLAMA_BASE_URL",
        },
    ]


def get_available_external_models(check_ollama_live: bool = False) -> List[Dict[str, Any]]:
    """Lista los modelos gratuitos/externos del catálogo que están configurados y listos para usarse."""
    providers = {p["id"]: p for p in get_external_providers_status(check_ollama_live=check_ollama_live)}
    out: List[Dict[str, Any]] = []
    for name, meta in EXTERNAL_FREE_MODELS.items():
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
            "tier": meta["tier"],
            "is_external": True,
            "is_free": True,
            "is_exhausted": False,
            "quota_remaining_pct": 100,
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
    Ejecuta una petición de chat completion priorizando OpenRouter (:free) -> Groq -> Ollama.
    Devuelve {"success": True, "content": ..., "provider": ..., "model": ...}
    o {"success": False, "error": ..., "errors": [...]}.
    """
    attempts = _build_provider_attempts(preferred_provider=preferred_provider, preferred_model=preferred_model)
    if not attempts:
        return {"success": False, "error": "No hay motores externos configurados (OPENROUTER_API_KEY, GROQ_API_KEY, OLLAMA_BASE_URL)"}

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
