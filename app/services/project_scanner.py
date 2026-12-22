import os
import re
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from app.database import get_db_connection

BASE_PROJECTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

DEFAULT_PROTOCOL_ITEMS = [
    {
        "item_key": "docs",
        "title": "1. Documentación en /docs",
        "description": "El cambio y las decisiones quedan explicados en la carpeta docs/ (REGISTRO_HITOS.md y PROCESO_PROYECTO.md).",
        "order_index": 1
    },
    {
        "item_key": "onenote",
        "title": "2. OneNote / Bitácora Actualizada",
        "description": "Páginas 01. Resumen del Proyecto, 02. Cambios Introducidos, 03. Notas y Mejoras Propuestas y 04+ Notas numeradas consistentes en OneNote.",
        "order_index": 2
    },
    {
        "item_key": "notebooklm",
        "title": "3. NotebookLM y Arquitectura del Proceso",
        "description": "Esquema visual docs/ARQUITECTURA_PROCESO.md revisado y fuentes del cuaderno de NotebookLM sincronizadas.",
        "order_index": 3
    },
    {
        "item_key": "git",
        "title": "4. Git Actualizado y Subido a GitHub",
        "description": "Commit limpio realizado en local y subido exitosamente con git push a GitHub.",
        "order_index": 4
    },
    {
        "item_key": "skills",
        "title": "5. Skills y Forma de Trabajo Revisadas",
        "description": "Revisión de directrices, estándares y patrones aplicados de 0000_Utilidades/01_Skills.",
        "order_index": 5
    },
    {
        "item_key": "telegram",
        "title": "6. Check y Envío a Telegram",
        "description": "Paso final: enviar la confirmación de la revisión y verificación al canal de Telegram.",
        "order_index": 6
    }
]

