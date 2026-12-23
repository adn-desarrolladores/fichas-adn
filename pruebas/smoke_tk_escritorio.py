# -*- coding: utf-8 -*-
"""Prueba de humo de la interfaz (sin mostrar ventana)."""
import os
import sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app-escritorio")
sys.path.insert(0, APP)
os.chdir(APP)
sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tk

casos = [
    "https://arrendamientosdelnorte.com/propiedades/arriendo/local/barrio/municipio/10894/",
    "https://arrendamientosdelnorte.com/propiedades/venta/terreno/barrio/municipio/venta3926/",
    "https://arrendamientosdelnorte.com/propiedades/venta/apartamento/barrio/municipio/venta3926/?utm_source=x#frag",
    "https://arrendamientosdelnorte.com/propiedades/arriendo/apartaestudio/barrio/municipio/555",
    "https://arrendamientosdelnorte.com/buscar/?concepto=Venta&tipo=casas",
    "https://arrendamientosdelnorte.com/propiedades/venta/casa-finca/barrio/municipio/venta99/",
]
for url in casos:
    print(tk.extraer_codigo_desde_url(url), "|", tk.detectar_estado_desde_url(url), "|", url)

from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
ex = tk.App()
print("App creada OK; título:", ex.windowTitle())
app.processEvents()
ex.close()
print("SMOKE OK")
