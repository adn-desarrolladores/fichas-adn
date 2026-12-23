# -*- coding: utf-8 -*-
"""Pruebas sin interfaz de la copia app-escritorio (funciones compartidas)."""
import contextlib
import io
import os
import sys
import time

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app-escritorio")
sys.path.insert(0, APP)
os.chdir(APP)
sys.stdout.reconfigure(encoding="utf-8")

LLAVE = os.path.normpath(os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..",
    "Backend-Gestor-Clientes-main", "Backend-Gestor-Clientes-main", "service_account_keys.json",
))

import bot
import main
import extraer_codigos

# La llave de Google Sheets vive en el backend; para la prueba se apunta allí en solo lectura.
extraer_codigos.ruta_archivo = lambda nombre: LLAVE if nombre == "service_account_keys.json" else nombre


def silencioso(func, *args, **kwargs):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = func(*args, **kwargs)
    return res, buf.getvalue()


print("== construir_url", flush=True)
for args in [("10894", "arriendo", "Local"), ("3926", "venta", "Terreno"), ("555", "arriendo", "Apartaestudio"), ("99", "venta", "Casa-Finca")]:
    print("  ", args, "->", bot.construir_url(*args))

print("== preparar_ficha", flush=True)
for cod, est in [("10894", "arriendo"), ("3926", "venta")]:
    f = bot.preparar_ficha(cod, est)
    print("  ", cod, est, "url:", f["url"], "| tipo:", f["tipo_inmueble"], "| es_local:", f["es_local"], "| faltantes:", f["faltantes"])

print("== main.get_chromium_path:", main.get_chromium_path(), flush=True)
print("== hojas: extraer_codigos", flush=True)
for tipo, estado, sede in [("arriendo", "apartamentos", "bello"), ("arriendo", "locales", "bello"), ("venta", "apartamentos", "bello")]:
    cods, _ = silencioso(main.extraer_codigos, tipo, estado, sede)
    print("  ", (tipo, estado, sede), "->", len(cods), cods[:5])

print("== validaciones directas de la API", flush=True)
t0 = time.time()
web, _ = silencioso(main.obtener_codigos_web, "Arriendo", "locales")
print("   Arriendo/locales:", len(web), "| 10894 en web:", "10894" in web, "tipo:", web.get("10894"), "| %.1fs" % (time.time() - t0))
t0 = time.time()
web2, _ = silencioso(main.obtener_codigos_web, "Venta", "casas")
print("   Venta/casas:", len(web2), "| tipos:", sorted(set(web2.values())), "| %.1fs" % (time.time() - t0))
print("   existe_codigo_en_web(Venta, 3926, 'todos'):", main.existe_codigo_en_web("Venta", "3926"))
print("   existe_codigo_en_web(Venta, 999999, 'todos'):", main.existe_codigo_en_web("Venta", "999999"))
print("   existe_codigo_en_web(Arriendo, 10894, 'locales'):", main.existe_codigo_en_web("Arriendo", "10894", "locales"))
print("   existe_codigo_en_web(Arriendo, 10894, 'apartamentos'):", main.existe_codigo_en_web("Arriendo", "10894", "apartamentos"))

print("== diagnóstico completo (API)", flush=True)
for tipo, estado, sede in [("arriendo", "apartamentos", "bello"), ("arriendo", "locales", "bello"), ("venta", "apartamentos", "bello")]:
    for modo in ["nuevos", "verificar", "faltantes"]:
        t0 = time.time()
        try:
            res, salida = silencioso(main.ejecutar_bot_buscar_codigo, tipo, estado, sede, modo=modo)
            tipos = sorted(set(str(r[1]) for r in res))
            print(f"   {tipo}/{estado}/{sede} modo={modo} -> {len(res)} {tipos} ({time.time()-t0:.1f}s) ej: {res[:4]}", flush=True)
        except Exception as e:
            print(f"   ERR {tipo}/{estado}/{sede} modo={modo}: {type(e).__name__}: {e}", flush=True)
print("FIN", flush=True)
