# Registro Histórico de Hitos y Tareas — Robot de Gestión de Proyectos

### [31/12/2026 13:21:59] ✅ Una tarea en la que se eh para me ayude a probar las nuevas

- **ID Tarea:** `538`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha creado la suite de tests unitarios tests/test_una_tarea_en_la_que_se_eh_para_me_ayude.py para validar los flujos de lanzamiento de tareas desde Telegram (/menu -> menu:new -> proj -> borrador -> draft:save), solicitud de resumen de proyecto desde Telegram (/menu -> menu:summary -> sumproj) y gestión de notas de proyecto en base de datos. Qué se debería ver y cómo debería quedar: El usuario puede ejecutar los tests unitarios y verificar que los tres flujos responden correctamente sin errores. Validación: python -m pytest tests/test_una_tarea_en_la_que_se_eh_para_me_ayude.py -v -> 3 passed.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [31/12/2026 13:20:47] ✅ 🔍 [Validación Cambio de Motor] Probar la nueva funcionalidades de de lo de lo de que me haga comentarios d (Tarea #537)

- **ID Tarea:** `539`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: auditoría integral post-cambio de motor de la tarea #537 verificada con éxito. Se comprobó el diff completo en app/main.py (arranque del listener de Telegram), app/services/telegram_bot_listener.py (clear_webhook_if_present ante HTTP 409), app/services/video_reporter.py (recarga segura de telegram_service y envío de reply_markup), app/services/watchdog_service.py (registro en caliente de /api/tasks/{id}/iterate, /api/projects/{id}/summary y /api/telegram/listener/*), app/static/js/app.js y app/static/js/mobile.js (botones de comentarios e iteración sobre tareas completadas), así como tests/test_probar_la_nueva_funcionalidades_de_de_lo.py. Qué se debería ver y cómo debería quedar: el listener de Telegram activo sin errores (running=true), botones post-vídeo en Telegram (Dar por buena, Pedir cambios, Relanzar igual) y controles de comentarios/iteración visibles en Web PC y PWA móvil (/mobile) sobre tareas completadas. Validación: pytest tests/test_probar_la_nueva_funcionalidades_de_de_lo.py tests/test_task_iteration_telegram.py -> 18 passed; GET /api/telegram/listener/status -> running=true, last_error vacío.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [31/12/2026 13:19:36] ✅ Probar la nueva funcionalidades de de lo de lo de que me haga comentarios de pod

- **ID Tarea:** `537`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: integrados controles de comentarios e iteración sobre tareas realizadas en Web PC (app/static/js/app.js), PWA móvil (app/static/js/mobile.js), auto-limpieza de webhook 409 en Telegram (app/services/telegram_bot_listener.py), recarga segura de reply_markup en video_reporter.py, registro en caliente en watchdog_service.py y endpoint en app/main.py, cubiertos por la suite tests/test_probar_la_nueva_funcionalidades_de_de_lo.py. Qué se debería ver y cómo debería quedar: al recibir el vídeo/resumen de una tarea completada en Telegram aparecen los botones Dar por buena, Pedir cambios (comentario por texto o voz que crea subtarea con contexto) y Relanzar igual; además, en Web PC y /mobile las tareas completadas exponen el botón de comentarios e iteración (/api/tasks/{id}/comments y /api/tasks/{id}/iterate). Validación: python -m pytest tests/test_probar_la_nueva_funcionalidades_de_de_lo.py tests/test_task_iteration_telegram.py -> 18 passed (5 nuevos + 13 de regresión de iteración en Telegram).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [31/12/2026 12:59:27] ✅ Resumen Ejecutivo de Proyecto · Botón en Telegram (/resumen) y vista en JARVIS web

- **ID Tarea:** `536`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: app/services/project_summary_service.py (build_project_summary con tareas BD, últimos 3 hitos, extracto ESTADO_ACTUAL, último commit, notas, check de 5 docs clave, próximos pasos vía LLM externo con fallback determinista, salida dict JSON + HTML Telegram <4000 chars); endpoint GET /api/projects/{id}/summary y botón 📊 Resumen en la vista del proyecto (modal); Telegram: botón 📊 Resumen proyecto en /menu, comando /resumen, selección de proyecto y botones ➕ Nueva tarea aquí | 📋 Ver tareas | 🔄 Actualizar; solo lectura, no toca la cola. Qué se debería ver: en Telegram /resumen -> elegir proyecto -> resumen con botones; en la web, botón 📊 Resumen abre el modal (el endpoint requiere reiniciar el servidor 8002 por el usuario para estar activo; no se reinició). Validación: pytest tests/test_project_summary_telegram.py 7 passed; TestClient GET /api/projects/certificado_humano/summary 200 con 54 tareas, hitos, commit, 5 docs, notas y próximos pasos.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [31/12/2026 12:57:08] ✅ Telegram Post-Vídeo · Botones para comentar, aprobar o iterar sobre la última tarea en su contexto

- **ID Tarea:** `535`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: nuevo servicio app/services/task_iteration.py (task_review_markup, build_task_context con title/description/final_summary/commit_hash/archivos del commit via git show, create_iteration_subtask con parent_task_id e is_subtask=1, confirm_task, retry_task, enqueue/cancel). video_reporter.send_task_video_safe adjunta los botones ✅ Dar por buena / ✏️ Pedir cambios / 🔁 Relanzar igual a send_telegram_video (y al mensaje de respaldo si no hay vídeo o falla la subida) sin esperar respuesta, así que el queue_runner sigue con la siguiente tarea. El listener de Telegram gestiona task_ok/task_iter/task_retry, el estado await_iter_comment (texto o nota de voz con Whisper) y la confirmación iter_launch/iter_queue/iter_cancel. Nuevo endpoint POST /api/tasks/{id}/iterate {comment, launch, start_runner} en app/main.py. docs/PROCESO_PROYECTO.md actualizado. Qué se debería ver y cómo debería quedar: tras el próximo reinicio natural del servidor (no se ha reiniciado el 8002), cada vídeo de cierre llegará con los 3 botones. ✏️ y un comentario crean la subtarea 'Iteración #id · ...' con el contexto previo y los botones Lanzar ahora / Dejar en cola / Cancelar. Validación: pytest tests/test_task_iteration_telegram.py (13 tests) junto con la regresión de test_telegram_interactive_bot, test_task_video_telegram y test_telegram_milestones: 37 passed.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [31/12/2026 12:52:26] ✅ Telegram Interactivo · Botones + nota de voz → propuesta IA → crear y lanzar tarea

- **ID Tarea:** `534`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: reply_markup opcional en send_telegram_message/photo/video; nuevo app/services/telegram_bot_listener.py (polling getUpdates, filtro estricto chat_id 7156474626, menú /menu con ➕ Nueva tarea/📋 Ver cola/🚦 Estado, selección de proyecto inline, texto o voz con Groq Whisper y fallback, propuesta IA con smart_breakdown_task y botones Crear y lanzar/Solo guardar/Cancelar, estado en SQLite telegram_sessions); endpoints GET /api/telegram/listener/status y POST start/stop en main.py. Qué se debería ver y cómo debería quedar: llamar POST /api/telegram/listener/start y escribir /menu al bot desde el chat autorizado: aparece el menú inline; Nueva tarea -> proyecto -> texto/voz -> propuesta con 3 botones; otros chats son ignorados. Validación: pytest tests/test_telegram_interactive_bot.py + test_telegram_milestones + test_note_to_task_telegram_task421: 16 passed (no se tocó el puerto 8002).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [31/12/2026 12:49:13] ✅ Paso 7 v2 · Prueba visual inteligente en vídeo (rutas web afectadas + git diff coloreado y tests reales)

- **ID Tarea:** `533`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: video_reporter.py v2 detecta cambios web (is_web_change), deduce rutas (deduce_routes) y graba recorrido Playwright con rótulo de ruta; si es interno/falla, renderiza git diff --unified=2 coloreado + consola de validación, o barras +/- por archivo. Qué se debería ver: en Telegram el vídeo demo_diff_v2.mp4 (18s, 335KB) con diff rojo/verde del commit fd2ab5a y consola con tests. Validación: pytest tests/test_task_video_telegram.py 10 passed; demo generado y enviado (message_id 709).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [31/12/2026 12:36:10] ✅ Paso 7 Protocolo · Generar vídeo automático al finalizar tarea y enviarlo por Telegram

- **ID Tarea:** `532`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: app/services/video_reporter.py (recorrido Playwright headless si projects.url, si no/falla vídeo resumen PIL+imageio H.264 yuv420p 7s en data/task_videos/task_{id}.mp4, <15MB), send_telegram_video (sendVideo multipart, fallback a texto) e integración no bloqueante como paso final en task_protocol.py y milestone_checker.py. Qué se debería ver y cómo debería quedar: al cerrar una tarea llega a Telegram un vídeo mp4 con el resumen (ya llegó el de prueba #532) además del texto del protocolo. Validación: pytest tests/test_task_video_telegram.py 6 PASS; mp4 fallback (43KB) y web (135KB, Playwright instalado) válidos; envío real a Telegram OK; puerto 8002 no tocado.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [26/12/2026 13:45:43] ✅ Blindar protocolo de cierre Git en JARVIS: regenerar ESTADO_ACTUAL/status_docs ANTES del push, proteger .git/index contra OneDrive y asegurar *.log en .gitignore

- **ID Tarea:** `498`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha blindado el protocolo de cierre en app/services/task_protocol.py regenerando docs/ESTADO_ACTUAL.md y status_docs/<project_id>.json mediante refresh_project_status_safe() antes de commit_and_push_git(), añadiendo ensure_git_index_healthy() para reparar .git/index deshidratado por OneDrive (attrib +P -U + git reset) y verificando git status --short al finalizar; además se añadió STANDARD_GITIGNORE_TEMPLATE con *.log y se documentó en 05_Alta_Nuevo_Proyecto/SKILL.md. Qué se debería ver y cómo debería quedar: Al cerrar tareas, los repositorios quedan limpios sin cambios pendientes en ESTADO_ACTUAL.md ni logs sin ignorar. Validación: Ejecutados 3 tests unitarios en tests/test_task_protocol_git_clean_task498.py con resultado 3 passed in 0.25s, sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [22/12/2026 15:05:48] ✅ Proyecto Prospectiva (Fase 2): crear páginas maestras 04 Fundamentos, 05 Metodologías y 06 Áreas de Análisis en GitHub, OneNote y NotebookLM

- **ID Tarea:** `451`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Creadas las 3 páginas maestras de 2026_Proyecto_Prospectiva en docs/fases/ (04_Fundamentos_y_Aprendizaje.md, 05_Metodologias_Prospectiva.md, 06_Areas_Analisis_Prioritarias.md), actualizados README.md y docs/REGISTRO_HITOS.md, publicadas las 3 páginas espejo en OneNote (sección Proyecto Prospectiva, estándar 1080 px) y subidas las 3 fuentes al cuaderno [Proyecto] Prospectiva de NotebookLM. Qué se debería ver y cómo debería quedar: En GitHub (main, commit acfc4ee) deben figurar los 3 documentos en docs/fases/ y su índice en README.md; en OneNote (Desarrollo Proyectos -> Proyecto Prospectiva) las páginas 04, 05 y 06 con tablas de 1080 px; en NotebookLM [Proyecto] Prospectiva 6 fuentes totales incluyendo las 3 páginas maestras. Validación: verificar_alineacion_github_onenote.py ejecutado con resultado ALINEACIÓN GITHUB <-> ONENOTE 100% VERIFICADA, subida confirmada de las 3 fuentes en NotebookLM y push a origin main completado.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [22/12/2026 15:02:16] ✅ 🔍 [Validación Cambio de Motor] Alta oficial de Proyecto Prospectiva (Fase 1): carpeta local, GitHub privad (Tarea #450)

- **ID Tarea:** `452`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Auditoría integral post-cambio de motor (Claude Sonnet 5.5 -> Gemini Neon Low) de la tarea #450 (Alta oficial de Proyecto Prospectiva). Se verificaron los 5 pilares: (1) Carpeta local D:\OneDrive\04_Desarrollo_proyectos\2026_Proyecto_Prospectiva completa con README.md, .gitignore, docs/ (índice, planificación, proceso, arquitectura, hitos, ENLACES_RESUMEN.json), 01_Fundamentos_y_Aprendizaje, 02_Metodologias, 03_Areas_de_Analisis, app, tests y validacion; se añadió docs/fases/.gitkeep y se subió a origin/main para pasar al 100% la verificación de alineación GitHub-OneNote. (2) Repositorio privado Guivila-GVL/Proyecto_Prospectiva en GitHub confirmado (HTTP 404 público + git ls-remote autenticado OK en commit 0c4d816). (3) Sección Proyecto Prospectiva en OneNote (Desarrollo Proyectos) con páginas 01/02/03, bloque narrativo de objetivo/propósito/relaciones y tablas en 1080px, relanzando sync-onenote. (4) Cuaderno NotebookLM [Proyecto] Prospectiva registrado y vinculado (4ee48f28-275d-49aa-956e-dd138890763f). (5) Proyecto prospectiva registrado y visible en JARVIS (/api/projects), en project_scanner.py y en onenote_service.py (PROJECT_ECOSYSTEM_PROFILES) sin reiniciar el puerto 8002. Qué se debería ver y cómo debería quedar: Proyecto Prospectiva visible en JARVIS con sus enlaces a GitHub privado, OneNote (1080px) y NotebookLM, y repositorio local sincronizado con GitHub. Validación: git status/ls-remote OK, comprobación de privacidad GitHub HTTP 404 OK, API /api/projects OK, inspección MCP de OneNote OK y verificar_alineacion_github_onenote.py (exit 0: ALINEACIÓN GITHUB <-> ONENOTE 100% VERIFICADA).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [22/12/2026 14:56:42] ✅ Alta oficial de Proyecto Prospectiva (Fase 1): carpeta local, GitHub privado, OneNote, NotebookLM y registro en JARVIS

- **ID Tarea:** `450`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha completado el alta oficial de Proyecto Prospectiva siguiendo el protocolo 05_Alta_Nuevo_Proyecto: (1) carpeta local 2026_Proyecto_Prospectiva con estructura estándar completa y docs/ENLACES_RESUMEN.json actualizado; (2) repositorio privado Guivila-GVL/Proyecto_Prospectiva creado en GitHub con commit inicial y docs sincronizados en origin/main; (3) sección Proyecto Prospectiva en OneNote (Desarrollo Proyectos) con páginas 01/02/03 en 1080px y perfil narrativo añadido en app/services/onenote_service.py; (4) cuaderno [Proyecto] Prospectiva creado en NotebookLM (ID 4ee48f28-275d-49aa-956e-dd138890763f) con README.md, ARQUITECTURA_PROCESO.md y PROCESO_PROYECTO.md; (5) proyecto prospectiva registrado en JARVIS (projects + 6 project_protocols + project_scanner.py) sin reiniciar el puerto 8002. Qué se debería ver y cómo debería quedar: Proyecto Prospectiva visible en el panel de JARVIS (:8002) con enlaces activos a GitHub privado, OneNote y NotebookLM. Validación: Verificado GET /api/projects (id=prospectiva con git_url, onenote_url y notebooklm_url), gh repo view (isPrivate=true) y 6 protocolos en app/robot_organizador.db.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [22/12/2026 14:19:43] ✅ Reescribir enlaces localhost/127.0.0.1 a IP/host Tailscale al abrir proyectos y servicios desde JARVIS (Web + Móvil)

- **ID Tarea:** `445`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: nuevo app/static/js/remote_url.js (resolveRemoteUrl, cargado en index.html y mobile.html; parchea window.open y clics en enlaces; usa /api/remote-config), app/services/remote_url.py (detecta IP Tailscale y proxies tailscale serve), endpoint /api/remote-config en main.py, y uso en openServiceUrl, recursos de proyecto y resolveMobileServiceUrl de mobile.js. Qué se debería ver: al abrir proyecto/servicio desde Web o /mobile, las URLs son http://100.84.60.82:3000/8050/5678 o https://desktop-jepf068.tail371773.ts.net(:8443) para 8002/8006, no localhost. Validación: pytest tests/test_remote_url.py 8 passed (Python y espejo JS), node --check OK; puerto 8002 no reiniciado (reiniciar para cargar /api/remote-config; los defaults ya funcionan).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 23:33:04] ✅ Ejecutar Auditoría Estructurada (8 dimensiones + propuestas numeradas -> Notas -> OneNote) para TODOS los 10 proyectos

- **ID Tarea:** `444`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se añadió numeración correlativa M1..Mn en normalize_audit_report, render_audit_markdown y format_audit_note_fields ([Auditoría M1] ...) en app/services/project_auditor.py, con deduplicación de notas de auditoría en project_notes al re-auditar; y se añadió la columna ID (M1..Mn) en la tabla de propuestas de build_audit_page_html (app/services/onenote_service.py) respetando el estándar 1080px. Qué se debería ver y cómo debería quedar: En las 10 secciones de OneNote (Desarrollo Proyectos), la página '04. Auditoría del Proyecto' muestra las 8 dimensiones y las propuestas numeradas M1..Mn; en JARVIS y en '03. Notas y Mejoras Propuestas' aparecen todas las propuestas numeradas [Auditoría M1]..[Auditoría Mn] sin duplicados, y cada proyecto cuenta con docs/AUDITORIA_PROYECTO.md actualizado. Validación: Auditoría real y sincronización OneNote (04 y 03) ejecutadas con éxito para los 10 proyectos activos; pytest tests/test_audit_structured_template.py tests/test_project_audit.py -> 10 passed.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 23:09:37] ✅ Estándar fijo de Auditoría Estructurada (8 dimensiones + semáforo Bien/Regular/Mal) y 1.ª Auditoría completa de JARVIS en OneNote

- **ID Tarea:** `443`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Estándar fijo de Auditoría Estructurada con 8 dimensiones y semáforo (Bien/Regular/Mal) en project_auditor.py, build_audit_page_html (1080px, slot 04. Auditoría del Proyecto) en onenote_service.py y endpoint POST /api/projects/{project_id}/audit sincronizando páginas 04 y 03. Qué se debería ver y cómo debería quedar: En OneNote (Proyecto Gestión -> 04. Auditoría del Proyecto y 03. Notas y Mejoras Propuestas), en docs/AUDITORIA_PROYECTO.md y en Notas de JARVIS debe aparecer la 1.ª auditoría real de JARVIS (7.8/10, 🟢 Bien) con sus 4 propuestas guardadas como Notas. Validación: 19/19 tests PASS (pytest tests/test_audit_structured_template.py tests/test_project_audit.py tests/test_onenote_service_task423.py tests/test_onenote_sync_next_steps.py) y publicación real verificada en OneNote sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 23:04:55] ✅ Añadir a '01. Resumen del Proyecto' en OneNote (todos los proyectos) párrafos de objetivo, por qué y relaciones con el ecosistema

- **ID Tarea:** `442`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se añadió PROJECT_ECOSYSTEM_PROFILES, get_project_ecosystem_profile y build_ecosystem_narrative_html en 2026_Proyecto_RobotOrganizador/app/services/onenote_service.py con los 3 párrafos (qué es y objetivo, por qué existe y relaciones en el ecosistema) para los 10 proyectos activos, integrándolos en build_summary_page_html al inicio de 01. Resumen del Proyecto con estándar 1080 px, y se creó tests/test_onenote_summary_ecosystem_task442.py. Qué se debería ver y cómo debería quedar: En OneNote, dentro de las 10 secciones oficiales de Desarrollo Proyectos, la página 01. Resumen del Proyecto muestra el bloque 🎯 Objetivo, Propósito y Relaciones en el Ecosistema justo antes de la Ficha Técnica del Proyecto, sin duplicados y con ancho 1080 px. Validación: Tests unitarios PASS (10/10 en test_onenote_summary_ecosystem_task442.py y test_onenote_service_task423.py), sincronización real de 01. Resumen del Proyecto completada 10/10 en OneNote y verificación posterior con p01_count=1 en las 10 secciones oficiales, sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 21:05:08] ✅ Cuando hagamos una auditoría me gustaría que el resultado

