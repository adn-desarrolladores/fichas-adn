# -*- coding: utf-8 -*-
"""Pruebas extra del motor PDF: bloqueo de archivo, imágenes ausentes y alias."""
import os
import shutil
import sys

import pymupdf

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(LAB, "app-sin-illustrator")
sys.path.insert(0, APP)
os.chdir(APP)
sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import bot
import motor_pdf

SCRATCH = os.path.join(LAB, "scratch")
SALIDA = os.path.join(SCRATCH, "salida_pdf_extra")
if os.path.isdir(SALIDA):
    shutil.rmtree(SALIDA)
os.makedirs(SALIDA)

resultados = []


def check(nombre, cond, detalle=""):
    print(("OK    " if cond else "FALLA "), nombre, detalle)
    resultados.append((nombre, bool(cond)))


# 1) Selección de plantillas y alias
check("alias start_bot_pdf", bot.start_bot_pdf is bot.start_bot_illustrator)
check("plantilla venta", motor_pdf.elegir_plantilla("venta", True).endswith("PLANTILLA_VENTA.ai"))
check("plantilla local", motor_pdf.elegir_plantilla("arriendo", True).endswith("PLANTILLA_LOCAL.ai"))
check("plantilla arriendo", motor_pdf.elegir_plantilla("arriendo", False).endswith("PLANTILLA_ARRIENDO.ai"))
check("plantilla mayúsculas", motor_pdf.elegir_plantilla("VENTA", False).endswith("PLANTILLA_VENTA.ai"))

ficha = bot.preparar_ficha("10894", "arriendo")
portada = os.path.join(SCRATCH, "fotos", "arr_10894.jpg")
qr = os.path.join(SCRATCH, "QR-poc10894.png")
if not os.path.isfile(portada):
    portada = os.path.join(SCRATCH, "tpl_xref_45.png")
base = {
    "{{tipo}}": "Local", "{{municipio}}": "Bello", "{{precio}}": "$200.000",
    "{{codigo}}": "10894", "{{barrio}}": "La Gabriela",
    "{{area}}": "3 m² aprox.", "{{piso}}": "1°Piso",
    "{{datos_generales}}": "Piso En Baldosa", "{{tipo_vivienda}}": "En Edificación",
}

# 2) Imágenes ausentes: conserva las de la plantilla y avisa
carpeta = os.path.join(SALIDA, "imagenes_ausentes")
logs = []
pdf = motor_pdf.generar_ficha_pdf(
    "SINIMG", "arriendo", carpeta,
    ruta_portada=os.path.join(SALIDA, "no_existe_portada.jpg"),
    ruta_qr=os.path.join(SALIDA, "no_existe_qr.png"),
    reemplazos=base, es_local=True, log=logs.append,
)
doc = pymupdf.open(pdf)
page = doc[0]
texto = page.get_text()
imgs = [(i[2], i[3]) for i in page.get_images(full=True)]
check("imagen ausente no rompe", os.path.isfile(pdf))
check("aviso portada ausente", any("portada" in l and "No existe" in l for l in logs))
check("aviso QR ausente", any("QR" in l and "No existe" in l for l in logs))
check("conserva 2 imágenes de plantilla", len(imgs) == 2, str(imgs))
check("texto correcto sin imágenes nuevas", "Local en Bello" in texto and "{{" not in texto)
doc.close()

# 3) Archivo bloqueado: debe guardar Ficha-CODIGO (2).pdf sin tocar el original
import msvcrt

carpeta = os.path.join(SALIDA, "bloqueo")
os.makedirs(carpeta)
params = dict(
    ruta_portada=portada, ruta_qr=qr, reemplazos=base, es_local=True,
    log=lambda *a, **k: None,
)
pdf1 = motor_pdf.generar_ficha_pdf("BLOQ", "arriendo", carpeta, **params)
check("primer guardado", os.path.basename(pdf1) == "Ficha-BLOQ.pdf" and os.path.isfile(pdf1))

manejadores = []
esperados = [(pdf1, 2), (os.path.join(carpeta, "Ficha-BLOQ (2).pdf"), 3)]
ok_bloqueo = True
detalle = ""
try:
    for ruta_a_bloquear, siguiente in esperados:
        if not os.path.exists(ruta_a_bloquear):
            # se genera antes de bloquear (el (2) se crea en la primera vuelta)
            pass
        manejador = open(ruta_a_bloquear, "r+b")
        msvcrt.locking(manejador.fileno(), msvcrt.LK_NBLCK, 1)
        manejadores.append(manejador)
        salida = motor_pdf.generar_ficha_pdf("BLOQ", "arriendo", carpeta, **params)
        nombre_esperado = f"Ficha-BLOQ ({siguiente}).pdf"
        if os.path.basename(salida) != nombre_esperado or not os.path.isfile(salida):
            ok_bloqueo = False
            detalle = f"se esperaba {nombre_esperado} y se obtuvo {salida}"
            break
        detalle = os.path.basename(salida)
finally:
    for m in manejadores:
        try:
            m.seek(0)
            msvcrt.locking(m.fileno(), msvcrt.LK_UNLCK, 1)
        except Exception:
            pass
        m.close()

check("guardado con archivo bloqueado", ok_bloqueo, detalle)
verificar = os.path.join(carpeta, "Ficha-BLOQ (3).pdf")
check("existe Ficha-BLOQ (3).pdf", os.path.isfile(verificar))
for nombre_pdf, etiqueta in ((verificar, "PDF tras bloqueo es válido"), (pdf1, "PDF bloqueado original intacto"), (os.path.join(carpeta, "Ficha-BLOQ (2).pdf"), "PDF (2) válido")):
    if os.path.isfile(nombre_pdf):
        try:
            d = pymupdf.open(nombre_pdf)
            check(etiqueta, "Local en Bello" in d[0].get_text() and "$200.000" in d[0].get_text())
            d.close()
        except Exception as e:
            check(etiqueta, False, repr(e))
    else:
        check(etiqueta, False, "no existe " + nombre_pdf)

# 4) Flujo completo bot.start_bot_pdf SIN ficha previa (consulta la API)
carpeta = os.path.join(SALIDA, "flujo_sin_ficha")
os.makedirs(carpeta)
try:
    pdf = bot.start_bot_pdf("10894", "arriendo", carpeta, portada, qr)
    doc = pymupdf.open(pdf)
    page = doc[0]
    texto = page.get_text()
    imgs = [(i[2], i[3]) for i in page.get_images(full=True)]
    ok = (
        os.path.basename(pdf) == "Ficha-10894.pdf"
        and "Local en Bello" in texto
        and "$200.000" in texto
        and "10894" in texto
        and "La Gabriela" in texto
        and "{{" not in texto
        and len(imgs) == 4  # 2 originales + 2 reemplazos internos de PyMuPDF
    )
    check("start_bot_pdf sin ficha (API + PDF)", ok, f"{os.path.basename(pdf)} imgs={len(imgs)}")
    check("portada copiada a la carpeta", os.path.isfile(os.path.join(carpeta, os.path.basename(portada))))
    doc.close()
except Exception as e:
    check("start_bot_pdf sin ficha (API + PDF)", False, repr(e))

print("\n===== RESUMEN EXTRA =====")
for nombre, ok in resultados:
    print(f"  {'OK ' if ok else 'FALLA'}  {nombre}")
total_ok = sum(1 for _, ok in resultados if ok)
print(f"TOTAL: {total_ok}/{len(resultados)}")
sys.exit(0 if total_ok == len(resultados) else 1)
