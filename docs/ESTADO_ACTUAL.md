# Estado Actual — Proyecto Gestión

> Actualizado automáticamente: 07/12/2026 17:44 | Categoría: **Orquestación General**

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

- **¿Qué tenemos consolidado hoy?:** Proyecto Gestión cuenta actualmente con **74 de 75 tareas completadas (99%)**, integrando en disco 24 módulos/archivos de código, 80 endpoints API, 15 etapas documentadas en el flujo de proceso, 46 suites de test (187 pruebas), con punto de acceso operativo en `http://localhost:8002`. La última modificación consolidada es **#426 «La tarea consiste en mejorar la parte de auditoría en concreto»** (Se añadieron atributos data-audit-point y el contenedor data-audit-notes-container en index.html, funciones collectProjectAuditPoints, buildAuditImprovementNotes, renderClientAuditNotes y handleAuditPointsClientNotes con listener de...)
- **¿Cuál debería ser el siguiente paso inmediato?:** **La tarea consiste revisar la consistencia de los OneNote de cada uno** [Tarea #427 · En curso] (La tarea consiste revisar la consistencia de los OneNote de cada uno de los proyectos en concreto hemos dicho que todos los proyectos tienen que tener una fase de resumen otra de cambios...). Es la única acción abierta actualmente para dejar el bloque cerrado al 100%.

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
- `app/services/ai_proposal.py` — Servicio «Analizar con IA» (estilo propuesta Antigravity)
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
- ... y 6 módulos/archivos de código adicionales en el repositorio.

**APIs, endpoints y automatización:**
- **API FastAPI (80 endpoints):** `GET /`, `GET /mobile`, `GET /sw-mobile.js`, `GET /api/projects`, `POST /api/projects/rescan`, `POST /api/projects/{project_id}/open-resource/{resource_key}`, `POST /api/projects/{project_id}/sync-onenote`, `POST /api/onenote/sync-all`, `POST /api/projects/{project_id}/sync-notebooklm`, `GET /api/projects/{project_id}/architecture`, `GET /api/projects/{project_id}/architecture/image`, `GET /api/projects/{project_id}/status-doc` (+68 rutas adicionales)
- **Flujos de automatización n8n (1):** `n8n/flujo_robot_telegram.json`
- **Scripts de arranque y operación:** `Iniciar_RobotOrganizador.bat`, `Iniciar_RobotOrganizador.vbs`

**Interfaz de usuario, vistas y entregables:**
- `app/static/sw-mobile.js`
- `app/static/css/mobile.css`
- `app/static/css/style.css`
- `app/static/js/app.js`
- `app/static/js/mobile.js`
- `app/templates/index.html`
- `app/templates/mobile.html`

**Documentación estructural y fases:**
- **Documentos estratégicos y de arquitectura (4):** `docs/ARQUITECTURA_PROCESO.md`, `docs/ESTRATEGIA_VERSION_MOVIL.md`, `docs/PROCESO_PROYECTO.md`, `docs/REGISTRO_HITOS.md`

**Validación técnica y pruebas automatizadas:**
- `tests/test_activity_console_esios_tabs.py` (4 pruebas)
- `tests/test_ai_proposal_and_final_summary.py` (7 pruebas)
- `tests/test_completed_history_panel.py` (3 pruebas)
- `tests/test_console_clear_order.py` (2 pruebas)
- `tests/test_console_header_simplification.py` (3 pruebas)
- `tests/test_external_engines_and_multirunner.py` (6 pruebas)
- `tests/test_jarvis_branding.py` (5 pruebas)
- `tests/test_la_tarea_consiste_en_mejorar_la_parte_de.py` (3 pruebas)
- `tests/test_mobile_project_overview.py` (6 pruebas)
- `tests/test_mobile_pwa.py` (4 pruebas)
- `tests/test_mobile_strategy_doc.py` (3 pruebas)
- `tests/test_mobile_version.py` (3 pruebas)
- ... (+34 archivos de test adicionales)
- `validacion/ESTADO_VALIDACION.txt` (Informe de validación técnica del protocolo)

### 1.5 Mapa Funcional Paso a Paso (`docs/PROCESO_PROYECTO.md`)

1. **Escaneo multi-proyecto y gestión de backlog**
   - *Qué hace:* Centraliza proyectos, protocolos estándar (6 pasos) y tareas secuenciales con hitos verificables, soportando aislamiento de base de datos (`ROBOT_ORGANIZADOR_DB_PATH`) y archivo de cola (`ROBOT_ORGANIZADOR_QUEUE_FILE`) para ejecución segura de suites de pruebas sin contaminar la instancia en vivo.
   - *Archivos clave:* `app/services/project_scanner.py, app/database.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto`
2. **Auditoría de Mejora por Proyecto (Botón 'Auditar Proyecto' → Notas → OneNote)**
   - *Qué hace:* Añade el endpoint `POST /api/projects/{project_id}/audit` (`app/services/project_auditor.py`) y el botón `🔍 Auditar Proyecto` en la parte General de cada proyecto tanto en Web PC (`#btnAuditProject` en `index.html` / `auditActiveProject()` en `app.js`) como en JARVIS Móvil (`#btn-audit-project` en `mobile.html` / `auditMobileProject()` en `mobile.js`). Al lanzarse, analiza estructura, documentación, tests, tareas activas/recientes, enlaces y notas existentes usando motores rápidos (OpenRouter / Groq / DeepSeek con fallback a Gemini CLI y respaldo heurístico), genera entre 3 y 6 propuestas priorizadas (Arquitectura / UX / Calidad / Seguridad / Docs), las guarda automáticamente en `project_notes` con `source='audit'` (`🔍 Auditoría`), refresca el listado de Notas para revisión y paso a tarea en 1 clic, y dispara la sincronización de `03. Siguientes Pasos y Notas` en OneNote (`onenote_service.py`).
   - *Archivos clave:* `app/services/project_auditor.py, app/services/onenote_service.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css, tests/test_project_audit.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 02_OneNote_Management`
3. **Cola Global, Watchdog Multi-Motor, Selección Inteligente de Motor por Tarea y control de avance (20/50/80/100%)**
   - *Qué hace:* Al crear, ingerir, escanear, desglosar o lanzar cualquier tarea en cualquiera de los 9 proyectos activos (`POST /api/tasks`, `/api/tasks/smart-create`, `/api/tasks/intake`, `/api/tasks/analyze-proposal`, `/api/tasks/decompose`, `/api/projects/rescan`), `app/services/model_selector.py` analiza automáticamente en qué consiste la tarea (capas de código reales vs entregables rutinarios del ecosistema, ficheros detectados, dominio técnico del proyecto, extensión, prioridad y criterio de validación) y propone uno de los 7 motores oficiales (`Claude Opus 5.5`, `Claude Sonnet 5.5`, `Gemini 4 Hydrogen Medium`, `Gemini 4 Carbon Medium`, `Gemini 4 Neon High`, `Gemini 4 Neon Medium`, `Gemini 4 Hydrogen Low`) para no desaprovechar los motores más potentes en tareas ligeras, documentales u operativas (`proposed_model`, `selected_model`, `model_selection_reason`), incluyendo backfill retroactivo, recalibración de pendientes (`recalibrate_pending_unmodified_models`) y panel/endpoint de seguimiento global (`GET /api/models/tasks-overview`). El motor propuesto y su justificación se previsualizan en vivo al escribir en la barra rápida (`#quickMotorPreviewBar` + `#quickTaskModelSelect` + `#btnSmartCreateAndLaunch`), pueden seguirse en tarjetas, Cola lateral, Cola Global, Histórico, Resumen Final y Telegram, y pueden modificarse en un clic en cualquier momento (`.task-inline-model-select` → `PATCH /api/tasks/{id}/model`), en modales (`#formTaskModel`, `#launchTaskModel`) y en la PWA móvil (`/mobile`), activándose en caliente sobre `:8002` sin reiniciar FastAPI (`watchdog_service.py`) y ejecutándose con preferencia por el motor elegido y fallback automático ante 429 en `queue_runner.py`.
   - *Archivos clave:* `app/services/model_selector.py, app/services/ai_proposal.py, app/services/project_scanner.py, app/services/execution_queue.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/services/final_summary.py, app/services/telegram_service.py, app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/css/style.css, app/static/js/mobile.js, app/static/css/mobile.css`
   - *Skills aplicadas:* `03_Gestion_Proyecto`
4. **Auditoría de Mejora por Proyecto (Botón 'Auditar Proyecto' → Notas → OneNote)**
   - *Qué hace:* Añade el endpoint `POST /api/projects/{project_id}/audit` (`app/services/project_auditor.py`) y el botón `🔍 Auditar Proyecto` en la parte General de cada proyecto tanto en Web PC (`#btnAuditProject` en `index.html` / `auditActiveProject()` en `app.js`) como en JARVIS Móvil (`#btn-audit-project` en `mobile.html` / `auditMobileProject()` en `mobile.js`). Al lanzarse, analiza estructura, documentación, tests, tareas activas/recientes, enlaces y notas existentes usando motores rápidos (OpenRouter / Groq / DeepSeek con fallback a Gemini CLI y respaldo heurístico), genera entre 3 y 6 propuestas priorizadas (Arquitectura / UX / Calidad / Seguridad / Docs), las guarda automáticamente en `project_notes` con `source='audit'` (`🔍 Auditoría`), refresca el listado de Notas para revisión y paso a tarea en 1 clic, y dispara la sincronización de `03. Siguientes Pasos y Notas` en OneNote (`onenote_service.py`).
   - *Archivos clave:* `app/services/project_auditor.py, app/services/onenote_service.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css, tests/test_project_audit.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 02_OneNote_Management`
5. **Sincronización automática con OneNote**
   - *Qué hace:* Actualiza '01. Resumen del Proyecto' y '02. Listado de Actividades' vía Microsoft Graph API.
   - *Archivos clave:* `app/services/task_protocol.py`
   - *Skills aplicadas:* `02_OneNote_Management`
6. **Revisión de Arquitectura del Proceso y Sincronización NotebookLM**
   - *Qué hace:* Regenera `docs/ARQUITECTURA_PROCESO.md` con el esquema visual Mermaid, consolida documentación/procesos/hitos (sin código fuente) y sincroniza el cuaderno de NotebookLM del proyecto al cerrar cada tarea.
   - *Archivos clave:* `0000_Utilidades/04_NotebookLM/sync_notebooklm_proyectos.py, app/services/task_protocol.py, app/services/milestone_checker.py`
   - *Skills aplicadas:* `04_NotebookLM_Antigravity, 03_Gestion_Proyecto`
7. **Alertas Telegram y Hub de Servicios Locales**
   - *Qué hace:* Envía resúmenes con capturas a Telegram y monitoriza/arranca los puertos del ecosistema.
   - *Archivos clave:* `app/services/telegram_service.py, app/services/service_hub.py`
   - *Skills aplicadas:* `02_n8n_Antigravity`
8. **Seguimiento de Cambios con Trazabilidad Git, OneNote y Visor Diff**
   - *Qué hace:* Muestra el historial de cambios implementados por proyecto priorizando el resultado técnico (`solution_summary`) y qué se debería ver / cómo debería quedar (`expected_behavior`) para confirmación directa del usuario (`POST /api/projects/{id}/changes/{task_id}/confirm`), junto con enlace directo al commit exacto en GitHub, acceso a OneNote y `docs/REGISTRO_HITOS.md`, estadísticas de archivos modificados y visor inline del diff técnico (`GET /api/projects/{id}/changes` y `/changes/{task_id}/diff`), dejando la petición original colapsada como referencia secundaria. Persiste `commit_hash`, `commit_url`, `user_confirmed` y `user_confirmed_at` en SQLite.
   - *Archivos clave:* `app/services/change_tracker.py, app/main.py, app/database.py, app/services/queue_runner.py, app/services/task_protocol.py, app/services/milestone_checker.py, app/static/js/app.js`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote`
9. **Versión Móvil PWA (`/mobile`), General del Proyecto y Acceso LAN/Tailscale**
   - *Qué hace:* Expone el servidor FastAPI en `0.0.0.0:8002` desde los lanzadores para acceso seguro desde LAN/Tailscale y ofrece una interfaz dedicada mobile-first e instalable como WebAPK en Chrome Android (`/mobile` + `/sw-mobile.js` + iconos 192×192 y 512×512 en `manifest-mobile.json`) con 4 pestañas (`Crear` con «Analizar con IA», acceso rápido `🧭 General`, selector de motor y desglose; `Cola` con reordenación y lanzamiento; `Avance` en vivo con log filtrado sin spam cada 15s y Watchdog; y `Proyectos` para los 10 proyectos activos con nombres cortos `Pro.`, badge de pendientes, `Estado Actual` con nota ejecutiva editable y dossier completo, panel interactivo `🧭 General del Proyecto` en <250 ms (`GET /api/projects/{id}/overview`, `PATCH /api/projects/{id}/general`, `GET /api/projects/{id}/docs-file`, `PATCH /api/projects/{id}/protocols/{id}`, `POST /api/projects/{id}/validation-report`, `GET /api/skills/{folder}/doc`, activados en caliente vía `watchdog_service.py`) para consultar y gestionar características generales/descripción/enlaces, OneNote, NotebookLM, servicio local, infografías (`/docs`, `/diseno`, `/entregables`) y arquitectura con visor full-screen `#m-viewer`, skills usadas por paso + catálogo `01_Skills` y sub-skills, criterios «¿Cómo se va a validar?» editables por tarea, protocolo de cierre, últimos cambios confirmables con visor Diff y documentación `/docs`, además de la subvista `Histórico` de tareas completadas) y auto-refresco inteligente cada 4 segundos.
   - *Archivos clave:* `arranque_unificado_pc.py, lanzador_escritorio.py, run_uvicorn_hidden.py, app/main.py, app/services/project_overview.py, app/services/watchdog_service.py, app/templates/mobile.html, app/static/css/mobile.css, app/static/js/mobile.js, app/static/manifest-mobile.json, app/static/sw-mobile.js, app/static/icons/icon-192.png, app/static/icons/icon-512.png, tests/test_mobile_project_overview.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 02_OneNote_Management, 04_NotebookLM_Antigravity, 06_Alineacion_GitHub_OneNote`
10. **Análisis con IA (Propuesta + Pasos + Skills + Protocolo) y Resumen Final Rico**
   - *Qué hace:* Al crear o editar tareas, «Analizar con IA» (`POST /api/tasks/analyze-proposal`, `/api/tasks/smart-create`, `/api/tasks/smart-breakdown`) genera una propuesta técnica editable con estrategia, plan de pasos secuenciales, skills globales detectadas dinámicamente en `0000_Utilidades/01_Skills/00_INDICE_SKILLS_Y_PATRONES.txt` y protocolo obligatorio de cierre. Al finalizar la tarea (`queue_runner.py` y `POST /api/tasks/{id}/check`), `final_summary.py` extrae los cambios reales de Git, persiste el «Resumen Final de Implementación» con enlaces clicables (`file:///` vía `/api/files/open` y GitHub) y trazabilidad `20% → 50% → 80% → 100%` en la ficha web (`app.js`/`index.html`), y `telegram_service.py` envía el resumen detallado de lo implementado respetando el límite de 4.096 caracteres.
   - *Archivos clave:* `app/services/ai_proposal.py, app/services/final_summary.py, app/services/project_scanner.py, app/services/milestone_checker.py, app/services/queue_runner.py, app/services/telegram_service.py, app/main.py, app/database.py, app/templates/index.html, app/static/js/app.js, app/static/css/style.css`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote, 02_OneNote_Management, 04_NotebookLM_Antigravity`
11. **Dossier de Estado Actual Detallado y Vivo por Proyecto**
   - *Qué hace:* Añade el cuadrito «Estado Actual» (`#protocolStatusItem`) en el panel de protocolo de todos los proyectos; al pulsarlo abre un modal amplio (`#statusDocModal`) que sirve un dossier ejecutivo vivo (`GET /api/projects/{id}/status-doc`, `POST /api/projects/{id}/status-note`, `POST /api/projects/status-doc/refresh-all`, persistido en `docs/ESTADO_ACTUAL.md` y snapshot JSON en `app/static/status_docs/{id}.json`). La Sección 1 incluye lema actual, comentario/nota ejecutiva editable por proyecto (`projects.status_note`), objetivo y visión completa sin truncar (priorizando español), especificaciones clave, diagnóstico directo «¿Qué tenemos consolidado ahora?» vs «¿Cuál debería ser el siguiente paso?», inventario real en vivo del repositorio por capas (módulos backend, endpoints API FastAPI/Next.js y flujos n8n, vistas/entregables, fases técnicas y suite de tests), mapa funcional detallado de `PROCESO_PROYECTO.md` y evolución viva incorporada con los últimos hitos. Se auto-regenera automáticamente en cada cierre de tarea (`milestone_checker.py`) y se registra en caliente en `:8002` sin reiniciar el servidor (`watchdog_service.py`).
   - *Archivos clave:* `app/services/project_status.py, app/main.py, app/database.py, app/services/milestone_checker.py, app/services/task_protocol.py, app/services/watchdog_service.py, app/templates/index.html, app/static/js/app.js`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote`
12. **Escalera Unificada de Motores (Gratis, DeepSeek, Gemini y Claude), Multi-Runner y Panel Único de Motores**
   - *Qué hace:* Integra `external_llm.py` (OpenRouter `:free`, Groq y DeepSeek Directo con consulta de cuota diaria y saldo USD en vivo) con prioridad automática y fallback a Gemini en `ai_proposal.py` y `final_summary.py`. Añade `RunnerAdapter` (`AgyRunnerAdapter` y `ExternalCliRunnerAdapter` con `aider`/`opencode` o `external_agent_runner.py`) en `queue_runner.py`, selección progresiva de ahorro en `model_selector.py` y control por tarea (`engine_mode`: `auto` / `free` / `antigravity`). La tarjeta lateral del Watchdog muestra únicamente el motor actualmente en ejecución con su barra de cuota/estado y el botón `🔀 Motores` (sin pastillas inferiores de proveedores externos), concentrando toda la información unificada de estado, cuota y saldo de los motores activos (OpenRouter `:free`, Groq, DeepSeek Directo y Antigravity Gemini Low/Medium/High y Claude, excluyendo Ollama) dentro del modal `#modelsModal`.
   - *Archivos clave:* `app/services/external_llm.py, app/services/external_agent_runner.py, app/services/ai_proposal.py, app/services/final_summary.py, app/services/model_selector.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/main.py, app/database.py, app/templates/index.html, app/static/js/app.js, .env.example, tests/test_watchdog_clean_card_task410.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto`
13. **Auditoría de Mejora por Proyecto (Botón 'Auditar Proyecto' → Notas → OneNote)**
   - *Qué hace:* Añade el endpoint `POST /api/projects/{project_id}/audit` (`app/services/project_auditor.py`) y el botón `🔍 Auditar Proyecto` en la parte General de cada proyecto tanto en Web PC (`#btnAuditProject` en `index.html` / `auditActiveProject()` en `app.js`) como en JARVIS Móvil (`#btn-audit-project` en `mobile.html` / `auditMobileProject()` en `mobile.js`). Al lanzarse, analiza estructura, documentación, tests, tareas activas/recientes, enlaces y notas existentes usando motores rápidos (OpenRouter / Groq / DeepSeek con fallback a Gemini CLI y respaldo heurístico), genera entre 3 y 6 propuestas priorizadas (Arquitectura / UX / Calidad / Seguridad / Docs), las guarda automáticamente en `project_notes` con `source='audit'` (`🔍 Auditoría`), refresca el listado de Notas para revisión y paso a tarea en 1 clic, y dispara la sincronización de `03. Siguientes Pasos y Notas` en OneNote (`onenote_service.py`).
   - *Archivos clave:* `app/services/project_auditor.py, app/services/onenote_service.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css, tests/test_project_audit.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 02_OneNote_Management`
14. **Notas del Proyecto (Acceso en General/Protocolo con Modal Dedicado, Dictado por Voz y Conversión a Tarea)**
   - *Qué hace:* Incorpora la gestión de notas de evolución por proyecto con persistencia en la tabla SQLite `project_notes` y endpoints REST (`GET/POST /api/projects/{id}/notes`, `PUT/DELETE /api/notes/{id}`, `POST /api/projects/{id}/notes/{note_id}/to-task`, `POST /api/notes/{id}/convert-to-task`). En la vista Web PC, el acceso **📝 Notas del Proyecto** (`#protocolNotesItem`, con contador en vivo de notas activas `#protocolNotesBadge`) se ubica dentro del bloque general `Protocolo y Gestión Centralizada (JARVIS)` (`#protocolGrid`, junto a OneNote, Validación Técnica y Estado Actual) sin ocupar espacio expandido en la página principal; al pulsarlo abre el modal `#projectNotesModal` (`openProjectNotesModal()`) con filtros (`Activas`, `Todas`, `Convertidas`), búsqueda, dictado por voz (`es-ES` mediante Web Speech API), edición, archivado y conversión directa en tarea (`➡️ Pasar a tarea` / `🚀 Pasar y lanzar`), además de la pestaña dedicada `📝 Notas` y su vista integrada en JARVIS Móvil (`/mobile`).
   - *Archivos clave:* `app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css, tests/test_project_notes_category.py, tests/test_project_notes_evolution.py, tests/test_project_notes_modal_task415.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto`
15. **Auditoría de Mejora por Proyecto (Botón 'Auditar Proyecto' → Notas → OneNote)**
   - *Qué hace:* Añade el endpoint `POST /api/projects/{project_id}/audit` (`app/services/project_auditor.py`) y el botón `🔍 Auditar Proyecto` en la parte General de cada proyecto tanto en Web PC (`#btnAuditProject` en `index.html` / `auditActiveProject()` en `app.js`) como en JARVIS Móvil (`#btn-audit-project` en `mobile.html` / `auditMobileProject()` en `mobile.js`). Al lanzarse, analiza estructura, documentación, tests, tareas activas/recientes, enlaces y notas existentes usando motores rápidos (OpenRouter / Groq / DeepSeek con fallback a Gemini CLI y respaldo heurístico), genera entre 3 y 6 propuestas priorizadas (Arquitectura / UX / Calidad / Seguridad / Docs), las guarda automáticamente en `project_notes` con `source='audit'` (`🔍 Auditoría`), refresca el listado de Notas para revisión y paso a tarea en 1 clic, y dispara la sincronización de `03. Siguientes Pasos y Notas` en OneNote (`onenote_service.py`).
   - *Archivos clave:* `app/services/project_auditor.py, app/services/onenote_service.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css, tests/test_project_audit.py`
   - *Skills aplicadas:* `03_Gestion_Proyecto, 02_OneNote_Management`

### 1.6 Evolución Incorporada con las Últimas Modificaciones

- **#426 La tarea consiste en mejorar la parte de auditoría en concreto** (2026-12-07): Se añadieron atributos data-audit-point y el contenedor data-audit-notes-container en index.html, funciones collectProjectAuditPoints, buildAuditImprovementNotes, renderClientAuditNotes y handleAuditPointsClientNotes con listener de...
- **#425 Integrar Auditoría de Mejora dentro del bloque/modal de Validación Técnica en JARVIS (Web + Móvil)** (2026-12-07): Se ha creado el modal #validationModal en app/templates/index.html y app/static/js/app.js (abierto desde openProjectResource('validation')) con el bloque de Validación Técnica (ecosistema, tests y protocolo de 6 pasos) y la sección...
- **#424 Añadir botón 'Auditar Proyecto' en JARVIS que genere propuestas de mejora directamente como Notas del proyecto y las sincronice a OneNote** (2026-12-07): creado app/services/project_auditor.py y endpoint POST /api/projects/{project_id}/audit en app/main.py que analiza estructura, docs, tests, tareas y notas existentes usando motores rápidos (OpenRouter/Groq/DeepSeek) con fallback a...
- **#423 Reorganización integral de OneNote (todos los proyectos): borrar duplicados, ampliar 01 Resumen con links y sincronizar 02 Actividades y 03 Siguientes Pasos y Notas** (2026-12-07): Se creó app/services/onenote_service.py con lógica anti-duplicados (lock de concurrencia, título explícito y actualización de índice vía update_page_title), tablas con ancho estándar 1080 px, tabla completa de enlaces en 01. Resumen del...
- **#422 Reservar DeepSeek/OpenRouter/Groq solo para análisis/títulos/resúmenes y ejecutar tareas completas siempre con agy.exe (Gemini Low primero)** (2026-12-07): Se actualizaron app/services/model_selector.py (recommend_model_for_task) y app/services/queue_runner.py (_pick_next_available_model) para que en modo auto ninguna tarea completa se asigne ni haga fallback a motores externos/aider...
- **#421 esto es nota de prueba para para probar que las notas que queremos entonces...** (2026-12-07): Se ha integrado el envío de notificación por Telegram en _convert_note_to_task_impl (app/main.py) cada vez que una nota se convierte en tarea o se lanza directamente, diferenciando cuando procede de una nota de voz (source=voice),...
- **#420 Pulir Notas de Proyecto: título automático 2-4 palabras, arreglar botones Pasar a Tarea/Lanzar y borrar nota al convertirla** (2026-12-07): (1) Añadido synthesize_note_title en app/services/project_scanner.py y conectado en _derive_note_title (app/main.py) para generar títulos automáticos de 2-4 palabras clave reutilizando synthesize_smart_title. (2) Actualizado...
- **#419 Timeout máximo por motor y escalado automático al siguiente motor si una tarea se atasca en la Cola Global** (2026-12-07): 1) En app/services/queue_runner.py se han implementado timeouts configurables (10 min externos aider/DeepSeek/OpenRouter/Groq, 25 min agy.exe y 6 min de inactividad sin salida ni cambio de hito/progreso en DB) mediante lector no...

## 2. Estado Actual

- **Progreso global:** 99% (74/75 tareas completadas)
- **En curso / lanzadas:** 1
- **Pendientes en backlog:** 0
- **Servicio activo:** http://localhost:8002

**Últimos hitos completados:**
- **#426 La tarea consiste en mejorar la parte de auditoría en concreto** — Se añadieron atributos data-audit-point y el contenedor data-audit-notes-container en index.html, funciones collectProjectAuditPoints, buildAuditImprovementNotes, renderClientAuditNotes y handleAuditPointsClientNotes con listener de...
- **#425 Integrar Auditoría de Mejora dentro del bloque/modal de Validación Técnica en JARVIS (Web + Móvil)** — Se ha creado el modal #validationModal en app/templates/index.html y app/static/js/app.js (abierto desde openProjectResource('validation')) con el bloque de Validación Técnica (ecosistema, tests y protocolo de 6 pasos) y la sección...
- **#424 Añadir botón 'Auditar Proyecto' en JARVIS que genere propuestas de mejora directamente como Notas del proyecto y las sincronice a OneNote** — creado app/services/project_auditor.py y endpoint POST /api/projects/{project_id}/audit en app/main.py que analiza estructura, docs, tests, tareas y notas existentes usando motores rápidos (OpenRouter/Groq/DeepSeek) con fallback a...
- **#423 Reorganización integral de OneNote (todos los proyectos): borrar duplicados, ampliar 01 Resumen con links y sincronizar 02 Actividades y 03 Siguientes Pasos y Notas** — Se creó app/services/onenote_service.py con lógica anti-duplicados (lock de concurrencia, título explícito y actualización de índice vía update_page_title), tablas con ancho estándar 1080 px, tabla completa de enlaces en 01. Resumen del...
- **#422 Reservar DeepSeek/OpenRouter/Groq solo para análisis/títulos/resúmenes y ejecutar tareas completas siempre con agy.exe (Gemini Low primero)** — Se actualizaron app/services/model_selector.py (recommend_model_for_task) y app/services/queue_runner.py (_pick_next_available_model) para que en modo auto ninguna tarea completa se asigne ni haga fallback a motores externos/aider...

**Últimos cambios en Git:**
- `da51b05` feat(hito): Integrar Auditoría de Mejora dentro del bloque/modal de Validación Técnica en JARVIS (Web + Móvil) [protocolo-completado] (2026-12-07)
- `b4af459` feat(hito): Añadir botón 'Auditar Proyecto' en JARVIS que genere propuestas de mejora directamente como Notas del proyecto y las sincronice a OneNote [protocolo-completado] (2026-12-07)
- `426189e` feat(hito): Reorganización integral de OneNote (todos los proyectos): borrar duplicados, ampliar 01 Resumen con links y sincronizar 02 Actividades y 03 Siguientes Pasos y Notas [protocolo-completado] (2026-12-07)
- `6d69372` feat(hito): Reservar DeepSeek/OpenRouter/Groq solo para análisis/títulos/resúmenes y ejecutar tareas completas siempre con agy.exe (Gemini Low primero) [protocolo-completado] (2026-12-07)
- `295f6e8` feat(hito): esto es nota de prueba para para probar que las notas que queremos entonces... [protocolo-completado] (2026-12-07)
- `d9c77e3` feat(hito): Pulir Notas de Proyecto: título automático 2-4 palabras, arreglar botones Pasar a Tarea/Lanzar y borrar nota al convertirla [protocolo-completado] (2026-12-07)

## 3. Siguientes Propuestas de Mejora

1. [Tarea #427 · En curso] **La tarea consiste revisar la consistencia de los OneNote de cada uno** — La tarea consiste revisar la consistencia de los OneNote de cada uno de los proyectos en concreto hemos dicho que todos los proyectos tienen que tener una fase de resumen otra de cambios...

## 4. Referencias Rápidas

- GitHub: https://github.com/Guivila-GVL/Robot_Organizador
- OneNote: https://onedrive.live.com/redir.aspx?cid=deb33f3aa7a42a08&page=edit&resid=DEB33F3AA7A42A08!51019&parId=DEB33F3AA7A42A08!149749&wd=target%28Desarrollo%20Proyectos%2FProyecto%20Gesti%C3%B3n.one%7Cdfe7d8f9-a2fb-4d05-90db-11c8b106af92%2F01.%20Resumen%20del%20Proyecto%7C780fbf2f-9607-44c1-9436-3291dd83c154%2F%29
- NotebookLM: https://notebook.google.com/notebook/a7f081c0-6503-489a-8f52-2598268be139