DEFAULT_PROJECTS = [
    {
        "id": "gestion_proyectos",
        "name": "Proyecto Gestión",
        "folder_name": "2026_Proyecto_RobotOrganizador",
        "category": "Orquestación General",
        "icon": "🤖",
        "color": "#8b5cf6",
        "port": 8002,
        "url": "http://localhost:8002",
        "order_index": 0,
        "description": "Centro de Mando, Gestión de Tareas Multi-Proyecto, Protocolos y Notificaciones Telegram",
        "tasks": [
            {
                "title": "Desplegar Interfaz Web y Servidor FastAPI",
                "description": "Servidor en puerto 8002 con panel visual moderno para planificación y control de tareas.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "http_200",
                "milestone_target": "http://127.0.0.1:8002",
                "milestone_description": "El servidor responde 200 OK y carga el dashboard interactivo.",
                "milestone_result": "Servidor desplegado y operativo en puerto 8002 con arquitectura SQLite y endpoints REST."
            },
            {
                "title": "Protocolo de Cierre Estándar por Tarea",
                "description": "Checklist de verificación post-tarea: Documentación en /docs, OneNote, Git, Skills y Validación.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Panel de protocolo estándar visible en cada proyecto y en el modal de cierre.",
                "milestone_result": "Protocolo estándar integrado en la cabecera y en el envío a Telegram."
            },
            {
                "title": "Asistente Rápido de Tareas por Lenguaje Natural",
                "description": "Creación de tareas en 1 sola frase o dictado de voz sin formularios pesados.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Permitir introducir una idea rápida y desglosarla automáticamente con IA.",
                "milestone_result": "Entrada rápida inteligente activa en la interfaz."
            },
            {
                "title": "Integrar Notificaciones con Foto a Telegram",
                "description": "Configuración del bot @Bot2_Video_bot para reportar cada check completado con imagen y comentario.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Recepción confirmada del mensaje de prueba con foto en el móvil.",
                "milestone_result": "Bot token y chat ID validados; entrega de prueba exitosa (Message ID 16 y 17)."
            },
            {
                "title": "Monitor de Puertos y Lanzador Unificado",
                "description": "Detección en tiempo real de servicios activos (8000, 8001, 8002, 3000, 5678) y botón 'Abrir Todo'.",
                "priority": "media",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Ver todos los servicios encendidos en pestañas de Chrome con un solo clic.",
                "milestone_result": "Lanzador Abrir_Todos_Los_Servicios.bat y botón en dock funcionando."
            },
            {
                "title": "Watchdog de Transcripción y Detección de Cuota Gemini",
                "description": "Monitorizar transcript.jsonl para pausar si Gemini agota cuota (429) y avanzar automáticamente.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "http_200",
                "milestone_target": "http://127.0.0.1:8002/api/watchdog/status",
                "milestone_description": "Bucle autónomo que detecta estado en transcript.jsonl, avisa a Telegram ante error 429 y genera prompts por tarea.",
                "milestone_result": "Servicio watchdog_service.py activo, endpoint /api/watchdog/status en vivo y botón Copiar Prompt en cada tarea."
            },
            {
                "title": "Sistema de Validación Técnica y Carpeta /validacion por Proyecto",
                "description": "Crear y abrir automáticamente la carpeta /validacion y el informe de estado y tests al pulsar en Validación Técnica.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "validacion/ESTADO_VALIDACION.txt",
                "milestone_description": "Al pulsar Validación Técnica se abre la carpeta de validación y el informe actualizado con tests y puertos del proyecto.",
                "milestone_result": "Carpeta /validacion creada y reporte ESTADO_VALIDACION.txt generado y abierto en editor y explorador."
            },
            {
                "title": "Organizar y Documentar Skills y Herramientas Globales",
                "description": "Inventario centralizado de Skills, Servidores MCP, Herramientas Globales y APIs compartidas en 0000_Utilidades/01_Skills y 04_Claves_Subcripciones_APIs con hoja de resumen descriptiva (00_INDICE_SKILLS_Y_PATRONES.txt).",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "D:\\OneDrive\\04_Desarrollo_proyectos\\0000_Utilidades\\01_Skills\\00_INDICE_SKILLS_Y_PATRONES.txt",
                "milestone_description": "Al pulsar Patrones de Skills se abre la carpeta de skills y la hoja de resumen descriptiva de todas las herramientas.",
                "milestone_result": "Catálogo exhaustivo creado en 00_INDICE_SKILLS_Y_PATRONES.txt y README.md; botón de Skills abre carpeta y resumen técnico."
            },
            {
                "title": "Protocolo Automatizado de Cierre de Tareas (Docs, OneNote, Git, Skills)",
                "description": "Al completar cualquier tarea de cualquier proyecto, se ejecuta automáticamente el protocolo de cierre: 1) Registro en docs/REGISTRO_HITOS.md, 2) Sincronización en OneNote (Resumen, Actividades y Siguientes Pasos), 3) Commit y Push a GitHub, 4) Revisión de Skills y 5) Alerta a Telegram.",
                "priority": "alta",
                "status": "in_progress",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Comprobación de extremo a extremo del flujo automatizado de cierre general en una tarea.",
                "milestone_result": ""
            }
        ]
    },
    {
        "id": "videos",
        "name": "Proyecto Videos",
        "folder_name": "2026_Proyecto_Videos",
        "category": "Producción Audiovisual",
        "icon": "🎬",
        "color": "#ec4899",
        "port": 8001,
        "url": "http://localhost:8001",
        "order_index": 1,
        "description": "Generación de Vídeos Cortos Narrativos a partir de Libros y Capítulos Literarios",
        "tasks": [
            {
                "title": "Plan de Producción y Arquitectura Human-in-the-Loop",
                "description": "Diseño del pipeline audiovisual para transformar capítulos literarios en vídeos verticales (9:16) con puntos de control y consistencia visual.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "docs/plan_proyecto.md",
                "milestone_description": "Documento de arquitectura y flujo de trabajo validado en /docs.",
                "milestone_result": "Arquitectura documentada en docs/plan_proyecto.md y README.md.",
                "completed_at": "2026-10-15T10:00:00"
            },
            {
                "title": "Extractor de Libros y Gestor de Proyectos Literarios",
                "description": "Implementación de document_parser.py (PDF, DOCX, TXT) y project_manager.py para organizar capítulos, personajes y escenarios.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "app/core/project_manager.py",
                "milestone_description": "Lectura de documentos y estructura de proyectos literarios operativa.",
                "milestone_result": "Módulos document_parser.py y project_manager.py integrados con biblioteca de proyectos.",
                "completed_at": "2026-10-20T12:30:00"
            },
            {
                "title": "Motor de Storyboard y Consistencia Visual (FLUX / DALL-E 3)",
                "description": "Desglose automático de capítulos en escenas (gancho, nudo, desenlace) e inyección de rasgos fijos del protagonista en cada prompt 9:16.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "app/core/script_generator.py",
                "milestone_description": "Generación de guion técnico e imágenes verticales consistentes.",
                "milestone_result": "Motores script_generator.py e image_engine.py operativos con soporte FLUX y DALL-E 3.",
                "completed_at": "2026-10-25T16:00:00"
            },
            {
                "title": "Locución Neuronal Multi-Motor (ElevenLabs, OpenAI y gTTS)",
                "description": "Integración de síntesis de voz de estudio con ElevenLabs y alternativa gratuita gTTS sin API Key.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "app/core/tts_engine.py",
                "milestone_description": "Generación de pistas de audio sincronizadas por escena.",
                "milestone_result": "Motor tts_engine.py validado con voces neuronales y fallback automático.",
                "completed_at": "2026-10-30T18:15:00"
            },
            {
                "title": "Renderizador FFmpeg con Efecto Ken Burns y Subtítulos",
                "description": "Montaje automático de vídeo vertical 1080x1920 con movimiento suave Ken Burns (zoom/paneo), audio y subtítulos quemados.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "app/core/video_renderer.py",
                "milestone_description": "Exportación de archivo MP4 final listo para TikTok, Reels y Shorts.",
                "milestone_result": "Renderizador video_renderer.py y ensamblar_video.py verificados con tests.",
                "completed_at": "2026-11-03T19:00:00"
            },
            {
                "title": "Verificar Servidor VideoStudio en Puerto 8001",
                "description": "Comprobar que FastAPI, la base de datos de libros/capítulos y el simulador móvil interactivo responden correctamente.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "http_200",
                "milestone_target": "http://127.0.0.1:8001",
                "milestone_description": "La página principal carga con el visor de proyectos de libros y generación de escenas.",
                "milestone_result": "Servidor 8001 activo y validado mediante navegador y suite test_api.py.",
                "completed_at": "2026-11-07T16:00:00"
            },
            {
                "title": "Alineación de Flujo Telegram para Aprobaciones Humanas",
                "description": "Integrar webhook n8n para enviar por Telegram los clips generados antes del ensamblado final.",
                "priority": "alta",
                "status": "pending",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Recepción de botón 'Aprobar' o 'Regenerar escena' en Telegram.",
                "milestone_result": ""
            },
            {
                "title": "Banco de Consistencia de Personajes (--cref / LoRA)",
                "description": "Crear y catalogar hojas de referencia de personajes principales para mantener coherencia en cada capítulo.",
                "priority": "media",
                "status": "pending",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Imágenes de referencia guardadas y accesibles por el generador de prompts.",
                "milestone_result": ""
            }
        ]
    },
    {
        "id": "comentarista",
        "name": "Proyecto Comentarista",
        "folder_name": "2026_Proyecto_Comentarista",
        "category": "Redes & Contenido",
        "icon": "✍️",
        "color": "#38bdf8",
        "port": 8000,
        "url": "http://localhost:8000",
        "order_index": 2,
        "description": "Asistente Editorial para X con Generación de Hilos e Integración de Gráficos Grafana",
        "tasks": [
            {
                "title": "Inicialización del Repositorio y Documentación Estratégica",
                "description": "Creación de estructura estándar del proyecto y definición de visión, arquitectura técnica y casos de uso en /docs.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "docs/00_Strategy/00_Vision_y_Estrategia.md",
                "milestone_description": "Documentación estratégica y mockups iniciales completados.",
                "milestone_result": "Estructura inicializada con 00_Vision_y_Estrategia.md, 01_Arquitectura_Tecnica.md y 02_Roadmap_y_Fases.md.",
                "completed_at": "2026-10-07T18:05:00"
            },
            {
                "title": "Arquitectura Backend Python + Conector Grafana",
                "description": "Diseño e implementación del backend FastAPI con conector directo a paneles de energía de Grafana.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "app/main.py",
                "milestone_description": "Backend FastAPI y simulador web de X operativos.",
                "milestone_result": "Aplicación FastAPI e interfaz web con simulador idéntico a X creadas y validadas.",
                "completed_at": "2026-10-07T18:23:00"
            },
            {
                "title": "Motor de Fact-Checking, Noticias RSS e Infografías 16:9",
                "description": "Implementación de verificación de datos técnicos en vivo (fact_checker.py) y generación automática de infografías 16:9 (infographic_generator.py).",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "app/services/fact_checker.py",
                "milestone_description": "Verificación de noticias reales y generación de infografías 16:9 superando tests.",
                "milestone_result": "Módulos fact_checker.py e infographic_generator.py implementados con éxito.",
                "completed_at": "2026-10-07T19:53:00"
            },
            {
                "title": "Bucle de Refinamiento Conversacional y Control de Versiones (v1/v2/v3)",
                "description": "Módulo de comentarios en vivo para ajustar el tweet, historial de versiones con deshacer/rehacer y píldoras rápidas.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Refinamiento iterativo del tweet e historial de versiones funcionando en el simulador.",
                "milestone_result": "Feedback loop conversacional, deshacer/rehacer y píldoras rápidas integradas.",
                "completed_at": "2026-10-07T20:05:00"
            },
            {
                "title": "Propuesta Directa en Simulador X y Editor Interactivo de Infografías",
                "description": "Búsqueda 100% en vivo de noticias RSS y datos técnicos con propuesta directa en el simulador y edición interactiva de infografías.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Flujo desacoplado de textos estáticos con pruebas 100% superadas.",
                "milestone_result": "Rediseño de flujo completado y validado con test_app.py.",
                "completed_at": "2026-10-07T20:15:00"
            },
            {
                "title": "Verificar Lanzador y Servidor Local en Puerto 8000",
                "description": "Ejecutar iniciar_comentarista.bat y comprobar respuesta en http://127.0.0.1:8000.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "http_200",
                "milestone_target": "http://127.0.0.1:8000",
                "milestone_description": "El asistente editorial carga con la plantilla de tweets e integración de métricas.",
                "milestone_result": "Servidor en puerto 8000 activo y auto-arranque integrado en el hub de servicios.",
                "completed_at": "2026-11-07T16:30:00"
            },
            {
                "title": "Validar Conexión con Grafana Renderer (8081)",
                "description": "Comprobar captura automática de paneles de energía para adjuntar imágenes a los comentarios.",
                "priority": "alta",
                "status": "pending",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Descarga de captura PNG del panel de precio horario de Grafana.",
                "milestone_result": ""
            }
        ]
    },
    {
        "id": "energia_graficos",
        "name": "Proyecto Energia",
        "folder_name": "2026_Proyecto_Energia_Graficos",
        "category": "Datos & Automatización",
        "icon": "⚡",
        "color": "#f59e0b",
        "port": 8050,
        "url": "http://localhost:8050",
        "order_index": 3,
        "description": "Series Temporales del Mercado Eléctrico, Ingesta ESIOS, TimescaleDB y Dashboards",
        "tasks": [
            {
                "title": "Arquitectura Docker Unificada (TimescaleDB, Grafana y n8n)",
                "description": "Consolidación de infraestructura en docker-compose.yml eliminando contenedores obsoletos de InfluxDB y unificando TimescaleDB + Grafana.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "01_Infraestructura_Docker/docker-compose.yml",
                "milestone_description": "Infraestructura Docker limpia y documentada.",
                "milestone_result": "Contenedores timescaledb-db, grafana-local, grafana-renderer y n8n-python-local unificados.",
                "completed_at": "2026-05-26T22:18:00"
            },
            {
                "title": "Ingesta Masiva de Series ESIOS y Vistas Jerárquicas PVPC",
                "description": "Scripts maestros de descarga de precios, energía, potencia real e instalada en TimescaleDB y creación de vista SQL v_esios_precios_grupo.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "02_Scripts_Python/03_REPORTE_ACTUALIZACIONES.md",
                "milestone_description": "Más de 7 millones de registros históricos sincronizados y jerarquía PVPC N0/N1/N2 activa.",
                "milestone_result": "Tablas esios_precios, esios_energia, esios_potencia_real y esios_potencia_instalada actualizadas.",
                "completed_at": "2026-06-01T12:00:00"
            },
            {
                "title": "Importación Histórica Eurostat y Dashboards Power BI / Grafana",
                "description": "Integración de series europeas de Eurostat y documentación de vistas analíticas para Power BI y cuadros de mando de Grafana.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "02_Scripts_Python/importar_eurostat_historico.py",
                "milestone_description": "Datos históricos europeos y vistas SQL de análisis disponibles.",
                "milestone_result": "Script importar_eurostat_historico.py y documentación técnica de vistas completados.",
                "completed_at": "2026-06-07T18:08:00"
            },
            {
                "title": "Verificar Contenedores Docker (TimescaleDB, Grafana, n8n)",
                "description": "Confirmar que la base de datos PostgreSQL/TimescaleDB en el puerto 5432 y Grafana en el 3000 están sanos.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "http_200",
                "milestone_target": "http://127.0.0.1:3000",
                "milestone_description": "Acceso al login o dashboard de Grafana confirmado.",
                "milestone_result": "Docker activo: n8n-python-local, grafana-local, timescaledb-db y grafana-renderer funcionando.",
                "completed_at": "2026-11-07T17:00:00"
            },
            {
                "title": "Dashboard Web de Actualización ESIOS en Segundo Plano (:8050)",
                "description": "Ejecución oculta con pythonw.exe sin ventana CMD y transmisión de progreso en tiempo real a la consola CMD Tareas del Robot Organizador.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "http_200",
                "milestone_target": "http://127.0.0.1:8050",
                "milestone_description": "Dashboard ESIOS activo en puerto 8050 y conectado con CMD Tareas.",
                "milestone_result": "Servicio ESIOS ejecutándose en segundo plano con telemetría conectada al panel central.",
                "completed_at": "2026-11-10T19:15:00"
            },
            {
                "title": "Comprobar Actualizador Diario Maestro ESIOS",
                "description": "Verificar ejecución del script de ingesta diaria de curvas de precio y demanda en TimescaleDB.",
                "priority": "alta",
                "status": "pending",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Última fecha en base de datos coincide con hoy.",
                "milestone_result": ""
            }
        ]
    },
    {
        "id": "certificado_humano",
        "name": "Proyecto Certificado Humano",
        "folder_name": "2026_Proyecto_Certificado_Humano",
        "category": "Plataforma Web",
        "icon": "🏅",
        "color": "#10b981",
        "port": 3001,
        "url": "https://human-certified.vercel.app/",
        "order_index": 4,
        "description": "Plataforma de Certificación y Auditoría de Contenido Generado por IA",
        "tasks": [
            {
                "title": "Plan Maestro, Arquitectura y Documentación Bilingüe (ES/EN)",
                "description": "Consolidación de estrategia, modelo de negocio, historias de usuario y sincronización con OneNote.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "docs/00_Strategy/12_Activity_Log.md",
                "milestone_description": "Documentación estratégica bilingüe estructurada en /docs.",
                "milestone_result": "Plan Maestro, Arquitectura, Roadmap e Historias de Usuario documentados.",
                "completed_at": "2026-05-11T16:17:00"
            },
            {
                "title": "Rutas en Inglés, Autenticación (AuthContext) y Página How It Works",
                "description": "Implementación de navegación bilingüe, Login con AuthContext y edición de perfil de especialista.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Flujo de login, registro y perfil de especialista operativos.",
                "milestone_result": "Rutas en inglés, AuthContext y página How It Works desplegadas.",
                "completed_at": "2026-05-12T22:55:00"
            },
            {
                "title": "Motor de Tarifación por Palabras (wordCount) y Nivel Seniority Master",
                "description": "Cálculo automático de presupuesto según extensión del documento y nivel de seniority requerido en el Checkout.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Checkout calcula dinámicamente la tarifa y asigna nivel Seniority.",
                "milestone_result": "Lógica de precios por wordCount y niveles Seniority Master integrada en producción.",
                "completed_at": "2026-05-16T18:50:00"
            },
            {
                "title": "Verificar Despliegue en Vercel",
                "description": "Comprobar salud y rutas de https://human-certified.vercel.app/.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Página pública accesible y operativa.",
                "milestone_result": "Despliegue verificado en producción (https://human-certified.vercel.app/).",
                "completed_at": "2026-11-07T17:30:00"
            },
            {
                "title": "Auditoría de Esquema Prisma y Migraciones",
                "description": "Comprobar compatibilidad entre base de datos de desarrollo (SQLite/Timescale) y producción Vercel.",
                "priority": "media",
                "status": "pending",
                "milestone_type": "manual",
                "milestone_target": "",
                "milestone_description": "Migraciones de Prisma ejecutadas sin inconsistencias.",
                "milestone_result": ""
            }
        ]
    },
    {
        "id": "remoto",
        "name": "Proyecto Remoto",
        "folder_name": "2026_Proyecto_Remoto",
        "category": "Infraestructura & Conectividad",
        "icon": "🌐",
        "color": "#06b6d4",
        "port": None,
        "url": None,
        "order_index": 5,
        "description": "Control Remoto del Entorno desde Tablet y Smartphone (Tailscale, RDP, SSH, Telegram)",
        "tasks": [
            {
                "title": "Análisis de Opciones de Conectividad Remota (Tailscale, RDP y SSH)",
                "description": "Evaluación comparativa de seguridad, latencia y coste para controlar Antigravity IDE y servidores Docker desde tablet y móvil.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "docs/01_Analisis_Opciones_Conectividad.md",
                "milestone_description": "Documento de arquitectura de red privada malla VPN y escritorio remoto completado.",
                "milestone_result": "Análisis técnico documentado en docs/01_Analisis_Opciones_Conectividad.md.",
                "completed_at": "2026-11-01T11:00:00"
            },
            {
                "title": "Hoja de Ruta de Implementación en 5 Fases y Scripts de Activación",
                "description": "Diseño paso a paso (Energía PC, Tailscale VPN, RD Client en Tablet, Acceso Web Docker y SSH/Telegram) y script activar_escritorio_remoto.bat.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "docs/02_Hoja_de_Ruta_Implementacion.md",
                "milestone_description": "Guía de implementación en 5 fases y automatización lista para ejecutar.",
                "milestone_result": "Hoja de ruta documentada en docs/02_Hoja_de_Ruta_Implementacion.md y repositorio Git inicializado.",
                "completed_at": "2026-11-08T14:12:00"
            }
        ]
    },
    {
        "id": "gestion_skills",
        "name": "Proyecto Skills",
        "folder_name": "2026_Proyecto_Gestion_Skills",
        "category": "Utilidades & IA",
        "icon": "🧠",
        "color": "#3b82f6",
        "port": 8005,
        "url": "http://localhost:8005",
        "order_index": 6,
        "description": "Gestión del Catálogo 0000_Utilidades/01_Skills, Matriz de Uso por Proyecto y Radar de Skills/MCPs en GitHub",
        "tasks": [
            {
                "title": "Definición de Arquitectura y Estructura Base",
                "description": "Creación de 2026_Proyecto_Gestion_Skills con /app, /docs, /validacion y /tests, conectado a 0000_Utilidades/01_Skills.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "docs/ARQUITECTURA_Y_DISENO.md",
                "milestone_description": "Arquitectura y separación de carpetas documentadas.",
                "milestone_result": "Estructura base y documentación creadas en docs/ARQUITECTURA_Y_DISENO.md.",
                "completed_at": "2026-11-27T10:03:00"
            },
            {
                "title": "Desarrollo v1.0 Backend FastAPI, Radar GitHub e Interfaz Web (5 Pestañas)",
                "description": "Implementación de gestión local de 01_Skills, matriz Skills x Proyectos, buscador y radar GitHub, descargas .md/.zip y sincronización de índices.",
                "priority": "alta",
                "status": "completed",
                "milestone_type": "file_exists",
                "milestone_target": "validacion/ESTADO_VALIDACION.txt",
                "milestone_description": "Aplicación web validada en puerto 8005 con tests unitarios y pruebas reales.",
                "milestone_result": "Servidor operativo en http://127.0.0.1:8005 y 3/3 tests superados.",
                "completed_at": "2026-11-27T10:10:00"
            }
        ]
    },
    {
        "id": "reactor",
        "name": "Proyecto Reactor",
        "folder_name": "2026_Proyecto_Reactor",
        "category": "Ingeniería Nuclear & Diseño",
        "icon": "⚛️",
        "color": "#f59e0b",
        "port": None,
        "url": None,
        "order_index": 7,
        "description": "Diseño conceptual, ingeniería y modelado técnico de un reactor nuclear reproductor rápido (FBR) de nueva generación",
        "tasks": [
            {
                "title": "Creación de estructura base, Git, OneNote y NotebookLM del Proyecto Reactor",
                "description": "Inicializar la carpeta 2026_Proyecto_Reactor con estructura estándar (/docs, /diseno, /calculos, /validacion, /tests), repositorio GitHub, sección en OneNote, cuaderno en NotebookLM y alta en el Gestor de Proyectos.",
                "priority": "alta",
                "status": "in_progress",
                "milestone_type": "file_exists",
                "milestone_target": "docs/PROCESO_PROYECTO.md",
                "milestone_description": "Carpeta 2026_Proyecto_Reactor creada con docs estándar, Git conectado a GitHub, OneNote y NotebookLM sincronizados.",
                "milestone_result": ""
            }
        ]
    },
    {
        "id": "automatizacion",
        "name": "Proyecto Automatización",
        "folder_name": "2026_Proyecto_Automatizacion",
        "category": "Automatización y Robots",
        "icon": "🤖",
        "color": "#06b6d4",
        "port": 5678,
        "url": "http://127.0.0.1:5678",
        "order_index": 8,
        "description": "Hub central de automatización, flujos n8n (:5678), webhooks y robots transversales del ecosistema",
        "tasks": [
            {
                "title": "Paso 1: Alta oficial de Proyecto Automatización (estructura, GitHub, OneNote y NotebookLM)",
                "description": "Inicializar 2026_Proyecto_Automatizacion con estructura estándar (/docker, /n8n/workflows/{energia,videos,redes_sociales,sistema}, /n8n/scripts, /n8n/backups, /bots, /docs, /validacion, /tests), repositorio privado Guivila-GVL/Proyecto_Automatizacion, sección OneNote, cuaderno NotebookLM y alta en Proyecto Gestión.",
                "priority": "alta",
                "status": "in_progress",
                "milestone_type": "file_exists",
                "milestone_target": "docs/PROCESO_PROYECTO.md",
                "milestone_description": "Carpeta 2026_Proyecto_Automatizacion creada, repo privado en GitHub, ficha en :8002, OneNote y NotebookLM sincronizados.",
                "milestone_result": ""
            }
        ]
    },
    {
        "id": "organizador",
        "name": "Proyecto Organizador",
        "folder_name": "2026_Proyecto_Organizador",
        "category": "Familia & Productividad",
        "icon": "👨‍👩‍👧‍👦",
        "color": "#f59e0b",
        "port": 8006,
        "url": "http://127.0.0.1:8006",
        "order_index": 9,
        "description": "Organizador familiar de tareas diarias, calendario escolar (cole/sin cole), recompensas y Outlook para Papá, Mamá, Paula y Guille",
        "tasks": [
            {
                "title": "Fase 1: Alta oficial de Proyecto Organizador (estructura, GitHub, OneNote y NotebookLM)",
                "description": "Inicializar 2026_Proyecto_Organizador con estructura estándar, plan maestro, repositorio privado Guivila-GVL/Proyecto_Organizador, alta en JARVIS (:8002), OneNote y NotebookLM.",
                "priority": "alta",
                "status": "in_progress",
                "milestone_type": "file_exists",
                "milestone_target": "docs/PROCESO_PROYECTO.md",
                "milestone_description": "Proyecto Organizador dado de alta con docs, GitHub privado, OneNote y NotebookLM sincronizados.",
                "milestone_result": ""
            }
        ]
    },
    {
        "id": "prospectiva",
        "name": "Proyecto Prospectiva",
        "folder_name": "2026_Proyecto_Prospectiva",
        "category": "Estrategia & Análisis",
        "icon": "🔭",
        "color": "#14b8a6",
        "port": None,
        "url": None,
        "order_index": 10,
        "description": "Aprendizaje, metodologías y análisis de prospectiva estratégica: escenarios, tendencias y anticipación de futuros",
        "tasks": []
    }
]

