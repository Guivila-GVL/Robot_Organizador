"""Generación de vídeo .mp4 al completar una tarea (Paso 7 del protocolo)."""
import os
import logging
import tempfile
import shutil
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VIDEO_DIR = os.path.join(BASE_DIR, "data", "task_videos")
MAX_BYTES = 15 * 1024 * 1024
W, H, FPS = 1280, 720, 10


def video_path_for(task_id) -> str:
    os.makedirs(VIDEO_DIR, exist_ok=True)
    return os.path.join(VIDEO_DIR, f"task_{task_id}.mp4")


def _font(size: int):
    from PIL import ImageFont
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _write_mp4(frames: List[Any], out_path: str, fps: int = FPS) -> str:
    import imageio
    import numpy as np
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    writer = imageio.get_writer(
        out_path, fps=fps, codec="libx264", macro_block_size=2,
        pixelformat="yuv420p", quality=6,
        ffmpeg_params=["-movflags", "+faststart"],
    )
    try:
        for fr in frames:
            writer.append_data(np.asarray(fr.convert("RGB").resize((W, H))))
    finally:
        writer.close()
    if os.path.getsize(out_path) > MAX_BYTES:
        raise RuntimeError("El vídeo supera 15 MB")
    return out_path


def generate_fallback_video(task: Dict[str, Any], out_path: str, commit: str = "",
                            files: Optional[List[str]] = None, validation: str = "") -> str:
    """Vídeo resumen de ~7s con PIL + imageio."""
    from PIL import Image, ImageDraw
    files = files or []
    lines = [
        ("Proyecto", str(task.get("project_name") or "-")),
        ("Tarea", f"#{task.get('id', '?')} {task.get('title', '')}"),
        ("Commit", commit[:10] if commit else "sin commit"),
        ("Archivos", ", ".join(os.path.basename(f) for f in files[:4]) + (f" (+{len(files) - 4})" if len(files) > 4 else "") if files else "-"),
        ("Validación", validation or "completada"),
        ("Fecha", datetime.now().strftime("%d/%m/%Y %H:%M")),
    ]
    ft, fl, fv = _font(48), _font(30), _font(30)
    frames = []
    n_total = 7 * FPS
    for i in range(n_total):
        img = Image.new("RGB", (W, H), (18, 24, 38))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 90], fill=(37, 99, 235))
        d.text((40, 22), "JARVIS · Tarea completada", font=ft, fill=(255, 255, 255))
        visible = min(len(lines), 1 + i * len(lines) // (n_total - 10))
        y = 140
        for label, val in lines[:visible]:
            d.text((60, y), f"{label}:", font=fl, fill=(147, 197, 253))
            d.text((290, y), val[:70], font=fv, fill=(240, 240, 240))
            y += 80
        d.rectangle([0, H - 10, int(W * (i + 1) / n_total), H], fill=(34, 197, 94))
        frames.append(img)
    return _write_mp4(frames, out_path)


WEB_EXT = (".html", ".htm", ".css", ".scss", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte")
WEB_HINTS = ("templates/", "page.", "component", "/static/", "/web/", "pages/")


def is_web_change(files: Optional[List[str]]) -> bool:
    for f in files or []:
        fl = f.replace("\\", "/").lower()
        if fl.startswith("tests/") or "/tests/" in fl:
            continue
        if fl.endswith(WEB_EXT) and (fl.endswith((".html", ".htm", ".css", ".scss", ".jsx", ".tsx", ".vue", ".svelte"))
                                      or any(h in fl for h in WEB_HINTS)):
            return True
    return False


def deduce_routes(files: Optional[List[str]]) -> List[str]:
    """web/app/how-it-works/page.js -> /how-it-works ; pages/about.jsx -> /about."""
    import re
    routes: List[str] = []
    for f in files or []:
        fl = f.replace("\\", "/")
        m = re.search(r"(?:^|/)app/(.*?)/?page\.(?:js|jsx|ts|tsx)$", fl)
        r = None
        if m:
            r = "/" + re.sub(r"\([^/]*\)/?", "", m.group(1)).strip("/")
        else:
            m = re.search(r"(?:^|/)pages/(.+?)\.(?:js|jsx|ts|tsx)$", fl)
            if m and not m.group(1).startswith(("_", "api/")):
                r = "/" + re.sub(r"(^|/)index$", "", m.group(1)).strip("/")
            else:
                m = re.search(r"(?:^|/)templates/(.+?)\.html?$", fl)
                if m and not m.group(1).startswith(("base", "_", "partials")):
                    r = "/" + m.group(1).strip("/")
        if r is not None and "[" not in r and r not in routes:
            routes.append(r if r else "/")
    return routes


def generate_web_video(url: str, out_path: str, routes: Optional[List[str]] = None) -> str:
    """Recorrido Playwright: portada + rutas afectadas con scroll suave y rótulo de ruta."""
    from playwright.sync_api import sync_playwright
    from PIL import Image, ImageDraw
    tmp = tempfile.mkdtemp(prefix="taskvid_")
    frames = []
    base = url.rstrip("/")
    targets = ["/"] + [r for r in (routes or []) if r != "/"][:4]
    lf = _font(22)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": W, "height": H})
                for ri, route in enumerate(targets):
                    try:
                        page.goto(base + route, wait_until="load", timeout=20000)
                    except Exception:
                        if ri == 0:
                            raise
                        continue
                    page.wait_for_timeout(600)
                    total = page.evaluate("document.documentElement.scrollHeight") or H
                    max_scroll = max(0, min(total - H, 4000))
                    steps = 12 if max_scroll else 1
                    for s in range(steps + 1 if max_scroll else 1):
                        y = int(max_scroll * s / steps) if max_scroll else 0
                        page.evaluate(f"window.scrollTo(0,{y})")
                        page.wait_for_timeout(100)
                        fp = os.path.join(tmp, f"f{ri}_{s}.png")
                        page.screenshot(path=fp)
                        img = Image.open(fp).convert("RGB")
                        img.load()
                        d = ImageDraw.Draw(img, "RGBA")
                        d.rectangle([0, 0, 420, 36], fill=(0, 0, 0, 150))
                        d.text((12, 5), f"Ruta: {route}", font=lf, fill=(255, 255, 255))
                        frames.extend([img] * (20 if not max_scroll else 4))
            finally:
                browser.close()
        if not frames:
            raise RuntimeError("Sin capturas")
        return _write_mp4(frames, out_path)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _git(args: List[str]) -> str:
    import subprocess
    try:
        r = subprocess.run(["git"] + args, cwd=BASE_DIR, capture_output=True, timeout=30)
        return r.stdout.decode("utf-8", "replace")
    except Exception:
        return ""


def get_commit_files(commit: str) -> List[str]:
    out = _git(["show", "--name-only", "--pretty=format:", commit])
    return [l.strip() for l in out.splitlines() if l.strip()]


def get_commit_diff(commit: str, max_lines: int = 40) -> List[tuple]:
    """Devuelve [(kind, text)] con kind in file/hunk/add/del/ctx; hunks más relevantes."""
    raw = _git(["show", "--unified=2", "--pretty=format:", "--no-color", commit])
    files = []  # (name, [hunks]) ; hunk = list[(kind,text)]
    for line in raw.splitlines():
        if line.startswith("diff --git"):
            files.append([line.split(" b/")[-1], []])
        elif not files or line.startswith(("index ", "--- ", "+++ ", "new file", "deleted file", "Binary")):
            continue
        elif line.startswith("@@"):
            files[-1][1].append([("hunk", line[:100])])
        elif files[-1][1]:
            k = "add" if line.startswith("+") else "del" if line.startswith("-") else "ctx"
            files[-1][1][-1].append((k, line))
    # priorizar ficheros de código (no json/datos) y hunks con más cambios
    def prio(f):
        n = f[0].lower()
        return 1 if n.endswith((".json", ".mp4", ".lock")) or n.startswith("data/") or "static/status_docs" in n else 0
    out: List[tuple] = []
    for name, hunks in sorted(files, key=prio):
        if not hunks:
            continue
        hunks = sorted(hunks, key=lambda h: -sum(1 for k, _ in h if k in ("add", "del")))
        out.append(("file", name))
        for h in hunks[:2]:
            out.extend(h)
        if len(out) >= max_lines * 3:
            break
    return out


def get_numstat(commit: str) -> List[tuple]:
    res = []
    for l in _git(["show", "--numstat", "--pretty=format:", commit]).splitlines():
        p = l.split("\t")
        if len(p) == 3:
            res.append((p[2], int(p[0]) if p[0].isdigit() else 0, int(p[1]) if p[1].isdigit() else 0))
    return res


_COLORS = {"add": ((20, 60, 30), (134, 239, 172)), "del": ((70, 25, 25), (252, 165, 165)),
           "ctx": ((30, 30, 36), (190, 190, 200)), "hunk": ((30, 41, 80), (147, 197, 253)),
           "file": ((55, 48, 100), (255, 255, 255))}


def _render_diff_frames(diff: List[tuple], per_page: int = 14, secs: float = 3.5) -> List[Any]:
    from PIL import Image, ImageDraw
    fm = _font(26)
    try:
        from PIL import ImageFont
        fm = ImageFont.truetype("consola.ttf", 26)
    except Exception:
        pass
    pages = [diff[i:i + per_page] for i in range(0, min(len(diff), per_page * 4), per_page)] or [[]]
    frames = []
    for pi, pg in enumerate(pages):
        img = Image.new("RGB", (W, H), (22, 22, 28))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 56], fill=(40, 40, 52))
        d.text((24, 12), f"git diff --unified=2   ({pi + 1}/{len(pages)})", font=_font(28), fill=(230, 230, 240))
        y = 66
        for kind, text in pg:
            bg, fg = _COLORS[kind]
            d.rectangle([0, y, W, y + 38], fill=bg)
            d.text((16, y + 3), (text.replace("\t", "  "))[:75], font=fm, fill=fg)
            y += 40
        frames.extend([img] * int(secs * FPS))
    return frames


