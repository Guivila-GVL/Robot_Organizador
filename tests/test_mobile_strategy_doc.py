import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRATEGY_DOC = os.path.join(BASE_DIR, "docs", "ESTRATEGIA_VERSION_MOVIL.md")
INDEX_DOC = os.path.join(BASE_DIR, "docs", "00_Indice_Documentacion.md")
MAIN_PY = os.path.join(BASE_DIR, "app", "main.py")


def test_mobile_strategy_document_exists_and_covers_user_goals():
    assert os.path.isfile(STRATEGY_DOC), "Debe existir docs/ESTRATEGIA_VERSION_MOVIL.md"
    with open(STRATEGY_DOC, "r", encoding="utf-8") as f:
        content = f.read()

    # Secciones obligatorias del análisis
    for section in [
        "## 1. Diagnóstico de la Situación Actual",
        "## 2. Qué Debe Tener la Versión Móvil",
        "## 3. Comparativa de Alternativas Técnicas",
        "## 4. Arquitectura Recomendada",
        "## 5. Hoja de Ruta de Implementación",
        "## 6. Recomendación Final",
    ]:
        assert section in content, f"Falta la sección obligatoria: {section}"

    # Requisitos funcionales pedidos por el usuario en la tarea #243
    lower = content.lower()
    for keyword in [
        "crear tareas con ayuda de la ia",
        "cola global",
        "avanzar",
        "progreso",
        "/mobile",
        "tailscale",
        "pwa",
        "telegram",
        "0.0.0.0",
    ]:
        assert keyword in lower, f"La estrategia debe abordar '{keyword}'"


def test_mobile_strategy_references_real_fastapi_endpoints():
    with open(STRATEGY_DOC, "r", encoding="utf-8") as f:
        doc_content = f.read()
    with open(MAIN_PY, "r", encoding="utf-8") as f:
        main_content = f.read()

    # Extraer todos los endpoints /api/... mencionados en el documento
    referenced_endpoints = set(re.findall(r"/api/[a-zA-Z0-9_\-\{\}/]+", doc_content))
    assert referenced_endpoints, "El documento debe referenciar endpoints reales de la API"

    # Extraer rutas declaradas en app/main.py
    declared_routes = set(re.findall(r'@app\.(?:get|post|put|patch|delete)\("(/api/[^"]+)"', main_content))

    missing = referenced_endpoints - declared_routes
    assert not missing, f"Endpoints referenciados en la estrategia que no existen en app/main.py: {missing}"


def test_docs_index_links_mobile_strategy():
    with open(INDEX_DOC, "r", encoding="utf-8") as f:
        index_content = f.read()
    assert "ESTRATEGIA_VERSION_MOVIL.md" in index_content, "El índice debe enlazar ESTRATEGIA_VERSION_MOVIL.md"