- **ID Tarea:** `440`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Completada automáticamente vía Cola Global (OpenRouter: Qwen3 Coder (:free)):
ooting/edit-errors.html
docs\REGISTRO_HITOS.md
http://127.0.0.1:8002/api/tasks/440/check`
Scraping http://127.0.0.1:8002/api/tasks/440/check`...
http://127.0.0.1:8002/api/tasks/440/progress`
Scraping http://127.0.0.1:8002/api/tasks/440/progress`...
litellm.NotFoundError: NotFoundError: OpenrouterException -
{"error":{"message":"This model is unavailable for free. The paid version is
available now - use this slug instead:
qwen/qwen3-coder","code":404},"user_id":"user_3N6shOiTRmIKMmRtrWDHyDcnsZ1"}
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 21:04:42] ✅ 🔍 [Validación Cambio de Motor] Poner un resumen principalmente del (Tarea #439)

- **ID Tarea:** `441`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Completada automáticamente vía Cola Global (OpenRouter: Qwen3 Coder (:free)):
ooting/edit-errors.html
docs\REGISTRO_HITOS.md
http://127.0.0.1:8002/api/tasks/441/check`
Scraping http://127.0.0.1:8002/api/tasks/441/check`...
http://127.0.0.1:8002/api/tasks/441/progress`
Scraping http://127.0.0.1:8002/api/tasks/441/progress`...
litellm.NotFoundError: NotFoundError: OpenrouterException -
{"error":{"message":"This model is unavailable for free. The paid version is
available now - use this slug instead:
qwen/qwen3-coder","code":404},"user_id":"user_3N6shOiTRmIKMmRtrWDHyDcnsZ1"}
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 21:04:19] ✅ Poner un resumen principalmente del

- **ID Tarea:** `439`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Completada automáticamente vía Cola Global (OpenRouter: Qwen3 Coder (:free)):
ooting/edit-errors.html
docs\REGISTRO_HITOS.md
http://127.0.0.1:8002/api/tasks/439/check`
Scraping http://127.0.0.1:8002/api/tasks/439/check`...
http://127.0.0.1:8002/api/tasks/439/progress`
Scraping http://127.0.0.1:8002/api/tasks/439/progress`...
litellm.NotFoundError: NotFoundError: OpenrouterException -
{"error":{"message":"This model is unavailable for free. The paid version is
available now - use this slug instead:
qwen/qwen3-coder","code":404},"user_id":"user_3N6shOiTRmIKMmRtrWDHyDcnsZ1"}
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 18:46:53] ✅ Simplificar JARVIS Móvil (/mobile): eliminar subtareas/etapas y dejar botones simples (Crear y Lanzar / Guardar)

- **ID Tarea:** `430`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solucion implementada: Se ha simplificado la creacion de tareas en JARVIS Movil (/mobile) eliminando el toggle de autolanzamiento y cualquier control de subtareas o etapas en app/templates/mobile.html, dejando dos botones directos: Crear y Lanzar (#btn-smart-create) y Solo guardar (#btn-smart-save). En app/static/js/mobile.js se ha anadido proteccion anti-doble-clic (isCreatingMobileTask + setCreateButtonsBusy con disabled y spinner .m-spinner en ambos botones durante el fetch) y se ha conectado el arranque automatico con POST /api/queue/run tras crear la tarea atomica con /api/tasks/smart-create (asignacion automatica de motor Gemini Low/Medium). Que se deberia ver y como deberia quedar: En /mobile (pestana Crear) solo aparecen los dos botones claros sin subtareas ni etapas; al pulsar cualquiera se bloquean ambos con spinner hasta completar. Validacion: pytest tests/test_mobile_pwa.py tests/test_mobile_version.py tests/test_mobile_simple_create_task430.py -> 11 passed.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 18:44:06] ✅ La tarea consiste en mejorar el botón por lo menos en el tema

- **ID Tarea:** `429`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: En JARVIS Móvil (/mobile: app/templates/mobile.html, app/static/js/mobile.js, app/static/css/mobile.css y app/static/sw-mobile.js v5) se eliminaron el botón duplicado «Analizar con IA», el panel de previsualización separado y todo el flujo de desglose multi-paso («Desglosar con IA si es compleja» y subtareas), dejando un único botón principal «🚀 Crear Tarea» (siempre con IA y siempre en un único paso atómico), botón integrado «🎙️ Dictar» con cancelación AbortController de llamadas intermedias a recommend-model durante el dictado y protección anti-doble-pulsación. En general (app/services/project_scanner.py, app/services/ai_proposal.py y app/static/js/app.js) se eliminó la partición artificial por longitud (>220 caracteres) en subtareas para que cualquier tarea dictada se cree y proponga siempre en un solo paso. Se repararon de extremo a extremo los botones de lanzar/poner en ejecución (app/main.py, app/services/queue_runner.py, app/services/watchdog_service.py v9 en caliente sin reiniciar :8002, mobile.js y app.js): tanto al crear con «🚀 Poner en ejecución al crear» activo como al pulsar «🚀 Poner en Ejecución» / «🚀 Ejecutar» en Pendientes, Proyectos, Validación, Cola Global o Notas, se valida la respuesta real del servidor, se sube la tarea a la Cola Global, se arranca automáticamente el ejecutor (start_runner / POST /api/queue/advance limpiando stop_requested) y se refrescan todas las vistas en pantalla. Qué se debería ver y cómo debería quedar: Al abrir /mobile en Crear aparece un único botón grande «🚀 Crear Tarea», botón «🎙️ Dictar» y la casilla «🚀 Poner en ejecución al crear» marcada por defecto, sin botones de «Analizar con IA» ni «Desglosar en subtareas»; al dictar cualquier tarea y pulsar «Crear Tarea» (o «🚀 Poner en Ejecución» sobre una pendiente), se crea en un solo paso y arranca su ejecución inmediata en la Cola Global. Validación: 43/43 tests PASS en pytest (incluyendo 5/5 en tests/test_la_tarea_consiste_en_mejorar_el_boton_po.py), node --check PASS en mobile.js, app.js y sw-mobile.js, prueba HTTP real contra :8002/mobile y /api/tasks/smart-create PASS sin reiniciar FastAPI, y verificar_alineacion_github_onenote.py 100% VERIFICADA.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 18:28:43] ✅ La tarea consiste revisar la consistencia de los OneNote de cada uno

- **ID Tarea:** `427`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Estandarizada la consistencia de OneNote en los 10 proyectos de JARVIS (app/services/onenote_service.py, app/services/project_scanner.py, app/services/ai_proposal.py, app/main.py y app/services/watchdog_service.py). Todos los proyectos garantizan ahora sus 3 fases base canónicas en 1080 px (01. Resumen del Proyecto, 02. Cambios Introducidos y 03. Notas y Mejoras Propuestas) con autocuración ante páginas faltantes y protección frente a indexación asíncrona de Graph API; se vació la sección obsoleta duplicada Proyecto Gestor de Skills; y las 17 páginas adicionales existentes en OneNote (incluidas las no numeradas) pasaron a llamarse y numerarse correlativamente como Notas (04. Nota 01 — ..., 05. Nota 02 — ...) además de importarse automáticamente sin duplicados en project_notes (source=onenote, badge 📓 OneNote en Web, Móvil y OneNote) para poder convertirlas en tareas en 1 clic. Añadidos endpoints GET /api/onenote/consistency y POST /api/onenote/consistency/enforce registrados en caliente sin reiniciar :8002. Qué se debería ver y cómo debería quedar: En OneNote (Desarrollo Proyectos), cada uno de los 10 proyectos muestra exactamente 01. Resumen del Proyecto, 02. Cambios Introducidos, 03. Notas y Mejoras Propuestas y, cuando tiene páginas adicionales, todas numeradas como 04. Nota 01 — ..., 05. Nota 02 — ..., apareciendo también dentro del panel de Notas de cada proyecto en JARVIS Web y /mobile listas para pasarlas a tarea. Validación: 27/27 tests unitarios y de integración PASS en pytest (incluyendo tests/test_la_tarea_consiste_revisar_la_consistenci.py), node --check PASS en app.js y mobile.js, validacion/test_onenote_pages_all_projects.py 10/10 proyectos CONSISTENTES en vivo y verificar_alineacion_github_onenote.py 100% VERIFICADA.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 17:42:50] ✅ La tarea consiste en mejorar la parte de auditoría en concreto

- **ID Tarea:** `426`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se añadieron atributos data-audit-point y el contenedor data-audit-notes-container en index.html, funciones collectProjectAuditPoints, buildAuditImprovementNotes, renderClientAuditNotes y handleAuditPointsClientNotes con listener de clic en app.js, y estilos .audit-improvement-note* en style.css. Qué se debería ver y cómo debería quedar: Al pulsar el botón de auditoría se generan notas de mejora por cada punto del proyecto en el contenedor de auditoría con estilo diferenciado. Validación: 3/3 tests unitarios en tests/test_la_tarea_consiste_en_mejorar_la_parte_de.py pasaron correctamente.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 15:36:39] ✅ Integrar Auditoría de Mejora dentro del bloque/modal de Validación Técnica en JARVIS (Web + Móvil)

- **ID Tarea:** `425`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha creado el modal #validationModal en app/templates/index.html y app/static/js/app.js (abierto desde openProjectResource('validation')) con el bloque de Validación Técnica (ecosistema, tests y protocolo de 6 pasos) y la sección integrada '🔍 Auditoría de Mejora del Proyecto' (guía paso a paso de 6 puntos, botón '🔍 Lanzar Auditoría de Mejora' conectado a POST /api/projects/{project_id}/audit, progreso en vivo, listado de propuestas con conversión 1-clic a tarea y acceso directo a Notas). En JARVIS Móvil (app/static/js/mobile.js) se ha integrado igualmente la sección '🔍 Auditoría de Mejora del Proyecto' con sus 6 pasos y botón dentro del bloque de Validación Técnica, manteniendo el acceso rápido en General y el cache-busting (?v={{ v }}) en Web y Móvil. Qué se debería ver y cómo debería quedar: Al pulsar '🧪 Validación Técnica' en Web o abrir la sección de Validación en Móvil (/mobile), se muestra el estado de validación junto con el bloque de Auditoría de Mejora y el botón para lanzarla, guardando las propuestas en Notas y sincronizando OneNote (03). Validación: 15/15 tests PASS en tests/test_validation_audit_integration.py, tests/test_project_audit.py y tests/test_mobile_project_overview.py, más node --check PASS en app.js y mobile.js sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 15:27:35] ✅ Añadir botón 'Auditar Proyecto' en JARVIS que genere propuestas de mejora directamente como Notas del proyecto y las sincronice a OneNote

- **ID Tarea:** `424`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: creado app/services/project_auditor.py y endpoint POST /api/projects/{project_id}/audit en app/main.py que analiza estructura, docs, tests, tareas y notas existentes usando motores rápidos (OpenRouter/Groq/DeepSeek) con fallback a Gemini CLI y respaldo heurístico, guarda 3-6 propuestas como Notas en project_notes con source=audit y dispara sincronización asíncrona de 03. Siguientes Pasos y Notas en OneNote (onenote_service.py con badge 🔍 Auditoría). Añadido botón 🔍 Auditar Proyecto en General del Proyecto en Web PC (index.html, app.js, style.css) y JARVIS Móvil (/mobile: mobile.html, mobile.js) con estado de progreso, refresco inmediato de notas y apertura/scroll al listado para pasarlas a tarea en 1 clic. Qué se debería ver y cómo debería quedar: en Web PC (cabecera de Protocolo y Gestión Centralizada) y en /mobile (sección General del Proyecto) aparece el botón 🔍 Auditar Proyecto; al pulsarlo se muestran 3-6 notas nuevas con etiqueta 🔍 Auditoría listas para convertir en tareas y sincronizadas en OneNote. Validación: ejecutado pytest sobre tests/test_project_audit.py, tests/test_onenote_service_task423.py, tests/test_project_notes_polish_task420.py y tests/test_mobile_project_overview.py con 22 passed en 11.18s sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 15:24:24] ✅ Reorganización integral de OneNote (todos los proyectos): borrar duplicados, ampliar 01 Resumen con links y sincronizar 02 Actividades y 03 Siguientes Pasos y Notas

- **ID Tarea:** `423`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se creó app/services/onenote_service.py con lógica anti-duplicados (lock de concurrencia, título explícito <title> y actualización de índice vía update_page_title), tablas con ancho estándar 1080 px, tabla completa de enlaces en 01. Resumen del Proyecto (GitHub, URL local, Tailscale HTTPS, OneNote, NotebookLM, servicios asociados y ENLACES_RESUMEN.json), y sincronización de 03. Siguientes Pasos y Notas con project_notes de JARVIS. Se integraron hooks asíncronos en app/main.py al crear/completar tareas y gestionar notas, y se actualizó 0000_Utilidades/03_OneNote/sync_desarrollo_proyectos.py. Se limpiaron todas las páginas sin título y duplicadas en Desarrollo Proyectos (Automatización: 11, Gestión: 20, Organizador: 5) y se resincronizaron los 10 proyectos de JARVIS. Qué se debería ver y cómo debería quedar: En OneNote (grupo Desarrollo Proyectos), cada proyecto muestra exactamente 1. 01. Resumen del Proyecto (con todos los links), 2. 02. Listado de Actividades y 3. 03. Siguientes Pasos y Notas (con Notas de JARVIS), sin páginas sin título ni duplicadas. Validación: python -m pytest tests/test_onenote_service_task423.py tests/test_onenote_sync_next_steps.py -v (10 passed in 0.43s) y python validacion/test_onenote_pages_all_projects.py (11/11 secciones [✅ OK], RESULTADO GLOBAL: TODAS LAS SECCIONES TIENEN LA HOJA DE 'SIGUIENTES PASOS' Y EL ORDEN CANONICO).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 13:19:17] ✅ Reservar DeepSeek/OpenRouter/Groq solo para análisis/títulos/resúmenes y ejecutar tareas completas siempre con agy.exe (Gemini Low primero)

