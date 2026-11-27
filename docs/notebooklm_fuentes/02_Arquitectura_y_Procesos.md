# Arquitectura del Proceso — Robot de Gestión de Proyectos

> Revisado automáticamente por el Protocolo Centralizado (JARVIS + NotebookLM).
> **Última revisión:** 27/11/2026 11:40 · **Categoría:** Orquestación General · **Servicio:** Puerto `:8002` (http://localhost:8002) · **Avance:** 35/35 tareas.

## Esquema Visual del Proceso

```mermaid
flowchart TD
    START(["🚀 Inicio · Robot de Gestión de Proyectos"])
    P1["Paso 1: Escaneo multi-proyecto y gestión de backlog — [03_Gestion_Proyecto]"]
    START --> P1
    P2["Paso 2: Cola Global y control de avance (20/50/80/100%) — [03_Gestion_Proyecto]"]
    P1 --> P2
    P3["Paso 3: Sincronización automática con OneNote — [02_OneNote_Management]"]
    P2 --> P3
    P4["Paso 4: Revisión de Arquitectura del Proceso y Sincronización NotebookLM — [04_NotebookLM_Antigravity, 03_Gestion_Proyecto]"]
    P3 --> P4
    P5["Paso 5: Alertas Telegram y Hub de Servicios Locales — [02_n8n_Antigravity]"]
    P4 --> P5
    END_NODE(["✅ Cierre y Protocolo Centralizado (Docs · OneNote · NotebookLM · Git · Telegram)"])
    P5 --> END_NODE
```

## Desglose de Etapas, Componentes y Skills

| Paso | Descripción | Componentes / Archivos | Skills |
| :--- | :--- | :--- | :--- |
| **Paso 1: Escaneo multi-proyecto y gestión de backlog** | Centraliza proyectos, protocolos estándar (6 pasos) y tareas secuenciales con hitos verificables. | `app/services/project_scanner.py, app/database.py` | `03_Gestion_Proyecto` |
| **Paso 2: Cola Global y control de avance (20/50/80/100%)** | Orquesta la ejecución de tareas en cola y controla los hitos del ciclo de vida. | `app/services/execution_queue.py, app/services/queue_runner.py` | `03_Gestion_Proyecto` |
| **Paso 3: Sincronización automática con OneNote** | Actualiza '01. Resumen del Proyecto' y '02. Listado de Actividades' vía Microsoft Graph API. | `app/services/task_protocol.py` | `02_OneNote_Management` |
| **Paso 4: Revisión de Arquitectura del Proceso y Sincronización NotebookLM** | Regenera `docs/ARQUITECTURA_PROCESO.md` con el esquema visual Mermaid, consolida documentación/procesos/hitos (sin código fuente) y sincroniza el cuaderno de NotebookLM del proyecto al cerrar cada tarea. | `0000_Utilidades/04_NotebookLM/sync_notebooklm_proyectos.py, app/services/task_protocol.py, app/services/milestone_checker.py` | `04_NotebookLM_Antigravity, 03_Gestion_Proyecto` |
| **Paso 5: Alertas Telegram y Hub de Servicios Locales** | Envía resúmenes con capturas a Telegram y monitoriza/arranca los puertos del ecosistema. | `app/services/telegram_service.py, app/services/service_hub.py` | `02_n8n_Antigravity` |

## Infografía / Esquema Gráfico (NotebookLM)

![Arquitectura del Proceso](arquitectura_proceso.jpg)

<!-- NOTAS_MANUALES_ARQUITECTURA -->
## Notas de Arquitectura y Decisiones

- Este documento se regenera desde `docs/PROCESO_PROYECTO.md` en cada cierre de tarea y se sincroniza con el cuaderno de NotebookLM del proyecto.


---

# Mapa de Proceso Original (docs/PROCESO_PROYECTO.md)

# Mapa de Proceso — RobotOrganizador

> Documento vivo estándar del proyecto (`docs/PROCESO_PROYECTO.md`).
> Última actualización: 27/11/2026 11:15. Se actualiza cada vez que cambian los pasos, programas o skills implicadas.

## Paso 1: Escaneo multi-proyecto y gestión de backlog
- **Descripción:** Centraliza proyectos, protocolos estándar (6 pasos) y tareas secuenciales con hitos verificables.
- **Programas / Archivos:** `app/services/project_scanner.py, app/database.py`
- **Skills utilizadas:** `03_Gestion_Proyecto`

## Paso 2: Cola Global y control de avance (20/50/80/100%)
- **Descripción:** Orquesta la ejecución de tareas en cola y controla los hitos del ciclo de vida.
- **Programas / Archivos:** `app/services/execution_queue.py, app/services/queue_runner.py`
- **Skills utilizadas:** `03_Gestion_Proyecto`

## Paso 3: Sincronización automática con OneNote
- **Descripción:** Actualiza '01. Resumen del Proyecto' y '02. Listado de Actividades' vía Microsoft Graph API.
- **Programas / Archivos:** `app/services/task_protocol.py`
- **Skills utilizadas:** `02_OneNote_Management`

## Paso 4: Revisión de Arquitectura del Proceso y Sincronización NotebookLM
- **Descripción:** Regenera `docs/ARQUITECTURA_PROCESO.md` con el esquema visual Mermaid, consolida documentación/procesos/hitos (sin código fuente) y sincroniza el cuaderno de NotebookLM del proyecto al cerrar cada tarea.
- **Programas / Archivos:** `0000_Utilidades/04_NotebookLM/sync_notebooklm_proyectos.py, app/services/task_protocol.py, app/services/milestone_checker.py`
- **Skills utilizadas:** `04_NotebookLM_Antigravity, 03_Gestion_Proyecto`

## Paso 5: Alertas Telegram y Hub de Servicios Locales
- **Descripción:** Envía resúmenes con capturas a Telegram y monitoriza/arranca los puertos del ecosistema.
- **Programas / Archivos:** `app/services/telegram_service.py, app/services/service_hub.py`
- **Skills utilizadas:** `02_n8n_Antigravity`
