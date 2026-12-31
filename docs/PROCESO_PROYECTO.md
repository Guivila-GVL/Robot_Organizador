# Mapa de Proceso — RobotOrganizador

> Documento vivo estándar del proyecto (`docs/PROCESO_PROYECTO.md`).
> Última actualización: 07/12/2026 18:45. Se actualiza cada vez que cambian los pasos, programas o skills implicadas.

## Paso 1: Escaneo multi-proyecto y gestión de backlog
- **Descripción:** Centraliza proyectos, protocolos estándar (6 pasos), validador de estructura de páginas OneNote (`parse_and_validate_onenote_pages`) y tareas secuenciales con hitos verificables, soportando aislamiento de base de datos (`ROBOT_ORGANIZADOR_DB_PATH`) y archivo de cola (`ROBOT_ORGANIZADOR_QUEUE_FILE`) para ejecución segura de suites de pruebas sin contaminar la instancia en vivo.
- **Programas / Archivos:** `app/services/project_scanner.py, app/database.py`
- **Skills utilizadas:** `03_Gestion_Proyecto`

## Paso 2: Cola Global, Watchdog Multi-Motor, Selección Inteligente de Motor por Tarea y control de avance (20/50/80/100%)
- **Descripción:** Al crear, ingerir, escanear, desglosar o lanzar cualquier tarea en cualquiera de los 10 proyectos activos (`POST /api/tasks`, `/api/tasks/smart-create`, `/api/tasks/intake`, `/api/tasks/analyze-proposal`, `/api/tasks/decompose`, `/api/projects/rescan`), `app/services/model_selector.py` analiza automáticamente la complejidad de la tarea y propone el motor óptimo (`proposed_model`, `selected_model`, `model_selection_reason`), con seguimiento global (`GET /api/models/tasks-overview`), edición en 1 clic (`PATCH /api/tasks/{id}/model`), registro en caliente sobre `:8002` sin reiniciar FastAPI (`watchdog_service.py`) y ejecución con fallback automático ante 429 en `queue_runner.py`.
- **Programas / Archivos:** `app/services/model_selector.py, app/services/ai_proposal.py, app/services/project_scanner.py, app/services/execution_queue.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/services/final_summary.py, app/services/telegram_service.py, app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/css/style.css, app/static/js/mobile.js, app/static/css/mobile.css`
- **Skills utilizadas:** `03_Gestion_Proyecto`

## Paso 3: Sincronización automática y consistencia canónica con OneNote
- **Descripción:** Mantiene sincronizadas vía Microsoft Graph API (`1080 px`) las 3 fases obligatorias de cada proyecto (`01. Resumen del Proyecto`, `02. Cambios Introducidos`, `03. Notas y Mejoras Propuestas`) y normaliza/numera cualquier página adicional como Nota (`04. Nota 01 — ...`), con autocuración de páginas faltantes y protección frente a indexación asíncrona.
- **Programas / Archivos:** `app/services/onenote_service.py, app/services/task_protocol.py, 0000_Utilidades/03_OneNote/sync_desarrollo_proyectos.py`
- **Skills utilizadas:** `02_OneNote_Management, 06_Alineacion_GitHub_OneNote`

## Paso 4: Revisión de Arquitectura del Proceso y Sincronización NotebookLM
- **Descripción:** Regenera `docs/ARQUITECTURA_PROCESO.md` con el esquema visual Mermaid, consolida documentación/procesos/hitos (sin código fuente) y sincroniza el cuaderno de NotebookLM del proyecto al cerrar cada tarea.
- **Programas / Archivos:** `0000_Utilidades/04_NotebookLM/sync_notebooklm_proyectos.py, app/services/task_protocol.py, app/services/milestone_checker.py`
- **Skills utilizadas:** `04_NotebookLM_Antigravity, 03_Gestion_Proyecto`

## Paso 5: Alertas Telegram y Hub de Servicios Locales
- **Descripción:** Envía resúmenes con capturas a Telegram y monitoriza/arranca los puertos del ecosistema.
- **Programas / Archivos:** `app/services/telegram_service.py, app/services/service_hub.py`
- **Skills utilizadas:** `02_n8n_Antigravity`

## Paso 6: Seguimiento de Cambios con Trazabilidad Git, OneNote y Visor Diff
- **Descripción:** Muestra el historial de cambios implementados por proyecto priorizando el resultado técnico (`solution_summary`) y qué se debería ver / cómo debería quedar (`expected_behavior`) para confirmación directa del usuario (`POST /api/projects/{id}/changes/{task_id}/confirm`), junto con enlace directo al commit exacto en GitHub, acceso a OneNote y `docs/REGISTRO_HITOS.md`, estadísticas de archivos modificados y visor inline del diff técnico (`GET /api/projects/{id}/changes` y `/changes/{task_id}/diff`).
- **Programas / Archivos:** `app/services/change_tracker.py, app/main.py, app/database.py, app/services/queue_runner.py, app/services/task_protocol.py, app/services/milestone_checker.py, app/static/js/app.js`
- **Skills utilizadas:** `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote`