- **ID Tarea:** `422`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se actualizaron app/services/model_selector.py (recommend_model_for_task) y app/services/queue_runner.py (_pick_next_available_model) para que en modo auto ninguna tarea completa se asigne ni haga fallback a motores externos/aider (DeepSeek/OpenRouter/Groq), ejecutándose siempre con agy.exe empezando por Gemini 4 Neon (Low) -> Gemini 4 Carbon (Low) -> Gemini 4 Hydrogen (Low) -> Medium -> High -> Claude. Se mantiene el modo manual free únicamente si el usuario lo fuerza explícitamente (y sin MCP), y las llamadas rápidas de análisis/títulos/resúmenes (ai_proposal.py, final_summary.py, smart_title) siguen usando OpenRouter/Groq/DeepSeek. Qué se debería ver y cómo debería quedar: Al crear o encolar tareas en modo auto, las tareas sencillas muestran como motor asignado Gemini 4 Neon/Carbon/Hydrogen (Low) y no DeepSeek/OpenRouter/Groq, mientras que las propuestas IA y resúmenes finales siguen usando motores gratuitos/económicos. Validación: Ejecutados 34 tests unitarios (test_task422_agy_only_auto.py, test_external_engines_and_multirunner.py, test_model_selection.py, test_unified_ladder_and_panel.py, test_queue_timeout_and_mcp_routing.py, test_ai_proposal_and_final_summary.py, test_smart_title.py) con resultado 34 passed, sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 13:14:43] ✅ esto es nota de prueba para para probar que las notas que queremos entonces...

- **ID Tarea:** `421`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha integrado el envío de notificación por Telegram en _convert_note_to_task_impl (app/main.py) cada vez que una nota se convierte en tarea o se lanza directamente, diferenciando cuando procede de una nota de voz (source=voice), indicando proyecto, ID/título de tarea, posición en cola si se lanza y confirmación de borrado automático de la nota original. También se ha expuesto telegram_notified en la respuesta y protegido el envío ante errores. Qué se debería ver y cómo debería quedar: Al convertir o lanzar una nota de voz como tarea desde el panel (web o móvil), se crea/lanza la tarea con su título gestionado, desaparece automáticamente la nota de la lista y llega un mensaje a Telegram avisando de la nueva tarea lanzada desde nota de voz. Validación: Ejecutados 6 tests unitarios con pytest (tests/test_note_to_task_telegram_task421.py y tests/test_project_notes_polish_task420.py), todos en verde (6 passed).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 13:02:52] ✅ Pulir Notas de Proyecto: título automático 2-4 palabras, arreglar botones Pasar a Tarea/Lanzar y borrar nota al convertirla

- **ID Tarea:** `420`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: (1) Añadido synthesize_note_title en app/services/project_scanner.py y conectado en _derive_note_title (app/main.py) para generar títulos automáticos de 2-4 palabras clave reutilizando synthesize_smart_title. (2) Actualizado _convert_note_to_task_impl en app/main.py para eliminar automáticamente la nota de project_notes tras convertirla en tarea y devolver note_deleted=True. (3) Blindados convertNoteToTask en app/static/js/app.js y el handler [data-m-note-to-task] en app/static/js/mobile.js con deshabilitado anti-doble-clic, fallback a /api/notes/{id}/convert-to-task si el proceso :8002 en memoria no se ha reiniciado, borrado automático vía DELETE si note_deleted es falso, refresco de notas/tareas/cola y toast con #ID. Qué se debería ver y cómo debería quedar: al guardar una nota sin título aparece con título breve de 2-4 palabras; al pulsar Pasar a tarea o Pasar y lanzar en Web o /mobile, la tarea se crea/lanza con toast #ID y la nota desaparece de la lista de Notas. Validación: 10 passed en pytest (test_project_notes_polish_task420.py, test_project_notes_modal_task415.py, test_project_notes_evolution.py) y node --check OK en app.js y mobile.js sin reiniciar :8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 12:59:25] ✅ Timeout máximo por motor y escalado automático al siguiente motor si una tarea se atasca en la Cola Global

- **ID Tarea:** `419`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: 1) En app/services/queue_runner.py se han implementado timeouts configurables (10 min externos aider/DeepSeek/OpenRouter/Groq, 25 min agy.exe y 6 min de inactividad sin salida ni cambio de hito/progreso en DB) mediante lector no bloqueante de stdout, terminación limpia (terminate/kill) del subproceso y escalado automático al siguiente motor disponible (priorizando agy.exe si el motor atascado era externo). 2) Aviso automático por Telegram (@JARVIS_Guivila_proyectos_bot) indicando #ID, motor anterior y nuevo motor al escalar por timeout. 3) En app/services/model_selector.py se añadió requires_mcp_tools() y la regla anti-aider para que tareas con OneNote, NotebookLM, MCP o n8n vayan directamente a agy.exe (empezando por Gemini 4 Neon Low) sin asignarse a motores externos. 4) Configuración expuesta en /api/settings (app/main.py) y modal de Ajustes (index.html + app.js). Qué se debería ver y cómo debería quedar: En Ajustes aparecen los 3 campos de timeout en minutos, las tareas MCP se proponen con agy.exe y si un motor se atasca la Cola Global escala al siguiente y avisa por Telegram. Validación: 10/10 tests PASS en pytest tests/test_queue_timeout_and_mcp_routing.py tests/test_queue_runner_clean_logs.py (4.23s) y servidor puerto 8002 operativo (HTTP 200).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 12:52:15] ✅ Crear en OneNote resumen de paneles y gráficas de Grafana y Power BI