def _render_console_frames(text: str, secs: float = 4.0) -> List[Any]:
    from PIL import Image, ImageDraw
    try:
        from PIL import ImageFont
        fm = ImageFont.truetype("consola.ttf", 26)
    except Exception:
        fm = _font(24)
    lines = [l[:80] for l in text.replace("\r", "").splitlines() if l.strip()][-16:]
    frames = []
    n = int(secs * FPS)
    for i in range(n):
        img = Image.new("RGB", (W, H), (12, 12, 12))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 44], fill=(45, 45, 45))
        d.text((16, 8), "Terminal · verificación ejecutada", font=_font(24), fill=(220, 220, 220))
        vis = max(1, int(len(lines) * min(1, (i + 1) / (n * 0.6))))
        d.text((20, 62), "$ pytest", font=fm, fill=(250, 250, 120))
        y = 100
        for l in lines[:vis]:
            low = l.lower()
            col = (120, 240, 120) if any(k in low for k in ("pass", "ok", "success")) else \
                  (250, 110, 110) if any(k in low for k in ("fail", "error")) else (210, 210, 210)
            d.text((20, y), l, font=fm, fill=col)
            y += 34
        frames.append(img)
    return frames


def _render_bars_frames(stats: List[tuple], secs: float = 5.0) -> List[Any]:
    from PIL import Image, ImageDraw
    stats = sorted(stats, key=lambda s: -(s[1] + s[2]))[:8] or [("(sin cambios)", 0, 0)]
    mx = max(1, max(a + r for _, a, r in stats))
    fl = _font(24)
    frames = []
    n = int(secs * FPS)
    for i in range(n):
        k = min(1.0, (i + 1) / (n * 0.5))
        img = Image.new("RGB", (W, H), (18, 24, 38))
        d = ImageDraw.Draw(img)
        d.text((30, 14), "Cambios por archivo   +añadidas / -quitadas", font=_font(34), fill=(255, 255, 255))
        y = 90
        for name, a, r in stats:
            d.text((30, y), os.path.basename(name)[:34], font=fl, fill=(220, 220, 230))
            wa, wr = int(500 * a / mx * k), int(500 * r / mx * k)
            d.rectangle([380, y + 4, 380 + wa, y + 30], fill=(34, 197, 94))
            d.rectangle([380 + wa, y + 4, 380 + wa + wr, y + 30], fill=(239, 68, 68))
            d.text((900, y), f"+{a} / -{r}", font=fl, fill=(240, 240, 240))
            y += 70
        frames.append(img)
    return frames


