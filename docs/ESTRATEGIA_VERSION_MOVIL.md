# Estrategia para Usar el Robot Organizador desde el Móvil (Versión Móvil Reducida)

> **Proyecto:** Robot de Gestión de Proyectos (`2026_Proyecto_RobotOrganizador` / JARVIS)  
> **Tarea de referencia:** #243 — *Al final yo lo que necesito es esto, lo de crear las tareas*  
> **Objetivo:** Definir una estrategia sencilla, mantenible y cómoda para gestionar tareas con ayuda de IA, ver la secuencia de la cola global, pulsar «Avanzar» y seguir el progreso desde un smartphone, sin depender del Escritorio Remoto (donde todo se ve demasiado pequeño).

---

## 1. Diagnóstico de la Situación Actual

Tras revisar el código real del Robot Organizador y la infraestructura ya configurada en el ecosistema (`2026_Proyecto_Remoto`), el escenario actual es mucho mejor de lo que parece: **ya tienes el 85% de la infraestructura lista**.

### ¿Por qué hoy se ve pequeño e incómodo en el móvil?
1. **Conexión actual por Escritorio Remoto (RDP):** Te obliga a ver un monitor completo de escritorio (1920×1080) encogido en una pantalla de ~6 pulgadas, haciendo zoom y arrastrando para pulsar botones pequeños.
2. **Interfaz web actual pensada para escritorio:** `app/templates/index.html` + `app/static/css/style.css` (~2.300 líneas, con un único `@media (max-width: 720px)`) está diseñada como un centro de mando multi-panel (sidebar de proyectos, cola, consola CMD/actividad, monitor de servicios, Watchdog, ESIOS, etc.).
3. **Detalle técnico clave detectado en el arranque local:** Tanto `arranque_unificado_pc.py` como `lanzador_escritorio.py` inician el servidor con `--host 127.0.0.1 --port 8002` (igual que el valor por defecto en `run_uvicorn_hidden.py`). Al escuchar únicamente en `127.0.0.1`, el móvil no puede abrir directamente la web del Robot Organizador por red local ni por Tailscale aunque estén en la misma red.

### ¿Qué YA tienes funcionando y podemos aprovechar?
- **Red privada segura (Tailscale):** Ya documentada y configurada en `2026_Proyecto_Remoto` (`100.84.60.82` / `tail371773.ts.net` fuera de casa y `192.168.1.238` en Wi-Fi local), cifrada de extremo a extremo sin abrir puertos en el router.
- **API REST completa en FastAPI (`app/main.py`, puerto `8002`):** Ya existen todos los endpoints exactos que necesitas desde el móvil:
  - **Crear tareas con IA:** `POST /api/tasks/smart-create`, `POST /api/tasks/analyze-decomposition`, `POST /api/tasks/decompose`, `POST /api/tasks/smart-breakdown`, `POST /api/tasks`.
  - **Ver y reordenar la secuencia (Cola Global):** `GET /api/queue`, `POST /api/queue/{task_id}/move/{direction}`.
  - **Darle a avanzar / controlar ejecución:** `POST /api/queue/run`, `POST /api/queue/advance`, `POST /api/queue/pause`, `POST /api/queue/stop`, `POST /api/tasks/{task_id}/launch`.
  - **Ver cómo avanzan las tareas:** `GET /api/queue/runner-status`, `GET /api/projects`, `GET /api/projects/{project_id}/tasks`, `GET /api/tasks/{task_id}`, `GET /api/watchdog/status`.
- **Base PWA ya iniciada:** Ya existe `app/static/manifest.json` (`display: "standalone"`).
- **Notificaciones Telegram ya operativas:** El bot (`@Bot2_Video_bot`) ya te avisa en el móvil en cada hito (20%, 50%, 80%, 100%).

---

## 2. Qué Debe Tener la Versión Móvil (Alcance Mínimo y Enfocado)

Para que sea realmente cómoda en el móvil, **no debe ser una copia encogida del escritorio**, sino un «mando a distancia» minimalista con **4 únicas funciones clave**:

1. **Crear tareas con ayuda de la IA:**
   - Elegir proyecto en un selector grande.
   - Escribir o **dictar por voz** (usando el micrófono nativo del teclado del móvil) la idea de la tarea.
   - Botón grande **«✨ Crear con IA»** (llama a `POST /api/tasks/smart-create` o `POST /api/tasks/analyze-decomposition` si la tarea es grande y conviene dividirla en subtareas).
2. **Ver la secuencia (Cola Global):**
   - Lista vertical limpia en tarjetas grandes con el orden exacto de ejecución (`GET /api/queue`).
   - Botones táctiles `⬆` / `⬇` para reordenar prioridades (`POST /api/queue/{task_id}/move/{direction}`).
3. **Darle a avanzar / controlar la cola:**
   - Barra de acciones principales con botones grandes (mínimo `48px` de altura): **▶ Avanzar / Ejecutar Cola** (`POST /api/queue/advance` / `POST /api/queue/run`), **⏸ Pausar** (`POST /api/queue/pause`) y **⏹ Detener** (`POST /api/queue/stop`).
