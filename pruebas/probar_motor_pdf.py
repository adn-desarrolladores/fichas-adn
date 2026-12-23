# -*- coding: utf-8 -*-
"""Pruebas del motor PDF sin Illustrator con códigos reales y casos límite."""
import os
import shutil
import sys

import pymupdf
import requests

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(LAB, "app-sin-illustrator")
sys.path.insert(0, APP)
os.chdir(APP)
sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import bot
import motor_pdf
from tk import generar_qr_con_logo

SCRATCH = os.path.join(LAB, "scratch")
SALIDA = os.path.join(SCRATCH, "salida_pdf")
FOTOS = os.path.join(SCRATCH, "fotos")
for d in (SALIDA, FOTOS):
    os.makedirs(d, exist_ok=True)
API = "https://arrendamientosdelnorte.com/wp-json/anorte/v1"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def bajar_portada(concepto, codigo):
    r = requests.get(API + "/buscador", params={"concepto": concepto, "codigo": str(codigo), "per_page": 10}, headers=UA, timeout=30)
    r.raise_for_status()
    for item in r.json().get("data") or []:
        if str(item.get("codigo")) != str(codigo):
            continue
        for rec in item.get("recursos") or []:
            url = rec.get("img") or ""
            if not url:
                continue
            ext = os.path.splitext(url.split("?")[0])[1] or ".jpg"
            destino = os.path.join(FOTOS, f"{concepto[:3].lower()}_{codigo}{ext}")
            if not os.path.isfile(destino):
                rr = requests.get(url, headers=UA, timeout=30)
                rr.raise_for_status()
                with open(destino, "wb") as f:
                    f.write(rr.content)
            return destino
    return None


def candidatos(concepto, tipo_api, limite=12):
    r = requests.get(API + "/buscador", params={"concepto": concepto, "tipo": tipo_api, "per_page": limite, "page": 1}, headers=UA, timeout=30)
    r.raise_for_status()
    return [str(it.get("codigo")) for it in (r.json().get("data") or []) if it.get("codigo")]


def buscar_caso(concepto, tipo_api, esperado, usados):
    estado = "venta" if concepto == "Venta" else "arriendo"
    for code in candidatos(concepto, tipo_api):
        if code in usados:
            continue
        try:
            ficha = bot.preparar_ficha(code, estado)
        except Exception as e:
            print(f"   (descartado {code}: {type(e).__name__})")
            continue
        if esperado.lower() in (ficha["tipo_inmueble"] or "").lower():
            return code, ficha
    return None, None


def renderizar(pdf, png, top_png=None, bot_png=None):
    doc = pymupdf.open(pdf)
    page = doc[0]
    pix = page.get_pixmap(matrix=pymupdf.Matrix(3, 3))
    pix.save(png)
    from PIL import Image
    im = Image.open(png)
    if top_png:
        im.crop((0, 0, im.width, 960)).save(top_png)
    if bot_png:
        im.crop((0, 900, im.width, im.height)).save(bot_png)
    texto = page.get_text()
    fuentes = sorted(set(f[3] for f in page.get_fonts(full=True)))
    imgs = [(i[0], i[2], i[3]) for i in page.get_images(full=True)]
    doc.close()
    return texto, fuentes, imgs


