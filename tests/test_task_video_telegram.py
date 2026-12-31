import os
from unittest import mock
from app.services import video_reporter as vr, telegram_service as ts

TASK = {"id": 9991, "title": "Prueba", "project_name": "Demo", "project_id": "demo"}


def _is_mp4(p):
    with open(p, "rb") as f:
        return f.read(12)[4:8] == b"ftyp"


def test_fallback_video(tmp_path):
    out = str(tmp_path / "t.mp4")
    vr.generate_fallback_video(TASK, out, "abcdef1234", ["a.py", "b.py"], "PASS")
    assert os.path.getsize(out) > 1000 and os.path.getsize(out) < 15 * 1024 * 1024
    assert _is_mp4(out)


def test_generate_task_video_without_url(tmp_path):
    with mock.patch.object(vr, "VIDEO_DIR", str(tmp_path)):
        p = vr.generate_task_video(TASK, web_url="")
    assert p and _is_mp4(p)


def test_web_failure_falls_back(tmp_path):
    with mock.patch.object(vr, "VIDEO_DIR", str(tmp_path)), \
         mock.patch.object(vr, "generate_web_video", side_effect=RuntimeError("x")):
        p = vr.generate_task_video(TASK, web_url="http://localhost:1")
    assert p and _is_mp4(p)


def test_send_video_mocked(tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"\x00\x00\x00\x18ftypmp42data")
    resp = mock.MagicMock()
    resp.read.return_value = b'{"ok": true}'
    resp.__enter__.return_value = resp
    with mock.patch.object(ts.urllib.request, "urlopen", return_value=resp) as u:
        r = ts.send_telegram_video(str(f), "hola")
    assert r["success"]
    req = u.call_args[0][0]
    assert req.full_url.endswith("/sendVideo") and b"video/mp4" in req.data


def test_send_video_error_falls_back_to_text(tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x")
    with mock.patch.object(ts.urllib.request, "urlopen", side_effect=OSError("net")), \
         mock.patch.object(ts, "send_telegram_message", return_value={"success": True}) as m:
        r = ts.send_telegram_video(str(f), "c")
    assert m.called and r["success"]


def test_safe_step_never_raises():
    with mock.patch.object(vr, "generate_task_video", side_effect=RuntimeError("boom")):
        assert vr.send_task_video_safe(TASK, "c") is False


def test_web_vs_internal_detection():
    assert vr.is_web_change(["web/app/how-it-works/page.js"])
    assert vr.is_web_change(["app/templates/index.html"])
    assert not vr.is_web_change(["app/services/x.py", "tests/test_a.py", "docs/a.md"])


def test_route_deduction():
    assert vr.deduce_routes(["web/app/how-it-works/page.js"]) == ["/how-it-works"]
    assert vr.deduce_routes(["web/app/page.js"]) == ["/"]
    assert vr.deduce_routes(["web/app/(m)/pricing/page.tsx", "x.py"]) == ["/pricing"]
    assert vr.deduce_routes(["pages/about.jsx"]) == ["/about"]


def test_diff_console_video_real_commit(tmp_path):
    out = str(tmp_path / "d.mp4")
    assert vr.get_commit_diff("fd2ab5a")
    vr.generate_diff_video(TASK, out, "fd2ab5a", "tests/test_x.py ....\n4 passed in 1.2s")
    assert _is_mp4(out) and 1000 < os.path.getsize(out) < 15 * 1024 * 1024


def test_bars_fallback(tmp_path):
    out = str(tmp_path / "b.mp4")
    vr.generate_diff_video(TASK, out, "fd2ab5a", "") if False else vr._write_mp4(vr._render_bars_frames(vr.get_numstat("fd2ab5a")), out)
    assert _is_mp4(out)
