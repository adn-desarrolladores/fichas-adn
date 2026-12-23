import os
import sys
import gspread
from google.oauth2 import service_account
import threading
import time

# CACHÉ GLOBAL PARA MEJORAR VELOCIDAD
_CACHED_CLIENT = None
_CLIENT_LOCK = threading.Lock()
_LAST_REFRESH_TIME = 0

# 📊 MAPEO DE SEDES, TIPOS Y ESTADOS A RANGOS DE CELDAS
SEDE_RANGES = {
    "bello": {
        "sheet_index": 0,
        "rangos": {
            ("arriendo", "locales"): "B3:I10",
            ("arriendo", "casas"): "J3:L10",
            ("arriendo", "apartamentos"): "M3:T10",
            ("arriendo", "apartaestudios"): "U3:W10",
            ("arriendo", "todos"): "B3:W10",
            ("venta", "casas"): "X3:Z10",
            ("venta", "apartamentos"): "AA3:AB10",
            ("venta", "apartaestudios"): "AC3:AC10",
            ("venta", "locales"): "AD3:AE10",
            ("venta", "todos"): "X3:AE10",
        },
    },
    "niquia": {
        "sheet_index": 1,
        "rangos": {
            ("arriendo", "locales"): "B3:K10",
            ("arriendo", "casas"): "L3:O10",
            ("arriendo", "apartamentos"): "P3:W10",
            ("arriendo", "apartaestudios"): "X3:Y10",
            ("arriendo", "todos"): "B3:Y10",
            ("venta", "casas"): "Z3:AA10",
            ("venta", "apartamentos"): "AB3:AC10",
            ("venta", "apartaestudios"): "AD3:AD10",
            ("venta", "locales"): "AE3:AI10",
            ("venta", "todos"): "Z3:AI10",
        },
    },
    "copacabana": {
        "sheet_index": 2,
        "rangos": {
            ("arriendo", "locales"): "B3:B10",
            ("arriendo", "casas"): "J3:K10",
            ("arriendo", "apartamentos"): "D3:I10",
            ("arriendo", "apartaestudios"): "C3:C10",
            ("arriendo", "todos"): "B3:K10",
            ("venta", "casas"): "L3:N10",
            ("venta", "apartamentos"): "O3:Q10",
            ("venta", "apartaestudios"): "R3:R10",
            ("venta", "locales"): "S3:W10",
            ("venta", "todos"): "L3:W10",
        },
    },
    "girardota": {
        "sheet_index": 3,
        "rangos": {
            ("arriendo", "locales"): "B3:I10",
            ("arriendo", "casas"): "J3:M10",
            ("arriendo", "apartamentos"): "N3:T10",
            ("arriendo", "apartaestudios"): "U3:W10",
            ("arriendo", "todos"): "B3:W10",
            ("venta", "casas"): "X3:Z10",
            ("venta", "apartamentos"): "AA3:AB10",
            ("venta", "apartaestudios"): "AC3:AC10",
            ("venta", "locales"): "AD3:AE10",
            ("venta", "todos"): "X3:AE10",
        },
    },
    "medellin1": {
        "sheet_index": 5,
        "rangos": {
            ("arriendo", "locales"): "B3:I10",
            ("arriendo", "casas"): "J3:M10",
            ("arriendo", "apartamentos"): "N3:T10",
            ("arriendo", "apartaestudios"): "U3:W10",
            ("arriendo", "todos"): "B3:W10",
            ("venta", "casas"): "X3:Z10",
            ("venta", "apartamentos"): "AA3:AB10",
            ("venta", "apartaestudios"): "AC3:AC10",
            ("venta", "locales"): "AD3:AE10",
            ("venta", "todos"): "X3:AE10",
        },
    },
    "medellin2": {
        "sheet_index": 4,
        "rangos": {
            ("arriendo", "locales"): "B3:I10",
            ("arriendo", "casas"): "J3:M10",
            ("arriendo", "apartamentos"): "N3:T10",
            ("arriendo", "apartaestudios"): "U3:W10",
            ("arriendo", "todos"): "B3:W10",
            ("venta", "casas"): "X3:Z10",
            ("venta", "apartamentos"): "AA3:AB10",
            ("venta", "apartaestudios"): "AC3:AC10",
            ("venta", "locales"): "AD3:AE10",
            ("venta", "todos"): "X3:AE10",
        },
    },
}