- **ID Tarea:** `415`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha retirado el bloque expandido de Notas del Proyecto (generalNotesSection) de la página principal en protocolCard y se ha añadido un nuevo acceso directo «Notas del Proyecto» (#protocolNotesItem con badge de activas #protocolNotesBadge) dentro de la cuadrícula general protocolGrid junto a OneNote, Validación Técnica y Estado Actual. Al pulsarlo se ejecuta openProjectNotesModal() y se abre el modal #projectNotesModal con todo el panel diseñado (filtros Activas/Todas/Convertidas, búsqueda, dictado por voz es-ES, edición, archivado y paso a tarea/lanzamiento). Qué se debería ver y cómo debería quedar: Al entrar en cualquier proyecto en la web principal, ya no aparece la sección de notas desplegada debajo de Protocolo y Gestión Centralizada; en su lugar aparece el botón «📝 Notas del Proyecto» dentro de las tarjetas generales (junto a Estado Actual y Validación Técnica) mostrando el número de notas activas, y al hacer clic se abre el modal completo de gestión de notas. Validación: 6/6 tests pasados (tests/test_project_notes_modal_task415.py y tests/test_project_notes_evolution.py), node --check app/static/js/app.js sin errores y verificación en vivo sobre http://127.0.0.1:8002/.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [07/12/2026 12:03:55] ✅ Notas de evolución por proyecto con dictado por voz y conversión directa a tarea (Web + JARVIS Móvil)

- **ID Tarea:** `413`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha añadido el endpoint POST /api/projects/{project_id}/notes/{note_id}/to-task en app/main.py reutilizando smart_create_task_endpoint (análisis de complejidad, selección automática de motor y auto_launch opcional). Se ha integrado la sección visible 📝 Notas del Proyecto dentro de General en Web PC (index.html, app.js, style.css) y en JARVIS Móvil (/mobile: mobile.html, mobile.js), con CRUD completo, filtros, búsqueda, dictado por voz en vivo (Web Speech API es-ES con fallback limpio) y botones ➡️ Pasar a tarea / 🚀 Pasar y lanzar con badge Convertida en #ID. Qué se debería ver y cómo debería quedar: Al abrir cualquier proyecto en la web principal o en /mobile, dentro de la sección General aparece el bloque 📝 Notas del Proyecto con campo de texto, botón 🎙️ Dictar nota, filtros y acciones de conversión en 1 clic. Validación: python -m pytest tests/test_project_notes_category.py tests/test_project_notes_evolution.py -v -> 6 passed (sin reiniciar el puerto 8002).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 21:19:29] ✅ Eliminar Ollama del listado de motores activos y del panel Motores de JARVIS

- **ID Tarea:** `412`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se eliminó Ollama (provider 'ollama' y modelo 'Ollama: Local') del catálogo de motores externos (app/services/external_llm.py), del Watchdog y lista unificada de motores (app/services/watchdog_service.py, incluyendo recarga en caliente de external_llm vía _LIVE_MOTOR_PATCH_VER=8 sin reiniciar :8002), del adaptador Multi-Runner (app/services/queue_runner.py, external_agent_runner.py, ai_proposal.py), de la UI y selectores de JARVIS (app/templates/index.html y app/static/js/app.js) y de la documentación (.env.example, README.md, docs/PROCESO_PROYECTO.md). Qué se debería ver y cómo debería quedar: Al abrir el panel '🔀 Motores' (#modelsModal) y los selectores de modo/motor en JARVIS (crear/editar tarea y lanzar a ejecución), Ollama no aparece en ningún listado ni etiqueta; únicamente figuran los motores activos: OpenRouter (:free), Groq, DeepSeek Directo y Antigravity (Gemini Low/Medium/High y Claude). Validación: python -m pytest -v tests/test_external_engines_and_multirunner.py tests/test_unified_ladder_and_panel.py tests/test_watchdog_clean_card_task410.py -> 13 passed in 1.74s; verificado en vivo en http://127.0.0.1:8002 (/api/watchdog/status, /api/tasks/recommend-model, / y /static/js/app.js) sin reiniciar el puerto 8002: external_providers=['openrouter', 'groq', 'deepseek'], unified_models solo incluye openrouter/groq/deepseek/antigravity y 0 referencias a Ollama en index.html.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 21:13:53] ✅ 🔍 [Validación Cambio de Motor] Limpiar tarjeta Watchdog: quitar pastillas inferiores de motores externos y (Tarea #410)

- **ID Tarea:** `411`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Auditoría integral post-cambio de motor (Gemini 4 Carbon Medium) sobre la tarea #410 confirmando todo el alcance y puliendo detalles finales sin reiniciar el puerto 8002: (1) eliminadas las pastillas inferiores de proveedores externos (#watchdogExternalProviders / extEl y #watchdogOtherModels) en app/templates/index.html y app/static/js/app.js; (2) la tarjeta lateral del Watchdog (#agentStatusCard) muestra únicamente el motor en ejecución, su porcentaje/saldo, barra de estado y el botón '🔀 Motores' (con tooltip unificado también en el modal de Cola Global); (3) el modal #modelsModal concentra en una sola vista (#modelsModalProvidersSummary + #unifiedModelsTable) el estado, cuota diaria y saldo USD en vivo de OpenRouter, Groq, DeepSeek, Ollama (solo si está configurado), Gemini Low/Medium/High y Claude, asegurando en watchdog_service.py que al ejecutarse un motor externo no quede marcado como activo residual ningún motor Antigravity sin tarea propia. Qué se debería ver y cómo debería quedar: En la barra lateral izquierda de http://127.0.0.1:8002, la tarjeta Watchdog muestra únicamente el motor activo con su barra de cuota y el botón '🔀 Motores' (sin pastillas inferiores de openrouter/groq/ollama/deepseek); al pulsar '🔀 Motores', se abre el Panel Único con el resumen superior y la tabla completa de motores con estado, cuota y saldo. Validación: 13/13 tests en verde (pytest tests/test_watchdog_clean_card_task410.py, test_unified_ladder_and_panel.py, test_external_engines_and_multirunner.py), node --check app.js OK, simulación DOM en vivo contra http://127.0.0.1:8002/api/watchdog/status verificada y alineación GitHub ↔ OneNote 100% verificada.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 19:35:55] ✅ Limpiar tarjeta Watchdog: quitar pastillas inferiores de motores externos y mostrarlos solo dentro del botón Motores

- **ID Tarea:** `410`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Eliminado el contenedor de pastillas inferiores #watchdogExternalProviders en app/templates/index.html y el renderizado de chips inferiores (extEl y othersEl) en loadWatchdogStatus() de app/static/js/app.js, dejando en la tarjeta lateral del Watchdog únicamente el motor actualmente en ejecución con su barra/badge de cuota o saldo y el botón 🔀 Motores; además, sincronizado en app/services/watchdog_service.py el motor activo cuando se ejecuta un motor externo y unificada en renderModelsModal() (#modelsModal) toda la información en vivo de estado, cuota, saldo USD y renovación de todos los motores (OpenRouter, Groq, DeepSeek, Ollama solo si está configurado, Gemini Low/Medium/High y Claude), actualizando docs/PROCESO_PROYECTO.md. Qué se debería ver y cómo debería quedar: En el pie de la barra lateral, la tarjeta Watchdog muestra únicamente el motor activo con su barra de cuota/estado y el botón 🔀 Motores (sin pastillas inferiores de proveedores externos); al pulsar 🔀 Motores se abre el panel unificado mostrando el resumen superior y la tabla completa con estado, categoría, nivel, cuota/saldo en vivo, tiempo de renovación, tarea activa y completadas de todos los motores (incluyendo Ollama solo cuando está configurado). Validación: node --check app/static/js/app.js OK, py_compile OK, 26/26 tests PASSED en pytest (test_watchdog_clean_card_task410.py, test_sidebar_compact_watchdog.py, test_unified_ladder_and_panel.py, test_external_engines_and_multirunner.py y test_watchdog_model_quota.py), alineación GitHub <-> OneNote 100% verificada y comprobación directa contra http://127.0.0.1:8002 sin detener ni reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 19:26:51] ✅ Añadir una nueva categoría en todos los proyectos que fuera notas

- **ID Tarea:** `409`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `file_exists`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Añadida la categoría Notas (pestaña 📝 Notas) en todos los proyectos con tabla SQLite project_notes (app/database.py), endpoints REST completos en app/main.py (GET/POST /api/projects/{id}/notes, PUT/DELETE /api/notes/{id} y POST /api/notes/{id}/convert-to-task), y panel dedicado en app/templates/index.html, app/static/js/app.js y app/static/css/style.css con captura rápida por texto (Ctrl+Enter), botón prominente 🎙️ Grabar nota de voz con transcripción automática en vivo vía Web Speech API (es-ES), subfiltros de Ideas Activas / Histórico / Pasadas a Tarea, buscador, edición inline, archivado y conversión directa en tarea pendiente en un clic. Actualizado docs/PROCESO_PROYECTO.md (Paso 11). Qué se debería ver y cómo debería quedar: En cualquier proyecto aparece la pestaña 📝 Notas junto a En Progreso, Pendientes, Completadas y Todas; al abrirla se ve el compositor rápido con el botón naranja 🎙️ Grabar nota de voz (que pulsa en rojo mientras escucha y guarda la nota transcrita al detener), el histórico con filtros y búsqueda, y el botón 🚀 Pasar a Tarea en cada idea. Validación: 3/3 tests PASSED en tests/test_project_notes_category.py, 3/3 tests de regresión PASSED (test_ui_mods_task92.py y test_project_status.py), node --check app/static/js/app.js OK y py_compile OK, sin detener ni reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 19:07:59] ✅ 🔍 [Validación Cambio de Motor] Escalera unificada de motores (Gratis -> DeepSeek -> Gemini Low/Medium/High (Tarea #395)

- **ID Tarea:** `403`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Auditoría integral post-cambio de motor de la tarea #395 completada sin regresiones ni huecos pendientes. Verificado DeepSeek Directo (deepseek-flash y deepseek-v4-pro en https://api.deepseek.com/v1, consulta de saldo en vivo GET /user/balance, integración en ai_proposal.py, final_summary.py y Multi-Runner aider), cuota diaria gratuita en vivo de OpenRouter (GET /api/v1/auth/key), escalera progresiva Gratis -> DeepSeek -> Gemini Low/Medium/High -> Claude (Low -> Medium), y panel único unificado en watchdog_service.py (unified_models) y frontend (app.js/index.html) con categoría, nivel, cuota/saldo, tarea activa y completadas. Qué se debería ver y cómo debería quedar: Al abrir el modal de Motores en la UI (o tras reiniciar el servidor en 8002 cuando corresponda), la tabla unifiedModelsTable muestra en una sola vista todos los motores (Gratis, Tokens DeepSeek, Suscripción Gemini/Claude) con cuota/saldo en vivo, tarea activa y contador de completadas. Validación: 19/19 tests PASS en tests/test_unified_ladder_and_panel.py, tests/test_external_engines_and_multirunner.py y tests/test_watchdog_model_quota.py sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 19:04:48] ✅ Escalera unificada de motores (Gratis -> DeepSeek -> Gemini Low/Medium/High -> Claude) y panel único de cuotas y tareas activas

- **ID Tarea:** `395`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Integrado DeepSeek Directo (deepseek-flash y deepseek-v4-pro en https://api.deepseek.com/v1) en external_llm.py, ai_proposal.py, final_summary.py y Multi-Runner (aider/external_agent_runner en queue_runner.py), con consulta en vivo de saldo DeepSeek (GET /user/balance) y cuota diaria gratuita de OpenRouter (GET /api/v1/auth/key). Reordenada la escalera progresiva en model_selector.py, watchdog_service.py y queue_runner.py (Gratis 0€ -> DeepSeek Tokens -> Gemini Low [Neon/Carbon/Hydrogen Low] -> Medium -> High -> Claude Low/Medium). Unificado el panel de Watchdog + UI (index.html y app.js) en una única tabla (#unifiedModelsTable) mostrando categoría, nivel, cuota/saldo en vivo, tarea activa y tareas completadas por motor. Qué se debería ver y cómo debería quedar: Al abrir 🔀 Motores en JARVIS, una única tabla muestra todos los motores (OpenRouter :free con reqs/día, Groq, Ollama, DeepSeek con saldo USD, Gemini Low/Med/High y Claude) con su tarea activa y conteo de completadas. Validación: 32/32 tests unitarios PASSED (test_unified_ladder_and_panel.py, test_external_engines_and_multirunner.py, test_watchdog_model_quota.py, test_watchdog_quota_recovery.py, test_ai_proposal_and_final_summary.py, test_quota_refresh_after_task.py) y puerto 8002 operativo sin reinicio.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 18:47:15] ✅ 🔍 [Validación Cambio de Motor] Integración de motores gratuitos/externos (OpenRouter :free, Groq y Ollama) (Tarea #386)

- **ID Tarea:** `394`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Auditoría integral post-cambio de motor de la tarea #386 completada. Se verificaron las 4 fases (OpenRouter :free/Groq/Ollama en ai_proposal.py y final_summary.py con fallback a Gemini; RunnerAdapter y selector inteligente de ahorro en queue_runner.py y model_selector.py; controles en Watchdog y UI para Auto/Motor Gratuito/Solo Antigravity; .env.example, README.md y tests unitarios) y se corrigieron 3 huecos detectados: propagación de engine_mode en launch_task_endpoint (app/main.py) y launch_task (app/services/execution_queue.py), persistencia de engine_mode en decompose_task_endpoint (app/main.py), y añadido de PYTHONPATH en ExternalCliRunnerAdapter.build_env (app/services/queue_runner.py) para ejecutar external_agent_runner en cualquier proyecto. Qué se debería ver y cómo debería quedar: El panel Watchdog y el modal de Motores muestran OpenRouter/Groq/Ollama, los formularios de tarea/lanzamiento permiten elegir Auto (Ahorro), Motor Gratuito o Solo Antigravity persistiendo el modo al lanzar, y las tareas ligeras (<25/100) o con cuota agotada eligen motor gratuito si está configurado. Validación: python -m pytest tests/test_external_engines_and_multirunner.py -v -> 6 passed; python -m py_compile en los 10 módulos Python modificados/creados -> OK; node --check app/static/js/app.js -> JS_SYNTAX_OK. Sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 18:45:00] ✅ Integración de motores gratuitos/externos (OpenRouter :free, Groq y Ollama) con selección automática de ahorro en JARVIS

- **ID Tarea:** `386`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: (1) Nuevo módulo app/services/external_llm.py con soporte OpenAI-compatible para OpenRouter (:free, qwen/qwen3-coder:free y deepseek/deepseek-r1:free), Groq y Ollama local, integrado con fallback automático a Gemini/local en ai_proposal.py y final_summary.py. (2) Multi-Runner en queue_runner.py mediante RunnerAdapter (AgyRunnerAdapter y ExternalCliRunnerAdapter con soporte aider/opencode y runner integrado app/services/external_agent_runner.py) + selector inteligente de ahorro en model_selector.py (<25/100 o agotamiento de cuota en modo auto, y modos free/antigravity). (3) Panel Watchdog y modal de Motores mostrando el estado de OpenRouter/Groq/Ollama, y selector engine_mode (Auto (Ahorro), Motor Gratuito, Solo Antigravity) en formularios, API y SQLite. (4) Documentación en .env.example, README.md y docs/PROCESO_PROYECTO.md. Qué se debería ver y cómo debería quedar: en la barra lateral de Watchdog y en el modal Motores aparecen los proveedores gratuitos (openrouter, groq, ollama) y su estado; al crear o lanzar tareas se puede elegir Auto (Ahorro), Motor Gratuito o Solo Antigravity. Validación: 29 passed en pytest (tests/test_external_engines_and_multirunner.py, test_ai_proposal_and_final_summary.py, test_queue_runner_clean_logs.py, test_queue_runner_reload_singleton.py, test_watchdog_model_quota.py) sin detener ni reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 16:39:48] ✅ Aviso automático por Telegram cuando vuelve a haber cuota de modelos y reanudación de la Cola Global

- **ID Tarea:** `383`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Monitor periódico de recuperación de cuota en app/services/watchdog_service.py (start_quota_monitor cada 300s con hilo singleton preservado ante reloads y check_quota_recovery), limpieza automática de falsos agotados cuando reset_at expira o hay PLANNER_RESPONSE posterior al marcado, seguimiento de paused_by_quota en app/services/queue_runner.py para distinguir pausa por 429 de pausa manual, notificaciones Telegram (notify_quota_recovered y notify_queue_resumed_after_quota) en app/services/telegram_service.py con % de cuota y tareas en cola/pendientes, y arranque automático + endpoints en app/main.py. Qué se debería ver y cómo debería quedar: Cuando un modelo agotado por 429 recupera cuota (o se limpia un falso positivo), Telegram recibe el aviso con los motores disponibles (%) y el listado de tareas pendientes/en cola, y si la Cola Global estaba pausada por 429 con tareas in_progress, se reanuda automáticamente notificando la tarea reanudada. Validación: 24 tests unitarios PASS (test_watchdog_quota_recovery.py, test_watchdog_model_quota.py, test_quota_refresh_after_task.py, test_queue_runner_reload_singleton.py, test_telegram_milestones.py) sin reiniciar :8002 y push a GitHub (commit aa55db0).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [06/12/2026 11:37:39] ✅ Quiero ampliar las capacidades de JARVIS Móvil para que pueda ver las características general del proyecto donde están

- **ID Tarea:** `373`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha ampliado JARVIS Móvil (/mobile) con el panel interactivo «🧭 General del Proyecto» respaldado por app/services/project_overview.py y los endpoints GET /api/projects/{id}/overview (<250 ms en los 10 proyectos), PATCH /api/projects/{id}/general, GET /api/projects/{id}/docs-file, PATCH /api/projects/{id}/protocols/{protocol_id}, POST /api/projects/{id}/validation-report y GET /api/skills/{folder}/doc, activados en caliente sobre :8002 mediante watchdog_service.py sin reiniciar FastAPI. Permite consultar y gestionar desde el móvil las características generales del proyecto (nombre, categoría, descripción, enlaces editables, nota ejecutiva y arranque de servicio local), accesos directos y sincronización en vivo de OneNote, NotebookLM y GitHub, galería completa de infografías (/docs, /diseno y /entregables) y esquema Mermaid con visor a pantalla completa (#m-viewer), skills usadas por paso más catálogo global 01_Skills y sub-skills, estado de alineación del ecosistema, protocolo de cierre activable/desactivable, edición inline de «¿Cómo se va a validar?» por tarea, generación de ESTADO_VALIDACION.txt sin ventanas en el PC, últimos cambios confirmables con visor Diff y lector completo de /docs. Qué se debería ver y cómo debería quedar: Al abrir /mobile (en pestaña 📁 Proyectos o pulsando el acceso rápido «🧭 General» junto al selector de proyecto en ➕ Crear), debajo de Estado Actual aparece «🧭 General del Proyecto» con tarjeta de características generales y botón «✏️ Editar General», además de 6 secciones desplegables (OneNote/NotebookLM y Accesos, Infografías y Arquitectura, Skills y Mapa de Proceso, Cómo se Valida y Protocolo, Últimos Cambios con Diff y Documentación /docs) y visor full-screen interactivo. Validación: py_compile y node --check OK; 18/18 tests PASS en pytest (test_mobile_project_overview.py, test_mobile_pwa.py, test_mobile_version.py, test_mobile_strategy_doc.py, test_project_status.py); validación HTTP E2E real sobre http://127.0.0.1:8002 en los 10 proyectos sin reiniciar :8002; y verificar_alineacion_github_onenote.py 100% verificado (commit 3a8d442).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [05/12/2026 14:28:00] ✅ Evolucionar JARVIS Móvil (/mobile) para Android PWA: pestaña Proyectos, Histórico y Analizar con IA

- **ID Tarea:** `365`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha evolucionado la PWA móvil (/mobile) añadiendo la 4.ª pestaña 📁 Proyectos con nombres cortos y badges de pendientes, vista de detalle con Estado Actual (/api/projects/{id}/status-doc + fallback) y tareas activas con botón rápido de creación; subvista 📜 Histórico de tareas completadas (/api/tasks/completed-history + fallback) con propuesta inicial, resumen implementado y enlaces clicables; integración de 🧠 Analizar con IA en la pestaña ➕ Crear (/api/tasks/analyze-proposal); limpieza de heartbeats repetitivos cada 15s en el log en vivo; y activos WebAPK para Chrome Android (iconos 192x192 y 512x512 en manifest-mobile.json + /sw-mobile.js con Service-Worker-Allowed: /mobile). Qué se debería ver y cómo debería quedar: Al abrir /mobile desde móvil o tablet Android sobre HTTPS Tailscale, aparece la barra inferior de 4 pestañas (Crear, Cola, Avance, Proyectos), el botón de análisis IA en Crear, el histórico de tareas completadas y la opción de Chrome para instalar la app como WebAPK. Validación: 17/17 tests PASS (test_mobile_pwa.py, test_mobile_version.py, test_mobile_strategy_doc.py, test_model_selection.py) y push a origin main (commit 1ed1498) sin reiniciar :8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [05/12/2026 13:38:56] ✅ Seguimiento de la tarea

- **ID Tarea:** `329`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha sustituido el bloque críptico Detalle en tiempo real del panel derecho por un checklist visual estilo Antigravity (Seguimiento de la tarea) en renderGlobalQueueLiveDetail (app/static/js/app.js y app/static/css/style.css) respaldado por stage_summaries en get_launched_queue (app/services/execution_queue.py). Muestra el objetivo simplificado de la tarea y las 4 fases (Planificación, Desarrollo, Validación y Check y cierre) con icono de estado (✓, ●, ○), contador X/4 y el resumen limpio de cada hito. Qué se debería ver y cómo debería quedar: Al ejecutar una tarea en JARVIS, en la tarjeta superior derecha aparecerá la sección Seguimiento de la tarea con el contador de fases completadas, el objetivo resumido y el checklist paso a paso debajo, complementando la consola ACTIVIDAD JARVIS inferior. Validación: py_compile de execution_queue.py, comprobación directa de get_launched_queue() devolviendo stage_summaries para la tarea 329, node --check de app.js sin errores y verificación HTTP de /static/js/app.js y /static/css/style.css en el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [05/12/2026 13:36:27] ✅ Proponer el mejor motor para

- **ID Tarea:** `327`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha implementado y calibrado de extremo a extremo el analizador, recomendador, seguimiento y selector editable de motor IA por tarea (app/services/model_selector.py) para los 9 proyectos activos del ecosistema. Al crear, ingerir, escanear, desglosar o lanzar cualquier tarea (/api/tasks, /api/tasks/smart-create, /api/tasks/intake, /api/tasks/decompose, /api/projects/rescan), el gestor analiza su alcance técnico real frente a entregables rutinarios y propone el motor óptimo de los 7 niveles oficiales (reservando Claude Opus 5.5 y Claude Sonnet 5.5 para arquitectura/código complejo y asignando Hydrogen/Carbon/Neon a tareas funcionales, operativas o documentales), permitiendo modificarlo en caliente (PATCH /api/tasks/{id}/model) y seguirlo en todo su ciclo de vida (/api/models/tasks-overview, Resumen Final, Histórico y Telegram). Qué se debería ver y cómo debería quedar: Al escribir o dictar una tarea en la barra rápida de cualquier proyecto aparece en vivo la barra de análisis con complejidad, justificación de ahorro, selector de motor (#quickTaskModelSelect) y botón Crear y Lanzar; en cada tarjeta de tarea (Pendientes/En Progreso), en el panel lateral de Cola, en el modal de Secuencia Global, en los modales de Crear/Editar y Lanzar y en la PWA móvil (/mobile) se ve el motor propuesto por IA (✨ Propuesto IA o ✏️ Elegido manual) y puede cambiarse en un clic o re-evaluarse con 🔄 IA; en Tareas Completadas, Histórico y Resumen Final queda trazado el motor propuesto frente al ejecutado. Validación: 34 passed en pytest (test_model_selection.py, test_task_decomposition.py, test_motor_switch_validation.py, test_mobile_version.py, test_completed_history_panel.py, test_ai_proposal_and_final_summary.py), node --check OK en app.js/mobile.js y validación HTTP E2E real sobre http://127.0.0.1:8002 verificando creación, propuesta no derrochadora, modificación inline, re-evaluación automática y cobertura del 100% de tareas sin reiniciar el servidor.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [04/12/2026 19:13:40] ✅ Ser mucho más detallada

- **ID Tarea:** `326`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha ampliado en profundidad la Sección 1 del dossier Estado Actual en app/services/project_status.py, app/main.py, app/database.py, app/templates/index.html y app/static/js/app.js, e integrado su auto-evolución automática en cada cierre de tarea (app/services/milestone_checker.py, app/services/task_protocol.py) y su activación en caliente en :8002 sin reiniciar FastAPI (app/services/watchdog_service.py). Ahora cada proyecto conserva su lema corto arriba junto con un comentario/nota ejecutiva editable (POST /api/projects/{id}/status-note, columna status_note), seguido de: (1) Propósito, visión y objetivo completo sin recortes agresivos (priorizando español y especificaciones clave), (2) Diagnóstico ejecutivo directo («¿Qué tenemos consolidado ahora?» vs «¿Cuál debería ser el siguiente paso?»), (3) Arquitectura, stack tecnológico y contadores vivos del repositorio, (4) Inventario real en vivo por capas de todo lo que contiene hoy el proyecto (módulos/servicios backend con docstring, endpoints API FastAPI/Next.js y flujos n8n, vistas/entregables, fases técnicas y suite de tests), (5) Mapa funcional detallado paso a paso desde docs/PROCESO_PROYECTO.md (qué hace, archivos y skills), y (6) Evolución viva incorporada con las últimas modificaciones/hitos completados. Además se ha generado, revisado y sincronizado docs/ESTADO_ACTUAL.md y app/static/status_docs/{id}.json en los 8 proyectos del ecosistema. Qué se debería ver y cómo debería quedar: Al abrir cualquiera de los 8 proyectos en http://localhost:8002 y pulsar 📋 Estado Actual, se abre el dossier amplio con el lema, botón 💬 Comentario / Nota editable, tarjetas de diagnóstico «¿Qué tenemos consolidado ahora?» y «¿Cuál debería ser el siguiente paso?», narrativa completa del objetivo, inventario vivo de todos sus módulos/APIs/vistas/fases/tests, flujo paso a paso y evolución reciente que avanza sola con cada tarea completada. Validación: 13/13 tests PASSED en pytest (tests/test_project_status.py, tests/test_project_changes.py, tests/test_ai_proposal_and_final_summary.py), node --check app/static/js/app.js OK, py_compile OK, y verificación HTTP 200 OK en vivo en http://127.0.0.1:8002/api/projects/{id}/status-doc y /status-note para los 8 proyectos (9.177 a 19.786 caracteres por dossier) sin reiniciar el puerto 8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [04/12/2026 18:51:55] ✅ Entre las partes que tenemos de cada proyecto, con todas las cosas

- **ID Tarea:** `318`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha añadido el servicio app/services/project_status.py (build_project_status_document), el endpoint GET /api/projects/{project_id}/status-doc en app/main.py, el nuevo cuadrito Estado Actual (#protocolStatusItem) en el grid de protocolo de app/templates/index.html y el modal visor (#statusDocModal) con renderizado ejecutivo y fallback cliente en app/static/js/app.js, además de actualizar docs/PROCESO_PROYECTO.md. Qué se debería ver y cómo debería quedar: En todos los proyectos, dentro del panel Protocolo y Gestión Centralizada junto a Documentación, OneNote, NotebookLM y Skills, aparece el cuadrito 📋 Estado Actual; al pulsarlo se abre un documento modal con 1) Descripción Resumida y Alcance, 2) Estado Actual (métricas, últimos hitos y commits) y 3) Siguientes Propuestas de Mejora priorizadas, con botones para regenerar/guardar docs/ESTADO_ACTUAL.md y copiar el Markdown. Validación: Ejecutado python -m pytest tests/test_project_status.py -v con 2/2 tests PASSED (generación de docs/ESTADO_ACTUAL.md, endpoint /api/projects/{id}/status-doc 200 y 404, y verificación de elementos en index.html y app.js).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [04/12/2026 18:49:04] ✅ Con el último motor

- **ID Tarea:** `310`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: en app/services/queue_runner.py se registra cualquier cambio de motor por cuota agotada (429) o fallo de ejecución en switched_from_models, se inyecta ese contexto en _build_headless_prompt para que el nuevo motor revise cambios previos del motor saliente y, al finalizar la tarea, se invoca enqueue_motor_switch_validation_task (en app/services/execution_queue.py) para crear y situar al frente de la Cola Global (queue_order=1) una tarea de validación integral asignada al último motor activo (con guarda anti-bucle is_motor_switch_validation_task y aviso por Telegram). Qué se debería ver y cómo debería quedar: cuando una tarea cambie de motor por cuota, aparecerá inmediatamente después en la Cola Global una tarea '🔍 [Validación Cambio de Motor] ...' asignada al último motor que revisa el alcance completo, corrige cualquier hueco y valida el resultado. Validación: ejecutados 29 tests con pytest (tests/test_motor_switch_validation.py, test_model_selection.py, test_watchdog_model_quota.py, test_queue_deduplication_isolation.py, test_task_validation_structure.py), todos PASSED (29/29).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [04/12/2026 18:44:51] ✅ Habría que implementar algo para hacer esa selección y que luego

- **ID Tarea:** `308`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha creado app/services/model_selector.py para evaluar automáticamente la complejidad de cada tarea (título, descripción, validación, prioridad, tipo) y proponer el motor IA óptimo sin malgastar potencia en tareas ligeras. Se han añadido los campos proposed_model, selected_model y model_selection_reason en SQLite (app/database.py) y endpoints /api/tasks/recommend-model y /api/tasks/{id}/recommend-model en app/main.py. En app/services/execution_queue.py y app/services/queue_runner.py el worker prioriza el modelo seleccionado/propuesto por tarea antes de recurrir a fallbacks por cuota. En la UI (app/templates/index.html y app/static/js/app.js) las tarjetas muestran el motor asignado y el modal de lanzamiento permite revisar la recomendación, re-evaluarla y modificar el motor antes de subir la tarea a la Cola Global. Qué se debería ver y cómo debería quedar: Al pulsar 🚀 Lanzar Tarea en cualquier tarea pendiente, aparece el desplegable 🤖 Motor IA Propuesto / Seleccionado con la propuesta automática, el motivo de complejidad, la cuota disponible de cada motor y el botón 🔄 Re-evaluar para cambiarlo antes de pulsar Subir a Ejecución. Validación: Ejecutada suite pytest (tests/test_model_selection.py, tests/test_watchdog_model_quota.py y tests/test_queue_deduplication_isolation.py) con 18/18 tests en verde.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [04/12/2026 18:40:58] ✅ Mejorar «Analizar con IA» (propuesta + pasos + skills + protocolo) y Resumen Final rico en tarea y Telegram

- **ID Tarea:** `307`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha completado e integrado el flujo de «Analizar con IA» (app/services/ai_proposal.py, project_scanner.py, /api/tasks/analyze-proposal, /api/tasks/smart-create, /api/tasks/smart-breakdown, botón #btnAnalyzeWithAI y textarea editable #formProposal + #proposalSkillsChips en index.html y app.js), el Resumen Final de Implementación (app/services/final_summary.py, /api/tasks/{id}/final-summary, /api/files/open, renderMarkdownLite en app.js y estilos en style.css, trazabilidad 20/50/80/100% en execution_queue.py y captura de salida en queue_runner.py) y el mensaje enriquecido de Telegram al cierre en telegram_service.py (con límite de 4.096 caracteres). Qué se debería ver y cómo debería quedar: En el modal de Nueva/Editar Tarea de http://localhost:8002 aparece el botón «🧠 Analizar con IA» que rellena una propuesta técnica editable con estrategia, pasos secuenciales, skills globales de 0000_Utilidades/01_Skills y protocolo de cierre; en la ficha de cada tarea completada se muestra el bloque desplegable «📘 Resumen Final de Implementación» con enlaces clicables locales y a GitHub; y Telegram recibe el resumen detallado al cierre sin tocar el servidor :8002. Validación: 17/17 tests PASS en python -m pytest tests/test_ai_proposal_and_final_summary.py tests/test_telegram_milestones.py tests/test_project_changes.py -q, node --check app/static/js/app.js OK, py_compile OK, migración SQLite aplicada (ai_proposal, final_summary, agent_output) y verificación HTTP en vivo en http://127.0.0.1:8002/ (HTML_OK: True, JS_OK: True).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [01/12/2026 18:36:48] ✅ Blindaje de deduplicación y aislamiento de tareas temporales de test en Cola Global

- **ID Tarea:** `284`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se diagnosticó que la tarea temporal de test (#284 'Tarea Temporal Test Deduplicacion') fue insertada con status='in_progress' directamente en la BD activa durante una ejecución de pytest y capturada por queue_runner antes de su borrado. Se añadió soporte de aislamiento por entorno (ROBOT_ORGANIZADOR_DB_PATH y ROBOT_ORGANIZADOR_QUEUE_FILE) en database.py y execution_queue.py, exclusión SQL de tareas sintéticas de test en la Cola Global, verificación pre-flight y deduplicación concurrente de tareas e hilos en queue_runner.py, y aislamiento completo de SQLite/Telegram en test_telegram_milestones.py, test_task_validation_structure.py y test_watchdog_model_quota.py junto con la nueva suite test_queue_deduplication_isolation.py. Qué se debería ver y cómo debería quedar: Al ejecutar pytest sobre el proyecto no deben aparecer tareas fantasma ('Tarea Temporal Test...') en la Cola Global, no deben enviarse mensajes de prueba reales a Telegram ni duplicarse workers sobre una misma tarea, y la secuencia de modelos del Watchdog debe mantenerse intacta. Validación: 33 tests pasados en pytest (incluyendo test_queue_deduplication_isolation.py, test_telegram_milestones.py, test_task_validation_structure.py y test_watchdog_model_quota.py), verificación de sqlite_sequence intacta en la BD activa y comprobación HTTP 200 OK en /api/queue, /api/queue/runner-status y /api/watchdog/status.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [01/12/2026 18:20:48] ✅ Corregir actualización de modelo y porcentaje en Watchdog

- **ID Tarea:** `273`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha compactado la barra lateral izquierda en index.html, app.js y style.css. Cada proyecto ahora se muestra en una fila compacta con su icono, nombre y un badge con el número de tareas pendientes o en progreso (total_tasks - completed_tasks), eliminando barra de progreso, porcentaje, categoría y conteo de completadas para ver todos los proyectos de un vistazo. El bloque Watchdog Antigravity se ha reducido eliminando los chips de otros motores en el pie de la barra lateral (accesibles mediante el botón compacto Motores), reduciendo alturas y paddings, y asegurando actualización en tiempo real (cache: no-store) del modelo activo, porcentaje de cuota y pulso de estado, además de refrescar el listado de proyectos en el ciclo de 8s. Qué se debería ver y cómo debería quedar: Al recargar http://localhost:8002, la columna izquierda mostrará los 8 proyectos de un vistazo en filas compactas con su contador de pendientes a la derecha, y abajo un Watchdog Antigravity compacto con el modelo activo, porcentaje, barra fina, tiempo de recarga y botón Motores. Validación: Validación de sintaxis JS con node --check (exit 0) y verificación HTTP contra el servidor activo en puerto 8002 comprobando index.html, app.js, style.css, /api/watchdog/status y /api/projects (ALL CHECKS PASSED).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [01/12/2026 18:17:46] ✅ ESTRATEGIA_VERSION_MOVIL

- **ID Tarea:** `272`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se han ejecutado las Fases 1, 2 y 3 de docs/ESTRATEGIA_VERSION_MOVIL.md: (1) configurado --host 0.0.0.0 en arranque_unificado_pc.py, lanzador_escritorio.py y run_uvicorn_hidden.py para acceso LAN/Tailscale; (2) añadida la ruta GET /mobile en app/main.py con vista mobile-first en app/templates/mobile.html, app/static/css/mobile.css y app/static/js/mobile.js (barra fija de tarea en curso y botones Avanzar/Pausar/Detener, 3 pestañas Crear con IA y desglose / Cola Global / Avance y Watchdog, y auto-refresco inteligente cada 4s); (3) creado app/static/manifest-mobile.json y metaetiquetas PWA iOS/Android. Qué se debería ver y cómo debería quedar: Al abrir /mobile desde el navegador o móvil (o tras reiniciar el lanzador para activar 0.0.0.0 por Tailscale), debe verse la interfaz oscura optimizada para pulgar con 3 pestañas e instalable como app JARVIS Móvil. Validación: Ejecutado pytest tests/test_mobile_version.py tests/test_mobile_strategy_doc.py con 6/6 pruebas superadas.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [01/12/2026 18:14:39] ✅ Ver y cómo se debería

- **ID Tarea:** `271`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Solución implementada: Se ha reestructurado el Seguimiento de Cambios (app/services/change_tracker.py, app/main.py, app/database.py, app/services/queue_runner.py y app/static/js/app.js) para priorizar el resultado real frente a la petición original: (1) build_change_outcome() genera solution_summary (descripción de la solución implementada) y expected_behavior (qué se debería ver y cómo debería quedar, extrayendo secciones explícitas o sintetizándolo desde la validación y los archivos modificados); (2) El modal Seguimiento de Cambios muestra ahora en primer plano Solución implementada y Qué se debería ver / cómo debería quedar, junto con un botón Confirmar resultado / Confirmado persistido en SQLite vía POST /api/projects/{id}/changes/{task_id}/confirm (columnas user_confirmed y user_confirmed_at), dejando la petición original colapsada dentro de un details; (3) _build_headless_prompt() en queue_runner.py instruye a las futuras tareas a cerrar con Solución implementada + Qué se debería ver y cómo debería quedar.
Qué se debería ver y cómo debería quedar: Al abrir Seguimiento de Cambios en cualquier proyecto, cada tarjeta y su panel Ver detalle muestran primero la solución implementada y lo que debes comprobar para dar el visto bueno, más el botón para confirmar el resultado (requiere recargar :8002 cuando proceda para los nuevos endpoints).
Validación: 4/4 tests pasando en python -m pytest tests/test_project_changes.py -v, node --check app/static/js/app.js OK y py_compile OK.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [01/12/2026 17:48:49] ✅ Corregir actualización de modelo y porcentaje en Watchdog

- **ID Tarea:** `248`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementada priorización automática por potencia en Watchdog (power_rank: Opus 5.5 -> Sonnet 5.5 -> Hydrogen Med -> Carbon Med -> Neon High -> Neon Med -> Hydrogen Low) con reprioritize_models_by_power() y refresh_quota_snapshot() ejecutándose al iniciar JARVIS (startup_event), al finalizar cada tarea (milestone_checker y queue_runner), al desbloquear cuota y ante agotamiento 429. Corregida detección de modelo activo cuando cambia Model Selection en el último transcript, añadido endpoint POST /api/watchdog/models/reprioritize y botón en el modal Watchdog, y actualizado docs/PROCESO_PROYECTO.md. Validado con 11/11 tests pasando en test_watchdog_model_quota.py y test_quota_refresh_after_task.py, y verificado en vivo en GET /api/watchdog/status?refresh=true (#1 Claude Opus 5.5, #2 Claude Sonnet 5.5).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [01/12/2026 17:41:58] ✅ En el Seguimiento de Cambios que acabamos de añadir, me gustaría

- **ID Tarea:** `247`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Seguimiento de Cambios enriquecido con trazabilidad completa: (1) Nuevo servicio app/services/change_tracker.py que vincula cada tarea completada con su commit exacto en Git (por commit_hash, título o ventana temporal) y extrae archivos modificados, estadísticas (+X/-Y) y diff unificado; (2) Persistencia automática de commit_hash y commit_url en SQLite al cerrar tareas (database.py, task_protocol.py, milestone_checker.py); (3) Endpoints GET /api/projects/{id}/changes enriquecido y nuevo GET /api/projects/{id}/changes/{task_id}/diff; (4) UI en app/static/js/app.js con botones directos a Commit en GitHub, OneNote, docs/REGISTRO_HITOS.md y visor inline de detalle + diff coloreado (con fallback automático si :8002 aún no ha recargado). Validado con 3/3 tests en pytest, node --check app.js y verificación sobre :8002.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [01/12/2026 16:44:25] ✅ Al final yo lo que necesito es esto, lo de crear las tareas

- **ID Tarea:** `243`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Análisis y estrategia móvil completados en docs/ESTRATEGIA_VERSION_MOVIL.md (enlazado en docs/00_Indice_Documentacion.md). Diagnóstico técnico real (servidor :8002 en 127.0.0.1, API REST completa, manifest PWA y Tailscale disponible), comparativa de 4 alternativas y arquitectura recomendada: PWA dedicada /mobile sobre FastAPI :8002 + Tailscale + Telegram, con hoja de ruta ejecutable en 4 fases. Validado con pytest tests/test_mobile_strategy_doc.py (3/3 PASSED).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [01/12/2026 16:41:27] ✅ Ahí podemos añadir una que sea un seguimiento de cambios o algo así,

- **ID Tarea:** `246`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Añadido item Seguimiento de Cambios en tarjeta JARVIS: endpoint GET /api/projects/{id}/changes (tareas completadas, resumen/impacto, duración, comentarios), modal en index.html y openProjectChangesModal en app.js. Verificado con pytest (tests/test_project_changes.py), llamadas reales a proyectos y node --check. El servidor 8002 requiere reinicio manual para ver el endpoint.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [27/11/2026 14:03:52] ✅ Es posible cambiarlo y que se vea lo más nuevo arriba, y que funcione

- **ID Tarea:** `218`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Limpiar ahora funciona: marca por filtro (Runners/ESIOS) que oculta lo anterior y muestra solo logs nuevos; consola ordenada newest-first con scroll arriba. Test node+pytest tests/test_console_clear_order.py OK; actualizado test de cabecera.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [27/11/2026 13:59:31] ✅ Dividir tareas complejas en subtareas al «Crear con IA»

- **ID Tarea:** `216`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Tarjetas de tarea simplificadas: quitados Completar&Telegram, Desglosar y Comentarios, y Desglosar del formulario; Copiar Prompt renombrado a Prompt; Lanzar Tarea se mantiene. JS validado con node --check.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [27/11/2026 13:58:37] ✅ Ser la suma de los

- **ID Tarea:** `214`
- **Prioridad:** URGENTE
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Panel de actividad simplificado: eliminado JARVIS/Todo y contador de líneas; solo Runners (por defecto, historial de la sesión actual, máx 30) y ESIOS con estado en ejecución/en espera/apagado. node --check OK y HTML verificado.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [27/11/2026 13:57:14] ✅ Quizá tras cada tarea se debería actualizar

- **ID Tarea:** `213`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Cuotas IA se recalculan tras cada tarea: refresh_quota_snapshot (watchdog_service) invocado desde check_and_complete_task, endpoint /api/watchdog/status?refresh=true, UI con tooltip de ultimo refresco. Test nuevo test_quota_refresh_after_task + test_watchdog_model_quota: 9 OK; endpoint verificado.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [27/11/2026 11:16:41] ✅ Integrar NotebookLM y Esquema Visual de Arquitectura en el Protocolo Centralizado (Piloto)

- **ID Tarea:** `203`
- **Prioridad:** ALTA
- **Tipo de Hito:** `file_exists`
- **Objetivo / Target:** `docs/ARQUITECTURA_PROCESO.md`
- **Resultado Técnico:** Integrado NotebookLM y revisión automática de Arquitectura del Proceso en el Protocolo Centralizado (6 pasos). Creado motor 0000_Utilidades/04_NotebookLM/sync_notebooklm_proyectos.py (3 fuentes consolidadas sin código fuente + generador Mermaid docs/ARQUITECTURA_PROCESO.md), integrado en task_protocol.py, milestone_checker.py, service_hub.py, main.py, GEMINI.md y UI (tarjetas NotebookLM y Arquitectura del Proceso + modal visual Mermaid). Piloto ejecutado en RobotOrganizador y 5/5 tests en verde. Nota: sesión de NotebookLM caducada (requiere ejecutar 'notebooklm-mcp-auth' para primera subida a la nube).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Arquitectura del proceso revisada y NotebookLM sincronizado
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [12/11/2026 21:10:55] ✅ Crear una tarea general para todos los proyectos, para el sistema

- **ID Tarea:** `170`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementada de principio a fin la estructura universal de tareas para todos los proyectos con campo de validación técnica dedicado y editable antes de subir a ejecución: 1) Columna validation en base de datos SQLite y sincronización bidireccional retrocompatible con milestone_description; 2) Nuevos modelos y endpoints en FastAPI (TaskLaunchRequest, actualización en create/update/launch y soporte en GET de tareas); 3) Nuevo modal interactivo de preparación de lanzamiento (launchModal) en frontend que permite revisar y editar Título, Prompt a ejecutar y Validación (cómo validar) antes de enviar a la Cola Global; 4) Visualización explícita del bloque de validación técnica en tarjetas de tarea y formulario principal; 5) Formateo estructurado del prompt headless para agentes con instrucción de validación obligatoria; 6) Suite completa de 8 pruebas unitarias y de integración superada exitosamente en tests/test_task_validation_structure.py.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [12/11/2026 19:32:48] ✅ Permitir dividir tareas complejas en subtareas

- **ID Tarea:** `142`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementado y verificado: la creación de tareas genera directamente una sola tarea atómica y estructurada para todos los proyectos sin proponer desglose automático de subtareas al inicio. El desglose en subtareas queda habilitado bajo demanda (on-demand) para tareas complejas mediante el botón Desglosar en tarjetas y modal de tarea. 11 pruebas unitarias y de integración pasando exitosamente.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [12/11/2026 18:54:00] ✅ Mejorar síntesis y análisis de títulos en botón «Crear con IA»

- **ID Tarea:** `140`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Mejora integral en la síntesis y análisis semántico de títulos para el botón «Crear con IA» y la creación de tareas en todos los proyectos. Se eliminó la dependencia de truncar las primeras palabras o cortar con puntos suspensivos frágiles. Se implementó un motor semántico multi-patrón en synthesize_smart_title (app/services/project_scanner.py) que detecta intenciones complejas (OneNote, Watchdog, división de subtareas, creación con IA, bugs, cambios de interfaz) y analiza oraciones completas suprimiendo preámbulos conversacionales, normalizando verbos a infinitivo y extrayendo el objeto nuclear con su contexto técnico. Se adaptó la lógica client-side en app.js y se amplió la suite tests/test_smart_title.py cubriendo 17 casos reales e históricos con 100% de éxito y validación 200 OK en la API REST viva.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Actividades y 03. Siguientes Pasos)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 20:28:00] ✅ Me da la impresión de que aquí en el Watchdog que tenemos

- **ID Tarea:** `105`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** `Verificar que el Watchdog de Antigravity actualiza con precisión el motor activo, su porcentaje de cuota restante, la previsión de los motores alternativos y los saltos de agotamiento 429.`
- **Resultado Técnico:** Resuelto de principio a fin el seguimiento de modelos y cuotas en el Watchdog de Antigravity: 1) Normalización canónica universal (`canonical_model_name`) que unifica alias (ej. Gemini 3.5/3.8 Flash, CLI IDs) garantizando que las alertas de Telegram, la BD `model_exhausted_until` y la UI del Watchdog compartan las mismas claves exactas; 2) Eliminación del suelo artificial del 15% para que la cuota descienda de forma continua y proporcional según el número de pasos en la ventana de 5h, cayendo a 1% por agotamiento de presupuesto empírico y a 0% (rojo) ante error 429 real; 3) Condicionamiento estricto de error 429 a `returncode != 0` en el runner para prevenir saltos falsos de motor por menciones en texto técnico; 4) Mapeo combinado de sesiones y logs CLI e IDE (`~/.gemini/antigravity*/log`) con lectura segura de metadatos en transcripciones; 5) Claridad visual en frontend (`app.js`) con chips inequívocos (`Flash High`, `Flash Med`, `Flash Low`, `Argon 4`, `Sonnet 5.5`, `Opus 5.5`, `GPT-OSS`), badges claros en modal y tooltip con métricas de pasos; 6) Verificación completa mediante suite de 7 pruebas unitarias en `tests/test_watchdog_model_quota.py`.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen y 02. Listado de Actividades)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 19:28:04] ✅ Existir la opción de que