def scan_and_seed_projects(force_reset: bool = False):
    conn = get_db_connection()
    cursor = conn.cursor()

    now = datetime.now().isoformat()

    # Clean old robot_organizador id if present and replace with gestion_proyectos
    cursor.execute("SELECT id FROM projects WHERE id = 'robot_organizador'")
    old_proj = cursor.fetchone()
    if old_proj:
        cursor.execute("UPDATE projects SET id = 'gestion_proyectos', name = 'Robot de Gestión de Proyectos', category = 'Orquestación General', order_index = 0 WHERE id = 'robot_organizador'")
        cursor.execute("UPDATE tasks SET project_id = 'gestion_proyectos' WHERE project_id = 'robot_organizador'")

    for p in DEFAULT_PROJECTS:
        folder_path = os.path.join(BASE_PROJECTS_DIR, p["folder_name"])
        
        cursor.execute("SELECT id FROM projects WHERE id = ?", (p["id"],))
        existing_project = cursor.fetchone()

        if not existing_project:
            cursor.execute("""
            INSERT INTO projects (id, name, folder_name, folder_path, category, icon, color, port, url, description, order_index, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                p["id"],
                p["name"],
                p["folder_name"],
                folder_path,
                p["category"],
                p["icon"],
                p["color"],
                p["port"],
                p["url"],
                p["description"],
                p["order_index"],
                now,
                now
            ))
        else:
            # Update name, icon, order_index
            cursor.execute("""
            UPDATE projects SET name = ?, icon = ?, color = ?, order_index = ?, description = ? WHERE id = ?
            """, (p["name"], p["icon"], p["color"], p["order_index"], p["description"], p["id"]))

        # Seed protocol items for project
        cursor.execute("SELECT COUNT(*) as count FROM project_protocols WHERE project_id = ?", (p["id"],))
        proto_count = cursor.fetchone()["count"]
        if proto_count == 0:
            for item in DEFAULT_PROTOCOL_ITEMS:
                cursor.execute("""
                INSERT INTO project_protocols (project_id, item_key, title, description, is_enabled, order_index)
                VALUES (?, ?, ?, ?, 1, ?)
                """, (p["id"], item["item_key"], item["title"], item["description"], item["order_index"]))

        # Deduplicate existing tasks by (project_id, title), keeping the best status
        cursor.execute("""
            DELETE FROM tasks
            WHERE project_id = ?
              AND id NOT IN (
                  SELECT id FROM (
                      SELECT id,
                             ROW_NUMBER() OVER (
                                 PARTITION BY project_id, LOWER(TRIM(title))
                                 ORDER BY CASE status
                                     WHEN 'completed' THEN 1
                                     WHEN 'in_progress' THEN 2
                                     ELSE 3
                                 END ASC, id DESC
                             ) as rn
                      FROM tasks
                      WHERE project_id = ?
                  ) WHERE rn = 1
              )
        """, (p["id"], p["id"]))

        if force_reset:
            cursor.execute("DELETE FROM tasks WHERE project_id = ?", (p["id"],))

        # Solo sembrar tareas iniciales al crear un proyecto por primera vez o en force_reset,
        # para no resucitar tareas que el usuario haya eliminado voluntariamente tras reiniciar.
        if not existing_project or force_reset:
            for idx, t in enumerate(p["tasks"]):
                cursor.execute(
                    "SELECT id, status, completed_at FROM tasks WHERE project_id = ? AND LOWER(TRIM(title)) = LOWER(TRIM(?))",
                    (p["id"], t["title"])
                )
                existing_task = cursor.fetchone()
                t_completed_at = t.get("completed_at") or (now if t["status"] == "completed" else None)
                if not existing_task:
                    cursor.execute("""
                    INSERT INTO tasks (
                        project_id, title, description, priority, status,
                        milestone_type, milestone_target, milestone_description,
                        milestone_result, order_index, created_at, completed_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        p["id"],
                        t["title"],
                        t["description"],
                        t["priority"],
                        t["status"],
                        t["milestone_type"],
                        t["milestone_target"],
                        t["milestone_description"],
                        t["milestone_result"],
                        idx,
                        now,
                        t_completed_at
                    ))
                else:
                    if t.get("completed_at") and not existing_task["completed_at"]:
                        cursor.execute(
                            "UPDATE tasks SET order_index = ?, completed_at = ? WHERE id = ?",
                            (idx, t["completed_at"], existing_task["id"])
                        )
                    else:
                        cursor.execute(
                            "UPDATE tasks SET order_index = ? WHERE id = ?",
                            (idx, existing_task["id"])
                        )

    conn.commit()
    try:
        from app.services.model_selector import backfill_missing_task_models
        backfill_missing_task_models(conn)
    except Exception:
        pass
    conn.close()
    return {"success": True, "message": "Proyectos, protocolos y tareas actualizados con éxito"}


