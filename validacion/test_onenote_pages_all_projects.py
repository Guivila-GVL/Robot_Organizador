import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
sys.path.insert(0, r"D:\OneDrive\04_Desarrollo_proyectos\0000_Utilidades\03_OneNote")

import graph_api
from app.services.onenote_service import (
    audit_all_projects_onenote_consistency,
    validate_section_consistency,
)


def main():
    fix_mode = "--fix" in sys.argv
    print(
        f"Iniciando auditoría de consistencia de OneNote en todos los proyectos "
        f"(modo={'CORRECCIÓN + VALIDACIÓN' if fix_mode else 'VALIDACIÓN'})..."
    )
    report = audit_all_projects_onenote_consistency(api=graph_api, fix=fix_mode)
    if not report.get("success"):
        print(f"❌ Error ejecutando auditoría: {report.get('error')}")
        sys.exit(1)

    if report.get("deleted_orphan_sections"):
        print(f"🧹 Secciones obsoletas eliminadas: {report['deleted_orphan_sections']}")
    if report.get("total_renamed_notes"):
        print(f"🏷️ Páginas adicionales renombradas/numeradas como Notas: {report['total_renamed_notes']}")
    if report.get("total_imported_notes"):
        print(f"📥 Notas adicionales de OneNote importadas en JARVIS: {report['total_imported_notes']}")

    print(
        f"Proyectos auditados: {report['projects_count']} | "
        f"Consistentes: {report['consistent_projects_count']}/{report['projects_count']}"
    )
    if report.get("remaining_orphan_sections"):
        print(f"⚠️ Secciones huérfanas restantes: {report['remaining_orphan_sections']}")
    print("-" * 72)

    for proj in report["projects"]:
        status = "✅ CONSISTENTE" if proj["consistent"] else "❌ INCONSISTENTE"
        print(f"[{status}] {proj['project_name']} -> Sección: {proj.get('section_name')}")
        slots = proj.get("slots") or {}
        print(f"      01: {slots.get('01')}")
        print(f"      02: {slots.get('02')}")
        print(f"      03: {slots.get('03')}")
        for en in proj.get("extra_notes") or []:
            print(f"      {en['page_num']:02d}: {en['title']}")
        for issue in proj.get("issues") or []:
            print(f"      ⚠️ {issue}")
        print()

    print("-" * 72)
    if report["consistent"]:
        print(
            "RESULTADO GLOBAL: ✅ 100% CONSISTENTE (01. Resumen del Proyecto, "
            "02. Cambios Introducidos, 03. Notas y Mejoras Propuestas y 04+ Notas numeradas)."
        )
        sys.exit(0)
    else:
        print("RESULTADO GLOBAL: ❌ SE DETECTARON INCONSISTENCIAS EN ONENOTE.")
        sys.exit(1)


if __name__ == "__main__":
    main()