def generate_diff_video(task: Dict[str, Any], out_path: str, commit: str = "", validation: str = "") -> str:
    """Escena A (diff coloreado) + B (consola) o C (barras) como último recurso."""
    frames: List[Any] = []
    diff = get_commit_diff(commit) if commit else []
    if diff:
        frames += _render_diff_frames(diff)
    if validation and validation.strip():
        frames += _render_console_frames(validation)
    if not frames:
        stats = get_numstat(commit) if commit else []
        frames += _render_bars_frames(stats)
    return _write_mp4(frames, out_path)

def _project_url(project_id: str) -> str:
    try:
        from app.database import get_db_connection
        conn = get_db_connection()
        row = conn.execute("SELECT url FROM projects WHERE id = ?", (project_id,)).fetchone()
        conn.close()
        return (row["url"] if row and row["url"] else "").strip()
    except Exception:
        return ""


def generate_task_video(task: Dict[str, Any], commit: str = "", files: Optional[List[str]] = None,
                        validation: str = "", web_url: Optional[str] = None) -> Optional[str]:
    """Genera data/task_videos/task_{id}.mp4 con prueba visual real. Nunca lanza; devuelve ruta o None."""
    try:
        out = video_path_for(task.get("id", "x"))
        if not files and commit:
            files = get_commit_files(commit)
        url = web_url if web_url is not None else _project_url(task.get("project_id", ""))
        if url.lower().startswith(("http://", "https://")) and is_web_change(files):
            try:
                return generate_web_video(url, out, deduce_routes(files))
            except Exception as e:
                logger.warning(f"Recorrido web falló ({e}); usando diff.")
        try:
            return generate_diff_video(task, out, commit, validation)
        except Exception as e:
            logger.warning(f"Vídeo diff falló ({e}); usando resumen.")
        return generate_fallback_video(task, out, commit, files, validation)
    except Exception as e:
        logger.error(f"No se pudo generar vídeo de tarea: {e}")
        return None

def send_task_video_safe(task: Dict[str, Any], caption: str, commit: str = "",
                         files: Optional[List[str]] = None, validation: str = "") -> bool:
    """Paso final no bloqueante: genera y envía vídeo; cualquier fallo se ignora."""
    markup = None
    try:
        # Botones post-vídeo (Tarea #535). Solo se adjuntan: no se espera respuesta (cola no bloqueada).
        if task.get("id") is not None:
            from app.services.task_iteration import task_review_markup
            markup = task_review_markup(int(task["id"]))
    except Exception:
        markup = None
    try:
        path = generate_task_video(task, commit, files, validation)
        import importlib
        import app.services.telegram_service as _tg_svc
        if not hasattr(_tg_svc, "send_telegram_video"):
            _tg_svc = importlib.reload(_tg_svc)
        if not path:
            if markup:
                _tg_svc.send_telegram_message(f"{caption}\n\n<i>¿Qué hacemos con esta tarea?</i>", reply_markup=markup)
            return False
        res = _tg_svc.send_telegram_video(path, caption, reply_markup=markup)
        return bool(res.get("success"))
    except Exception as e:
        logger.error(f"Paso de vídeo falló sin afectar al cierre: {e}")
        return False
