# Estado Actual — Proyecto Gestión

> Actualizado automáticamente: 31/12/2026 12:58 | Categoría: **Orquestación General**

## 1. Descripción Resumida y Alcance (Dossier Detallado y Contenido Vivo)

**Lema / Definición corta:** Centro de Mando, Gestión de Tareas Multi-Proyecto, Protocolos y Notificaciones Telegram

### 1.1 Propósito, Visión y Objetivo del Proyecto

Centro de Mando, Gestión de Tareas Multi-Proyecto y Notificaciones Automáticas a Telegram para el entorno de desarrollo local.

Permitir planificar, organizar y ejecutar tareas e hitos secuenciales de todos los proyectos (`Videos`, `Comentarista`, `Certificado Humano`, `Energía & Gráficos`, `Remoto`), verificar su cumplimiento y **enviar automáticamente una notificación a Telegram con el resumen y la captura o imagen del resultado** sin necesidad de estar sentado frente al ordenador.

JARVIS soporta motores compatibles con OpenAI API para análisis de tareas (`ai_proposal.py`), resúmenes finales (`final_summary.py`) y ejecución Multi-Runner (`queue_runner.py`):

**Especificaciones y puntos clave del proyecto:**
- Robot Organizador: :8002 (Centro de Mando, Backlog, Hitos y Telegram)
- VideoStudio AI: :8001 (Producción de Vídeos Cortos Narrativos)
- Comentarista X: :8000 (Asistente Editorial con Grafana e IA)
- n8n Automation: :5678 (Motor de Automatización y Webhooks)
- Grafana: :3000 (Dashboards de Series Temporales de Energía)
- TimescaleDB: :5432 (Base de Datos PostgreSQL / Series Temporales)
- Certificado Humano: Producción (Plataforma de Auditoría Técnica de IA)

### 1.2 Diagnóstico Ejecutivo: Qué Tenemos Ahora vs. Siguiente Paso

