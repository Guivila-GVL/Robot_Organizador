"""Resolución de URLs localhost -> Tailscale (IP o Tailscale Serve HTTPS)."""
import re
import subprocess

DEFAULT_IP = "100.84.60.82"
DEFAULT_PROXIES = {
    "8002": "https://desktop-jepf068.tail371773.ts.net",
    "8006": "https://desktop-jepf068.tail371773.ts.net:8443",
}
_RE = re.compile(r"^http://(?:localhost|127\.0\.0\.1)(?::(\d+))?(?=[/?#]|$)", re.I)


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return ""


def detect_tailscale_ip() -> str:
    out = _run(["tailscale", "ip", "-4"]).strip().splitlines()
    return out[0].strip() if out and out[0].strip().startswith("100.") else DEFAULT_IP


def detect_https_proxies() -> dict:
    out = _run(["tailscale", "serve", "status"])
    res, host = {}, None
    for line in out.splitlines():
        m = re.match(r"^(https://\S+)", line)
        if m:
            host = m.group(1)
            continue
        p = re.search(r"proxy http://(?:127\.0\.0\.1|localhost):(\d+)", line)
        if p and host:
            res[p.group(1)] = host
    return res or dict(DEFAULT_PROXIES)


def get_remote_config() -> dict:
    return {"tailscale_ip": detect_tailscale_ip(), "https_proxies": detect_https_proxies()}


def resolve_remote_url(url, config=None) -> str:
    cfg = config or get_remote_config()
    s = str(url or "").strip()
    m = _RE.match(s)
    if not m:
        return s
    rest = s[m.end():]
    px = cfg.get("https_proxies", {}).get(m.group(1) or "80")
    if px:
        return px.rstrip("/") + rest
    return "http://" + cfg["tailscale_ip"] + (":" + m.group(1) if m.group(1) else "") + rest