def probar_caso(etiqueta, estado, code, ficha, portada=None):
    print("\n=== CASO", etiqueta, code, estado, "| tipo:", ficha["tipo_inmueble"], "| local:", ficha["es_local"])
    print("    reemplazos:", ficha["reemplazos"])
    carpeta = os.path.join(SALIDA, f"{etiqueta}_{estado}_{code}")
    if os.path.isdir(carpeta):
        shutil.rmtree(carpeta)
    os.makedirs(carpeta)
    nombre_qr = f"{'venta' if estado == 'venta' else ''}{code}"
    ruta_qr = generar_qr_con_logo(ficha["url"], carpeta, nombre_archivo=nombre_qr)
    if portada is None:
        portada = bajar_portada("Venta" if estado == "venta" else "Arriendo", code)
    if not portada:
        portada = os.path.join(SCRATCH, "tpl_xref_45.png")
    print("    portada:", portada, "| qr:", ruta_qr)
    pdf = bot.start_bot_illustrator(code, estado, carpeta, portada, ruta_qr, ficha=ficha)
    print("    PDF:", pdf, os.path.getsize(pdf), "bytes")
    png = os.path.join(carpeta, "render.png")
    top = os.path.join(carpeta, "render_top.png")
    botp = os.path.join(carpeta, "render_bot.png")
    texto, fuentes, imgs = renderizar(pdf, png, top, botp)
    print("    fuentes embebidas:", fuentes)
    print("    imágenes:", imgs)
    errores = []
    if "{{" in texto or "}}" in texto:
        errores.append("quedaron marcadores {{...}} en el texto")
    for estatico in ("Precio:", "pesos", "Código:", "Barrio:", "Área:", "Consultar Restricciones.", "Más información en QR:", "Datos sujetos a cambios.", "Consultar con asesor."):
        if estatico not in texto:
            errores.append(f"falta texto estático {estatico!r}")
    r = ficha["reemplazos"]
    for clave, esperado in r.items():
        if clave in ("{{datos_generales}}", "{{precio}}"):
            continue
        if esperado and esperado not in texto:
            if clave == "{{tipo_vivienda}}" and esperado == "En Edificación":
                continue  # puede partirse en dos líneas
            errores.append(f"no aparece {clave}={esperado!r} en el texto")
    if r["{{codigo}}"] not in texto:
        errores.append("no aparece el código")
    print("    texto extraído:", repr(texto[:400]))
    print("    RESULTADO:", "OK" if not errores else "ERRORES: " + "; ".join(errores))
    return not errores


def probar_sintetico(etiqueta, estado, es_local, reemplazos):
    print("\n=== SINTÉTICO", etiqueta, estado, "es_local:", es_local)
    carpeta = os.path.join(SALIDA, "sint_" + etiqueta)
    if os.path.isdir(carpeta):
        shutil.rmtree(carpeta)
    os.makedirs(carpeta)
    qr = os.path.join(SCRATCH, "QR-poc10894.png")
    portada = os.path.join(FOTOS, "arr_10894.jpg")
    if not os.path.isfile(portada):
        portada = os.path.join(SCRATCH, "tpl_xref_45.png")
    pdf = motor_pdf.generar_ficha_pdf("TEST", estado, carpeta, portada, qr, reemplazos=reemplazos, es_local=es_local)
    png = os.path.join(carpeta, "render.png")
    top = os.path.join(carpeta, "render_top.png")
    botp = os.path.join(carpeta, "render_bot.png")
    texto, fuentes, imgs = renderizar(pdf, png, top, botp)
    print("    PDF:", pdf, os.path.getsize(pdf), "bytes | fuentes:", fuentes)
    faltan = [e for e in ("Precio:", "pesos", "Código:", "Barrio:", "Área:", "Consultar Restricciones.", "Más información en QR:", "Datos sujetos a cambios.", "Consultar con asesor.") if e not in texto]
    print("    faltan estáticos:", faltan)
    print("    texto:", repr(texto[:300]))
    ok = "{{" not in texto and "}}" not in texto and not faltan
    print("    RESULTADO:", "OK" if ok else "ERRORES")
    return ok