4. **Ver cómo avanzan las tareas en tiempo real:**
   - Tarjeta fija superior de «Tarea en curso» con barra de progreso (`20% → 50% → 80% → 100%`), etapa actual (`plan`, `development`, `validation`, `completed`), texto del último paso y refresco automático cada 4 segundos (`GET /api/queue/runner-status`).

> Todo lo demás (consola CMD detallada, logs largos, editor de protocolos, monitor ESIOS, gestión avanzada de servicios) se queda en la versión de escritorio (`/`).

---

## 3. Comparativa de Alternativas Técnicas

| Opción | En qué consiste | Pros | Contras | Esfuerzo | Veredicto |
|---|---|---|---|---|---|
| **A. Vista dedicada `/mobile` (PWA instalable en el mismo FastAPI `:8002`)** | Nueva plantilla ligera `app/templates/mobile.html` servida en `http://<IP-Tailscale>:8002/mobile`, instalable con «Añadir a pantalla de inicio» (icono propio, pantalla completa sin barra del navegador). | Reutiliza el 100% de la API actual; **0 servidores nuevos**; funciona en Android e iPhone; botones grandes diseñados para el pulgar; dictado por voz nativo; actualización instantánea al editar código en el PC. | Requiere cambiar `--host 127.0.0.1` a `0.0.0.0` (solo accesible en LAN/Tailscale) y tener Tailscale encendido en el móvil fuera de casa. | **Bajo (1-2 tareas cortas)** | **✅ RECOMENDADA (Solución Principal)** |
| **B. Bot de Telegram interactivo / Mini App** | Ampliar el bot actual (vía n8n o polling Python) para aceptar comandos/notas de voz (`/nueva`, `/cola`, `/avanzar`, `/estado`) y botones inline. | Cero cambio de app si ya estás en Telegram; ideal para dictar una tarea por nota de voz caminando. | Peor para ver una lista visual y reordenar la cola; requiere configurar receptor de webhooks/polling bidireccional. | **Medio** | **⭐ COMPLEMENTO IDEAL (Fase posterior)** |
| **C. Hacer responsive la web actual (`index.html`)** | Añadir muchas reglas CSS `@media` a las 2.300 líneas de `style.css` para ocultar paneles en móvil. | Una sola URL (`/`). | `index.html` tiene demasiada complejidad de escritorio; fácil romper el diseño desktop al tocar CSS; carga innecesaria en el móvil. | **Medio-Alto** | **❌ Descartada como principal** |
| **D. App nativa móvil (Flutter / React Native / Swift / Kotlin)** | Desarrollar una app independiente para instalar en iOS/Android. | Sensación 100% nativa. | Sobredimensionada; mantener dos proyectos; en iOS obliga a cuenta de Apple Developer (99 €/año) o reinstalar cada 7 días. | **Muy Alto** | **❌ Descartada** |

---

## 4. Arquitectura Recomendada (Estrategia Híbrida Pragmática)

La estrategia ganadora combina **sencillez máxima** con **cero fricción diaria**:

1. **Capa de red (ya existente):** Tailscale activo en PC y móvil (`100.84.60.82:8002`) + Wi-Fi local en casa (`192.168.1.238:8002`). Sin abrir puertos públicos en el router ni exponer el servidor a Internet.
2. **Capa de interfaz móvil (nueva ruta `/mobile`):** Una PWA dedicada ultraligera servida por el propio FastAPI en `:8002/mobile`, con icono en la pantalla de inicio del móvil («JARVIS Móvil»).
3. **Capa de avisos (ya existente):** Telegram sigue notificándote los hitos 20/50/80/100% y el cierre, de modo que no tienes que estar mirando la pantalla todo el rato.

```mermaid
flowchart LR
    M["📱 Móvil (PWA 'JARVIS Móvil')"] -->|"Red privada cifrada\nTailscale / Wi-Fi"| API["🖥️ FastAPI :8002\n(--host 0.0.0.0)"]
    API -->|"/mobile"| UI["Vista Mobile-First\n3 pestañas: Crear · Cola · En Curso"]
    UI -->|"POST /api/tasks/smart-create\nPOST /api/tasks/analyze-decomposition"| IA["✨ Creación / Desglose IA"]
    UI -->|"GET /api/queue\nPOST /api/queue/advance"| Q["⚡ Queue Runner\n(Cola Global)"]
    Q -->|"Hitos 20/50/80/100%"| TG["📩 Bot Telegram\n(@Bot2_Video_bot)"]
    TG -->|"Notificación push"| M
```

### Diseño de Pantallas Propuesto (Navegación Inferior de 3 Pestañas)