import re

VERB_CONJUGATIONS = {
    # 1ª pers plural
    "añadamos": "añadir", "agreguemos": "agregar", "creemos": "crear", "hagamos": "hacer",
    "pongamos": "poner", "mejoremos": "mejorar", "corrijamos": "corregir", "arreglemos": "arreglar",
    "solucionemos": "solucionar", "reparemos": "reparar", "optimicemos": "optimizar", "actualicemos": "actualizar",
    "modifiquemos": "modificar", "cambiemos": "cambiar", "revisemos": "revisar", "verifiquemos": "verificar",
    "probemos": "probar", "integremos": "integrar", "conectemos": "conectar", "configuremos": "configurar",
    "diseñemos": "diseñar", "eliminemos": "eliminar", "quitemos": "quitar", "limpiemos": "limpiar",
    "sincronicemos": "sincronizar", "automaticemos": "automatizar", "exportemos": "exportar", "importemos": "importar",
    "despleguemos": "desplegar", "instalemos": "instalar", "generemos": "generar", "refactoricemos": "refactorizar",
    "implementemos": "implementar", "migremos": "migrar", "documentemos": "documentar", "mostremos": "mostrar",
    "simplifiquemos": "simplificar", "compactemos": "compactar", "dockericemos": "dockerizar", "fijemos": "fijar",
    "mantengamos": "mantener",
    # 3ª pers / imperativo
    "añade": "añadir", "agrega": "agregar", "crea": "crear", "haz": "hacer", "pon": "poner",
    "mejora": "mejorar", "corrige": "corregir", "arregla": "arreglar", "soluciona": "solucionar",
    "repara": "reparar", "optimiza": "optimizar", "actualiza": "actualizar", "modifica": "modificar",
    "cambia": "cambiar", "revisa": "revisar", "verifica": "verificar", "comprueba": "comprobar",
    "integra": "integrar", "conecta": "conectar", "configura": "configurar", "elimina": "eliminar",
    "quita": "quitar", "limpia": "limpiar", "sincroniza": "sincronizar", "automatiza": "automatizar",
    "exporta": "exportar", "importa": "importar", "despliega": "desplegar", "instala": "instalar",
    "genera": "generar", "refactoriza": "refactorizar", "implementa": "implementar", "muestra": "mostrar",
    "muestren": "mostrar", "muestre": "mostrar", "simplifica": "simplificar", "compacta": "compactar",
    "dockeriza": "dockerizar", "fija": "fijar", "mantén": "mantener", "mantenga": "mantener",
    # 1ª pers singular
    "añado": "añadir", "agrego": "agregar", "creo": "crear", "hago": "hacer", "pongo": "poner",
    "mejoro": "mejorar", "corrijo": "corregir", "arreglo": "arreglar", "soluciono": "solucionar",
    "optimizo": "optimizar", "actualizo": "actualizar", "modifico": "modificar", "cambio": "cambiar",
    "reviso": "revisar", "verifico": "verificar", "compruebo": "comprobar", "muestro": "mostrar",
    "limpio": "limpiar", "exporto": "exportar", "importo": "importar", "simplifico": "simplificar",
    # Subjuntivo / peticiones / dictado
    "abrieras": "abrir", "abriera": "abrir", "ábreme": "abrir", "abrirme": "abrir", "abre": "abrir",
    "hicieras": "hacer", "hiciera": "hacer", "hazme": "hacer", "hacerme": "hacer",
    "listaras": "listar", "listara": "listar", "lístame": "listar", "listarme": "listar",
    "pusieras": "poner", "pusiera": "poner", "ponme": "poner", "pónmelo": "poner",
    "propusieras": "proponer", "proponme": "proponer", "propón": "proponer",
    "analizaras": "analizar", "analizara": "analizar",
    "dividiera": "dividir", "dividieras": "dividir", "dividirlo": "dividir"
}