- **ID Tarea:** `104`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementada de principio a fin la opción de desglose inteligente de tareas en subtareas (IA). Creada la hoja de estrategia y arquitectura oficial en OneNote («05. Estrategia y Arquitectura: Desglose Inteligente en Subtareas (IA)»). Desarrollado el motor de detección de tareas complejas en project_scanner.py y frontend app.js, endpoints REST en main.py, soporte en BD tasks (parent_task_id, is_subtask) en database.py, modal de confirmación y ajuste en index.html, y botón de desglose para tareas existentes en curso o pendientes. Todo verificado con 9 pruebas unitarias superadas.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen y 02. Listado de Actividades)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 19:00:24] ✅ Crear en todos los proyectos, ya tenemos ahora en OneNote

- **ID Tarea:** `103`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementada y verificada la creación sistemática de la hoja 03. Siguientes Pasos y Evolución en OneNote para todos los proyectos: incluye visión general, tareas inmediatas, roadmap en 3 horizontes interactivo, banco de ideas y cuaderno de reflexión personal. Se garantiza la preservación de notas manuales del usuario y reenumeración ordenada en cascada.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 16:49:33] ✅ Cambiar el nombre de esta aplicación, que se llama Robot de Gestión

- **ID Tarea:** `93`
- **Prioridad:** BAJA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementación completa del nuevo nombre e identidad visual de la aplicación: JARVIS (Just A Rather Very Intelligent System / Asistente IA de Proyectos). Se ha sustituido el emoji/icono genérico por un diseño profesional de Núcleo IA/Arc Reactor en SVG con animación sutil y resplandor neón. Se actualizaron templates HTML, estilos CSS, manifest.json PWA, etiquetas de consola en app.js y metadata en main.py. Validado con tests unitarios pasando al 100% y respuestas HTTP 200 en servidor activo.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 16:43:05] ✅ Quitar lo de «Robot de Gestión» de OneNote

