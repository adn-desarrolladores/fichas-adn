import os
import sys
import time

import requests

from extraer_codigos import obtener_codigos

API_BASE = "https://arrendamientosdelnorte.com/wp-json/anorte/v1"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
PER_PAGE_API = 200

# La API pública del buscador recibe el tipo de inmueble en singular.
TIPOS_API = {
    "apartamentos": "apartamento",
    "apartaestudios": "apartaestudio",
    "casas": "casa",
    "locales": "local",
}

# Mapeo que usa la web en /buscar/ (solo para el respaldo con Playwright).
MAPEO_TIPOS_WEB = {
    "apartamentos": "Apartamento",
    "apartaestudios": "Apartaestudio",
    "locales": "Local",
    "casas": "Casa",
}


def resource_path(relative_path):
    """Obtiene la ruta absoluta de los recursos, compatible con PyInstaller."""
    if hasattr(sys, "_MEIPASS"):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


# Si la app trae su propio Chromium, Playwright lo usa; si no, se busca en el sistema.
_ms_playwright = resource_path("ms-playwright")
if os.path.isdir(_ms_playwright):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = _ms_playwright

LAUNCH_ARGS = [
    "--no-sandbox",
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-sync",
    "--disable-translate",
    "--disable-notifications",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
    "--disable-ipc-flooding-protection",
    "--disable-hang-monitor",
    "--disable-prompt-on-repost",
    "--disable-domain-reliability",
    "--no-zygote",
    "--single-process",
]


# =====================================================================
# DIAGNÓSTICO POR API PÚBLICA (método principal, sin navegador)
# =====================================================================

def _concepto_api(tipo):
    return "Venta" if (tipo or "").strip().lower() == "venta" else "Arriendo"


def _filtro_tipo_api(estado):
    estado = (estado or "").strip().lower()
    if estado in ("", "todos"):
        return ""
    return TIPOS_API.get(estado, estado)