ACTION_NOUNS = {
    "creación": "crear", "adición": "añadir", "incorporación": "incorporar",
    "mejora": "mejorar", "corrección": "corregir", "arreglo": "arreglar",
    "solución": "solucionar", "optimización": "optimizar", "actualización": "actualizar",
    "modificación": "modificar", "cambio": "cambiar", "revisión": "revisar",
    "verificación": "verificar", "comprobación": "comprobar", "integración": "integrar",
    "conexión": "conectar", "configuración": "configurar", "diseño": "diseñar",
    "eliminación": "eliminar", "limpieza": "limpiar", "sincronización": "sincronizar",
    "automatización": "automatizar", "exportación": "exportar", "importación": "importar",
    "despliegue": "desplegar", "instalación": "instalar", "generación": "generar",
    "refactorización": "refactorizar", "implementación": "implementar", "migración": "migrar",
    "documentación": "documentar", "simplificación": "simplificar"
}

TRAILING_STOPWORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "al", "del",
    "de", "en", "con", "por", "para", "sobre", "entre", "hacia", "hasta",
    "y", "e", "o", "u", "pero", "que", "si", "como", "cuando", "donde",
    "tenga", "tengan", "haga", "hagan", "sea", "sean", "esté", "estén", "haya", "hayan",
    "a", "no", "se", "su", "sus", "lo", "le", "les", "me", "te", "nos", "desde",
    "tras", "sin", "ir", "ser", "estar", "hacer"
}

def clean_fillers_recursively(text: str) -> str:
    patterns = [
        r"^(?:sí|si|no)[,\s]+",
        r"^(?:hola|buenas(?: tardes| noches| días)?|oye(?: mira)?|mira|bueno|vale|por favor|te comento|quería comentarte|comentarte)[,\s]+",
        r"^(?:al parecer|por lo que veo|veo que|creo que|parece que|me he dado cuenta de que|noto que|resulta que)[,\s]+",
        r"^(?:a ver\s+si\s+(?:podemos|podéis|podés|se puede)|si\s+(?:podemos|podéis|podés|se puede))\s+",
        r"^(?:a ver)[,\s]+",
        r"^(?:en la parte (?:de|del|de la|de los|de las|de arriba de|superior de)|en la sección (?:de|del)|en la pestaña (?:de|del)|en el área (?:de|del)|en la pantalla (?:de|del|principal)?|en el dashboard|en el frontend|en el backend|en el modal|en el inicio|en la interfaz)[,\s]+",
        r"^(?:dentro de la parte de [^,]+)[,\s]+",
        r"^(?:cuando vamos a lanzar una tarea|cuando vamos a [^,]+)[,\s]+(?:me gustaría que|quisiera que|sería bueno que)?\s*",
        r"^(?:cuando das al botón de [^,]+|al darle a [^,]+)[,\s]+",
        r"^(?:otra cosa que me gustaría (?:hacer|comentar|pedir) es\s+)",
        r"^(?:me da la impresión de que\s+)",
        r"^(?:quiero crear una tarea que sea:?\s*)",
        r"^(?:debería existir la opción de que\s*)",
        r"^(?:es decir,?\s*)",
        r"^(?:¿puedes abrirme [^?]+\?\s*)",
        r"^(?:¿cómo podemos hacer [^?]+\?\s*)",
        r"^(?:¿qué es lo que deberíamos plantear ahí\?\s*)",
        r"^(?:entonces,?\s*(?:aquí en [^,]+,?\s*)?)",
        r"^(?:me gustaría que me abrieras en onenote|ábreme en onenote|abrirme en onenote)\s+",
        r"^(?:me gustaría crear en todos los proyectos,?\s*)",
        r"^(?:me gustaría que|me gustaria que|quisiera que|querría que|querria que|necesito que|necesitamos que|quiero que|queremos que)\s+",
        r"^(?:me gustaría|me gustaria|quisiera|querría|querria|necesito|necesitamos|quiero|queremos|deseo|deseamos)\s+",
        r"^(?:hacer una pequeña modificación sobre|hacer una modificacion sobre|hacer un pequeño cambio en|hacer un cambio en|hacer una modificación en|hacer un cambio de)\s+",
        r"^(?:hay que|tenemos que|deberíamos|deberiamos|podríamos|podriamos|se debe|se requiere|sería bueno|seria bueno|convendría|convendria|sería conveniente|seria conveniente)\s+",
        r"^(?:crear|añadir|agregar|poner)\s+una\s+tarea\s+(?:que\s+sea|que\s+fuera|para|sobre|de)\s+",
        r"^(?:que\s+fuera|que\s+sea)\s+",
        r"^(?:un poco de|un poco|un poquito)\s+",
        r"^(?:de|sobre|en cuanto a|con respecto a)\s+",
    ]
    prev = ""
    curr = text.strip()
    while prev != curr:
        prev = curr
        for p in patterns:
            curr = re.sub(p, "", curr, flags=re.IGNORECASE).strip()
    return curr