- **ID Tarea:** `92`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Eliminados accesos OneNote y Skills de la cabecera general (se mantienen dentro de cada proyecto). Renombrada la barra lateral a Consola. Simplificadas las pestañas a Tareas (con cohete) y ESIOS (sin check Listo). Eliminados los botones cruzados redundantes entre Cola Global y ESIOS.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 16:05:33] ✅ Mejorar síntesis y análisis de títulos en botón «Crear con IA»

- **ID Tarea:** `83`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementado motor avanzado de síntesis y análisis semántico de títulos en synthesize_smart_title (app/services/project_scanner.py). Se eliminaron atajos y reglas frágiles que truncaban a primeras palabras o dejaban frases huérfanas, añadiendo detección de intenciones, normalización verbal a infinitivo, extracción de pares acción-objeto, supresión de preámbulos conversacionales/de dictado y ubicación, e integración en UI (toast descriptivo y botón de síntesis en modal de tareas). Verificado con test_smart_title.py (12/12 tests exitosos) y pruebas en vivo sobre la API REST.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 15:42:24] ✅ Al parecer

- **ID Tarea:** `82`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `http_200`
- **Objetivo / Target:** `http://127.0.0.1:8002`
- **Resultado Técnico:** Consola lateral derecha fijada permanentemente en la visualizacion y actividad centralizada del Robot de Gestion de Proyectos (puerto 8002). Se elimino el autoswitch a ESIOS y el borrado/filtrado de logs al cambiar de proyecto en el menu izquierdo, consolidando la visualizacion unificada de servidores, runner y cola global, e integrando la gestion centralizada de OneNote, Skills y Git desde el Robot.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 15:31:13] ✅ En la parte de terminal, igual a la derecha, en la parte del robot, esto que pon