def _api_get(ruta, params=None, timeout=30):
    resp = requests.get(
        API_BASE + ruta,
        params=params or {},
        headers={"User-Agent": USER_AGENT},
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()


def _acumular_codigos(codigos, datos):
    for item in datos or []:
        codigo = str(item.get("codigo") or "").strip()
        if codigo:
            codigos[codigo] = str(item.get("tipo") or "").strip() or "Inmueble"


def obtener_codigos_web(concepto, tipo_inmueble="todos"):
    """Devuelve {codigo: tipo_real} con todos los inmuebles publicados en la web
    para un concepto (Arriendo/Venta) y tipo de inmueble, usando la API pública."""
    params = {"concepto": concepto, "page": 1, "per_page": PER_PAGE_API}
    filtro = _filtro_tipo_api(tipo_inmueble)
    if filtro:
        params["tipo"] = filtro

    primera = _api_get("/buscador", params, timeout=45)
    total = int(primera.get("total") or 0)
    paginas = int(primera.get("total_pages") or 1)
    datos = primera.get("data") or []
    recibidos = len(datos)
    codigos = {}
    _acumular_codigos(codigos, datos)

    for page in range(2, paginas + 1):
        params_pagina = dict(params)
        params_pagina["page"] = page
        ultimo_error = None
        for intento in range(2):
            try:
                j = _api_get("/buscador", params_pagina, timeout=45)
                datos = j.get("data") or []
                ultimo_error = None
                break
            except Exception as e:
                ultimo_error = e
                time.sleep(1)
        if ultimo_error is not None:
            raise RuntimeError(f"Error consultando la página {page} de la API: {ultimo_error}") from ultimo_error
        if not datos:
            break
        recibidos += len(datos)
        _acumular_codigos(codigos, datos)

    if total and recibidos < total:
        raise RuntimeError(f"La API devolvió {recibidos} de {total} inmuebles publicados")

    return codigos


def existe_codigo_en_web(concepto, codigo, tipo_inmueble="todos"):
    """Valida un código puntual contra la API (con el mismo filtro de tipo)."""
    params = {"concepto": concepto, "codigo": str(codigo), "per_page": 10}
    filtro = _filtro_tipo_api(tipo_inmueble)
    if filtro:
        params["tipo"] = filtro
    try:
        j = _api_get("/buscador", params, timeout=20)
    except Exception as e:
        print(f"⚠️ No se pudo validar el código {codigo} en la API ({e}); se asume que existe.")
        return True
    return any(
        str(item.get("codigo") or "").strip() == str(codigo)
        for item in (j.get("data") or [])
    )


def extraer_codigos(tipo, estado="todos", sede="bello"):
    codigos = obtener_codigos(tipo, estado, sede)
    tipo_amigable = estado.capitalize()
    return [(str(c), tipo_amigable) for c in codigos]


def diagnosticar_codigos(tipo, estado, sede, modo="nuevos", maximo=200, codigos_existentes=None):
    """Compara los códigos de la hoja de inventario con los publicados en la web.

    tipo: "arriendo" o "venta" (concepto).
    estado: tipo de inmueble en plural ("apartamentos", "casas", "locales",
            "apartaestudios" o "todos").
    modo: "nuevos" (en la web y no en la hoja), "faltantes" (en la hoja y no
          en la web) o "verificar" (en ambas).
    Devuelve una lista de tuplas (codigo, tipo).
    """
    concepto = _concepto_api(tipo)
    if codigos_existentes is None:
        codigos_existentes = extraer_codigos(tipo, estado, sede)

    codigos_hoja_set = set(str(item[0]).strip() for item in codigos_existentes if str(item[0]).strip())

    print(f"🔎 Comparando {len(codigos_hoja_set)} códigos de la hoja contra la web ({concepto} / {estado})...")
    codigos_web = obtener_codigos_web(concepto, estado)
    print(f"🌐 Inmuebles publicados encontrados en la web: {len(codigos_web)}")

    if modo == "nuevos":
        encontrados = []
        for codigo, tipo_real in codigos_web.items():
            if codigo not in codigos_hoja_set:
                encontrados.append((codigo, tipo_real))
                print(f"✅ Nuevo: {codigo} ({tipo_real})")
                if maximo and len(encontrados) >= maximo:
                    break
        return encontrados

    if modo == "verificar":
        encontrados = []
        for codigo, tipo_real in codigos_web.items():
            if codigo in codigos_hoja_set:
                encontrados.append((codigo, tipo_real))
                print(f"✔ Verificado: {codigo}")
                if maximo and len(encontrados) >= maximo:
                    break
        return encontrados

    if modo == "faltantes":
        faltantes = []
        faltantes_set = set()
        print("🔁 Iniciando validación por código...")
        for codigo, tipo_original in codigos_existentes:
            codigo = str(codigo).strip()
            if not codigo or codigo in faltantes_set:
                continue
            if codigo in codigos_web or existe_codigo_en_web(concepto, codigo, "todos"):
                continue
            faltantes.append((codigo, tipo_original))
            faltantes_set.add(codigo)
            print(f"❌ Faltante REAL: {codigo}")
        return faltantes

    raise ValueError(f"Modo de búsqueda desconocido: {modo}")


# =====================================================================
# RESPALDO CON PLAYWRIGHT (solo si la API pública falla)
# =====================================================================

def get_chromium_path():
    """Busca el Chromium empaquetado (ms-playwright) y, si no está,
    Chrome o Edge instalados en el sistema."""
    base = resource_path("ms-playwright")
    if os.path.isdir(base):
        for folder in sorted(os.listdir(base)):
            if folder.startswith("chromium"):
                for sub in ("chrome-win/chrome.exe", "chrome-win64/chrome.exe"):
                    chrome_exe = os.path.join(base, folder, sub)
                    if os.path.exists(chrome_exe):
                        return chrome_exe

    if sys.platform == "win32":
        rutas = [
            r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
            r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
            r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
            r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
            r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
        ]
        for ruta in rutas:
            ruta = os.path.expandvars(ruta)
            if os.path.exists(ruta):
                return ruta
    return None


def _lanzar_navegador(p):
    opciones = {"headless": True, "args": LAUNCH_ARGS}
    exe = get_chromium_path()
    if exe:
        opciones["executable_path"] = exe
    return p.chromium.launch(**opciones)


def construir_url(tipo, estado):
    if tipo == "arriendo":
        if estado == "todos":
            return "https://arrendamientosdelnorte.com/buscar/?concepto=Arriendo&tipo=&sector=&barrio=&nivel=&codigo=&min-price=0&max-price=2.500.000&min-area=0&max-area=300&estrato=&alcobas=&banos=&tipo_cocina=&urbanizacion=&direccion=&sn-map=0"
        else:
            return f"https://arrendamientosdelnorte.com/buscar/?concepto=Arriendo&tipo={estado}&sector=&barrio=&nivel=&codigo=&min-price=0&max-price=2.500.000&min-area=0&max-area=300&estrato=&alcobas=&banos=&tipo_cocina=&urbanizacion=&direccion=&sn-map=0"
    else:
        if estado == "todos":
            return "https://arrendamientosdelnorte.com/buscar/?concepto=Venta&tipo=&sector=&barrio=&nivel=&codigo=&min-price=0&max-price=3.000.000.000&min-area=0&max-area=300&estrato=&alcobas=&banos=&tipo_cocina=&urbanizacion=&direccion=&sn-map=0"
        else:
            return f"https://arrendamientosdelnorte.com/buscar/?concepto=Venta&tipo={estado}&sector=&barrio=&nivel=&codigo=&min-price=0&max-price=3.000.000.000&min-area=0&max-area=300&estrato=&alcobas=&banos=&tipo_cocina=&urbanizacion=&direccion=&sn-map=0"


def _bloquear_recursos(route):
    try:
        if not route.request.is_navigation_request():
            route.abort()
        else:
            route.continue_()
    except Exception:
        pass


def verificar_codigo_individual(page, codigo):
    try:
        page.fill('input[name="codigo"]', "")
        page.fill('input[name="codigo"]', codigo)
        page.keyboard.press("Enter")
        page.wait_for_load_state("domcontentloaded")

        try:
            page.wait_for_selector(".vc_grid-item-mini", timeout=8000)
        except:
            print(f"🔴 Código {codigo} NO aparece (timeout)")
            return False

        items = page.query_selector_all(".vc_grid-item-mini")
        for item in items:
            try:
                if codigo in item.inner_text():
                    print(f"🟡 Código {codigo} SÍ aparece")
                    return True
            except:
                continue

        print(f"🔴 Código {codigo} NO aparece")
        return False

    except Exception as e:
        print(f"⚠️ Error verificando {codigo}: {e}")
        return False


def _paginar(page):
    """Intenta ir a la página siguiente. Retorna True si lo logró, False si no hay más páginas."""
    btn_locator = page.locator('button[aria-label="Página siguiente"]')
    if btn_locator.count() == 0:
        return False
    try:
        btn_locator.click(timeout=5000)
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_selector(".vc_grid-item-mini", timeout=8000)
        return True
    except Exception as e:
        print(f"⚠️ Error al paginar: {e}")
        return False


def buscar_en_paginas(codigos_existentes, tipo, estado, minimo=5, maximo=10, modo="nuevos"):
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        raise RuntimeError("Playwright no está disponible para el respaldo de navegación.") from e

    codigos_set = set(c[0] for c in codigos_existentes)
    encontrados = []
    encontrados_set = set()
    codigos_web = set()
    codigos_web_tipos = {}

    estado_url = MAPEO_TIPOS_WEB.get(estado.lower(), estado)

    with sync_playwright() as p:
        browser = _lanzar_navegador(p)
        page = browser.new_page()
        page.route("**/*.{png,jpg,jpeg,gif,webp,svg,woff,woff2,ttf}", _bloquear_recursos)
        page.goto(construir_url(tipo, estado_url), wait_until="domcontentloaded")

        limite_alcanzado = False

        while True:
            try:
                page.wait_for_selector(".vc_grid-item-mini", timeout=10000)
            except Exception as e:
                print(f"⚠️ Timeout esperando items: {e}")
                break

            items = page.query_selector_all(".vc_grid-item-mini")

            for item in items:
                try:
                    codigo_raw = item.query_selector("strong").inner_text()
                    codigo = codigo_raw.replace("Código:", "").strip()

                    codigos_web.add(codigo)

                    titulo_elemento = item.query_selector(".titulo")
                    tipo_real = (
                        titulo_elemento.inner_text().split("-")[0].strip()
                        if titulo_elemento else estado.capitalize()
                    )
                    codigos_web_tipos[codigo] = tipo_real

                    if modo == "nuevos":
                        if codigo not in codigos_set and codigo not in encontrados_set:
                            encontrados.append((codigo, tipo_real))
                            encontrados_set.add(codigo)
                            print(f"✅ Nuevo: {codigo} ({tipo_real})")

                    elif modo == "verificar":
                        if codigo in codigos_set and codigo not in encontrados_set:
                            encontrados.append((codigo, tipo_real))
                            encontrados_set.add(codigo)
                            print(f"✔ Verificado: {codigo}")

                    if modo != "faltantes" and len(encontrados) >= maximo:
                        limite_alcanzado = True
                        break

                except Exception as e:
                    print(f"⚠️ Error procesando item: {e}")
                    continue

            if limite_alcanzado:
                break

            hay_siguiente = page.locator('button[aria-label="Página siguiente"]').count() > 0

            if modo == "nuevos" and len(encontrados) >= minimo and not hay_siguiente:
                break

            if not _paginar(page):
                break

        try:
            page.unroute_all()
        except Exception:
            pass
        browser.close()

    if modo == "faltantes":
        faltantes = []
        print("🔁 Iniciando segunda validación por código...")

        with sync_playwright() as p:
            browser = _lanzar_navegador(p)
            page = browser.new_page()
            page.route("**/*.{png,jpg,jpeg,gif,webp,svg,woff,woff2,ttf}", _bloquear_recursos)
            page.goto(construir_url(tipo, estado_url), wait_until="domcontentloaded")

            for codigo, tipo_original in codigos_existentes:
                if codigo not in codigos_web:
                    existe = verificar_codigo_individual(page, codigo)
                    if not existe:
                        faltantes.append((codigo, tipo_original))
                        print(f"❌ Faltante REAL: {codigo}")
                    else:
                        print(f"⚠️ Falso faltante: {codigo}")

            try:
                page.unroute_all()
            except Exception:
                pass
            browser.close()

        return faltantes

    return encontrados


def ejecutar_bot_buscar_codigo(tipo, estado, sede, modo="nuevos"):
    print(f"🔍 Ejecutando bot tipo='{tipo}' estado='{estado}' sede='{sede}' modo='{modo}'")
    codigos_existentes = extraer_codigos(tipo, estado, sede)
    try:
        return diagnosticar_codigos(
            tipo, estado, sede, modo=modo, maximo=200, codigos_existentes=codigos_existentes
        )
    except Exception as e:
        print(f"⚠️ El diagnóstico por API falló ({e}). Se intentará el respaldo con Playwright...")

    resultado = buscar_en_paginas(codigos_existentes, tipo, estado, minimo=5, maximo=200, modo=modo)
    print("Resultado:", resultado)
    return resultado