def synthesize_smart_title(prompt: str) -> str:
    clean = " ".join(prompt.strip().split())
    if not clean:
        return "Nueva Tarea"

    # Preservar o normalizar entrecomillados («...» o "...")
    normalized = re.sub(r'[""«»]', '"', clean)
    quoted_items = re.findall(r'"([^"]+)"', normalized)
    primary_quoted = quoted_items[0].strip() if quoted_items else ""

    lower_full = clean.lower()

    # Patrón 1: 'Crear con IA' y análisis/síntesis de títulos
    if ("crear con ia" in lower_full or "crear ia" in lower_full or "smart" in lower_full or "lanzar una tarea" in lower_full or "botón de la creación" in lower_full) and any(w in lower_full for w in ["título", "titulo", "primeras palabras", "resumen", "resumido", "síntesis", "sintesis"]):
        return "Mejorar síntesis y análisis de títulos en botón «Crear con IA»"

    # Patrón 2: Subtareas / División de tareas complejas
    if any(w in lower_full for w in ["subtarea", "subtareas", "dividirla en subtareas", "dividir en subtareas", "desglose en subtareas", "desglosar"]):
        if any(w in lower_full for w in ["crear con ia", "crear ia", "creación", "lanzar"]):
            return "Dividir tareas complejas en subtareas al «Crear con IA»"
        elif "onenote" in lower_full:
            return "Estrategia en OneNote para división de tareas en subtareas"
        else:
            return "Permitir dividir tareas complejas en subtareas"

    # Patrón 3: OneNote análisis / resúmenes específicos
    if "onenote" in lower_full:
        if any(w in lower_full for w in ["panel", "paneles", "grafana", "power bi", "gráficas", "graficas"]):
            return "Crear en OneNote resumen de paneles y gráficas de Grafana y Power BI"
        elif any(w in lower_full for w in ["siguientes pasos", "evolución", "evolucion"]):
            return "Crear hoja de siguientes pasos y evolución en OneNote para todos los proyectos"
        elif any(w in lower_full for w in ["voz", "voces", "narración", "narracion", "narrador", "personajes", "acento"]):
            return "Estrategia en OneNote para selección de voces de narración en español"
        elif any(w in lower_full for w in ["mcp", "certificado humano", "validación humana", "validacion humana"]):
            return "Estrategia de integración MCP en OneNote para Certificado Humano"

    # Patrón 4: Watchdog / Telemetría de modelos / Porcentaje
    if "watchdog" in lower_full and any(w in lower_full for w in ["modelo", "porcentaje", "actualiza", "motor"]):
        return "Corregir actualización de modelo y porcentaje en Watchdog"

    # Patrón 5: Nombre e icono de la aplicación / JARVIS
    if any(w in lower_full for w in ["nombre de esta aplicación", "nombre de este robot", "llamar a este robot", "jarvis"]) and any(w in lower_full for w in ["cambiar", "propuesta", "renombrar", "icono"]):
        return "Cambiar nombre e icono del Robot de Gestión de Proyectos"

    # Patrón especial 2: Deseado tras fallo u observación ("debería mantenerse fija...")
    m_should = re.search(r"\b(?:debería|deberia|tendría que|tendria que)\s+([a-záéíóúñ]+(?:\s+[a-záéíóúñ]+){1,4})", clean, re.IGNORECASE)
    if m_should:
        action_phrase = m_should.group(1).strip()
        words = action_phrase.split()
        first_w = words[0].lower()
        if first_w.endswith("se"):
            stem = first_w[:-2]
            base = VERB_CONJUGATIONS.get(stem, stem)
            words[0] = base
        elif first_w in VERB_CONJUGATIONS:
            words[0] = VERB_CONJUGATIONS[first_w]

        # Componente relevante
        m_comp = re.search(r"\b(la consola(?:\s+de\s+actividad)?|el botón|la tabla|el formulario|el proceso|el terminal)\b", clean, re.IGNORECASE)
        comp = f" {m_comp.group(1)}" if m_comp and m_comp.group(1).lower() not in " ".join(words).lower() else ""

        # Condición
        m_cond = re.search(r"\b(?:cuando\s+cambias\s+de\s+proyecto|al\s+cambiar\s+de\s+proyecto)\b", clean, re.IGNORECASE)
        cond = " al cambiar de proyecto" if m_cond else ""
        if not cond:
            m_cond2 = re.search(r"\b(al cerrar el navegador|al iniciar el servidor|al recargar)\b", clean, re.IGNORECASE)
            if m_cond2:
                cond = f" {m_cond2.group(1)}"

        cand = (" ".join(words) + comp + cond).strip()
        if len(cand) >= 15:
            cand = cand[0].upper() + cand[1:]
            return cand[:75]

    # Patrón especial 3: "un botón para [acción]" o "que tuviera un botón para [acción]"
    m_btn = re.search(r"\b(un\s+botón|un\s+boton|el\s+botón|el\s+boton|botón|boton)\s+para\s+([a-záéíóúñ0-9]+(?:\s+[a-záéíóúñ0-9]+)*?)(?=\s+(?:en\s+(?:la|el)|de\s+(?:la|el)|para\s+que|cuando|que\s+cuando)\b|[,\.;]|$)", clean, re.IGNORECASE)
    if m_btn:
        btn_noun = m_btn.group(1).strip()
        btn_action = m_btn.group(2).strip()
        m_loc = re.search(r"\b(?:en|de)\s+(?:la\s+|el\s+)?(tabla\s+de\s+tareas|consola(?:\s+de\s+[a-záéíóúñ]+)?|terminal(?:\s+cmd\s+logs)?|modal|formulario|pantalla)\b", clean, re.IGNORECASE)
        loc = f" en {m_loc.group(1)}" if m_loc and m_loc.group(1).lower() not in btn_action.lower() else ""
        if primary_quoted and primary_quoted.lower() not in loc.lower() and primary_quoted.lower() not in btn_action.lower():
            loc = f" en «{primary_quoted}»"
        title = f"Añadir {btn_noun} para {btn_action}{loc}"
        title = title[0].upper() + title[1:]
        if len(title) <= 72:
            return title

    # Patrón especial 4: "que los [elementos] muestren [X]"
    m_show = re.search(r"\bque\s+(?:los|las)\s+([a-záéíóúñ]+)\s+(?:muestren|muestre)\s+([a-záéíóúñ0-9]+(?:\s+[a-záéíóúñ0-9]+)*?)(?=\s+(?:en|de|para|cuando)\b|[,\.;]|$)", clean, re.IGNORECASE)
    if m_show:
        elem = m_show.group(1)
        what = m_show.group(2)
        m_loc = re.search(r"\b(?:en|de)\s+(?:la\s+|el\s+)?(consola\s+de\s+actividad|terminal|tabla|modal|formulario)\b", clean, re.IGNORECASE)
        loc = f" de {m_loc.group(1)}" if m_loc else ""
        title = f"Mostrar {what} en {elem}{loc}"
        return title[0].upper() + title[1:]

    # Patrón especial 5: "hay que arreglar / corregir el fallo en el puerto [X]"
    m_bug = re.search(r"\b(?:hay\s+que\s+(?:arreglar|corregir)\s+el\s+fallo\s+en\s+el\s+puerto\s+(\d+)|(?:hay\s+un\s+fallo|hay\s+un\s+error|hay\s+un\s+bug|hay\s+un\s+problema)\s+(?:en\s+)?([a-záéíóúñ0-9]+(?:\s+[a-záéíóúñ0-9]+){1,5}))", clean, re.IGNORECASE)
    if m_bug:
        if m_bug.group(1):
            return f"Arreglar el fallo en el puerto {m_bug.group(1)}"
        elif m_bug.group(2):
            where = m_bug.group(2).strip()
            title = f"Arreglar fallo en {where}"
            return title[0].upper() + title[1:]

    # Segmentación en oraciones
    raw_sentences = [s.strip() for s in re.split(r'[\.\n;]+', clean) if s.strip()]

    action_regex = r"\b(mejorar|crear|añadir|agregar|implementar|corregir|arreglar|solucionar|optimizar|actualizar|modificar|refactorizar|revisar|verificar|comprobar|configurar|dockerizar|eliminar|quitar|limpiar|sincronizar|exportar|importar|desplegar|simplificar|compactar|fijar|mantener)\b"

    target_sentence = raw_sentences[0]
    best_cand = clean_fillers_recursively(raw_sentences[0])

    for s in raw_sentences:
        cand = clean_fillers_recursively(s)
        words_cand = cand.split()
        if words_cand:
            first_w = words_cand[0].lower().rstrip(",.;:")
            if first_w in VERB_CONJUGATIONS or re.match(action_regex, first_w):
                target_sentence = s
                best_cand = cand
                break
        if re.search(action_regex, cand, re.IGNORECASE):
            target_sentence = s
            best_cand = cand

    working = best_cand

    # Limpiar cláusulas parentéticas incidentales entre comas: ", cuando se ejecutan tareas,"
    working = re.sub(r",\s*(?:cuando|si|mientras)\s+[^,]+,", "", working, flags=re.IGNORECASE)

    # Si hay 'que todas las actividades sigan el protocolo de ir informando por Telegram'
    working = re.sub(r"\bque\s+(?:todas\s+las\s+actividades\s+)?sigan?\s+(?:el\s+)?", "el ", working, flags=re.IGNORECASE)
    working = re.sub(r"\bde\s+ir\s+informando\b", "de notificación", working, flags=re.IGNORECASE)

    m_context_header = re.search(r"\b(Consola\s+&\s+Actividad|Terminal\s+CMD\s+logs|Telegram|FastAPI|Docker|OneNote)\b", clean)
    context_to_append = ""
    if m_context_header and m_context_header.group(1).lower() not in working.lower():
        context_to_append = m_context_header.group(1)

    m_lead = re.match(r"^(?:esto\s+que\s+pone\s+[a-záéíóúñ\s«»\"\-]+?[,\s]+)?(.*)$", working, re.IGNORECASE)
    if m_lead and re.search(action_regex, m_lead.group(1), re.IGNORECASE):
        working = clean_fillers_recursively(m_lead.group(1))

    softeners = [
        r"\b(un poco|un poquito|una pequeña modificación|una modificacion|un pequeño cambio|por favor)\b",
        r"\b(de alguna manera|en la medida de lo posible|si es posible|lo antes posible)\b",
    ]
    for soft in softeners:
        working = re.sub(soft, "", working, flags=re.IGNORECASE).strip()

    words = working.split()
    if words:
        first_word_clean = words[0].lower().rstrip(" ,;:")
        if first_word_clean in VERB_CONJUGATIONS:
            words[0] = VERB_CONJUGATIONS[first_word_clean]
            working = " ".join(words)
        elif first_word_clean in ACTION_NOUNS:
            words[0] = ACTION_NOUNS[first_word_clean]
            if len(words) > 1 and words[1].lower() in ["de", "del"]:
                words.pop(1)
            working = " ".join(words)

    subordinate_cuts = [
        r"\s*,\s*(?:para\s+que|de\s+(?:forma|manera|modo)\s+que|cuando\s+lo\s+pulsemos|una\s+vez\s+que|siempre\s+que|por\s+supuesto\s+que|manteniendo|ya\s+que|dado\s+que|porque|en\s+caso\s+de\s+que)\b.*$",
        r"\s+(?:para\s+que\s+(?:cuando|descargue)|de\s+(?:forma|manera|modo)\s+que|cuando\s+le\s+demos|cuando\s+se\s+cierra|que\s+cuando|una\s+vez\s+que|por\s+supuesto\s+que|manteniendo\s+todo\s+igual)\b.*$",
        r"\s+(?:donde\s+el\s+selector|donde\s+la|que\s+hace\s+que)\b.*$",
        r"\s+(?:en\s+el\s+dashboard(?:\s+principal)?|en\s+la\s+pantalla(?:\s+principal)?|en\s+el\s+frontend|en\s+el\s+backend)\b.*$",
        r"\s*,\s*(?:pero|aunque|sin\s+embargo)\b.*$",
        r"\s+(?:y\s+(?:comprobar|verificar|validar|asegurar|revisar)\s+que)\b.*$",
        r"\s+(?:para\s+evitar\s+[a-záéíóúñ\s]+)$",
        r"\s+(?:porque\s+cuando\s+[a-záéíóúñ\s]+)$",
        r"\s+(?:ya\s+que\s+tarda\s+[a-záéíóúñ\s0-9]+)$",
    ]
    for cut_pat in subordinate_cuts:
        cand_cut = re.split(cut_pat, working, flags=re.IGNORECASE)[0].strip()
        if len(cand_cut.split()) >= 3 and len(cand_cut) >= 20:
            working = cand_cut

    if context_to_append and context_to_append.lower() not in working.lower():
        if len(working) + len(context_to_append) + 4 <= 72:
            working = f"{working} de {context_to_append}"

    working = re.sub(r"\s+", " ", working).strip()
    working = re.sub(r"[\.,;:!\-]+$", "", working).strip()

    if len(working) > 72:
        parts = re.split(r"\s+(?:con\s+respecto\s+a|sobre|en\s+relación\s+a|en\s+relacion\s+a|con\s+el\s+fin\s+de|con\s+el\s+objetivo\s+de|mediante|utilizando|usando)\s+", working, flags=re.IGNORECASE)
        if len(parts) > 1 and len(parts[0]) >= 25:
            working = parts[0].strip()
        else:
            cut_idx = working[:70].rfind(" ")
            if cut_idx > 25:
                working = working[:cut_idx].strip()

    w_words = working.split()
    while w_words and (w_words[-1].lower().rstrip(",.;:") in TRAILING_STOPWORDS or (w_words[-1].isdigit() and int(w_words[-1]) < 100)):
        w_words.pop()
    working = " ".join(w_words)

    if not working:
        working = "Nueva Tarea"

    title = working[0].upper() + working[1:]
    return title[:80]