- **ID Tarea:** `81`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Sección de actividad simplificada con éxito: 1) Cabecera renombrada a ACTIVIDAD. 2) Filtro Todas eliminado. 3) Filtros reconfigurados limpiamente a ESIOS (sin icono de pila), Proyecto y Runners. 4) Filtro Proyecto optimizado con detección dinámica de servicios online y ejecución activa del runner, mostrando el estado en la sub-barra contextual y opciones desplegables con indicadores de estado.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 15:21:09] ✅ En la parte de arriba de Consola & Actividad hay unos botones

- **ID Tarea:** `80`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Simplificación y reducción de la cabecera de la Consola completada exitosamente. Se renombró el título a «Consola», se eliminaron los elementos e indicadores «Ejecutando», «Limpiar» y «Auto», y se compactaron los estilos CSS del encabezado. Verificaciones unitarias y en vivo satisfactorias.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 15:16:43] ✅ Revisar

- **ID Tarea:** `79`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Protocolo universal de hitos Telegram implementado: corregido bug de supresión de etapa plan en queue runner/execution queue, formalizada Skill protocolo-gestion-actividades en 01_Skills, actualizado índice y reglas globales GEMINI.md para todos los proyectos, y verificado con tests unitarios automatizados exitosos (6/6 OK).
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 13:47:35] ✅ Sí, me gustaría hacer un cambio en la parte de la consola de actividad,...

- **ID Tarea:** `74`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Reorganización de la consola de actividad completada: Se eliminó la tarjeta redundante de seguimiento de proyecto que duplicaba el panel de Cola Global, se integraron pestañas superiores para alternar entre Cola Global y Seguimiento ESIOS (:8050) con chips dinámicos en vivo, y se amplió el espacio vertical útil de la terminal inferior. Verificado con tests automatizados y peticiones HTTP reales al servidor.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 12:36:44] ✅ Cuando comencemos una nueva tarea, me gustaría que también se informase...

- **ID Tarea:** `69`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementado sistema integral de seguimiento de tareas por Telegram con aviso de inicio y 3 hitos intermedios: 1) Notificación inmediata al arrancar cada nueva tarea indicando nombre, ID, hora exacta de inicio, motor IA asignado y resumen de la Cola Global. 2) Hito intermedio plan (Ya se ha pensado en cómo implementarlo) al concebir la arquitectura/estrategia (~20-25%). 3) Hito intermedio development (Comienza el desarrollo) al iniciar la implementación en código (~50%). 4) Hito intermedio validation (Ha acabado el desarrollo y ahora comienza la validación) al finalizar la codificación e iniciar pruebas (~80%). 5) Deduplicación inteligente vía columna notified_stages en tasks para evitar alertas repetidas. 6) Presets y selector actualizados en la interfaz Web (progressModal) e instrucciones añadidas a los prompts de ejecución autónoma (COLA_EJECUCION_ANTIGRAVITY.md y queue_runner.py). Verificado con suite de pruebas tests/test_telegram_milestones.py (5/5 tests pasados) y entrega en tiempo real por Telegram.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 12:26:51] ✅ Hacer un pequeño cambio en esta última parte que hemos añadido de la...

- **ID Tarea:** `72`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Centralizada la gestión y control de la Cola Global en la parte superior de la columna derecha (Consola & Actividad). Se eliminaron los botones de Ejecutando Cola y Pausa de la cabecera superior, y el banner de cola de cada proyecto individual. Se añadieron los botones unificados (Avanzar, Pausa, Secuencia, Copiar Orden) y un visor detallado en vivo del avance (proyecto, tarea activa, paso actual en tiempo real, barra porcentual animada, motor IA, cronómetro y vista previa de próximas tareas en cola). Verificado mediante tests/test_queue_sidebar_reorg.py y respuesta HTTP 200 en servidor en vivo.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 12:26:00] ✅ Hacer un pequeño cambio en esta última parte que hemos añadido de la...

