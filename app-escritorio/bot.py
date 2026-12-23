import os
import re
import shutil
import sys
import requests
import time
import pythoncom
import pywintypes
import win32com.client

# 🔥 FUNCIÓN CLAVE PARA .EXE
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# Códigos COM que Illustrator devuelve cuando está ocupado (renderizando,
# vinculando imágenes, con un diálogo abierto...). Se reintenta la llamada.
_COM_OCUPADO = {
    -2147467259,  # E_FAIL ("Error no especificado")
    -2147418111,  # RPC_E_CALL_REJECTED
    -2147417846,  # RPC_E_SERVERCALL_RETRYLATER
    -2147417848,  # RPC_E_DISCONNECTED
    -2147023174,  # RPC_S_SERVER_UNAVAILABLE
}


def _com_reintentar(fn, intentos=10, espera=1.0):
    """Ejecuta una llamada COM reintentando mientras Illustrator esté ocupado."""
    for intento in range(intentos):
        try:
            return fn()
        except pywintypes.com_error as e:
            if e.hresult not in _COM_OCUPADO or intento == intentos - 1:
                raise
            print(f"⏳ Illustrator ocupado, reintentando ({intento + 1}/{intentos})...")
            time.sleep(espera)


def formatear_precio(precio_str):
    precio_int = int(re.sub(r'[^\d]', '', precio_str))

    if precio_int >= 1000000:
        millones = precio_int // 1000000
        resto = precio_int % 1000000
        resto_str = f"{resto:06d}"
        resto_formateado = f"{resto_str[:3]}.{resto_str[3:]}"
        return f"{millones}’{resto_formateado}"
    else:
        return f"{precio_int:,}".replace(",", ".")


def construir_url(codigo, estado, tipo_inmueble):
    """Arma la URL pública real de la propiedad (la que usa el buscador de la web).
    El campo `link` de la API apunta a /arriendo/arriendoXXXX, que responde 404."""
    tipo = re.sub(r"[^a-z0-9]+", "-", (tipo_inmueble or "apartamento").strip().lower()).strip("-")
    tipo = tipo or "apartamento"
    codigo = str(codigo).strip()

    if estado == "arriendo":
        return f"https://arrendamientosdelnorte.com/propiedades/arriendo/{tipo}/barrio/municipio/{codigo}/"
    if estado == "venta":
        return f"https://arrendamientosdelnorte.com/propiedades/venta/{tipo}/barrio/municipio/venta{codigo}/"

    return None


API_INMUEBLE = "https://arrendamientosdelnorte.com/wp-json/anorte/v1/inmueble"

MAPA_CAMPOS = {
    "patios": "Patio",
    "patio": "Patio",
    "baño": "Baños",
    "baños": "Baños",
    "closet": "Closets",
    "closets": "Closets",
    "zona de ropas": "Zona de ropas",
    "zona de ropa": "Zona de ropas",
    "zona ropas": "Zona de ropas",
    "tipo de piso": "Tipo de Piso",
    "tipo piso": "Tipo de Piso",
    "piso": "Tipo de Piso",
    "valor": "Precio",
}


def _quitar_html(texto):
    texto = texto or ""
    # Los saltos de bloque sí deben dejar un espacio (para no pegar
    # palabras de párrafos/líneas distintas); el resto de etiquetas
    # (p.ej. <sup>2</sup> en "m<sup>2</sup>") se quitan sin dejar espacio.
    texto = re.sub(r"(?i)<br\s*/?>|</p>|<p[^>]*>", " ", texto)
    return re.sub(r"<[^<]+?>", "", texto)