- **¿Qué tenemos consolidado hoy?:** Proyecto Gestión cuenta actualmente con **92 de 93 tareas completadas (99%)**, integrando en disco 28 módulos/archivos de código, 87 endpoints API, 15 etapas documentadas en el flujo de proceso, 56 suites de test (245 pruebas), con punto de acceso operativo en `http://localhost:8002`. La última modificación consolidada es **#535 «Telegram Post-Vídeo · Botones para comentar, aprobar o iterar sobre la última tarea en su contexto»** (nuevo servicio app/services/task_iteration.py (task_review_markup, build_task_context con title/description/final_summary/commit_hash/archivos del commit via git show, create_iteration_subtask con parent_task_id e is_subtask=1,...)
- **¿Cuál debería ser el siguiente paso inmediato?:** **Resumen Ejecutivo de Proyecto · Botón en Telegram (/resumen) y vista en JARVIS web** [Tarea #536 · En curso] (Permitir pedir desde Telegram (@JARVIS_Guivila_proyectos_bot) y desde la web de JARVIS un resumen completo y accionable del estado actual de cualquier proyecto para inspirar siguientes...). Es la única acción abierta actualmente para dejar el bloque cerrado al 100%.

### 1.3 Arquitectura, Stack y Piezas Conectadas

- **Stack tecnológico detectado:** Python + FastAPI · Uvicorn ASGI · SQLite · n8n Workflows
- **Servicio / URL principal:** http://localhost:8002 (Puerto `8002`)
- **Ubicación local:** `D:\OneDrive\04_Desarrollo_proyectos\2026_Proyecto_RobotOrganizador`
- **Cobertura del protocolo ecosistema:** ✅ README.md · ✅ PROCESO_PROYECTO.md · ✅ ARQUITECTURA_PROCESO.md · ✅ REGISTRO_HITOS.md · ✅ GitHub · ✅ OneNote · ✅ NotebookLM

### 1.4 Todo lo que Contiene Hoy el Proyecto (Inventario Vivo del Repositorio)

**Módulos, servicios y lógica principal:**
- `arranque_unificado_pc.py` — Define: is_port_open, wait_for_port, start_hidden_process, main
- `lanzador_escritorio.py` — Define: is_port_open, start_hidden_process, main
- `run_uvicorn_hidden.py` — Define: main
- `app/database.py` — Define: get_db_path, get_db_connection, init_db
- `app/main.py`
- `app/services/activity_logger.py` — Define: log_activity, read_activity_logs
- `app/services/ai_proposal.py`
- `app/services/change_tracker.py`
- `app/services/execution_queue.py` — Define: get_queue_file_path, is_synthetic_test_task, sync_execution_queue_file, launch_task
- `app/services/external_agent_runner.py` — Runner agéntico ligero compatible con OpenRouter (:free), Groq y DeepSeek Directo
- `app/services/external_llm.py`
- `app/services/final_summary.py`
- `app/services/milestone_checker.py`
- `app/services/model_selector.py`
- `app/services/onenote_service.py`
- `app/services/project_auditor.py`
- `app/services/project_overview.py`
- `app/services/project_scanner.py`
- ... y 10 módulos/archivos de código adicionales en el repositorio.

**APIs, endpoints y automatización:**
- **API FastAPI (87 endpoints):** `GET /`, `GET /mobile`, `GET /sw-mobile.js`, `GET /api/projects`, `POST /api/projects/rescan`, `POST /api/projects/{project_id}/open-resource/{resource_key}`, `POST /api/projects/{project_id}/sync-onenote`, `POST /api/onenote/sync-all`, `GET /api/onenote/consistency`, `POST /api/onenote/consistency/enforce`, `POST /api/projects/{project_id}/sync-notebooklm`, `GET /api/projects/{project_id}/architecture` (+75 rutas adicionales)
- **Flujos de automatización n8n (1):** `n8n/flujo_robot_telegram.json`
- **Scripts de arranque y operación:** `Iniciar_RobotOrganizador.bat`, `Iniciar_RobotOrganizador.vbs`

**Interfaz de usuario, vistas y entregables:**
- `app/static/sw-mobile.js`
- `app/static/css/mobile.css`
- `app/static/css/style.css`
- `app/static/js/app.js`
- `app/static/js/mobile.js`
- `app/static/js/remote_url.js`
- `app/templates/index.html`
- `app/templates/mobile.html`

**Documentación estructural y fases:**
- **Documentos estratégicos y de arquitectura (5):** `docs/ARQUITECTURA_PROCESO.md`, `docs/AUDITORIA_PROYECTO.md`, `docs/ESTRATEGIA_VERSION_MOVIL.md`, `docs/PROCESO_PROYECTO.md`, `docs/REGISTRO_HITOS.md`

**Validación técnica y pruebas automatizadas:**
- `tests/test_activity_console_esios_tabs.py` (4 pruebas)
- `tests/test_ai_proposal_and_final_summary.py` (7 pruebas)
- `tests/test_audit_structured_template.py` (5 pruebas)
- `tests/test_completed_history_panel.py` (3 pruebas)
- `tests/test_console_clear_order.py` (2 pruebas)
- `tests/test_console_header_simplification.py` (3 pruebas)
- `tests/test_external_engines_and_multirunner.py` (6 pruebas)
- `tests/test_jarvis_branding.py` (5 pruebas)
- `tests/test_la_tarea_consiste_en_mejorar_el_boton_po.py` (5 pruebas)
- `tests/test_la_tarea_consiste_en_mejorar_la_parte_de.py` (3 pruebas)
- `tests/test_la_tarea_consiste_revisar_la_consistenci.py` (4 pruebas)
- `tests/test_mobile_project_overview.py` (6 pruebas)
- ... (+44 archivos de test adicionales)
- `validacion/ESTADO_VALIDACION.txt` (Informe de validación técnica del protocolo)

### 1.5 Mapa Funcional Paso a Paso (`docs/PROCESO_PROYECTO.md`)

1. **Escaneo multi-proyecto y gestión de backlog**
   - *Qué hace:* Centraliza proyectos, protocolos estándar (6 pasos), validador de estructura de páginas OneNote (`parse_and_validate_onenote_pages`) y tareas secuenciales con hitos verificables, soportando aislamiento de base de datos (`ROBOT_ORGANIZADOR_DB_PATH`) y archivo de cola (`ROBOT_ORGANIZADOR_QUEUE_FILE`) para ejecución segura de suites de pruebas sin contaminar la instancia en vivo.
   - *Archivos clave:* `app/services/project_scanner.py, app/database.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto`
2. **Cola Global, Watchdog Multi-Motor, Selección Inteligente de Motor por Tarea y control de avance (20/50/80/100%)**
   - *Qué hace:* Al crear, ingerir, escanear, desglosar o lanzar cualquier tarea en cualquiera de los 10 proyectos activos (`POST /api/tasks`, `/api/tasks/smart-create`, `/api/tasks/intake`, `/api/tasks/analyze-proposal`, `/api/tasks/decompose`, `/api/projects/rescan`), `app/services/model_selector.py` analiza automáticamente la complejidad de la tarea y propone el motor óptimo (`proposed_model`, `selected_model`, `model_selection_reason`), con seguimiento global (`GET /api/models/tasks-overview`), edición en 1 clic (`PATCH /api/tasks/{id}/model`), registro en caliente sobre `:8002` sin reiniciar FastAPI (`watchdog_service.py`) y ejecución con fallback automático ante 429 en `queue_runner.py`.
   - *Archivos clave:* `app/services/model_selector.py, app/services/ai_proposal.py, app/services/project_scanner.py, app/services/execution_queue.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/services/final_summary.py, app/services/telegram_service.py, app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/css/style.css, app/static/js/mobile.js, app/static/css/mobile.css`
   - *Skills aplicadas:* `03_Gestion_Proyecto`
3. **Sincronización automática y consistencia canónica con OneNote**
   - *Qué hace:* Mantiene sincronizadas vía Microsoft Graph API (`1080 px`) las 3 fases obligatorias de cada proyecto (`01. Resumen del Proyecto`, `02. Cambios Introducidos`, `03. Notas y Mejoras Propuestas`) y normaliza/numera cualquier página adicional como Nota (`04. Nota 01 — ...`), con autocuración de páginas faltantes y protección frente a indexación asíncrona.
   - *Archivos clave:* `app/services/onenote_service.py, app/services/task_protocol.py, 0000_Utilidades/03_OneNote/sync_desarrollo_proyectos.py`
   - *Skills aplicadas:* `02_OneNote_Management, 06_Alineacion_GitHub_OneNote`
4. **Revisión de Arquitectura del Proceso y Sincronización NotebookLM**
   - *Qué hace:* Regenera `docs/ARQUITECTURA_PROCESO.md` con el esquema visual Mermaid, consolida documentación/procesos/hitos (sin código fuente) y sincroniza el cuaderno de NotebookLM del proyecto al cerrar cada tarea.
   - *Archivos clave:* `0000_Utilidades/04_NotebookLM/sync_notebooklm_proyectos.py, app/services/task_protocol.py, app/services/milestone_checker.py`
   - *Skills aplicadas:* `04_NotebookLM_Antigravity, 03_Gestion_Proyecto`
5. **Alertas Telegram y Hub de Servicios Locales**
   - *Qué hace:* Envía resúmenes con capturas a Telegram y monitoriza/arranca los puertos del ecosistema.
   - *Archivos clave:* `app/services/telegram_service.py, app/services/service_hub.py`
   - *Skills aplicadas:* `02_n8n_Antigravity`
6. **Seguimiento de Cambios con Trazabilidad Git, OneNote y Visor Diff**
   - *Qué hace:* Muestra el historial de cambios implementados por proyecto priorizando el resultado técnico (`solution_summary`) y qué se debería ver / cómo debería quedar (`expected_behavior`) para confirmación directa del usuario (`POST /api/projects/{id}/changes/{task_id}/confirm`), junto con enlace directo al commit exacto en GitHub, acceso a OneNote y `docs/REGISTRO_HITOS.md`, estadísticas de archivos modificados y visor inline del diff técnico (`GET /api/projects/{id}/changes` y `/changes/{task_id}/diff`).
   - *Archivos clave:* `app/services/change_tracker.py, app/main.py, app/database.py, app/services/queue_runner.py, app/services/task_protocol.py, app/services/milestone_checker.py, app/static/js/app.js`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote`
7. **Versión Móvil PWA (`/mobile`), Creación Unificada en 1 Paso con Dictado, General del Proyecto y Acceso LAN/Tailscale**
   - *Qué hace:* Expone el servidor FastAPI en `0.0.0.0:8002` para acceso desde LAN/Tailscale y ofrece la PWA instalable (`/mobile` + `/sw-mobile.js`) con 4 pestañas (`Crear`, `Cola`, `Avance` y `Proyectos` con panel `🧭 General del Proyecto`, `Estado Actual`, `Validación Técnica`, `Notas` e `Histórico`). La pestaña `Crear` integra dictado por voz (`🎙️ Dictar` con cancelación `AbortController` de previsualizaciones en curso), un único botón directo `🚀 Crear Tarea` que estructura siempre con IA en **un solo paso** (sin desgloses multi-etapa) y puesta en ejecución inmediata arrancando automáticamente el runner de la Cola Global (`start_runner` / `POST /api/queue/advance`), tanto al crear como desde los botones `🚀 Poner en Ejecución` / `🚀 Ejecutar` de Pendientes, Proyectos, Validación y Notas.
   - *Archivos clave:* `arranque_unificado_pc.py, lanzador_escritorio.py, run_uvicorn_hidden.py, app/main.py, app/services/project_overview.py, app/services/project_scanner.py, app/services/ai_proposal.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/templates/mobile.html, app/static/css/mobile.css, app/static/js/mobile.js, app/static/manifest-mobile.json, app/static/sw-mobile.js, tests/test_la_tarea_consiste_en_mejorar_el_boton_po.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 02_OneNote_Management, 04_NotebookLM_Antigravity, 06_Alineacion_GitHub_OneNote`
8. **Análisis con IA (Propuesta + Pasos + Skills + Protocolo) y Resumen Final Rico**
   - *Qué hace:* «Analizar con IA» (`POST /api/tasks/analyze-proposal`, `/api/tasks/smart-create`, `/api/tasks/smart-breakdown`) genera una propuesta técnica editable con estrategia, plan de pasos secuenciales, skills globales de `0000_Utilidades/01_Skills` y protocolo de cierre. Al finalizar la tarea, `final_summary.py` persiste el Resumen Final con enlaces clicables y trazabilidad `20% → 50% → 80% → 100%`.
   - *Archivos clave:* `app/services/ai_proposal.py, app/services/final_summary.py, app/services/project_scanner.py, app/services/milestone_checker.py, app/services/queue_runner.py, app/services/telegram_service.py, app/main.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote, 02_OneNote_Management, 04_NotebookLM_Antigravity`
9. **Dossier de Estado Actual Detallado y Vivo por Proyecto**
   - *Qué hace:* Añade el acceso «Estado Actual» (`#protocolStatusItem` / `#statusDocModal`) que sirve el dossier ejecutivo vivo (`GET /api/projects/{id}/status-doc`, `POST /api/projects/{id}/status-note`, persistido en `docs/ESTADO_ACTUAL.md`).
   - *Archivos clave:* `app/services/project_status.py, app/main.py, app/database.py, app/services/milestone_checker.py, app/services/task_protocol.py, app/services/watchdog_service.py, app/templates/index.html, app/static/js/app.js`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote`
10. **Escalera Unificada de Motores (Gratis, DeepSeek, Gemini y Claude), Multi-Runner y Panel Único de Motores**
   - *Qué hace:* Integra `external_llm.py` (OpenRouter `:free`, Groq y DeepSeek Directo) para análisis/títulos/resúmenes rápidos y `agy.exe` para ejecución completa con herramientas MCP y protocolo de cierre, concentrando cuotas y saldos en `#modelsModal`.
   - *Archivos clave:* `app/services/external_llm.py, app/services/external_agent_runner.py, app/services/ai_proposal.py, app/services/final_summary.py, app/services/model_selector.py, app/services/queue_runner.py, app/services/watchdog_service.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto`
11. **Notas del Proyecto (Acceso en General/Protocolo con Modal Dedicado, Dictado por Voz, Origen OneNote y Conversión a Tarea)**
   - *Qué hace:* Gestiona notas y mejoras propuestas por proyecto en `project_notes` (`GET/POST /api/projects/{id}/notes`, `PUT/DELETE /api/notes/{id}`, `POST /api/projects/{id}/notes/{note_id}/to-task`) con orígenes `text` (`✍️ Texto`), `voice` (`🎙️ Voz`), `audit` (`🔍 Auditoría`) y `onenote` (`📓 OneNote`), accesibles desde `#projectNotesModal` en Web PC y `/mobile` para convertir cualquier mejora propuesta en tarea en 1 clic.
   - *Archivos clave:* `app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 02_OneNote_Management`
12. **Auditoría de Mejora por Proyecto (Botón 'Auditar Proyecto' → Notas → OneNote)**
   - *Qué hace:* Añade `POST /api/projects/{project_id}/audit` (`app/services/project_auditor.py`) y el bloque/botón de Auditoría de Mejora en General y dentro de `🧪 Validación Técnica` (Web PC y `/mobile`), generando propuestas de mejora por cada punto del proyecto, guardándolas en `project_notes` (`source='audit'`) y sincronizando `03. Notas y Mejoras Propuestas` en OneNote.
   - *Archivos clave:* `app/services/project_auditor.py, app/services/onenote_service.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css, tests/test_project_audit.py, tests/test_validation_audit_integration.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 02_OneNote_Management`
13. **Consistencia Multi-Proyecto de OneNote (3 Fases Obligatorias + Páginas Adicionales como Notas Numeradas)**
   - *Qué hace:* Audita y estandariza las secciones de OneNote de todos los proyectos (`GET /api/onenote/consistency`, `POST /api/onenote/consistency/enforce`, `audit_all_projects_onenote_consistency` y `validacion/test_onenote_pages_all_projects.py`) garantizando que cada proyecto tenga una sección 1-a-1 (eliminando duplicados obsoletos como `Proyecto Gestor de Skills`), las 3 páginas base obligatorias (`01. Resumen del Proyecto`, `02. Cambios Introducidos`, `03. Notas y Mejoras Propuestas`) con autocuración ante huecos, y que el resto de páginas en OneNote pasen a llamarse Notas numeradas correlativamente (`04. Nota 01 — ...`, `05. Nota 02 — ...`) e importadas automáticamente en `project_notes` (`source='onenote'`) como mejoras propuestas introducibles en el proyecto.
   - *Archivos clave:* `app/services/onenote_service.py, app/services/project_scanner.py, app/services/ai_proposal.py, app/services/watchdog_service.py, app/main.py, app/templates/index.html, app/static/js/app.js, app/static/js/mobile.js, validacion/test_onenote_pages_all_projects.py, tests/test_la_tarea_consiste_revisar_la_consistenci.py`
   - *Skills aplicadas:* `02_OneNote_Management, 03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote`
14. **Paso extra: Telegram interactivo (tarea 534)**
   - *Qué hace:* El bot @JARVIS_Guivila_proyectos_bot se controla con /menu (➕ Nueva tarea, 📋 Ver cola, 🚦 Estado). Flujo: proyecto -> texto o nota de voz (Groq Whisper) -> propuesta IA -> ✅ Crear y lanzar / 📝 Solo guardar / ❌ Cancelar. Solo acepta chat_id 7156474626. Programas: app/services/telegram_bot_listener.py, telegram_service.py; endpoints /api/telegram/listener/{status,start,stop}.
15. **Paso extra: Revisión e iteración post-vídeo desde Telegram (tarea 535)**
   - *Qué hace:* Al cerrar una tarea, el vídeo (o resumen si no hay vídeo) se envía con botones ✅ Dar por buena (`task_ok:<id>` → user_confirmed=1), ✏️ Pedir cambios (`task_iter:<id>` → modo comentario por texto o nota de voz) y 🔁 Relanzar igual (`task_retry:<id>`). El comentario crea una subtarea hija (`parent_task_id`, `is_subtask=1`) con el contexto real (title, description, final_summary, commit_hash, archivos tocados) y se confirma con 🚀 Lanzar ahora / 📝 Dejar en cola / ❌ Cancelar. No bloquea la cola: el queue_runner sigue con la siguiente tarea sin esperar respuesta. Programas: app/services/task_iteration.py, video_reporter.py, telegram_bot_listener.py, telegram_service.py; endpoint `POST /api/tasks/{task_id}/iterate` (reutilizable desde la web). Tests: tests/test_task_iteration_telegram.py. Skills: 03_Gestion_Proyecto.

### 1.6 Evolución Incorporada con las Últimas Modificaciones

- **#535 Telegram Post-Vídeo · Botones para comentar, aprobar o iterar sobre la última tarea en su contexto** (2026-12-31): nuevo servicio app/services/task_iteration.py (task_review_markup, build_task_context con title/description/final_summary/commit_hash/archivos del commit via git show, create_iteration_subtask con parent_task_id e is_subtask=1,...
- **#534 Telegram Interactivo · Botones + nota de voz → propuesta IA → crear y lanzar tarea** (2026-12-31): reply_markup opcional en send_telegram_message/photo/video; nuevo app/services/telegram_bot_listener.py (polling getUpdates, filtro estricto chat_id 7156474626, menú /menu con ➕ Nueva tarea/📋 Ver cola/🚦 Estado, selección de proyecto...
- **#533 Paso 7 v2 · Prueba visual inteligente en vídeo (rutas web afectadas + git diff coloreado y tests reales)** (2026-12-31): video_reporter.py v2 detecta cambios web (is_web_change), deduce rutas (deduce_routes) y graba recorrido Playwright con rótulo de ruta; si es interno/falla, renderiza git diff --unified=2 coloreado + consola de validación, o barras +/-...
- **#532 Paso 7 Protocolo · Generar vídeo automático al finalizar tarea y enviarlo por Telegram** (2026-12-31): app/services/video_reporter.py (recorrido Playwright headless si projects.url, si no/falla vídeo resumen PIL+imageio H.264 yuv420p 7s en data/task_videos/task_{id}.mp4, <15MB), send_telegram_video (sendVideo multipart, fallback a texto)...
- **#498 Blindar protocolo de cierre Git en JARVIS: regenerar ESTADO_ACTUAL/status_docs ANTES del push, proteger .git/index contra OneDrive y asegurar *.log en .gitignore** (2026-12-26): Se ha blindado el protocolo de cierre en app/services/task_protocol.py regenerando docs/ESTADO_ACTUAL.md y status_docs/.json mediante refresh_project_status_safe() antes de commit_and_push_git(), añadiendo ensure_git_index_healthy()...
- **#451 Proyecto Prospectiva (Fase 2): crear páginas maestras 04 Fundamentos, 05 Metodologías y 06 Áreas de Análisis en GitHub, OneNote y NotebookLM** (2026-12-22): Creadas las 3 páginas maestras de 2026_Proyecto_Prospectiva en docs/fases/ (04_Fundamentos_y_Aprendizaje.md, 05_Metodologias_Prospectiva.md, 06_Areas_Analisis_Prioritarias.md), actualizados README.md y docs/REGISTRO_HITOS.md, publicadas...
- **#452 🔍 [Validación Cambio de Motor] Alta oficial de Proyecto Prospectiva (Fase 1): carpeta local, GitHub privad (Tarea #450)** (2026-12-22): Auditoría integral post-cambio de motor (Claude Sonnet 5.5 -> Gemini Neon Low) de la tarea #450 (Alta oficial de Proyecto Prospectiva). Se verificaron los 5 pilares: (1) Carpeta local...
- **#450 Alta oficial de Proyecto Prospectiva (Fase 1): carpeta local, GitHub privado, OneNote, NotebookLM y registro en JARVIS** (2026-12-22): Se ha completado el alta oficial de Proyecto Prospectiva siguiendo el protocolo 05_Alta_Nuevo_Proyecto: (1) carpeta local 2026_Proyecto_Prospectiva con estructura estándar completa y docs/ENLACES_RESUMEN.json actualizado; (2)...

## 2. Estado Actual

- **Progreso global:** 99% (92/93 tareas completadas)
- **En curso / lanzadas:** 1
- **Pendientes en backlog:** 0
- **Servicio activo:** http://localhost:8002

**Últimos hitos completados:**
- **#535 Telegram Post-Vídeo · Botones para comentar, aprobar o iterar sobre la última tarea en su contexto** — nuevo servicio app/services/task_iteration.py (task_review_markup, build_task_context con title/description/final_summary/commit_hash/archivos del commit via git show, create_iteration_subtask con parent_task_id e is_subtask=1,...
- **#534 Telegram Interactivo · Botones + nota de voz → propuesta IA → crear y lanzar tarea** — reply_markup opcional en send_telegram_message/photo/video; nuevo app/services/telegram_bot_listener.py (polling getUpdates, filtro estricto chat_id 7156474626, menú /menu con ➕ Nueva tarea/📋 Ver cola/🚦 Estado, selección de proyecto...
- **#533 Paso 7 v2 · Prueba visual inteligente en vídeo (rutas web afectadas + git diff coloreado y tests reales)** — video_reporter.py v2 detecta cambios web (is_web_change), deduce rutas (deduce_routes) y graba recorrido Playwright con rótulo de ruta; si es interno/falla, renderiza git diff --unified=2 coloreado + consola de validación, o barras +/-...
- **#532 Paso 7 Protocolo · Generar vídeo automático al finalizar tarea y enviarlo por Telegram** — app/services/video_reporter.py (recorrido Playwright headless si projects.url, si no/falla vídeo resumen PIL+imageio H.264 yuv420p 7s en data/task_videos/task_{id}.mp4, <15MB), send_telegram_video (sendVideo multipart, fallback a texto)...
- **#498 Blindar protocolo de cierre Git en JARVIS: regenerar ESTADO_ACTUAL/status_docs ANTES del push, proteger .git/index contra OneDrive y asegurar *.log en .gitignore** — Se ha blindado el protocolo de cierre en app/services/task_protocol.py regenerando docs/ESTADO_ACTUAL.md y status_docs/.json mediante refresh_project_status_safe() antes de commit_and_push_git(), añadiendo ensure_git_index_healthy()...

**Últimos cambios en Git:**
- `d35f350` feat(hito): Telegram Interactivo · Botones + nota de voz → propuesta IA → crear y lanzar tarea [protocolo-completado] (2026-12-31)
- `f87fddd` feat(hito): Paso 7 v2 · Prueba visual inteligente en vídeo (rutas web afectadas + git diff coloreado y tests reales) [protocolo-completado] (2026-12-31)
- `fd2ab5a` feat(hito): Paso 7 Protocolo · Generar vídeo automático al finalizar tarea y enviarlo por Telegram [protocolo-completado] (2026-12-31)
- `69f4c20` chore(status): actualizar ESTADO_ACTUAL con hash del hito #498 (2026-12-26)
- `2ebad53` feat(hito): Blindar protocolo de cierre Git en JARVIS: regenerar ESTADO_ACTUAL/status_docs ANTES del push, proteger .git/index contra OneDrive y asegurar *.log en .gitignore [protocolo-completado] (2026-12-26)
- `c508fdd` chore(sync): sincronizar estado, auditorias y cambios locales (2026-12-26)

## 3. Siguientes Propuestas de Mejora

1. [Tarea #536 · En curso] **Resumen Ejecutivo de Proyecto · Botón en Telegram (/resumen) y vista en JARVIS web** — Permitir pedir desde Telegram (@JARVIS_Guivila_proyectos_bot) y desde la web de JARVIS un resumen completo y accionable del estado actual de cualquier proyecto para inspirar siguientes...

## 4. Referencias Rápidas

- GitHub: https://github.com/Guivila-GVL/Robot_Organizador
- OneNote: https://onedrive.live.com/redir.aspx?cid=deb33f3aa7a42a08&page=edit&resid=DEB33F3AA7A42A08!51019&parId=DEB33F3AA7A42A08!149749&wd=target%28Desarrollo%20Proyectos%2FProyecto%20Gesti%C3%B3n.one%7Cdfe7d8f9-a2fb-4d05-90db-11c8b106af92%2F01.%20Resumen%20del%20Proyecto%7Ca4ef12af-e596-4aa8-b6ea-66795af7f0ac%2F%29
- NotebookLM: https://notebook.google.com/notebook/a7f081c0-6503-489a-8f52-2598268be139