def main():
    resultados = []
    usados = set()

    # Casos reales fijos
    for etiqueta, estado, code in [("real_local", "arriendo", "10894"), ("real_terreno", "venta", "3926")]:
        ficha = bot.preparar_ficha(code, estado)
        usados.add(code)
        resultados.append((etiqueta, probar_caso(etiqueta, estado, code, ficha)))

    # Buscar casos reales para otros tipos
    busquedas = [
        ("real_apto_arr", "Arriendo", "apartamento", "Apartamento"),
        ("real_apto_ven", "Venta", "apartamento", "Apartamento"),
        ("real_casa_arr", "Arriendo", "casa", "Casa"),
        ("real_casa_ven", "Venta", "casa", "Casa"),
        ("real_aptoest", "Arriendo", "apartaestudio", "Apartaestudio"),
    ]
    for etiqueta, concepto, tipo_api, esperado in busquedas:
        estado = "venta" if concepto == "Venta" else "arriendo"
        code, ficha = buscar_caso(concepto, tipo_api, esperado, usados)
        if not code:
            print("\n=== No se encontró caso real para", etiqueta)
            resultados.append((etiqueta, False))
            continue
        usados.add(code)
        resultados.append((etiqueta, probar_caso(etiqueta, estado, code, ficha)))

    # Casos sintéticos con textos largos
    base = {
        "{{tipo}}": "Apartaestudio",
        "{{municipio}}": "Copacabana",
        "{{precio}}": "$1’250.000.000",
        "{{codigo}}": "11762",
        "{{barrio}}": "Urbanización Villas de La Colina",
        "{{area}}": "120 m² aprox.",
        "{{piso}}": "12°Piso",
        "{{datos_generales}}": "Sala, Comedor, Cocina, 3 Alcobas, 2 Baños, Parqueadero, Zona de Ropas y Balcón",
        "{{tipo_vivienda}}": "En Urb.Cerrada",
    }
    resultados.append(("sint_arriendo_largo", probar_sintetico("arriendo_largo", "arriendo", False, base)))
    base_local = dict(base)
    base_local.update({
        "{{tipo}}": "Local",
        "{{municipio}}": "Bello",
        "{{precio}}": "$250.000.000",
        "{{codigo}}": "10002",
        "{{barrio}}": "Centro Comercial Los Molinos",
        "{{area}}": "250 m² aprox.",
        "{{piso}}": "2°Piso",
        "{{datos_generales}}": "Sala, Comedor, Cocina, 2 Alcobas, 2 Baños, Parqueadero",
    })
    resultados.append(("sint_local_largo", probar_sintetico("local_largo", "arriendo", True, base_local)))
    base_venta = dict(base)
    base_venta.update({
        "{{precio}}": "$7’000.000",
        "{{codigo}}": "3926",
        "{{barrio}}": "Jardines De La Fe",
        "{{area}}": "4 m² aprox.",
        "{{piso}}": "0°Piso",
        "{{datos_generales}}": "",
        "{{tipo}}": "Terreno",
        "{{municipio}}": "Bello",
    })
    resultados.append(("sint_venta_min", probar_sintetico("venta_min", "venta", False, base_venta)))

    # Prueba de fuentes alternativas (Arial Narrow y base14)
    print("\n=== PRUEBA DE RESPALDO DE FUENTES")
    originales = (motor_pdf.USAR_MYRIAD, motor_pdf.USAR_ARIAL_NARROW, motor_pdf.USAR_ARIAL, motor_pdf.USAR_BASE14)
    try:
        motor_pdf.USAR_MYRIAD = False
        textos = list(base.values()) + [" en ", "."]
        fuentes = motor_pdf.resolver_fuentes(textos)
        print("  sin Myriad ->", fuentes["nombre"])
        resultados.append(("fuentes_arial_narrow", fuentes["nombre"] == "Arial Narrow"))
        motor_pdf.USAR_ARIAL_NARROW = False
        motor_pdf.USAR_ARIAL = False
        fuentes = motor_pdf.resolver_fuentes(textos)
        print("  solo base14 ->", fuentes["nombre"])
        resultados.append(("fuentes_base14", fuentes["nombre"].startswith("Helvetica")))
        # generar con Arial Narrow y con base14 para revisar render
        motor_pdf.USAR_MYRIAD, motor_pdf.USAR_ARIAL_NARROW, motor_pdf.USAR_ARIAL, motor_pdf.USAR_BASE14 = False, True, True, True
        resultados.append(("render_arial_narrow", probar_sintetico("fuente_arialnarrow", "arriendo", False, base)))
        motor_pdf.USAR_ARIAL_NARROW, motor_pdf.USAR_ARIAL = False, False
        resultados.append(("render_base14", probar_sintetico("fuente_base14", "venta", False, base_venta)))
    finally:
        motor_pdf.USAR_MYRIAD, motor_pdf.USAR_ARIAL_NARROW, motor_pdf.USAR_ARIAL, motor_pdf.USAR_BASE14 = originales

    print("\n===== RESUMEN =====")
    for nombre, ok in resultados:
        print(f"  {'OK ' if ok else 'FALLA'}  {nombre}")
    print("TOTAL:", sum(1 for _, ok in resultados if ok), "/", len(resultados))


if __name__ == "__main__":
    main()
