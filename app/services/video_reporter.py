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


def generate_web_video(url: str, out_path: str) -> str:
    """Recorrido con Playwright headless: portada + scroll suave -> mp4 (vía capturas)."""
    from playwright.sync_api import sync_playwright
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="taskvid_")
    frames = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": W, "height": H})
                page.goto(url, wait_until="load", timeout=20000)
                page.wait_for_timeout(800)
                total = page.evaluate("document.documentElement.scrollHeight") or H
                max_scroll = max(0, min(total - H, 6000))
                steps = 24 if max_scroll else 1
                for s in range(steps + 1 if max_scroll else 1):
                    y = int(max_scroll * s / steps) if max_scroll else 0
                    page.evaluate(f"window.scrollTo(0,{y})")
                    page.wait_for_timeout(120)
                    fp = os.path.join(tmp, f"f{s}.png")
                    page.screenshot(path=fp)
                    img = Image.open(fp).convert("RGB")
                    img.load()
                    frames.extend([img] * (30 if not max_scroll else 3))
            finally:
                browser.close()
        if not frames:
            raise RuntimeError("Sin capturas")
        return _write_mp4(frames, out_path)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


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
    """Genera data/task_videos/task_{id}.mp4. Nunca lanza excepciones; devuelve ruta o None."""
    try:
        out = video_path_for(task.get("id", "x"))
        url = web_url if web_url is not None else _project_url(task.get("project_id", ""))
        if url.lower().startswith(("http://", "https://")):
            try:
                return generate_web_video(url, out)
            except Exception as e:
                logger.warning(f"Recorrido web falló ({e}); usando vídeo resumen.")
        return generate_fallback_video(task, out, commit, files, validation)
    except Exception as e:
        logger.error(f"No se pudo generar vídeo de tarea: {e}")
        return None


def send_task_video_safe(task: Dict[str, Any], caption: str, commit: str = "",
                         files: Optional[List[str]] = None, validation: str = "") -> bool:
    """Paso final no bloqueante: genera y envía vídeo; cualquier fallo se ignora."""
    try:
        path = generate_task_video(task, commit, files, validation)
        if not path:
            return False
        from app.services.telegram_service import send_telegram_video
        res = send_telegram_video(path, caption)
        return bool(res.get("success"))
    except Exception as e:
        logger.error(f"Paso de vídeo falló sin afectar al cierre: {e}")
        return False
