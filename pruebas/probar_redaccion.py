# -*- coding: utf-8 -*-
"""Verifica qué texto queda tras la redacción de marcadores en cada plantilla."""
import os
import sys

import pymupdf

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(LAB, "app-sin-illustrator")
sys.path.insert(0, APP)
sys.stdout.reconfigure(encoding="utf-8")

import motor_pdf

ESTATICOS = [
    "Precio:", "pesos", "Código:", "Barrio:", "Área:",
    "Consultar Restricciones.", "Más información en QR:",
    "Datos sujetos a cambios.", "Consultar con asesor.",
]

valores = {
    "{{tipo}}": "Local", "{{municipio}}": "Bello", "{{precio}}": "$1’250.000.000",
    "{{codigo}}": "11762", "{{barrio}}": "La Gabriela", "{{area}}": "120 m² aprox.",
    "{{piso}}": "1°Piso", "{{datos_generales}}": "Piso En Baldosa",
    "{{tipo_vivienda}}": "En Edificación",
}

for nombre in ["PLANTILLA_ARRIENDO.ai", "PLANTILLA_LOCAL.ai", "PLANTILLA_VENTA.ai"]:
    print("=" * 80)
    print(nombre)
    doc = pymupdf.open(os.path.join(APP, nombre))
    page = doc[0]
    fuentes = motor_pdf.resolver_fuentes(list(valores.values()))
    ops, redacts = motor_pdf._calcular_ops(page, valores, fuentes, log=print)
    for i, r in enumerate(redacts):
        print(f"  redact {i}: ({r.x0:.2f},{r.y0:.2f},{r.x1:.2f},{r.y1:.2f}) ancho={r.width:.2f} alto={r.height:.2f}")
    for r in redacts:
        page.add_redact_annot(r, fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    texto = page.get_text()
    print("  TEXTO RESTANTE:", repr(texto))
    faltan = [t for t in ESTATICOS if t not in texto]
    sobra = "{{" in texto or "}}" in texto
    print("  estáticos faltantes:", faltan, "| marcadores sobrantes:", sobra)
    print("  RESULTADO:", "OK" if not faltan and not sobra else "FALLA")
    doc.close()