## Paso 7: Versión Móvil PWA (`/mobile`), Creación Unificada en 1 Paso con Dictado, General del Proyecto y Acceso LAN/Tailscale
- **Descripción:** Expone el servidor FastAPI en `0.0.0.0:8002` para acceso desde LAN/Tailscale y ofrece la PWA instalable (`/mobile` + `/sw-mobile.js`) con 4 pestañas (`Crear`, `Cola`, `Avance` y `Proyectos` con panel `🧭 General del Proyecto`, `Estado Actual`, `Validación Técnica`, `Notas` e `Histórico`). La pestaña `Crear` integra dictado por voz (`🎙️ Dictar` con cancelación `AbortController` de previsualizaciones en curso), un único botón directo `🚀 Crear Tarea` que estructura siempre con IA en **un solo paso** (sin desgloses multi-etapa) y puesta en ejecución inmediata arrancando automáticamente el runner de la Cola Global (`start_runner` / `POST /api/queue/advance`), tanto al crear como desde los botones `🚀 Poner en Ejecución` / `🚀 Ejecutar` de Pendientes, Proyectos, Validación y Notas.
- **Programas / Archivos:** `arranque_unificado_pc.py, lanzador_escritorio.py, run_uvicorn_hidden.py, app/main.py, app/services/project_overview.py, app/services/project_scanner.py, app/services/ai_proposal.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/templates/mobile.html, app/static/css/mobile.css, app/static/js/mobile.js, app/static/manifest-mobile.json, app/static/sw-mobile.js, tests/test_la_tarea_consiste_en_mejorar_el_boton_po.py`
- **Skills utilizadas:** `03_Gestion_Proyecto, 02_OneNote_Management, 04_NotebookLM_Antigravity, 06_Alineacion_GitHub_OneNote`

## Paso 8: Análisis con IA (Propuesta + Pasos + Skills + Protocolo) y Resumen Final Rico
- **Descripción:** «Analizar con IA» (`POST /api/tasks/analyze-proposal`, `/api/tasks/smart-create`, `/api/tasks/smart-breakdown`) genera una propuesta técnica editable con estrategia, plan de pasos secuenciales, skills globales de `0000_Utilidades/01_Skills` y protocolo de cierre. Al finalizar la tarea, `final_summary.py` persiste el Resumen Final con enlaces clicables y trazabilidad `20% → 50% → 80% → 100%`.
- **Programas / Archivos:** `app/services/ai_proposal.py, app/services/final_summary.py, app/services/project_scanner.py, app/services/milestone_checker.py, app/services/queue_runner.py, app/services/telegram_service.py, app/main.py`
- **Skills utilizadas:** `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote, 02_OneNote_Management, 04_NotebookLM_Antigravity`

## Paso 9: Dossier de Estado Actual Detallado y Vivo por Proyecto
- **Descripción:** Añade el acceso «Estado Actual» (`#protocolStatusItem` / `#statusDocModal`) que sirve el dossier ejecutivo vivo (`GET /api/projects/{id}/status-doc`, `POST /api/projects/{id}/status-note`, persistido en `docs/ESTADO_ACTUAL.md`).
- **Programas / Archivos:** `app/services/project_status.py, app/main.py, app/database.py, app/services/milestone_checker.py, app/services/task_protocol.py, app/services/watchdog_service.py, app/templates/index.html, app/static/js/app.js`
- **Skills utilizadas:** `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote`

## Paso 10: Escalera Unificada de Motores (Gratis, DeepSeek, Gemini y Claude), Multi-Runner y Panel Único de Motores
- **Descripción:** Integra `external_llm.py` (OpenRouter `:free`, Groq y DeepSeek Directo) para análisis/títulos/resúmenes rápidos y `agy.exe` para ejecución completa con herramientas MCP y protocolo de cierre, concentrando cuotas y saldos en `#modelsModal`.
- **Programas / Archivos:** `app/services/external_llm.py, app/services/external_agent_runner.py, app/services/ai_proposal.py, app/services/final_summary.py, app/services/model_selector.py, app/services/queue_runner.py, app/services/watchdog_service.py`
- **Skills utilizadas:** `03_Gestion_Proyecto`

