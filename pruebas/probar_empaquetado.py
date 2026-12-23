# -*- coding: utf-8 -*-
"""Prueba de los artefactos de distribucion: ZIP portables e instaladores."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(LAB, "distribucion")
sys.stdout.reconfigure(encoding="utf-8")

APPS = [
    {
        "clave": "con",
        "zip": "FichasADN-ConIllustrator-v1.4-Portable.zip",
        "instalador": "Instalador-FichasADN-ConIllustrator-v1.4.exe",
        "carpeta": "FichasADN-ConIllustrator",
        "exe": "FichasADN-ConIllustrator.exe",
    },
    {
        "clave": "sin",
        "zip": "FichasADN-SinIllustrator-PDF-v1.4-Portable.zip",
        "instalador": "Instalador-FichasADN-SinIllustrator-PDF-v1.4.exe",
        "carpeta": "FichasADN-SinIllustrator",
        "exe": "FichasADN-SinIllustrator.exe",
    },
]

resultados = []


def check(nombre, cond, detalle=""):
    print(("OK    " if cond else "FALLA "), nombre, detalle)
    resultados.append((nombre, bool(cond)))
    return bool(cond)


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def probar_arranque(exe, etiqueta):
    env = dict(os.environ)
    env["QT_QPA_PLATFORM"] = "offscreen"
    p = subprocess.Popen([exe], env=env, cwd=os.path.dirname(exe))
    try:
        time.sleep(6)
        if p.poll() is not None:
            return check(etiqueta, False, f"terminó con código {p.returncode}")
        return check(etiqueta, True, f"PID {p.pid} vivo")
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=5)
            except Exception:
                p.kill()
                p.wait(timeout=5)
        time.sleep(0.5)


def probar_zip(app, raiz_tmp):
    ruta_zip = os.path.join(DIST, app["zip"])
    if not check(f"ZIP existe ({app['zip']})", os.path.isfile(ruta_zip)):
        return
    with zipfile.ZipFile(ruta_zip) as z:
        nombres = z.namelist()
        malos = [n for n in nombres if n.lower().endswith("service_account_keys.json")]
        check(f"ZIP sin claves ({app['clave']})", not malos, f"{len(nombres)} entradas")
        check(f"ZIP tiene LEEME ({app['clave']})", f"{app['carpeta']}/LEEME.txt" in nombres)
        check(f"ZIP tiene exe ({app['clave']})", f"{app['carpeta']}/{app['exe']}" in nombres)
        corrupto = z.testzip()
        check(f"ZIP íntegro ({app['clave']})", corrupto is None, str(corrupto or ""))

        destino = os.path.join(raiz_tmp, "zip_" + app["clave"])
        z.extractall(destino)
    app_dir = os.path.join(destino, app["carpeta"])
    exe = os.path.join(app_dir, app["exe"])
    check(f"extraído exe ({app['clave']})", os.path.isfile(exe))
    check(f"extraído LEEME ({app['clave']})", os.path.isfile(os.path.join(app_dir, "LEEME.txt")))
    if os.path.isfile(exe):
        probar_arranque(exe, f"arranque portable ({app['clave']})")


def probar_instalador(app, raiz_tmp):
    setup = os.path.join(DIST, app["instalador"])
    if not check(f"instalador existe ({app['instalador']})", os.path.isfile(setup)):
        return

    carpeta_desktop = os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")
    antes_desktop = {}
    if os.path.isdir(carpeta_desktop):
        for n in sorted(os.listdir(carpeta_desktop)):
            if n.lower().endswith(".lnk"):
                p = os.path.join(carpeta_desktop, n)
                antes_desktop[n] = os.path.getmtime(p)

    grupo_inicio = os.path.join(
        os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Fichas ADN"
    )
    inicio_existia = os.path.exists(grupo_inicio)

    destino = os.path.join(raiz_tmp, "inst_" + app["clave"])
    log_inst = os.path.join(raiz_tmp, f"inst_{app['clave']}.log")
    args = [
        setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER",
        f"/DIR={destino}", "/NOICONS", "/MERGETASKS=!desktopicon", f"/LOG={log_inst}",
    ]
    r = subprocess.run(args, timeout=300)
    check(f"instalación silenciosa ({app['clave']})", r.returncode == 0, f"código {r.returncode}")

    exe = os.path.join(destino, app["exe"])
    check(f"exe instalado ({app['clave']})", os.path.isfile(exe))
    check(f"LEEME instalado ({app['clave']})", os.path.isfile(os.path.join(destino, "LEEME.txt")))
    check(f"plantillas instaladas ({app['clave']})",
          all(os.path.isfile(os.path.join(destino, "_internal", f"PLANTILLA_{n}.ai")) for n in ("ARRIENDO", "LOCAL", "VENTA")))
    check(f"sin claves en instalación ({app['clave']})",
          not os.path.exists(os.path.join(destino, "service_account_keys.json")))
    if os.path.isfile(exe):
        probar_arranque(exe, f"arranque instalado ({app['clave']})")

    desinst = os.path.join(destino, "unins000.exe")
    if check(f"desinstalador presente ({app['clave']})", os.path.isfile(desinst)):
        r = subprocess.run([desinst, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], timeout=300)
        check(f"desinstalación silenciosa ({app['clave']})", r.returncode == 0, f"código {r.returncode}")
        for _ in range(40):
            if not os.path.exists(destino):
                break
            time.sleep(0.5)
        check(f"carpeta eliminada tras desinstalar ({app['clave']})", not os.path.exists(destino))

    despues_desktop = {}
    if os.path.isdir(carpeta_desktop):
        for n in sorted(os.listdir(carpeta_desktop)):
            if n.lower().endswith(".lnk"):
                p = os.path.join(carpeta_desktop, n)
                despues_desktop[n] = os.path.getmtime(p)
    check(f"Escritorio intacto durante la prueba ({app['clave']})", antes_desktop == despues_desktop)
    check(f"Menú Inicio intacto durante la prueba ({app['clave']})", os.path.exists(grupo_inicio) == inicio_existia)


def main():
    for nombre in ("LEEME.txt", "SHA256SUMS.txt"):
        check(f"archivo de distribución {nombre}", os.path.isfile(os.path.join(DIST, nombre)))

    # Verificar checksums
    ruta_sums = os.path.join(DIST, "SHA256SUMS.txt")
    if os.path.isfile(ruta_sums):
        with open(ruta_sums, encoding="ascii") as f:
            lineas = [l.strip() for l in f if l.strip()]
        ok_sums = True
        for linea in lineas:
            partes = linea.split("  ", 1)
            if len(partes) != 2:
                ok_sums = False
                continue
            esperado, nombre = partes
            ruta = os.path.join(DIST, nombre)
            if not os.path.isfile(ruta) or sha256(ruta) != esperado:
                ok_sums = False
                print("   checksum distinto:", nombre)
        check("SHA256SUMS.txt coincide", ok_sums, f"{len(lineas)} archivos")

    raiz_tmp = tempfile.mkdtemp(prefix="fichas_pkg_")
    try:
        for app in APPS:
            probar_zip(app, raiz_tmp)
            probar_instalador(app, raiz_tmp)
    finally:
        shutil.rmtree(raiz_tmp, ignore_errors=True)

    print("\n===== RESUMEN EMPAQUETADO =====")
    for nombre, ok in resultados:
        print(f"  {'OK ' if ok else 'FALLA'}  {nombre}")
    ok_total = sum(1 for _, ok in resultados if ok)
    print(f"TOTAL: {ok_total}/{len(resultados)}")
    sys.exit(0 if ok_total == len(resultados) else 1)


if __name__ == "__main__":
    main()
