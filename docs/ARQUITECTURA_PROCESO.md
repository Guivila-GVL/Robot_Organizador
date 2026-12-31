# Arquitectura del Proceso — Proyecto Gestión

> Revisado automáticamente por el Protocolo Centralizado (JARVIS + NotebookLM).
> **Última revisión:** 31/12/2026 13:20 · **Categoría:** Orquestación General · **Servicio:** Puerto `:8002` (http://localhost:8002) · **Avance:** 95/96 tareas.

## Esquema Visual del Proceso

```mermaid
flowchart TD
    START(["🚀 Inicio · Proyecto Gestión"])
    P1["Paso 1: Escaneo multi-proyecto y gestión de backlog — [03_Gestion_Proyecto]"]
    START --> P1
    P2["Paso 2: Cola Global, Watchdog Multi-Motor, Selección Inteligente de Motor por Tarea y control de avance (20/50/80/100%) — [03_Gestion_Proyecto]"]
    P1 --> P2
    P3["Paso 3: Sincronización automática y consistencia canónica con OneNote — [02_OneNote_Management, 06_Alineacion_GitHub_OneNote]"]
    P2 --> P3
    P4["Paso 4: Revisión de Arquitectura del Proceso y Sincronización NotebookLM — [04_NotebookLM_Antigravity, 03_Gestion_Proyecto]"]
    P3 --> P4
    P5["Paso 5: Alertas Telegram y Hub de Servicios Locales — [02_n8n_Antigravity]"]
    P4 --> P5
    P6["Paso 6: Seguimiento de Cambios con Trazabilidad Git, OneNote y Visor Diff — [03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote]"]
    P5 --> P6
    P7["Paso 7: Versión Móvil PWA (`/mobile`), Creación Unificada en 1 Paso con Dictado, General del Proyecto y Acceso LAN/Tailscale — [03_Gestion_Proyecto, 02_OneNote_Management, 04_NotebookLM_Antigravity, 06_Alineacion_GitHub_OneNote]"]
    P6 --> P7
    P8["Paso 8: Análisis con IA (Propuesta + Pasos + Skills + Protocolo) y Resumen Final Rico — [03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote, 02_OneNote_Management, 04_NotebookLM_Antigravity]"]
    P7 --> P8
    P9["Paso 9: Dossier de Estado Actual Detallado y Vivo por Proyecto — [03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote]"]
    P8 --> P9
    P10["Paso 10: Escalera Unificada de Motores (Gratis, DeepSeek, Gemini y Claude), Multi-Runner y Panel Único de Motores — [03_Gestion_Proyecto]"]
    P9 --> P10
    P11["Paso 11: Notas del Proyecto (Acceso en General/Protocolo con Modal Dedicado, Dictado por Voz, Origen OneNote y Conversión a Tarea) — [03_Gestion_Proyecto, 02_OneNote_Management]"]
    P10 --> P11
    P12["Paso 12: Auditoría de Mejora por Proyecto (Botón 'Auditar Proyecto' → Notas → OneNote) — [03_Gestion_Proyecto, 02_OneNote_Management]"]
    P11 --> P12
    P13["Paso 13: Consistencia Multi-Proyecto de OneNote (3 Fases Obligatorias + Páginas Adicionales como Notas Numeradas) — [02_OneNote_Management, 03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote]"]
    P12 --> P13
    P14["Paso extra: Telegram interactivo (tarea 534)"]
    P13 --> P14
    P15["Paso extra: Revisión e iteración post-vídeo desde Telegram (tarea 535)"]
    P14 --> P15
    END_NODE(["✅ Cierre y Protocolo Centralizado (Docs · OneNote · NotebookLM · Git · Telegram)"])
    P15 --> END_NODE
```

## Desglose de Etapas, Componentes y Skills

| Paso | Descripción | Componentes / Archivos | Skills |
| :--- | :--- | :--- | :--- |
| **Paso 1: Escaneo multi-proyecto y gestión de backlog** | Centraliza proyectos, protocolos estándar (6 pasos), validador de estructura de páginas OneNote (`parse_and_validate_onenote_pages`) y tareas secuenciales con hitos verificables, soportando aislamiento de base de datos (`ROBOT_ORGANIZADOR_DB_PATH`) y archivo de cola (`ROBOT_ORGANIZADOR_QUEUE_FILE`) para ejecución segura de suites de pruebas sin contaminar la instancia en vivo. | `app/services/project_scanner.py, app/database.py` | `03_Gestion_Proyecto` |
| **Paso 2: Cola Global, Watchdog Multi-Motor, Selección Inteligente de Motor por Tarea y control de avance (20/50/80/100%)** | Al crear, ingerir, escanear, desglosar o lanzar cualquier tarea en cualquiera de los 10 proyectos activos (`POST /api/tasks`, `/api/tasks/smart-create`, `/api/tasks/intake`, `/api/tasks/analyze-proposal`, `/api/tasks/decompose`, `/api/projects/rescan`), `app/services/model_selector.py` analiza automáticamente la complejidad de la tarea y propone el motor óptimo (`proposed_model`, `selected_model`, `model_selection_reason`), con seguimiento global (`GET /api/models/tasks-overview`), edición en 1 clic (`PATCH /api/tasks/{id}/model`), registro en caliente sobre `:8002` sin reiniciar FastAPI (`watchdog_service.py`) y ejecución con fallback automático ante 429 en `queue_runner.py`. | `app/services/model_selector.py, app/services/ai_proposal.py, app/services/project_scanner.py, app/services/execution_queue.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/services/final_summary.py, app/services/telegram_service.py, app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/css/style.css, app/static/js/mobile.js, app/static/css/mobile.css` | `03_Gestion_Proyecto` |
| **Paso 3: Sincronización automática y consistencia canónica con OneNote** | Mantiene sincronizadas vía Microsoft Graph API (`1080 px`) las 3 fases obligatorias de cada proyecto (`01. Resumen del Proyecto`, `02. Cambios Introducidos`, `03. Notas y Mejoras Propuestas`) y normaliza/numera cualquier página adicional como Nota (`04. Nota 01 — ...`), con autocuración de páginas faltantes y protección frente a indexación asíncrona. | `app/services/onenote_service.py, app/services/task_protocol.py, 0000_Utilidades/03_OneNote/sync_desarrollo_proyectos.py` | `02_OneNote_Management, 06_Alineacion_GitHub_OneNote` |
| **Paso 4: Revisión de Arquitectura del Proceso y Sincronización NotebookLM** | Regenera `docs/ARQUITECTURA_PROCESO.md` con el esquema visual Mermaid, consolida documentación/procesos/hitos (sin código fuente) y sincroniza el cuaderno de NotebookLM del proyecto al cerrar cada tarea. | `0000_Utilidades/04_NotebookLM/sync_notebooklm_proyectos.py, app/services/task_protocol.py, app/services/milestone_checker.py` | `04_NotebookLM_Antigravity, 03_Gestion_Proyecto` |
| **Paso 5: Alertas Telegram y Hub de Servicios Locales** | Envía resúmenes con capturas a Telegram y monitoriza/arranca los puertos del ecosistema. | `app/services/telegram_service.py, app/services/service_hub.py` | `02_n8n_Antigravity` |
| **Paso 6: Seguimiento de Cambios con Trazabilidad Git, OneNote y Visor Diff** | Muestra el historial de cambios implementados por proyecto priorizando el resultado técnico (`solution_summary`) y qué se debería ver / cómo debería quedar (`expected_behavior`) para confirmación directa del usuario (`POST /api/projects/{id}/changes/{task_id}/confirm`), junto con enlace directo al commit exacto en GitHub, acceso a OneNote y `docs/REGISTRO_HITOS.md`, estadísticas de archivos modificados y visor inline del diff técnico (`GET /api/projects/{id}/changes` y `/changes/{task_id}/diff`). | `app/services/change_tracker.py, app/main.py, app/database.py, app/services/queue_runner.py, app/services/task_protocol.py, app/services/milestone_checker.py, app/static/js/app.js` | `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote` |
| **Paso 7: Versión Móvil PWA (`/mobile`), Creación Unificada en 1 Paso con Dictado, General del Proyecto y Acceso LAN/Tailscale** | Expone el servidor FastAPI en `0.0.0.0:8002` para acceso desde LAN/Tailscale y ofrece la PWA instalable (`/mobile` + `/sw-mobile.js`) con 4 pestañas (`Crear`, `Cola`, `Avance` y `Proyectos` con panel `🧭 General del Proyecto`, `Estado Actual`, `Validación Técnica`, `Notas` e `Histórico`). La pestaña `Crear` integra dictado por voz (`🎙️ Dictar` con cancelación `AbortController` de previsualizaciones en curso), un único botón directo `🚀 Crear Tarea` que estructura siempre con IA en **un solo paso** (sin desgloses multi-etapa) y puesta en ejecución inmediata arrancando automáticamente el runner de la Cola Global (`start_runner` / `POST /api/queue/advance`), tanto al crear como desde los botones `🚀 Poner en Ejecución` / `🚀 Ejecutar` de Pendientes, Proyectos, Validación y Notas. | `arranque_unificado_pc.py, lanzador_escritorio.py, run_uvicorn_hidden.py, app/main.py, app/services/project_overview.py, app/services/project_scanner.py, app/services/ai_proposal.py, app/services/queue_runner.py, app/services/watchdog_service.py, app/templates/mobile.html, app/static/css/mobile.css, app/static/js/mobile.js, app/static/manifest-mobile.json, app/static/sw-mobile.js, tests/test_la_tarea_consiste_en_mejorar_el_boton_po.py` | `03_Gestion_Proyecto, 02_OneNote_Management, 04_NotebookLM_Antigravity, 06_Alineacion_GitHub_OneNote` |
| **Paso 8: Análisis con IA (Propuesta + Pasos + Skills + Protocolo) y Resumen Final Rico** | «Analizar con IA» (`POST /api/tasks/analyze-proposal`, `/api/tasks/smart-create`, `/api/tasks/smart-breakdown`) genera una propuesta técnica editable con estrategia, plan de pasos secuenciales, skills globales de `0000_Utilidades/01_Skills` y protocolo de cierre. Al finalizar la tarea, `final_summary.py` persiste el Resumen Final con enlaces clicables y trazabilidad `20% → 50% → 80% → 100%`. | `app/services/ai_proposal.py, app/services/final_summary.py, app/services/project_scanner.py, app/services/milestone_checker.py, app/services/queue_runner.py, app/services/telegram_service.py, app/main.py` | `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote, 02_OneNote_Management, 04_NotebookLM_Antigravity` |
| **Paso 9: Dossier de Estado Actual Detallado y Vivo por Proyecto** | Añade el acceso «Estado Actual» (`#protocolStatusItem` / `#statusDocModal`) que sirve el dossier ejecutivo vivo (`GET /api/projects/{id}/status-doc`, `POST /api/projects/{id}/status-note`, persistido en `docs/ESTADO_ACTUAL.md`). | `app/services/project_status.py, app/main.py, app/database.py, app/services/milestone_checker.py, app/services/task_protocol.py, app/services/watchdog_service.py, app/templates/index.html, app/static/js/app.js` | `03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote` |
| **Paso 10: Escalera Unificada de Motores (Gratis, DeepSeek, Gemini y Claude), Multi-Runner y Panel Único de Motores** | Integra `external_llm.py` (OpenRouter `:free`, Groq y DeepSeek Directo) para análisis/títulos/resúmenes rápidos y `agy.exe` para ejecución completa con herramientas MCP y protocolo de cierre, concentrando cuotas y saldos en `#modelsModal`. | `app/services/external_llm.py, app/services/external_agent_runner.py, app/services/ai_proposal.py, app/services/final_summary.py, app/services/model_selector.py, app/services/queue_runner.py, app/services/watchdog_service.py` | `03_Gestion_Proyecto` |
| **Paso 11: Notas del Proyecto (Acceso en General/Protocolo con Modal Dedicado, Dictado por Voz, Origen OneNote y Conversión a Tarea)** | Gestiona notas y mejoras propuestas por proyecto en `project_notes` (`GET/POST /api/projects/{id}/notes`, `PUT/DELETE /api/notes/{id}`, `POST /api/projects/{id}/notes/{note_id}/to-task`) con orígenes `text` (`✍️ Texto`), `voice` (`🎙️ Voz`), `audit` (`🔍 Auditoría`) y `onenote` (`📓 OneNote`), accesibles desde `#projectNotesModal` en Web PC y `/mobile` para convertir cualquier mejora propuesta en tarea en 1 clic. | `app/database.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css` | `03_Gestion_Proyecto, 02_OneNote_Management` |
| **Paso 12: Auditoría de Mejora por Proyecto (Botón 'Auditar Proyecto' → Notas → OneNote)** | Añade `POST /api/projects/{project_id}/audit` (`app/services/project_auditor.py`) y el bloque/botón de Auditoría de Mejora en General y dentro de `🧪 Validación Técnica` (Web PC y `/mobile`), generando propuestas de mejora por cada punto del proyecto, guardándolas en `project_notes` (`source='audit'`) y sincronizando `03. Notas y Mejoras Propuestas` en OneNote. | `app/services/project_auditor.py, app/services/onenote_service.py, app/main.py, app/templates/index.html, app/templates/mobile.html, app/static/js/app.js, app/static/js/mobile.js, app/static/css/style.css, tests/test_project_audit.py, tests/test_validation_audit_integration.py` | `03_Gestion_Proyecto, 02_OneNote_Management` |
| **Paso 13: Consistencia Multi-Proyecto de OneNote (3 Fases Obligatorias + Páginas Adicionales como Notas Numeradas)** | Audita y estandariza las secciones de OneNote de todos los proyectos (`GET /api/onenote/consistency`, `POST /api/onenote/consistency/enforce`, `audit_all_projects_onenote_consistency` y `validacion/test_onenote_pages_all_projects.py`) garantizando que cada proyecto tenga una sección 1-a-1 (eliminando duplicados obsoletos como `Proyecto Gestor de Skills`), las 3 páginas base obligatorias (`01. Resumen del Proyecto`, `02. Cambios Introducidos`, `03. Notas y Mejoras Propuestas`) con autocuración ante huecos, y que el resto de páginas en OneNote pasen a llamarse Notas numeradas correlativamente (`04. Nota 01 — ...`, `05. Nota 02 — ...`) e importadas automáticamente en `project_notes` (`source='onenote'`) como mejoras propuestas introducibles en el proyecto. | `app/services/onenote_service.py, app/services/project_scanner.py, app/services/ai_proposal.py, app/services/watchdog_service.py, app/main.py, app/templates/index.html, app/static/js/app.js, app/static/js/mobile.js, validacion/test_onenote_pages_all_projects.py, tests/test_la_tarea_consiste_revisar_la_consistenci.py` | `02_OneNote_Management, 03_Gestion_Proyecto, 06_Alineacion_GitHub_OneNote` |
| **Paso extra: Telegram interactivo (tarea 534)** | - | - | - |
| **Paso extra: Revisión e iteración post-vídeo desde Telegram (tarea 535)** | - | - | - |

## Infografía / Esquema Gráfico (NotebookLM)

![Arquitectura del Proceso](arquitectura_proceso.svg)

<!-- NOTAS_MANUALES_ARQUITECTURA -->
## Notas de Arquitectura y Decisiones

- Este documento se regenera desde `docs/PROCESO_PROYECTO.md` en cada cierre de tarea y se sincroniza con el cuaderno de NotebookLM del proyecto.
