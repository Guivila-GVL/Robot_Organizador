import json, shutil, subprocess, pathlib
import pytest
from app.services.remote_url import resolve_remote_url

CFG = {"tailscale_ip": "100.84.60.82", "https_proxies": {"8002": "https://desktop-jepf068.tail371773.ts.net", "8006": "https://desktop-jepf068.tail371773.ts.net:8443"}}
CASES = [
    ("http://localhost:3000", "http://100.84.60.82:3000"),
    ("http://127.0.0.1:8050/x?a=1", "http://100.84.60.82:8050/x?a=1"),
    ("http://localhost:5678/", "http://100.84.60.82:5678/"),
    ("http://localhost:8006", "https://desktop-jepf068.tail371773.ts.net:8443"),
    ("http://127.0.0.1:8002/mobile", "https://desktop-jepf068.tail371773.ts.net/mobile"),
    ("https://github.com/x", "https://github.com/x"),
]

@pytest.mark.parametrize("src,exp", CASES)
def test_python(src, exp):
    assert resolve_remote_url(src, CFG) == exp

@pytest.mark.skipif(not shutil.which("node"), reason="node no disponible")
def test_js_mirror():
    js = pathlib.Path(__file__).parent.parent / "app" / "static" / "js" / "remote_url.js"
    code = "const r=require(%s);const c=%s;console.log(JSON.stringify(%s.map(s=>r.resolveRemoteUrl(s,c))))" % (
        json.dumps(str(js)), json.dumps(CFG), json.dumps([c[0] for c in CASES]))
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [c[1] for c in CASES]

def test_wired_in_templates():
    base = pathlib.Path(__file__).parent.parent / "app" / "templates"
    for f in ("index.html", "mobile.html"):
        assert "remote_url.js" in (base / f).read_text(encoding="utf-8")
