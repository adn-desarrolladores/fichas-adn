# -*- coding: utf-8 -*-
"""Crea los ZIP portables a partir de las compilaciones de PyInstaller.

Comprime directamente desde dist\\ (sin copiar a una carpeta temporal, para
evitar rutas demasiado largas en Windows) y agrega LEEME.txt dentro del ZIP.
"""
import os
import shutil
import sys
import time
import zipfile

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
DIST = os.path.join(LAB, "dist")
DEST = os.path.join(LAB, "distribucion")
EMPAQ = os.path.join(LAB, "empaquetado")

VERSION = "1.4"
APPS = [
    {
        "clave": "con",
        "carpeta": "FichasADN-ConIllustrator",
        "build": os.path.join(DIST, "app-escritorio", "FichasADN-ConIllustrator"),
        "zip": f"FichasADN-ConIllustrator-v{VERSION}-Portable.zip",
        "leeme": "LEEME-ConIllustrator.txt",
    },
    {
        "clave": "sin",
        "carpeta": "FichasADN-SinIllustrator",
        "build": os.path.join(DIST, "app-sin-illustrator", "FichasADN-SinIllustrator"),
        "zip": f"FichasADN-SinIllustrator-PDF-v{VERSION}-Portable.zip",
        "leeme": "LEEME-SinIllustrator.txt",
    },
]


def empaquetar(app, nivel=6):
    build = app["build"]
    carpeta = app["carpeta"]
    exe = os.path.join(build, carpeta + ".exe")
    if not os.path.isfile(exe):
        raise RuntimeError("No existe la compilacion: " + exe)

    leeme = os.path.join(EMPAQ, app["leeme"])
    if not os.path.isfile(leeme):
        raise RuntimeError("No existe el LEEME: " + leeme)

    entradas = [(leeme, carpeta + "/LEEME.txt")]
    for base, _, files in os.walk(build):
        for nombre in files:
            ruta = os.path.join(base, nombre)
            if nombre.lower() == "service_account_keys.json":
                raise RuntimeError("No se puede incluir una clave en el ZIP portable: " + ruta)
            rel = os.path.relpath(ruta, build).replace(os.sep, "/")
            entradas.append((ruta, carpeta + "/" + rel))
    entradas.sort(key=lambda par: par[1])

    os.makedirs(DEST, exist_ok=True)
    destino = os.path.join(DEST, app["zip"])
    temporal = destino + ".tmp"
    print(f"Empaquetando {carpeta} ({len(entradas)} archivos, nivel {nivel})...")
    inicio = time.time()
    with zipfile.ZipFile(temporal, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=nivel, allowZip64=True) as z:
        z.writestr(carpeta + "/", b"")
        for origen, arcname in entradas:
            z.write(origen, arcname)
    os.replace(temporal, destino)
    mb = os.path.getsize(destino) / (1024 * 1024)
    largo_max = max(len(arc) for _, arc in entradas)
    print(f"  -> {destino} ({mb:.1f} MB, {time.time() - inicio:.1f}s, ruta interna mas larga: {largo_max} caracteres)")
    return destino


def main():
    nivel = int(os.environ.get("ZIP_LEVEL", "6"))
    os.makedirs(DEST, exist_ok=True)
    # Limpiar restos de intentos anteriores con carpeta temporal
    restos = os.path.join(LAB, "scratch", "stage_portables")
    if os.path.isdir(restos):
        shutil.rmtree(restos, ignore_errors=True)
    for app in APPS:
        empaquetar(app, nivel)
    shutil.copy2(
        os.path.join(EMPAQ, "LEEME-Distribucion.txt"),
        os.path.join(DEST, "LEEME.txt"),
    )
    print("ZIP portables listos en:", DEST)


if __name__ == "__main__":
    main()