_NOTE_TITLE_STOPWORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "lo",
    "de", "del", "al", "a", "en", "por", "para", "con", "sin", "sobre",
    "entre", "hacia", "desde", "hasta", "y", "o", "u", "e", "que", "como",
    "cuando", "donde", "cual", "cuales", "su", "sus", "mi", "mis", "tu", "tus",
    "este", "esta", "estos", "estas", "ese", "esa", "esos", "esas",
    "se", "me", "te", "nos", "les", "le", "ya", "muy", "más", "mas",
}


def synthesize_note_title(content: str) -> str:
    """
    Sintetiza un título breve de 2 a 4 palabras clave a partir del contenido de una nota
    (texto o dictado por voz), reutilizando la lógica de síntesis de tareas inteligentes.
    """
    clean = " ".join((content or "").strip().split())
    if not clean:
        return "Idea rápida"

    base_title = synthesize_smart_title(clean)
    if not base_title or base_title == "Nueva Tarea":
        base_title = clean_fillers_recursively(clean) or clean

    raw_tokens = base_title.split()
    cleaned_tokens = []
    for tok in raw_tokens:
        stripped = tok.strip("«»\"'.,;:!?()[]{}")
        if stripped:
            cleaned_tokens.append(stripped)

    if not cleaned_tokens:
        return "Idea rápida"

    # Seleccionar palabras clave (omitiendo artículos, preposiciones y conectores)
    keywords = [t for t in cleaned_tokens if t.lower() not in _NOTE_TITLE_STOPWORDS]

    if len(keywords) >= 2:
        selected = keywords[:4]
    elif len(cleaned_tokens) <= 4:
        selected = cleaned_tokens
    else:
        selected = keywords[:]
        for t in cleaned_tokens:
            if t not in selected:
                selected.append(t)
            if len(selected) >= 3:
                break

    while len(selected) > 2 and selected[-1].lower() in _NOTE_TITLE_STOPWORDS:
        selected.pop()

    result = " ".join(selected[:4]).strip()
    if not result:
        return "Idea rápida"
    return result[0].upper() + result[1:]