```text
+-----------------------------------+
|  🤖 JARVIS Móvil    [● En línea]  |
+-----------------------------------+
|  ⚡ EN CURSO (#243 · 50%)         |
|  [==========----------]           |
|  Desarrollo: redactando estrategia|
|  [ ▶ Avanzar ] [ ⏸ Pausar ]      |
+-----------------------------------+
|                                   |
|  (Contenido de la pestaña activa) |
|                                   |
|  • Pestaña 1 "➕ Crear":          |
|    - Selector grande de proyecto  |
|    - Caja texto / dictado por voz |
|    - Toggle "Desglosar con IA"    |
|    - Botón grande "Crear Tarea"   |
|                                   |
|  • Pestaña 2 "📋 Cola":           |
|    - Tarjetas en orden secuencial |
|    - Estado + botones ⬆ ⬇ ▶       |
|                                   |
|  • Pestaña 3 "📊 Avance":         |
|    - Progreso detallado 20/50/80% |
|    - Estado Watchdog / Cuota IA   |
|    - Últimas tareas completadas   |
|                                   |
+-----------------------------------+
|  [ ➕ Crear ] [ 📋 Cola ] [ 📊 ]  |
+-----------------------------------+
```

### Consideración de Seguridad (Simple y Suficiente)
- Al conectar mediante **Tailscale**, el tráfico viaja cifrado (WireGuard) únicamente entre tus dispositivos autorizados.
- En el Firewall de Windows solo se permite el puerto `8002` para perfil **Privado** (Wi-Fi de casa) y la interfaz de **Tailscale** (nunca redes públicas).
- Si en el futuro quisieras abrir acceso fuera de Tailscale (por ejemplo vía Cloudflare Tunnel), se añadiría un PIN o token sencillo en cabecera/cookie antes de exponer nada.

---

## 5. Hoja de Ruta de Implementación (Fases Listas para Ejecutar)

Esta estrategia está pensada para ejecutarse en **4 fases pequeñas e independientes** que puedes lanzar como tareas secuenciales en el propio Robot Organizador:

### Fase 1 — Habilitar acceso en red local y Tailscale (10 min)
- Cambiar `--host 127.0.0.1` por `--host 0.0.0.0` en `arranque_unificado_pc.py`, `lanzador_escritorio.py` y el valor por defecto de `run_uvicorn_hidden.py`.
- Confirmar regla de Firewall de Windows para el puerto TCP `8002` en red privada / Tailscale (ya existe `habilitar_acceso_tablet.bat` en `2026_Proyecto_Remoto`).
- **Validación:** Abrir `http://100.84.60.82:8002/api/projects` desde el navegador del móvil y recibir el JSON de proyectos.

### Fase 2 — Crear la vista Mobile-First `/mobile` (Núcleo MVP)
- Añadir ruta `@app.get("/mobile", response_class=HTMLResponse)` en `app/main.py`.
- Crear `app/templates/mobile.html`, `app/static/css/mobile.css` y `app/static/js/mobile.js` (ligeros, sin tocar `index.html` ni romper el escritorio).
- Conectar directamente a los endpoints ya existentes:
  - Creación IA: `/api/projects`, `/api/tasks/smart-create`, `/api/tasks/analyze-decomposition`, `/api/tasks/decompose`.
  - Cola y secuencia: `/api/queue`, `/api/queue/{task_id}/move/{direction}`.
  - Control y avance: `/api/queue/advance`, `/api/queue/pause`, `/api/queue/stop`, `/api/queue/runner-status`.
- **Validación:** Crear una tarea con IA, verla aparecer en la cola, moverla y pulsar «Avanzar» desde el móvil (o emulador móvil 390×844px).

### Fase 3 — Convertir `/mobile` en PWA Instalable
- Crear `app/static/manifest-mobile.json` con `"start_url": "/mobile"` y `"display": "standalone"` enlazado desde `mobile.html`.
- Añadir metaetiquetas iOS/Android (`apple-mobile-web-app-capable`, `viewport` optimizado, tema oscuro `#0f172a`) y auto-refresco inteligente (polling cada 4 segundos pausado cuando la pestaña está en segundo plano).
- **Validación:** Pulsar «Añadir a pantalla de inicio» en Chrome (Android) o Safari (iOS) y abrir «JARVIS Móvil» a pantalla completa como una app nativa.

### Fase 4 (Opcional / Plus) — Atajos Rápidos por Telegram
- Añadir en n8n o en el servicio de Telegram comandos rápidos (`/cola`, `/avanzar`, `/crear <texto>`) para operar incluso sin abrir la PWA, por ejemplo dictando una nota de voz.

---

## 6. Recomendación Final

**Empieza por las Fases 1 + 2 + 3 (PWA `/mobile` sobre Tailscale).**  
Es la opción con **mejor relación sencillez / resultado**:
- No instalas ni mantienes ninguna app nativa ni servidores nuevos.
- Dejas de pelear con el Escritorio Remoto diminuto.
- Tienes un icono en tu móvil que se abre a pantalla completa con botones grandes para exactamente lo que necesitas: **crear tareas con IA, ver la secuencia, darle a avanzar y seguir el progreso en vivo**.
