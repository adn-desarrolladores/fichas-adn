# -*- coding: utf-8 -*-
"""Prueba de humo de la interfaz de app-sin-illustrator (sin mostrar ventana)."""
import os
import sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app-sin-illustrator")
sys.path.insert(0, APP)
os.chdir(APP)
sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tk
import bot

fallos = []

# Extracción de código y detección de estado desde la URL
casos = [
    ("https://arrendamientosdelnorte.com/propiedades/arriendo/local/barrio/municipio/10894/", "10894", "arriendo"),
    ("https://arrendamientosdelnorte.com/propiedades/venta/terreno/barrio/municipio/venta3926/", "3926", "venta"),
    ("https://arrendamientosdelnorte.com/propiedades/venta/apartamento/barrio/municipio/venta3926/?utm_source=x#frag", "3926", "venta"),
    ("https://arrendamientosdelnorte.com/propiedades/arriendo/apartaestudio/barrio/municipio/555", "555", "arriendo"),
    ("https://arrendamientosdelnorte.com/buscar/?concepto=Venta&tipo=casas", "codigo_qr_generado", "venta"),
    ("https://arrendamientosdelnorte.com/propiedades/venta/casa-finca/barrio/municipio/venta99/", "99", "venta"),
]
for url, cod, est in casos:
    obtenido = (tk.extraer_codigo_desde_url(url), tk.detectar_estado_desde_url(url))
    ok = obtenido == (cod, est)
    print("OK " if ok else "FALLA", obtenido, "|", url)
    if not ok:
        fallos.append(f"URL {url}: {obtenido} != {(cod, est)}")

# Alias sin Illustrator y mensajes de error orientados a PDF
if tk.start_bot_pdf is not bot.start_bot_pdf or bot.start_bot_pdf is not bot.start_bot_illustrator:
    fallos.append("El alias start_bot_pdf no apunta al generador PDF")
msg_pdf = tk.mensaje_amigable_error("RuntimeError: No se pudo generar la ficha PDF: No se encontró la plantilla")
if "PDF" not in msg_pdf or "Illustrator" in msg_pdf:
    fallos.append(f"Mensaje de error PDF inesperado: {msg_pdf!r}")
print("Mensaje PDF:", msg_pdf)
msg_web = tk.mensaje_amigable_error("RuntimeError: No se pudo consultar el inmueble 9999 en la web")
if "datos del inmueble" not in msg_web:
    fallos.append(f"Mensaje de error web inesperado: {msg_web!r}")
print("Mensaje web:", msg_web)

from PyQt5.QtWidgets import QApplication, QLabel

app = QApplication(sys.argv)
ex = tk.App()
print("App creada OK; título:", ex.windowTitle())
etiquetas = [l.text() for l in ex.findChildren(QLabel) if "Version" in (l.text() or "")]
print("Etiquetas de versión:", etiquetas)
if not any("PDF" in t for t in etiquetas):
    fallos.append("No se encontró la etiqueta de versión PDF")
app.processEvents()
ex.close()

if fallos:
    print("FALLOS:", fallos)
    sys.exit(1)
print("SMOKE PDF OK")