def ruta_archivo(nombre):
    """Obtiene la ruta correcta del archivo, funcionando en .py y .exe"""
    if getattr(sys, 'frozen', False):
        carpeta_interna = getattr(sys, '_MEIPASS', os.path.abspath("."))
        # En la versión empaquetada se busca primero junto al .exe (para poder
        # colocar allí service_account_keys.json sin entrar en _internal).
        carpeta_exe = os.path.dirname(os.path.abspath(sys.executable))
        for base_path in (carpeta_exe, carpeta_interna):
            if os.path.isfile(os.path.join(base_path, nombre)):
                return os.path.join(base_path, nombre)
        return os.path.join(carpeta_interna, nombre)
    else:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, nombre)


def normalizar_tipo_inmueble(tipo_inmueble):
    """Normaliza el nombre del tipo de inmueble para coincidir con las claves del mapeo"""
    tipo_lower = tipo_inmueble.lower()
    normalizacion = {
        "apartamento": "apartamentos",
        "casa": "casas",
        "local": "locales",
        "apartaestudio": "apartaestudios",
    }
    return normalizacion.get(tipo_lower, tipo_lower)


def obtener_rango(sede, tipo, estado):
    """Obtiene el rango de celdas para una combinación sede/tipo/estado"""
    sede_lower = sede.lower()
    tipo_lower = tipo.lower()
    estado_normalized = normalizar_tipo_inmueble(estado)
    
    if sede_lower not in SEDE_RANGES:
        raise ValueError(f"❌ Sede inválida: '{sede}'. Sedes válidas: {list(SEDE_RANGES.keys())}")
    
    sede_data = SEDE_RANGES[sede_lower]
    clave_rango = (tipo_lower, estado_normalized)
    
    if clave_rango not in sede_data["rangos"]:
        raise ValueError(
            f"❌ Combinación inválida para {sede}: tipo='{tipo}', estado='{estado}'. "
            f"Combinaciones válidas: {list(sede_data['rangos'].keys())}"
        )
    
    return sede_data["sheet_index"], sede_data["rangos"][clave_rango]


def obtener_codigos(tipo, estado, sede):
    """Extrae códigos del Google Sheets usando cuenta de servicio - OPTIMIZADO"""
    global _CACHED_CLIENT, _LAST_REFRESH_TIME

    # REUTILIZAR CLIENTE EN CACHÉ
    if _CACHED_CLIENT is not None and time.time() - _LAST_REFRESH_TIME < 3300:
        print(f"⚡ Usando cliente en caché")
        try:
            sheet_index, cell_range = obtener_rango(sede, tipo, estado)
            spreadsheet = _CACHED_CLIENT
            sheet = spreadsheet.get_worksheet(sheet_index)
            data = sheet.get(cell_range)

            if data:
                codigos = _extraer_codigos_desde_datos(data)
                print(f"✅ Códigos extraídos (caché): {len(codigos)} códigos")
                return codigos
        except Exception as e:
            print(f"⚠️ Error con cliente en caché: {e}. Reconectando...")
            _CACHED_CLIENT = None

    # AUTENTICAR CON CUENTA DE SERVICIO
    print("🔑 Autenticando con cuenta de servicio...")
    with _CLIENT_LOCK:
        client = gspread.service_account(filename=ruta_archivo("service_account_keys.json"))
        spreadsheet = client.open_by_url(
            "https://docs.google.com/spreadsheets/d/1TUgroh2YY5xqAn0L6uhyGKqHIwWPledZlM4O-ITdgPM/edit?gid=1244912432#gid=1244912432"
        )
        _CACHED_CLIENT = spreadsheet
        _LAST_REFRESH_TIME = time.time()

    # Obtener datos
    sheet_index, cell_range = obtener_rango(sede, tipo, estado)
    sheet = spreadsheet.get_worksheet(sheet_index)
    data = sheet.get(cell_range)

    if not data:
        raise ValueError(f"❌ No hay datos para {sede}/{tipo}/{estado}")

    codigos = _extraer_codigos_desde_datos(data)
    print(f"✅ Códigos extraídos: {len(codigos)} códigos")
    return codigos


def _extraer_codigos_desde_datos(data):
    """Extrae códigos numéricos de los datos - función auxiliar"""
    codigos = []
    for fila in data:
        for valor in fila:
            valor = str(valor).strip()
            if valor.isdigit():
                codigos.append(int(valor))
    return codigos


def limpiar_cache():
    """Limpia el caché del cliente - útil si necesitas reconectar"""
    global _CACHED_CLIENT, _LAST_REFRESH_TIME
    _CACHED_CLIENT = None
    _LAST_REFRESH_TIME = 0
    print("🗑️ Caché limpiado")