## Paso 11: Notas del Proyecto (Acceso en General/Protocolo con Modal Dedicado, Dictado por Voz, Origen OneNote y Conversión a Tarea)
- **Descripción:** Gestiona notas y mejoras propuestas por proyecto en `project_notes` (`GET/POST /api/projects/{id}/notes`, `PUT/DELETE /api/notes/{id}`, `POST /api/projects/{id}/notes/{note_id}/to-task`) con orígenes `text` (`✍️ Texto`), `voice` (`🎙️ Voz`), `audit` (`🔍 Auditoría`) y `onenote` (`📓 OneNote`), accesibles desde `#projectNotesModal` en Web PC y `/mobile` para convertir cualquier mejora propuesta en tarea en 1 clic.
- **Programas / Archivos:** `app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css`
- **Skills utilizadas:** `03_Gestion_Proyecto, 02_OneNote_Management`

## Paso 12: Auditoría de Mejora por Proyecto (Botón 'Auditar Proyecto' → Notas → OneNote)
- **Descripción:** Añade `POST /api/projects/{project_id}/audit` (`app/services/project_auditor.py`) y el bloque/botón de Auditoría de Mejora en General y dentro de `🧪 Validación Técnica` (Web PC y `/mobile`), generando propuestas de mejora por cada punto del proyecto, guardándolas en `project_notes` (`source='audit'`) y sincronizando `03. Notas y Mejoras Propuestas` en OneNote.
- **Programas / Archivos:** `app/services/project_auditor.py, app/services/onenote_service.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css, tests/test_project_audit.py, tests/test_validation_audit_integration.py`
- **Skills utilizadas:** `03_Gestion_Proyecto, 02_OneNote_Management`

## Paso 13: Consistencia Multi-Proyecto de OneNote (3 Fases Obligatorias + Páginas Adicionales como Notas Numeradas)
- **Descripción:** Audita y estandariza las secciones de OneNote de todos los proyectos (`GET /api/onenote/consistency`, `POST /api/onenote/consistency/enforce`, `audit_all_projects_onenote_consistency` y `validacion/test_onenote_pages_all_projects.py`) garantizando que cada proyecto tenga una sección 1-a-1 (eliminando duplicados obsoletos como `Proyecto Gestor de Skills`), las 3 páginas base obligatorias (`01. Resumen del Proyecto`, `02. Cambios Introducidos`, `03. Notas y Mejoras Propuestas`) con autocuración ante huecos, y que el resto de páginas en OneNote pasen a llamarse Notas numeradas correlativamente (`04. Nota 01 — ...`, `05. Nota 02 — ...`) e importadas automáticamente en `project_notes` (`source='onenote'`) como mejoras propuestas introducibles en el proyecto.
- **Programas / Archivos:** `app/services/onenote_service.py, app/services/project_scanner.py, app/services/ai_proposal.py, app/services/watchdog_service.py, app/main.py, app/templates/index.html, app/static/js/app.js, app/static/js/mobile.js, validacion/test_onenote_pages_all_projects.py, tests/test_la_tarea_consiste_revisar_la_consistenci.py`
- **Skills utilizadas:** `02_OneNote_Management, 03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote`

## Paso extra: Telegram interactivo (tarea 534)
El bot @JARVIS_Guivila_proyectos_bot se controla con /menu (➕ Nueva tarea, 📋 Ver cola, 🚦 Estado). Flujo: proyecto -> texto o nota de voz (Groq Whisper) -> propuesta IA -> ✅ Crear y lanzar / 📝 Solo guardar / ❌ Cancelar. Solo acepta chat_id 7156474626. Programas: app/services/telegram_bot_listener.py, telegram_service.py; endpoints /api/telegram/listener/{status,start,stop}.

## Paso extra: Revisión e iteración post-vídeo desde Telegram (tarea 535)
Al cerrar una tarea, el vídeo (o resumen si no hay vídeo) se envía con botones ✅ Dar por buena (`task_ok:<id>` → user_confirmed=1), ✏️ Pedir cambios (`task_iter:<id>` → modo comentario por texto o nota de voz) y 🔁 Relanzar igual (`task_retry:<id>`). El comentario crea una subtarea hija (`parent_task_id`, `is_subtask=1`) con el contexto real (title, description, final_summary, commit_hash, archivos tocados) y se confirma con 🚀 Lanzar ahora / 📝 Dejar en cola / ❌ Cancelar. No bloquea la cola: el queue_runner sigue con la siguiente tarea sin esperar respuesta. Programas: app/services/task_iteration.py, video_reporter.py, telegram_bot_listener.py, telegram_service.py; endpoint `POST /api/tasks/{task_id}/iterate` (reutilizable desde la web). Tests: tests/test_task_iteration_telegram.py. Skills: 03_Gestion_Proyecto.