def obtener_datos_inmueble(codigo, estado):
    """Consulta la API pública de la web (la misma que usa la página para
    llenar los datos reales) en vez de renderizar la página y esperar a que
    reemplace el precio/datos genéricos de precarga por los definitivos."""
    codigo_api = f"venta{codigo}" if estado == "venta" else codigo

    resp = requests.get(
        API_INMUEBLE,
        params={"codigo": codigo_api},
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()

    tipo_inmueble = (data.get("tipo") or "Apartamento").strip()
    es_local = "local" in tipo_inmueble.lower()
    # El campo "link" de la API (/arriendo/arriendoXXXX) da 404; se arma la URL
    # real del buscador con el tipo de inmueble que devuelve la API.
    url = construir_url(codigo, estado, tipo_inmueble) or data.get("link") or ""

    texto_extra = _quitar_html(data.get("tener_cuenta")).lower()
    alcobas_con_puertas = "alcobas con puerta" in texto_extra
    banos_cabinados = "baño cabinado" in texto_extra or "baños cabinados" in texto_extra or "baño cabina" in texto_extra

    datos = {}
    for par in data.get("detalles") or []:
        try:
            clave_raw, valor = par[0], par[1]
        except (IndexError, TypeError, ValueError):
            continue
        clave_raw = str(clave_raw).replace(":", "").strip()
        clave = MAPA_CAMPOS.get(clave_raw.lower(), clave_raw)
        datos[clave] = _quitar_html(str(valor)).strip()

    return {
        "datos": datos,
        "url": url,
        "tipo_inmueble": tipo_inmueble,
        "es_local": es_local,
        "alcobas_con_puertas": alcobas_con_puertas,
        "banos_cabinados": banos_cabinados,
    }


def preparar_ficha(codigo, estado):
    """Consulta el inmueble y arma los textos exactos que irán en la ficha.
    La usa la vista previa de la app y el bot de Illustrator."""
    info = obtener_datos_inmueble(codigo, estado)

    datos = info["datos"]
    alcobas_con_puertas = info["alcobas_con_puertas"]
    banos_cabinados = info["banos_cabinados"]

    # 🔥 DATOS BASE
    municipio = datos.get("Municipio", "")
    precio_raw = datos.get("Precio", "0")
    barrio = datos.get("Barrio", "")
    area = datos.get("Área", "")
    area = area.replace("m2", "m²")
    piso = datos.get("Nivel", "")

    unidad_cerrada = datos.get("Unidad Cerrada", "")
    urbanizacion = datos.get("Urbanizacion", "")

    # 🔥 DATOS GENERALES
    orden = [
        "Sala", "Comedor", "Alcobas", "Closets", "Estudio", "Baños",
        "Calentador", "Cocina", "Gas", "Balcón", "Patio", "Terraza",
        "Lavadero", "Zona de ropas", "Tipo de Piso", "Parqueadero", "Cuarto útil"
    ]

    datos_generales_lista = []

    for campo in orden:
        if campo in datos and datos[campo]:
            valor = datos[campo].strip()
            nombre = campo.lower()

            if valor.lower() in ("0", "no", "no tiene", "ninguno") or valor.lower().startswith("sin "):
                continue

            if nombre in ["sala", "comedor", "calentador", "parqueadero", "terraza", "balcón", "estudio"]:
                datos_generales_lista.append(nombre)

            elif nombre == "gas":
                datos_generales_lista.append(valor.lower())

            elif nombre == "cocina":
                datos_generales_lista.append(f"{valor}")

            elif nombre == "tipo de piso":
                datos_generales_lista.append(f"piso en {valor.lower()}")

            elif nombre == "zona de ropas":
                datos_generales_lista.append("zona de ropas")

            elif nombre == "cuarto útil":
                datos_generales_lista.append("cuarto útil")

            elif nombre == "alcobas":
                if alcobas_con_puertas:
                    datos_generales_lista.append(f"{valor} alcobas con puertas")
                else:
                    datos_generales_lista.append(f"{valor} alcobas")

            elif nombre == "baños":
                if banos_cabinados:
                    datos_generales_lista.append(f"{valor} baños cabinados")
                else:
                    datos_generales_lista.append(f"{valor} baños")

            elif nombre == "closets":
                datos_generales_lista.append(f"{valor} closets")

            else:
                datos_generales_lista.append(f"{valor} {nombre}")

    if len(datos_generales_lista) > 1:
        datos_generales = ", ".join(datos_generales_lista[:-1]) + " y " + datos_generales_lista[-1]
    elif datos_generales_lista:
        datos_generales = datos_generales_lista[0]
    else:
        datos_generales = ""

    # 🔥 TIPO VIVIENDA
    if unidad_cerrada.lower() == "si":
        tipo_vivienda = "En Urb.Cerrada"
    elif urbanizacion.lower().startswith("condominio"):
        tipo_vivienda = "En Condominio"
    else:
        tipo_vivienda = "En Edificación"

    try:
        precio = f"${formatear_precio(precio_raw)}"
    except ValueError:
        precio = "$0"

    reemplazos = {
        "{{tipo}}": info["tipo_inmueble"].title(),
        "{{municipio}}": municipio.title(),
        "{{precio}}": precio,
        "{{codigo}}": codigo,
        "{{barrio}}": barrio.title(),
        "{{area}}": area,
        "{{piso}}": piso.title(),
        "{{datos_generales}}": datos_generales.title(),
        "{{tipo_vivienda}}": tipo_vivienda.title(),
    }

    # Campos que la web tiene vacíos y quedarían en blanco en la ficha
    faltantes = []
    if precio == "$0":
        faltantes.append("precio")
    for nombre, valor in (("barrio", barrio), ("municipio", municipio), ("área", area), ("piso", piso)):
        if not valor.strip():
            faltantes.append(nombre)
    if not datos_generales:
        faltantes.append("datos generales")

    return {
        "codigo": codigo,
        "estado": estado,
        "url": info["url"],
        "tipo_inmueble": info["tipo_inmueble"],
        "es_local": info["es_local"],
        "reemplazos": reemplazos,
        "faltantes": faltantes,
    }


def start_bot_illustrator(codigo, estado, ruta_salida=None, img1=None, img2=None, ficha=None):
    # Si la app ya consultó los datos (vista previa) se reutilizan
    if ficha is None or ficha.get("codigo") != codigo or ficha.get("estado") != estado:
        try:
            ficha = preparar_ficha(codigo, estado)
        except Exception as e:
            raise RuntimeError(f"No se pudo consultar el inmueble {codigo} en la web: {e}") from e

    url = ficha["url"]
    tipo_inmueble = ficha["tipo_inmueble"]
    es_local = ficha["es_local"]
    reemplazos = ficha["reemplazos"]

    print(f"ENTRANDO A: {url}")

    paso = "iniciando Illustrator"
    # El bot corre en un hilo aparte: COM debe inicializarse en cada hilo
    pythoncom.CoInitialize()
    try:
        app = _com_reintentar(lambda: win32com.client.Dispatch("Illustrator.Application"))

        # Evita que diálogos (fuentes/vínculos faltantes) bloqueen las llamadas COM
        try:
            app.UserInteractionLevel = -1  # aiDontDisplayAlerts
        except Exception:
            pass

        if ruta_salida:
            carpeta_salida = ruta_salida
        else:
            carpeta_salida = os.path.join(os.getcwd(), "documentos_generados")

        # Illustrator (COM) falla con rutas con "/" o mezcladas; normalizar a "\\"
        carpeta_salida = os.path.normpath(os.path.abspath(carpeta_salida))
        if img1:
            img1 = os.path.normpath(os.path.abspath(img1))
        if img2:
            img2 = os.path.normpath(os.path.abspath(img2))

        os.makedirs(carpeta_salida, exist_ok=True)

        print("TIPO:", tipo_inmueble)
        print("URL:", url)
        print("ES LOCAL:", es_local)
        
        # 🔥 PLANTILLAS DESDE EL .EXE
        if estado == "venta":
            plantilla = resource_path("PLANTILLA_VENTA.ai")
        elif estado == "arriendo" and es_local:
            plantilla = resource_path("PLANTILLA_LOCAL.ai")
        else:
            plantilla = resource_path("PLANTILLA_ARRIENDO.ai")

        plantilla = os.path.normpath(plantilla)
        salida_ai = os.path.join(carpeta_salida, f"Ficha-{codigo}.ai")

        # Illustrator no puede guardar encima de un documento que tiene abierto
        # (SaveAs falla con E_FAIL). Si la ficha ya está abierta se deja tal
        # cual y la nueva se guarda como "Ficha-1234 (2).ai", "(3)", etc.
        # La plantilla sí se cierra si quedó abierta, para abrirla limpia.
        paso = "revisando documentos abiertos en Illustrator"
        abiertos = set()
        listado_ok = True
        try:
            total_docs = _com_reintentar(lambda: app.Documents.Count)
        except pywintypes.com_error as e:
            print(f"⚠️ No se pudieron listar documentos abiertos: {e}")
            total_docs = 0
            listado_ok = False
        for i in range(total_docs - 1, -1, -1):
            try:
                d = _com_reintentar(lambda: app.Documents[i], intentos=3)
                ruta_d = os.path.normcase(os.path.normpath(d.FullName))
                if ruta_d == os.path.normcase(plantilla):
                    _com_reintentar(lambda: d.Close(2), intentos=3)  # aiDoNotSaveChanges
                else:
                    abiertos.add(ruta_d)
            except Exception:
                pass

        def _ocupado(ruta):
            # Si no se pudo listar, evitar pisar un archivo que podría estar abierto
            if not listado_ok:
                return os.path.exists(ruta)
            return os.path.normcase(ruta) in abiertos

        n = 2
        while _ocupado(salida_ai):
            salida_ai = os.path.join(carpeta_salida, f"Ficha-{codigo} ({n}).ai")
            n += 1

        # 🔥 ABRIR DOC
        paso = f"abriendo plantilla {plantilla}"
        doc = _com_reintentar(lambda: app.Open(plantilla))
        _com_reintentar(doc.Activate)

        time.sleep(0.5)  # 🔥 clave


        # 🔥 COPIA SEGURA DE TEXTFRAMES
        paso = "reemplazando textos"
        total = _com_reintentar(lambda: doc.TextFrames.Count)

        for i in range(total):
            try:
                tf = doc.TextFrames[i]
                contenido = str(tf.Contents)

                nuevo = contenido
                for key, value in reemplazos.items():
                    if key in nuevo:
                        nuevo = nuevo.replace(key, str(value))

                if nuevo != contenido:
                    tf.Contents = nuevo

            except Exception as e:
                print(f"⚠️ TextFrame {i}: {e}")

        # 🔥 PAUSA OBLIGATORIA
        time.sleep(1.3)

        paso = "reemplazando imágenes"
        for item in _com_reintentar(lambda: list(doc.PlacedItems)):
            try:
                nombre = os.path.basename(item.File)
            except:
                continue

            # Primera imagen
            if nombre.lower() == "3.jpg" and img1:
                if os.path.exists(img1):
                    paso = f"reemplazando portada con {img1}"
                    _com_reintentar(lambda: setattr(item, "File", img1))
                    print(f"✅ Reemplazada 3.jpg -> {img1}")
                else:
                    print("❌ Ruta img1 no existe")

            # Segunda imagen
            elif nombre.lower() == "captura.png" and img2:
                if os.path.exists(img2):
                    paso = f"reemplazando QR con {img2}"
                    _com_reintentar(lambda: setattr(item, "File", img2))
                    print(f"✅ Reemplazada Captura.PNG -> {img2}")
                else:
                    print("❌ Ruta img2 no existe")

        # 🔥 GUARDAR COMO (MEJOR MÉTODO)
        paso = f"guardando {salida_ai}"
        _com_reintentar(lambda: doc.SaveAs(salida_ai))

        time.sleep(0.8)

        # La ficha queda abierta en Illustrator para revisarla/editarla
        print(f"✅ Generado: {salida_ai}")

        # Copiar foto de portada a la carpeta de salida
        if img1 and os.path.exists(img1):
            try:
                nombre_foto = os.path.basename(img1)
                ruta_foto_destino = os.path.join(carpeta_salida, nombre_foto)
                if img1 != ruta_foto_destino:
                    shutil.copy2(img1, ruta_foto_destino)
                    print(f"✅ Portada copiada: {ruta_foto_destino}")
            except Exception as e:
                print(f"⚠️ Error copiando portada: {e}")

        return salida_ai

    except Exception as e:
        print(f"❌ Illustrator error ({paso}): {e}")
        raise RuntimeError(f"Illustrator falló {paso}: {e}") from e
    finally:
        try:
            app.UserInteractionLevel = 1  # aiDisplayAlerts: restaurar diálogos
        except Exception:
            pass
        pythoncom.CoUninitialize()
