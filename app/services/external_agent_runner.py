"""
Runner agéntico ligero compatible con OpenRouter (:free), Groq y DeepSeek Directo.

Se usa como fallback integrado cuando `aider` / `opencode` no están instalados
en el sistema, permitiendo ejecutar tareas sencillas de código/documentación
desde `ExternalCliRunnerAdapter` en `queue_runner.py`.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from typing import Any, Dict, List

from app.services.external_llm import call_external_chat_completion


def _post_json(url: str, payload: Dict[str, Any], method: str = "PATCH") -> None:
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method=method,
        )
        with urllib.request.urlopen(req, timeout=8):
            pass
    except Exception:
        pass


def _extract_file_edits(response_text: str) -> List[Dict[str, str]]:
    """
    Extrae bloques con formato:
    ```file:ruta/relativa.py
    ...contenido...
    ```
    """
    pattern = re.compile(r"```file:([^\n\r`]+)\r?\n(.*?)```", re.DOTALL)
    edits: List[Dict[str, str]] = []
    for m in pattern.finditer(response_text or ""):
        rel = m.group(1).strip().replace("\\", "/").lstrip("./")
        if rel and ".." not in rel.split("/"):
            edits.append({"path": rel, "content": m.group(2)})
    return edits


def _apply_edits(workdir: str, edits: List[Dict[str, str]]) -> List[str]:
    applied: List[str] = []
    base = os.path.abspath(workdir)
    for ed in edits:
        target = os.path.abspath(os.path.join(base, ed["path"]))
        if not target.startswith(base):
            continue
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            f.write(ed["content"])
        applied.append(ed["path"])
    return applied


def run_external_agent(
    prompt: str,
    workdir: str,
    provider: str = "",
    model: str = "",
    task_id: int = 0,
) -> int:
    if task_id:
        _post_json(
            f"http://127.0.0.1:8002/api/tasks/{task_id}/progress",
            {
                "progress_pct": 20,
                "stage": "plan",
                "current_step": f"Ya se ha pensado en cómo implementarlo con {provider or 'motor externo'}:{model or 'auto'}.",
            },
            method="PATCH",
        )

    system_msg = (
        "Eres un agente de desarrollo autónomo. Responde de forma concisa en español.\n"
        "Si necesitas crear o modificar archivos en el repositorio, devuelve cada archivo usando bloques:\n"
        "```file:ruta/relativa/archivo.ext\n<contenido completo>\n```\n"
        "Al final incluye un resumen técnico breve de lo realizado."
    )
    res = call_external_chat_completion(
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": f"Directorio de trabajo: {workdir}\n\n{prompt}"},
        ],
        preferred_provider=provider or None,
        preferred_model=model or None,
        temperature=0.15,
        max_tokens=2400,
        timeout=45,
    )
    if not res.get("success"):
        print(f"[EXTERNAL_RUNNER_ERROR] {res.get('error', 'Error desconocido')}", file=sys.stderr)
        return 1

    content = res.get("content", "")
    if task_id:
        _post_json(
            f"http://127.0.0.1:8002/api/tasks/{task_id}/progress",
            {
                "progress_pct": 50,
                "stage": "development",
                "current_step": f"Comienza el desarrollo con {res.get('engine_label')}.",
            },
            method="PATCH",
        )

    edits = _extract_file_edits(content)
    applied = _apply_edits(workdir, edits) if edits else []

    if task_id:
        _post_json(
            f"http://127.0.0.1:8002/api/tasks/{task_id}/progress",
            {
                "progress_pct": 80,
                "stage": "validation",
                "current_step": f"Ha acabado el desarrollo ({len(applied)} archivos) y comienza la validación.",
            },
            method="PATCH",
        )

    print(f"[EXTERNAL_RUNNER] Motor: {res.get('engine_label')} | Archivos aplicados: {applied}")
    print(content)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Runner agéntico externo (OpenRouter/Groq/DeepSeek)")
    parser.add_argument("--provider", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--workdir", default=".")
    parser.add_argument("--task-id", type=int, default=0)
    parser.add_argument("--prompt", required=True)
    args = parser.parse_args()
    return run_external_agent(
        prompt=args.prompt,
        workdir=args.workdir,
        provider=args.provider,
        model=args.model,
        task_id=args.task_id,
    )


if __name__ == "__main__":
    raise SystemExit(main())
