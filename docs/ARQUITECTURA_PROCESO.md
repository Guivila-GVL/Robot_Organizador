# Arquitectura del Proceso — Proyecto Gestión

> Revisado automáticamente por el Protocolo Centralizado (JARVIS + NotebookLM).
> **Última revisión:** 05/12/2026 14:28 · **Categoría:** Orquestación General · **Servicio:** Puerto `:8002` (http://localhost:8002) · **Avance:** 54/54 tareas.

## Esquema Visual del Proceso

```mermaid
flowchart TD
    START(["🚀 Inicio · Proyecto Gestión"])
    P1["Paso 1: Escaneo multi-proyecto y gestión de backlog — [03_Gestion_Proyecto]"]
    START --> P1
    P2["Paso 2: Cola Global, Watchdog Multi-Motor, Selección Inteligente de Motor por Tarea y control de avance (20/50/80/100%) — [03_Gestion_Proyecto]"]
    P1 --> P2
    P3["Paso 3: Sincronización automática con OneNote — [02_OneNote_Management]"]
    P2 --> P3
    P4["Paso 4: Revisión de Arquitectura del Proceso y Sincronización NotebookLM — [04_NotebookLM_Antigravity, 03_Gestion_Proyecto]"]
    P3 --> P4
    P5["Paso 5: Alertas Telegram y Hub de Servicios Locales — [02_n8n_Antigravity]"]
    P4 --> P5
    P6["Paso 6: Seguimiento de Cambios con Trazabilidad Git, OneNote y Visor Diff — [03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote]"]
    P5 --> P6
    P7["Paso 7: Versión Móvil PWA (`/mobile`) y Acceso LAN/Tailscale — [03_Gestion_Proyecto]"]
    P6 --> P7
    P8["Paso 8: Análisis con IA (Propuesta + Pasos + Skills + Protocolo) y Resumen Final Rico — [03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote, 02_OneNote_Management, 04_NotebookLM_Antigravity]"]
    P7 --> P8
    P9["Paso 9: Dossier de Estado Actual Detallado y Vivo por Proyecto — [03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote]"]
    P8 --> P9
    END_NODE(["✅ Cierre y Protocolo Centralizado (Docs · OneNote · NotebookLM · Git · Telegram)"])
    P9 --> END_NODE
```

## Desglose de Etapas, Componentes y Skills

| Paso | Descripción | Componentes / Archivos | Skills |
| :--- | :--- | :--- | :--- |
| **Paso 1: Escaneo multi-proyecto y gestión de backlog** | Centraliza proyectos, protocolos estándar (6 pasos) y tareas secuenciales con hitos verificables, soportando aislamiento de base de datos (`ROBOT_ORGANIZADOR_DB_PATH`) y archivo de cola (`ROBOT_ORGANIZADOR_QUEUE_FILE`) para ejecución segura de suites de pruebas sin contaminar la instancia en vivo. | `app/services/project_scanner.py, app/database.py` | `03_Gestion_Proyecto` |
| **Paso 2: Cola Global, Watchdog Multi-Motor, Selección Inteligente de Motor por Tarea y control de avance (20/50/80/100%)** | Al crear, ingerir, escanear, desglosar o lanzar cualquier tarea en cualquiera de los 9 proyectos activos (`POST /api/tasks`, `/api/tasks/smart-create`, `/api/tasks/intake`, `/api/tasks/analyze-proposal`, `/api/tasks/decompose`, `/api/projects/rescan`), `app/services/model_selector.py` analiza automáticamente en qué consiste la tarea (capas de código reales vs entregables rutinarios del ecosistema, ficheros detectados, dominio técnico del proyecto, extensión, prioridad y criterio de validación) y propone uno de los 7 motores oficiales (`Claude Opus 5.5`, `Claude Sonnet 5.5`, `Gemini 4 Hydrogen Medium`, `Gemini 4 Carbon Medium`, `Gemini 4 Neon High`, `Gemini 4 Neon Medium`, `Gemini 4 Hydrogen Low`) para no desaprovechar los motores más potentes en tareas ligeras, documentales u operativas (`proposed_model`, `selected_model`, `model_selection_reason`), incluyendo backfill retroactivo, recalibración de pendientes (`recalibrate_pending_unmodified_models`) y panel/endpoint de seguimiento global (`GET /api/models/tasks-overview`). El motor propuesto y su justificación se previsualizan en vivo al escribir en la barra rápida (`#quickMotorPreviewBar` + `#quickTaskModelSelect` + `#btnSmartCreateAndLaunch`), pueden seguirse en tarjetas, Cola lateral, Cola Global, Histórico, Resumen Final y Telegram, y pueden modificarse en un clic en cualquier momento (`.task-inline-model-select` → `PATCH /api/tasks/{id}/model`), en modales (`#formTaskModel`, `#launchTaskModel`) y en la PWA móvil (`/mobile`), activándose en caliente sobre `:8002` sin reiniciar FastAPI (`watchdog_service.py`) y ejecutándose con preferencia por el motor elegido y fallback automático ante 429 en `queue_runner.py`. | `app/services/model_selector.py, app/services/ai_proposal.py, app/services/project_scanner.py, app/services/execution_queue.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/services/final_summary.py, app/services/telegram_service.py, app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/css/style.css, app/static/js/mobile.js, app/static/css/mobile.css` | `03_Gestion_Proyecto` |
| **Paso 3: Sincronización automática con OneNote** | Actualiza '01. Resumen del Proyecto' y '02. Listado de Actividades' vía Microsoft Graph API. | `app/services/task_protocol.py` | `02_OneNote_Management` |
| **Paso 4: Revisión de Arquitectura del Proceso y Sincronización NotebookLM** | Regenera `docs/ARQUITECTURA_PROCESO.md` con el esquema visual Mermaid, consolida documentación/procesos/hitos (sin código fuente) y sincroniza el cuaderno de NotebookLM del proyecto al cerrar cada tarea. | `0000_Utilidades/04_NotebookLM/sync_notebooklm_proyectos.py, app/services/task_protocol.py, app/services/milestone_checker.py` | `04_NotebookLM_Antigravity, 03_Gestion_Proyecto` |
| **Paso 5: Alertas Telegram y Hub de Servicios Locales** | Envía resúmenes con capturas a Telegram y monitoriza/arranca los puertos del ecosistema. | `app/services/telegram_service.py, app/services/service_hub.py` | `02_n8n_Antigravity` |
| **Paso 6: Seguimiento de Cambios con Trazabilidad Git, OneNote y Visor Diff** | Muestra el historial de cambios implementados por proyecto priorizando el resultado técnico (`solution_summary`) y qué se debería ver / cómo debería quedar (`expected_behavior`) para confirmación directa del usuario (`POST /api/projects/{id}/changes/{task_id}/confirm`), junto con enlace directo al commit exacto en GitHub, acceso a OneNote y `docs/REGISTRO_HITOS.md`, estadísticas de archivos modificados y visor inline del diff técnico (`GET /api/projects/{id}/changes` y `/changes/{task_id}/diff`), dejando la petición original colapsada como referencia secundaria. Persiste `commit_hash`, `commit_url`, `user_confirmed` y `user_confirmed_at` en SQLite. | `app/services/change_tracker.py, app/main.py, app/database.py, app/services/queue_runner.py, app/services/task_protocol.py, app/services/milestone_checker.py, app/static/js/app.js` | `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote` |
| **Paso 7: Versión Móvil PWA (`/mobile`) y Acceso LAN/Tailscale** | Expone el servidor FastAPI en `0.0.0.0:8002` desde los lanzadores para acceso seguro desde LAN/Tailscale y ofrece una interfaz dedicada mobile-first e instalable como WebAPK en Chrome Android (`/mobile` + `/sw-mobile.js` + iconos 192×192 y 512×512 en `manifest-mobile.json`) con 4 pestañas (`Crear` con «Analizar con IA», selector de motor y desglose; `Cola` con reordenación y lanzamiento; `Avance` en vivo con log filtrado sin spam cada 15s y Watchdog; y `Proyectos` con nombres cortos, badge de pendientes, Estado Actual y subvista `Histórico` de tareas completadas) y auto-refresco inteligente cada 4 segundos. | `arranque_unificado_pc.py, lanzador_escritorio.py, run_uvicorn_hidden.py, app/main.py, app/templates/mobile.html, app/static/css/mobile.css, app/static/js/mobile.js, app/static/manifest-mobile.json, app/static/sw-mobile.js, app/static/icons/icon-192.png, app/static/icons/icon-512.png` | `03_Gestion_Proyecto` |
| **Paso 8: Análisis con IA (Propuesta + Pasos + Skills + Protocolo) y Resumen Final Rico** | Al crear o editar tareas, «Analizar con IA» (`POST /api/tasks/analyze-proposal`, `/api/tasks/smart-create`, `/api/tasks/smart-breakdown`) genera una propuesta técnica editable con estrategia, plan de pasos secuenciales, skills globales detectadas dinámicamente en `0000_Utilidades/01_Skills/00_INDICE_SKILLS_Y_PATRONES.txt` y protocolo obligatorio de cierre. Al finalizar la tarea (`queue_runner.py` y `POST /api/tasks/{id}/check`), `final_summary.py` extrae los cambios reales de Git, persiste el «Resumen Final de Implementación» con enlaces clicables (`file:///` vía `/api/files/open` y GitHub) y trazabilidad `20% → 50% → 80% → 100%` en la ficha web (`app.js`/`index.html`), y `telegram_service.py` envía el resumen detallado de lo implementado respetando el límite de 4.096 caracteres. | `app/services/ai_proposal.py, app/services/final_summary.py, app/services/project_scanner.py, app/services/milestone_checker.py, app/services/queue_runner.py, app/services/telegram_service.py, app/main.py, app/database.py, app/templates/index.html, app/static/js/app.js, app/static/css/style.css` | `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote, 02_OneNote_Management, 04_NotebookLM_Antigravity` |
| **Paso 9: Dossier de Estado Actual Detallado y Vivo por Proyecto** | Añade el cuadrito «Estado Actual» (`#protocolStatusItem`) en el panel de protocolo de todos los proyectos; al pulsarlo abre un modal amplio (`#statusDocModal`) que sirve un dossier ejecutivo vivo (`GET /api/projects/{id}/status-doc`, `POST /api/projects/{id}/status-note`, `POST /api/projects/status-doc/refresh-all`, persistido en `docs/ESTADO_ACTUAL.md` y snapshot JSON en `app/static/status_docs/{id}.json`). La Sección 1 incluye lema actual, comentario/nota ejecutiva editable por proyecto (`projects.status_note`), objetivo y visión completa sin truncar (priorizando español), especificaciones clave, diagnóstico directo «¿Qué tenemos consolidado ahora?» vs «¿Cuál debería ser el siguiente paso?», inventario real en vivo del repositorio por capas (módulos backend, endpoints API FastAPI/Next.js y flujos n8n, vistas/entregables, fases técnicas y suite de tests), mapa funcional detallado de `PROCESO_PROYECTO.md` y evolución viva incorporada con los últimos hitos. Se auto-regenera automáticamente en cada cierre de tarea (`milestone_checker.py`) y se registra en caliente en `:8002` sin reiniciar el servidor (`watchdog_service.py`). | `app/services/project_status.py, app/main.py, app/database.py, app/services/milestone_checker.py, app/services/task_protocol.py, app/services/watchdog_service.py, app/templates/index.html, app/static/js/app.js` | `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote` |

## Infografía / Esquema Gráfico (NotebookLM)

![Arquitectura del Proceso](arquitectura_proceso.svg)

<!-- NOTAS_MANUALES_ARQUITECTURA -->
## Notas de Arquitectura y Decisiones

- Este documento se regenera desde `docs/PROCESO_PROYECTO.md` en cada cierre de tarea y se sincroniza con el cuaderno de NotebookLM del proyecto.