def _build_atomic_task(prompt: str, project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Construye la representación atómica de una tarea individual con título sintetizado,
    prioridad, criterio de validación y recomendación automática del mejor motor IA.
    """
    clean = prompt.strip()
    if not clean:
        return {}

    title = synthesize_smart_title(clean)
    description = clean
    milestone_desc = f"Verificar que '{title}' funciona correctamente y cumple con el objetivo descrito."
    priority = "media"
    milestone_type = "manual"
    milestone_target = ""

    lower = clean.lower()
    if any(k in lower for k in ["urgente", "critico", "error", "bug", "falla"]):
        priority = "urgente"
    elif any(k in lower for k in ["importante", "servidor", "api", "seguridad", "base de datos", "db", "arrancar", "inicio", "pc", "cola global"]):
        priority = "alta"
    elif any(k in lower for k in ["estilo", "color", "icono", "documentar", "cosmetico", "cosmético"]):
        priority = "baja"

    if any(k in lower for k in ["servidor", "puerto", "http", "api", "endpoint"]):
        milestone_type = "http_200"
        m = re.search(r"(\d{4})", lower)
        if m:
            milestone_target = f"http://127.0.0.1:{m.group(1)}"
            milestone_desc = f"Servidor responde 200 OK en el puerto {m.group(1)}."

    elif any(k in lower for k in ["archivo", "exportar", "guardar", "script", "generar", "mp4", "json", "csv", "xlsx"]):
        milestone_type = "file_exists"
        milestone_desc = f"Comprobar que el archivo resultante existe en disco con contenido válido."

    proposed_model = ""
    model_reason = ""
    complexity_level = "media"
    complexity_label = "Complejidad Media"
    complexity_score = 25
    try:
        from app.services.model_selector import recommend_model_for_task
        rec = recommend_model_for_task(
            title=title,
            description=description,
            validation=milestone_desc,
            priority=priority,
            milestone_type=milestone_type,
            project_id=project_id or "",
            project_folder=_resolve_project_folder(project_id) if project_id else None,
            prefer_available=True,
        )
        proposed_model = rec.get("proposed_model", "")
        model_reason = rec.get("reason", "")
        complexity_level = rec.get("complexity_level", "media")
        complexity_label = rec.get("complexity_label", "Complejidad Media")
        complexity_score = rec.get("complexity_score", 25)
    except Exception:
        pass

    return {
        "title": title,
        "description": description,
        "priority": priority,
        "milestone_type": milestone_type,
        "milestone_target": milestone_target,
        "milestone_description": milestone_desc,
        "validation": milestone_desc,
        "proposed_model": proposed_model,
        "selected_model": proposed_model,
        "model_selection_reason": model_reason,
        "complexity_level": complexity_level,
        "complexity_label": complexity_label,
        "complexity_score": complexity_score,
    }


def analyze_task_decomposition(prompt: str, force_split_phases: bool = False, project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Analiza si una tarea solicitada es compleja o extensa y propone su desglose
    en subtareas independientes para seguimiento granular y trazabilidad.
    """
    clean = prompt.strip()
    if not clean:
        return {
            "is_complex": False,
            "reason": "La descripción está vacía.",
            "subtasks": []
        }

    prefix_cleaner = re.compile(
        r'^(?:además\s+(?:de\s+esto,?\s*)?(?:hay\s+que\s+|se\s+debe\s+)?|'
        r'por\s+último\s*,?\s*|finalmente\s*,?\s*|luego\s*,?\s*|después\s*,?\s*|'
        r'paso\s*\d+[:\.]?\s*|\d+[\.\)]\s*|[-*•]\s*)',
        re.IGNORECASE
    )

    # 1. Chequeo de numeración o viñetas
    numbered = re.split(
        r'(?:(?:\r?\n|\s+)(?:(?:\d+[\.\)]|[-*•])\s+)|(?:(?:\bpaso|\bfase)\s+\d+[:\.]?\s*))',
        clean,
        flags=re.IGNORECASE
    )
    candidate_parts = [prefix_cleaner.sub('', s).strip(' .,;') for s in numbered if s and len(s.strip()) > 8]

    # 2. Si no hay numeración explícita, buscar conectores secuenciales o puntos y coma
    if len(candidate_parts) < 2:
        connectors_pattern = (
            r'(?:\r?\n+|(?:;\s*)|(?:\.\s+(?=[A-ZÁÉÍÓÚ]))|'
            r'(?:\s*,\s*(?:y\s+)?(?:luego|después|posteriormente|a continuación|finalmente|por último)\s+)|'
            r'(?:\s+(?:y luego|luego|después|posteriormente|a continuación|y finalmente|finalmente|y por último|por último|además,|además de esto,)\s+))'
        )
        parts = re.split(connectors_pattern, clean, flags=re.IGNORECASE)
        candidate_parts = [prefix_cleaner.sub('', p).strip(' .,;') for p in parts if len(p.strip(' .,;')) > 8]

    is_complex = len(candidate_parts) >= 2
    lower = clean.lower()
    explicit_split_requested = any(w in lower for w in ['subtarea', 'subtareas', 'dividir', 'en varias tareas', 'desglosar', 'fases', 'etapas'])

    # Si se fuerza o se pide explícitamente dividir en subtareas (nunca solo por longitud del dictado)
    if not is_complex and (force_split_phases or explicit_split_requested):
        base_title = synthesize_smart_title(clean)
        candidate_parts = [
            f"Planificación y arquitectura para {base_title}",
            f"Desarrollo e integración de {base_title}",
            f"Validación técnica y pruebas de {base_title}"
        ]
        is_complex = True

    if is_complex and len(candidate_parts) >= 2:
        subtasks = []
        for part in candidate_parts:
            st = _build_atomic_task(part, project_id=project_id)
            if st and st.get("title"):
                subtasks.append(st)

        if len(subtasks) >= 2:
            return {
                "is_complex": True,
                "should_decompose": True,
                "reason": f"Se han detectado {len(subtasks)} fases o subtareas diferenciadas en la solicitud.",
                "original_prompt": clean,
                "subtasks": subtasks
            }

    # Si es simple o atómica
    single_st = _build_atomic_task(clean, project_id=project_id)
    return {
        "is_complex": False,
        "should_decompose": False,
        "reason": "La tarea es concisa y de alcance atómico.",
        "original_prompt": clean,
        "subtasks": [single_st] if single_st else []
    }


def _resolve_project_folder(project_id: Optional[str]) -> Optional[str]:
    if not project_id:
        return None
    try:
        from app.database import get_db_connection
        conn = get_db_connection()
        row = conn.execute("SELECT folder_path FROM projects WHERE id = ?", (project_id,)).fetchone()
        conn.close()
        return row["folder_path"] if row else None
    except Exception:
        return None


def build_ai_proposal(prompt: str, project_id: Optional[str] = None, project_folder: Optional[str] = None,
                      title: Optional[str] = None) -> Dict[str, Any]:
    """«Analizar con IA»: propuesta + pasos + skills + protocolo de cierre (ver app/services/ai_proposal.py)."""
    import importlib
    import app.services.ai_proposal as ap
    importlib.reload(ap)
    folder = project_folder or _resolve_project_folder(project_id)
    try:
        return ap.build_task_proposal(prompt, project_folder=folder, title=title)
    except Exception as e:
        return {"error": str(e)}


def smart_breakdown_task(prompt: str, project_id: Optional[str] = None, with_proposal: bool = True) -> Dict[str, Any]:
    """
    Desglosa una frase o idea en lenguaje natural siempre en UNA SOLA tarea atómica (1 solo paso),
    con título corto y enfocado mediante síntesis semántica, descripción completa,
    criterio de validación concreto, prioridad sugerida, motor IA propuesto y propuesta técnica IA.
    """
    clean = prompt.strip()
    if not clean:
        return {}
    atomic = _build_atomic_task(clean, project_id=project_id)

    atomic["single_step"] = True
    atomic["is_complex"] = False
    atomic["should_decompose"] = False
    atomic["reason"] = "Creación directa en un solo paso con IA."
    atomic["subtasks"] = []
    if with_proposal:
        proposal = build_ai_proposal(clean, project_id=project_id, title=atomic.get("title"))
        atomic["proposal"] = proposal
        # Si la propuesta enriqueció el análisis con ficheros reales del proyecto, refrescar motor propuesto
        try:
            from app.services.model_selector import recommend_model_for_task
            rec = recommend_model_for_task(
                title=atomic.get("title") or "",
                description=clean,
                validation=atomic.get("validation") or "",
                priority=atomic.get("priority") or "media",
                milestone_type=atomic.get("milestone_type") or "manual",
                ai_proposal=(proposal or {}).get("markdown", ""),
                project_id=project_id or "",
                project_folder=_resolve_project_folder(project_id) if project_id else None,
                prefer_available=True,
            )
            atomic["proposed_model"] = rec["proposed_model"]
            atomic["selected_model"] = rec["proposed_model"]
            atomic["model_selection_reason"] = rec["reason"]
            atomic["complexity_level"] = rec["complexity_level"]
            atomic["complexity_label"] = rec["complexity_label"]
            atomic["complexity_score"] = rec["complexity_score"]
        except Exception:
            pass
    return atomic


def parse_and_validate_onenote_pages(pages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Parsea y valida las páginas de una sección de proyecto en OneNote garantizando:
      - 01. Resumen del Proyecto
      - 02. Cambios Introducidos
      - 03. Notas y Mejoras Propuestas
      - Resto de páginas (04+) consideradas y numeradas como Notas ('04. Nota 01 — ...').
    """
    from app.services.onenote_service import validate_section_consistency
    return validate_section_consistency(pages)