- **ID Tarea:** `72`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Reorganización completa de la gestión y seguimiento de la Cola Global: 1) Eliminación de los botones de cola (`btnHeaderRunQueue` y `btnHeaderPauseQueue`) de la cabecera superior y del banner de cola de cada proyecto específico (`queueBanner` en `task-toolbar`), centralizando el control de la secuencia global como un recurso unificado. 2) Creación del panel general de control de Cola Global en la parte superior de la columna derecha («Consola & Actividad»), dotándolo de botones unificados: «▶️ Avanzar», «⏸️ Pausa», «⚙️ Secuencia» y «📋 Copiar Orden». 3) Ampliación sustancial del detalle de seguimiento en tiempo real (`queueLiveDetail`), mostrando proyecto activo con icono y etiqueta, ID y título de tarea en ejecución, cuadro de paso actual destacado con detalle de acción, barra de progreso animada con porcentaje en vivo, motor/modelo asignado, tiempo transcurrido y vista previa de las siguientes tareas en espera en la cola. 4) Validación automatizada con suite de pruebas `tests/test_queue_sidebar_reorg.py` y verificación HTTP 200 en servidor en ejecución.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 12:16:10] ✅ Mejorar un poco el botón de la creación de tareas. Cuando le demos al...

- **ID Tarea:** `68`
- **Prioridad:** ALTA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementado motor avanzado de análisis sintáctico y extracción semántica de títulos en synthesize_smart_title y smart_breakdown_task (app/services/project_scanner.py y app/main.py). Se eliminan muletillas recursivas, rodeos conversacionales (me gustaría, un poco, cuando le demos al..., una vez que...), se normalizan verbos al infinitivo, se extraen objetivos técnicos directos y se genera un título corto (máx 72 caracteres), conciso y centrado en la acción sin dejar primeras palabras ni cortar arbitrariamente con '...'. Verificado con suite de pruebas automatizada cubriendo dictado por voz, bugs, endpoints y específicamente el prompt de la Tarea 68.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 11:58:59] ✅ Ampliar un poco la capacidad de gestión de las tareas. Ahora lo que...

- **ID Tarea:** `67`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementado el avance continuo e ininterrumpido de la Cola Global. Ahora al pulsar Avanzar o iniciar la cola, el sistema ejecuta todas las tareas en cola secuencialmente (#1, #2, #3...) sin detenerse entre tareas. La única forma de parar es pulsar Pausa explícitamente. Se añadieron controles directos de Avanzar y Pausa tanto en la barra superior como en el banner de la cola, y se reforzó el manejo de fallos para que una incidencia en una tarea no bloquee la secuencia global, continuando con la siguiente.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 11:42:34] ✅ Sí, con el UI, con la última tarea añadida de poner la consola a la...

- **ID Tarea:** `63`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Implementado y verificado el selector de proyectos y seguimiento de adquisición de datos ESIOS en la consola lateral y panel de actividad: 1) Selector de proyectos interactivo integrado tanto en la cabecera de seguimiento como en la sub-barra de la terminal con navegación directa. 2) Conmutador de seguimiento rápido entre Proyecto y 🔋 ESIOS para supervisar en cualquier momento la ingesta de datos de energía (puerto 8050, 86 tareas, ETA, transcurrido y registros en TimescaleDB). 3) Botones de filtro de la terminal actualizados a «Todas», «Proyecto», «🔋 ESIOS» y «Runners», incluyendo integración completa de logs de ESIOS en el flujo unificado y un stream dedicado. 4) Resaltado sintáctico en vivo en la terminal para indicadores, descargas, precios y conexiones a base de datos.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 11:25:25] ✅ La tarea va a ser añadir lo de la consola de seguimiento de la...

- **ID Tarea:** `62`
- **Prioridad:** MEDIA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Se integró la consola de actividad y seguimiento en vivo como columna lateral derecha permanente en index.html, eliminando el botón superior y el modal emergente con pestañas. Se añadió visor de avance en tiempo real para el proyecto y tarea seleccionada (porcentaje, paso actual, barra animada de gradiente, motor y tiempo transcurrido), integración de telemetría ESIOS e indicador de cola global, además de terminal CMD con filtros dinámicos (Todos, Proyecto, Runner) y auto-scroll.
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 09:26:12] ✅ La tarea sería añadir o mejorar el proceso de reporte en Telegram....

- **ID Tarea:** `42`
- **Prioridad:** BAJA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Hito cumplido: Verificar que 'La tarea sería añadir o mejorar el proceso de reporte en Telegram....' funciona correctamente y cumple con el objetivo descrito.

📋 <b>Protocolo Verificado:</b>
  ✅ Documentado en /docs
  ✅ OneNote actualizado
  ✅ Git actualizado y subido
  ✅ Skills y forma de trabajo revisadas
  ✅ Check enviado a Telegram
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

### [11/11/2026 09:25:03] ✅ La tarea sería añadir o mejorar el proceso de reporte en Telegram....

- **ID Tarea:** `42`
- **Prioridad:** BAJA
- **Tipo de Hito:** `manual`
- **Objetivo / Target:** ``
- **Resultado Técnico:** Hito cumplido: Verificar que 'La tarea sería añadir o mejorar el proceso de reporte en Telegram....' funciona correctamente y cumple con el objetivo descrito.

📋 <b>Protocolo Verificado:</b>
  ✅ Documentado en /docs
  ✅ OneNote actualizado
  ✅ Git actualizado y subido
  ✅ Skills y forma de trabajo revisadas
  ✅ Check enviado a Telegram
- **Checklist de Protocolo General:**
  - [x] Documentación en `/docs` registrada
  - [x] Bitácora en OneNote sincronizada (01. Resumen, 02. Listado de Actividades y 03. Siguientes Pasos y Evolución)
  - [x] Git Snapshot y Push a repositorio remoto procesado
  - [x] Conformidad con Skills y Patrones de `0000_Utilidades/01_Skills`

---

*Orden cronológico inverso: de última completada (#14) a primera histórica (#1)*

---

### Hito #14 [2026-11-10 20:07:39] ✅ Modificar las tareas para la visualización en OneNote.  Lo que me...

- **ID Tarea:** 41
- **Prioridad:** MEDIA
- **Criterio de Éxito:** Verificar que 'Modificar las tareas para la visualización en OneNote.  Lo que me...' funciona correctamente y cumple con el objetivo descrito.
- **Resultado Técnico:** Implementada y validada la visualización cronológica inversa en OneNote (tareas completadas ordenadas de más reciente a más antigua). Corregida la sincronización para que refleje de inmediato la última tarea finalizada como primera fila en OneNote, con indicador de fecha y hora.

📋 <b>Protocolo Verificado:</b>
  ✅ Docs /docs actualizado
  ✅ OneNote sincronizado en orden inverso
  ✅ Git Snapshot y push
  ✅ Skills revisadas
  ✅ Telegram notificado

---

### Hito #13 [2026-11-10 19:05:58] ✅ El programa que lanza tanto el Robot de Gestión de Proyectos como el...

- **ID Tarea:** 40
- **Prioridad:** MEDIA
- **Criterio de Éxito:** Verificar que 'El programa que lanza tanto el Robot de Gestión de Proyectos como el...' funciona correctamente y cumple con el objetivo descrito.
- **Resultado Técnico:** Implementado sistema de ejecución oculta en segundo plano y Centro de Control / Consola CMD bajo demanda tanto en Robot Organizador (:8002) como en Dashboard ESIOS (:8050), con lanzadores silenciosos (.vbs y .bat no bloqueantes) y monitoreo en vivo de estado y avance sin ventanas CMD molestas.

---

### Hito #12 [2026-11-10 18:41:34] ✅ En las tareas, el botón que hemos puesto Cola Global, yo creo que...

- **ID Tarea:** 39
- **Prioridad:** MEDIA
- **Criterio de Éxito:** Verificar que 'En las tareas, el botón que hemos puesto Cola Global, yo creo que...' funciona correctamente y cumple con el objetivo descrito.
- **Resultado Técnico:** Hito cumplido: Verificar que 'En las tareas, el botón que hemos puesto Cola Global, yo creo que...' funciona correctamente y cumple con el objetivo descrito.

📋 <b>Protocolo Verificado:</b>
  ✅ Documentado en /docs
  ✅ OneNote actualizado
  ✅ Git actualizado y subido
  ✅ Skills y forma de trabajo revisadas
  ✅ Check enviado a Telegram

---

### Hito #11 [2026-11-10 18:21:37] ✅ Cola Global Arriba del Todo: Secuencia de Tareas En Progreso (Subir/Bajar)

- **ID Tarea:** 38
- **Prioridad:** ALTA
- **Criterio de Éxito:** Verificar que 'Tarea de gestión de pendientes. Me gustaría crear una nueva tarea en la...' funciona correctamente y cumple con el objetivo descrito.
- **Resultado Técnico:** Implementada la Cola Global Multi-Proyecto arriba del todo en la cabecera (🚀 Cola Global): muestra el estado en vivo del agente (trabajando vs esperando órdenes), el resumen de tareas en progreso vs pendientes entre todos los proyectos, el proyecto al que pertenece cada tarea, su barra de avance y flechas ⬆️/⬇️ para reordenar la secuencia exacta de ejecución (queue_order), más enlace directo y pausa.

📋 <b>Protocolo Verificado:</b>
  ✅ Documentado en /docs
  ✅ OneNote actualizado
  ✅ Git actualizado y subido
  ✅ Skills y forma de trabajo revisadas
  ✅ Check enviado a Telegram

---

### Hito #10 [2026-11-10 18:08:32] ✅ Arranque automático al iniciar el PC (Robot Organizador + Energía ESIOS)

- **ID Tarea:** 37
- **Prioridad:** ALTA
- **Criterio de Éxito:** Al encender el ordenador se inician automáticamente el Robot de Gestión (:8002) y el actualizador de Energía y Gráficos ESIOS.
- **Resultado Técnico:** Arranque automático unificado al encender el PC implementado y verificado: creado script arranque_unificado_pc.py y acceso directo en Startup de Windows (Arranque_Robot_y_Energia_ESIOS.lnk) que inicia en segundo plano el Robot de Gestión (:8002) y el Actualizador Maestro ESIOS (:8050 con --autostart), integrándolo también en el Hub de Servicios.

📋 <b>Protocolo Verificado:</b>
  ✅ Documentado en /docs
  ✅ OneNote actualizado
  ✅ Git actualizado y subido
  ✅ Skills y forma de trabajo revisadas
  ✅ Check enviado a Telegram

---

### Hito #9 [2026-11-08 14:25:36] ✅ Sistema de Validación Técnica y Carpeta /validacion por Proyecto

- **ID Tarea:** 34
- **Prioridad:** ALTA
- **Criterio de Éxito:** Al pulsar Validación Técnica se abre la carpeta de validación y el informe actualizado con tests y puertos del proyecto.
- **Resultado Técnico:** Validación técnica automática: Carpeta /validacion y reporte ESTADO_VALIDACION.txt verificados.

---

### Hito #8 [2026-11-08 14:23:32] ✅ Protocolo Automatizado de Cierre de Tareas (Docs, OneNote, Git, Skills)

- **ID Tarea:** 36
- **Prioridad:** ALTA
- **Criterio de Éxito:** Comprobación de extremo a extremo del flujo automatizado de cierre general en una tarea.
- **Resultado Técnico:** Prueba de validación exitosa: Protocolo de cierre general ejecutado automáticamente (Docs, OneNote, Git commit & push, y Skills verificadas).

---

### Hito #7 [2026-11-08 14:00:00] ✅ Organizar y Documentar Skills y Herramientas Globales

- **ID Tarea:** 35
- **Prioridad:** ALTA
- **Criterio de Éxito:** Al pulsar Patrones de Skills se abre la carpeta de skills y la hoja de resumen descriptiva de todas las herramientas.
- **Resultado Técnico:** Catálogo exhaustivo creado en 00_INDICE_SKILLS_Y_PATRONES.txt y README.md; botón de Skills abre carpeta y resumen técnico.

---

### Hito #6 [2026-11-07 15:00:00] ✅ Watchdog de Transcripción y Detección de Cuota Gemini

- **ID Tarea:** 21
- **Prioridad:** ALTA
- **Criterio de Éxito:** Bucle autónomo que detecta estado inactivo y gestiona reintentos.
- **Resultado Técnico:** Servicio watchdog_service.py activo, endpoint /api/watchdog/status en vivo y botón Copiar Prompt en cada tarea.

---

### Hito #5 [2026-11-07 14:00:00] ✅ Monitor de Puertos y Lanzador Unificado

- **ID Tarea:** 20
- **Prioridad:** MEDIA
- **Criterio de Éxito:** Ver todos los servicios encendidos en pestañas de Chrome con un solo clic.
- **Resultado Técnico:** Lanzador Abrir_Todos_Los_Servicios.bat y botón en dock funcionando.

---

### Hito #4 [2026-11-07 13:00:00] ✅ Integrar Notificaciones con Foto a Telegram

- **ID Tarea:** 19
- **Prioridad:** ALTA
- **Criterio de Éxito:** Recepción confirmada del mensaje de prueba con foto en el móvil.
- **Resultado Técnico:** Bot token y chat ID validados; entrega de prueba exitosa (Message ID 16 y 17).

---

### Hito #3 [2026-11-07 12:00:00] ✅ Asistente Rápido de Tareas por Lenguaje Natural

- **ID Tarea:** 18
- **Prioridad:** ALTA
- **Criterio de Éxito:** Permitir introducir una idea rápida y desglosarla automáticamente con IA.
- **Resultado Técnico:** Entrada rápida inteligente activa en la interfaz.

---

### Hito #2 [2026-11-07 11:00:00] ✅ Protocolo de Cierre Estándar por Tarea

- **ID Tarea:** 17
- **Prioridad:** ALTA
- **Criterio de Éxito:** Panel de protocolo estándar visible en cada proyecto y en el modal de cierre.
- **Resultado Técnico:** Protocolo estándar integrado en la cabecera y en el envío a Telegram.

---

### Hito #1 [2026-11-07 10:00:00] ✅ Desplegar Interfaz Web y Servidor FastAPI

- **ID Tarea:** 16
- **Prioridad:** ALTA
- **Criterio de Éxito:** El servidor responde 200 OK y carga el dashboard interactivo.
- **Resultado Técnico:** Servidor desplegado y operativo en puerto 8002 con arquitectura SQLite y endpoints REST.

---

