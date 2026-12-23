# -*- coding: utf-8 -*-
"""Motor de generación de fichas de vitrina en PDF, sin Adobe Illustrator.

Las plantillas .ai del proyecto son PDF 1.6 compatibles. Este motor las abre
con PyMuPDF, calcula la posición y el tamaño de cada texto a partir de la
geometría de la propia plantilla, borra los marcadores {{...}}, inserta los
datos reales y reemplaza las imágenes de portada y QR. El resultado se guarda
como un PDF normal ({codigo}.pdf) que se puede abrir en cualquier visor.
"""
import os
import sys

import pymupdf

# Carpetas donde se buscan las fuentes Myriad Pro (si no están, se usan
# alternativas: Arial Narrow -> Arial -> Helvetica incluida en el PDF).
USAR_MYRIAD = True
USAR_ARIAL_NARROW = True
USAR_ARIAL = True
USAR_BASE14 = True

PLACEHOLDERS = (
    "{{tipo}}", "{{municipio}}", "{{precio}}", "{{codigo}}", "{{barrio}}",
    "{{piso}}", "{{tipo_vivienda}}", "{{datos_generales}}", "{{area}}",
)


def resource_path(relative_path):
    """Ruta de un recurso, compatible con PyInstaller y con ejecución normal."""
    if hasattr(sys, "_MEIPASS"):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


def _carpeta_fuentes_windows():
    return os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")


def _carpetas_fuentes():
    carpetas = []
    candidatas = (
        os.path.dirname(os.path.abspath(__file__)),
        resource_path("fuentes"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
        os.path.join(os.environ.get("APPDATA", ""), "Adobe", "Fonts"),
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Common Files", "Adobe", "Fonts"),
        _carpeta_fuentes_windows(),
    )
    for carpeta in candidatas:
        if carpeta and os.path.isdir(carpeta) and carpeta not in carpetas:
            carpetas.append(carpeta)
    return carpetas


CARPETAS_FUENTES = _carpetas_fuentes()


# =====================================================================
# PLANTILLAS Y FUENTES
# =====================================================================

def elegir_plantilla(estado, es_local=False):
    """Devuelve la ruta de la plantilla que corresponde a la ficha."""
    estado = (estado or "").strip().lower()
    if estado == "venta":
        nombre = "PLANTILLA_VENTA.ai"
    elif es_local:
        nombre = "PLANTILLA_LOCAL.ai"
    else:
        nombre = "PLANTILLA_ARRIENDO.ai"
    return resource_path(nombre)


def _primer_archivo(carpetas, nombres):
    for carpeta in carpetas:
        for nombre in nombres:
            ruta = os.path.join(carpeta, nombre)
            if os.path.isfile(ruta):
                return ruta
    return None


def _candidatos_fuentes():
    """Lista ordenada de pares (condensada, negrita condensada) disponibles."""
    candidatos = []
    carpetas = list(CARPETAS_FUENTES)
    if _carpeta_fuentes_windows() not in carpetas:
        carpetas.append(_carpeta_fuentes_windows())

    if USAR_MYRIAD:
        cond = _primer_archivo(carpetas, ("MYRIADPRO-COND.OTF", "MyriadPro-Cond.otf"))
        bold = _primer_archivo(carpetas, ("MYRIADPRO-BOLDCOND.OTF", "MyriadPro-BoldCond.otf"))
        if cond and bold:
            candidatos.append(("Myriad Pro Condensed", ("archivo", cond), ("archivo", bold)))

    if USAR_ARIAL_NARROW:
        cond = _primer_archivo(carpetas, ("arialn.ttf",))
        bold = _primer_archivo(carpetas, ("arialnb.ttf",))
        if cond and bold:
            candidatos.append(("Arial Narrow", ("archivo", cond), ("archivo", bold)))

    if USAR_ARIAL:
        cond = _primer_archivo(carpetas, ("arial.ttf",))
        bold = _primer_archivo(carpetas, ("arialbd.ttf",))
        if cond and bold:
            candidatos.append(("Arial", ("archivo", cond), ("archivo", bold)))

    if USAR_BASE14:
        candidatos.append(("Helvetica (base PDF)", ("base14", "helv"), ("base14", "hebo")))
    return candidatos


def _cargar_fuente(spec):
    tipo, valor = spec
    if tipo == "base14":
        fuente = pymupdf.Font(valor)
        return {"font": fuente, "buffer": fuente.buffer}
    with open(valor, "rb") as archivo:
        datos = archivo.read()
    return {"font": pymupdf.Font(fontbuffer=datos), "buffer": datos}


def _cubre_glyphs(fuente, caracteres):
    return all(fuente.has_glyph(ord(c)) for c in caracteres if not c.isspace())


def resolver_fuentes(textos):
    """Elige el primer par de fuentes disponible que cubra todos los caracteres."""
    caracteres = set("".join(t for t in textos if t))
    for nombre, spec_cond, spec_bold in _candidatos_fuentes():
        try:
            fuente_cond = _cargar_fuente(spec_cond)
            fuente_bold = _cargar_fuente(spec_bold)
        except Exception:
            continue
        if _cubre_glyphs(fuente_cond["font"], caracteres) and _cubre_glyphs(fuente_bold["font"], caracteres):
            return {"nombre": nombre, "cond": fuente_cond, "bold": fuente_bold}

    # Último recurso: las fuentes base del PDF (no dependen de archivos externos).
    return {
        "nombre": "Helvetica (base PDF)",
        "cond": _cargar_fuente(("base14", "helv")),
        "bold": _cargar_fuente(("base14", "hebo")),
    }


# =====================================================================
# UTILIDADES DE TEXTO Y GEOMETRÍA
# =====================================================================

def _rgb(color_int):
    return (
        ((color_int >> 16) & 255) / 255.0,
        ((color_int >> 8) & 255) / 255.0,
        (color_int & 255) / 255.0,
    )


def _area_interseccion(a, b):
    x0 = max(a.x0, b.x0)
    y0 = max(a.y0, b.y0)
    x1 = min(a.x1, b.x1)
    y1 = min(a.y1, b.y1)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0)


def _leer_spans(page):
    spans = []
    for bloque in page.get_text("rawdict").get("blocks", []):
        if bloque.get("type") != 0:
            continue
        for linea in bloque.get("lines", []):
            for s in linea.get("spans", []):
                chars = []
                for ch in s.get("chars", []):
                    chars.append({"c": ch.get("c", ""), "bbox": pymupdf.Rect(ch["bbox"])})
                spans.append({
                    "text": "".join(ch["c"] for ch in chars),
                    "bbox": pymupdf.Rect(s["bbox"]),
                    "origin": pymupdf.Point(s["origin"]),
                    "size": s["size"],
                    "color": s["color"],
                    "font": s.get("font", ""),
                    "chars": chars,
                })
    return spans


def _es_negrita(font_name):
    return "bold" in (font_name or "").lower()


def _cruce(a, b):
    return a.x1 > b.x0 and a.x0 < b.x1 and a.y1 > b.y0 and a.y0 < b.y1


def _cubre_cajas(rect, cajas):
    return all(_cruce(rect, c) for c in cajas)


def _zona_redaccion(spans_marcador, todos_spans, avisos=None):
    """Rectángulo que cubre solo los glifos del marcador.

    Las cajas de línea de dos renglones seguidos se solapan aunque la tinta no;
    como apply_redactions borra todo carácter que se cruce con el rectángulo,
    aquí se recorta la zona para no pisar letras estáticas vecinas (etiquetas
    como "Barrio:", "Consultar Restricciones.", etc.).
    """
    cajas = [ch["bbox"] for s in spans_marcador for ch in s["chars"] if ch["c"].strip()]
    if not cajas:
        cajas = [s["bbox"] for s in spans_marcador]
    rect = pymupdf.Rect(cajas[0])
    for caja in cajas[1:]:
        rect |= caja

    ids_marcador = set(id(s) for s in spans_marcador)
    eps = 0.35

    for _ in range(40):
        recortado = False
        for s in todos_spans:
            if id(s) in ids_marcador:
                continue
            for ch in s["chars"]:
                if not ch["c"].strip():
                    continue
                q = ch["bbox"]
                if not _cruce(rect, q):
                    continue

                candidatos = []
                superior = pymupdf.Rect(rect.x0, q.y1 + eps, rect.x1, rect.y1)
                if superior.height > 0.5 and not _cruce(superior, q) and _cubre_cajas(superior, cajas):
                    candidatos.append(superior)
                inferior = pymupdf.Rect(rect.x0, rect.y0, rect.x1, q.y0 - eps)
                if inferior.height > 0.5 and not _cruce(inferior, q) and _cubre_cajas(inferior, cajas):
                    candidatos.append(inferior)
                izquierdo = pymupdf.Rect(q.x1 + eps, rect.y0, rect.x1, rect.y1)
                if izquierdo.width > 0.5 and not _cruce(izquierdo, q) and _cubre_cajas(izquierdo, cajas):
                    candidatos.append(izquierdo)
                derecho = pymupdf.Rect(rect.x0, rect.y0, q.x0 - eps, rect.y1)
                if derecho.width > 0.5 and not _cruce(derecho, q) and _cubre_cajas(derecho, cajas):
                    candidatos.append(derecho)

                if candidatos:
                    rect = max(candidatos, key=lambda r: r.get_area())
                    recortado = True
                    break
                if avisos is not None:
                    avisos.append(f"⚠️ No se pudo recortar la zona de redacción por el carácter {ch['c']!r}")
            if recortado:
                break
        if not recortado:
            break
    return rect


def _geo_placeholder(page, spans, key, avisos=None):
    """Localiza un marcador y deduce su tipografía a partir de la plantilla."""
    rects = page.search_for(key)
    if not rects:
        return None
    union = pymupdf.Rect(rects[0])
    for r in rects[1:]:
        union |= r

    # Un span pertenece al marcador si el centro de sus letras visibles cae
    # dentro de las zonas encontradas por search_for. Así se descartan spans
    # vecinos cuyas cajas de línea se solapan (p. ej. "Precio:" con espacios
    # finales o la etiqueta "Barrio:" encima del marcador).
    marcador = []
    for s in spans:
        visibles = [ch for ch in s["chars"] if ch["c"].strip()]
        if not visibles:
            continue
        dentro = 0
        for ch in visibles:
            cx = (ch["bbox"].x0 + ch["bbox"].x1) / 2.0
            cy = (ch["bbox"].y0 + ch["bbox"].y1) / 2.0
            if any(r.x0 <= cx <= r.x1 and r.y0 <= cy <= r.y1 for r in rects):
                dentro += 1
        if dentro / len(visibles) >= 0.5:
            marcador.append(s)
    if not marcador:
        marcador = [s for s in spans if key in s["text"]]
    if not marcador:
        return None

    principal = max(marcador, key=lambda s: _area_interseccion(s["bbox"], union))
    return {
        "union": union,
        "principal": principal,
        "marcador": marcador,
        "redact": _zona_redaccion(marcador, spans, avisos),
        "tam": min(s["size"] for s in marcador),
        "color": principal["color"],
        "rol": "bold" if _es_negrita(principal["font"]) else "cond",
    }


def _ajustar_tamano(texto, fuente, tam, ancho_max, tam_min=6.0):
    """Reduce el tamaño de fuente lo justo para que el texto quepa en el ancho."""
    if not texto or not ancho_max or ancho_max <= 0:
        return tam
    ancho = fuente.text_length(texto, tam)
    if ancho <= ancho_max:
        return tam
    return max(tam_min, tam * ancho_max / ancho)


def _envolver_texto(texto, fuente, tam, ancho_max):
    """Reparte el texto en varias líneas (por palabras) para un ancho máximo."""
    palabras = texto.split()
    if not palabras:
        return [""]
    lineas = []
    actual = palabras[0]
    for palabra in palabras[1:]:
        prueba = actual + " " + palabra
        if fuente.text_length(prueba, tam) <= ancho_max:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    lineas.append(actual)
    return lineas


def _geo_datos(page, spans, avisos=None):
    """El marcador de datos generales comparte span con el punto final."""
    for s in spans:
        if "{{datos_generales}}" in s["text"]:
            return {
                "union": pymupdf.Rect(s["bbox"]),
                "principal": s,
                "marcador": [s],
                "redact": _zona_redaccion([s], spans, avisos),
                "tam": s["size"],
                "color": s["color"],
                "rol": "bold" if _es_negrita(s["font"]) else "cond",
            }
    return _geo_placeholder(page, spans, "{{datos_generales}}", avisos)


def _caja_informacion(drawings):
    """Encuentra el recuadro (solo contorno) que enmarca los datos de la ficha."""
    mejor = None
    for d in drawings:
        r = d.get("rect")
        if not r:
            continue
        if d.get("fill") is None and d.get("color") is not None and r.width > 100 and r.height > 100:
            if mejor is None or r.get_area() > mejor.get_area():
                mejor = pymupdf.Rect(r)
    if mejor is None:
        mejor = pymupdf.Rect(9.65, 310.39, 196.76, 456.76)
    return mejor


# =====================================================================
# CÁLCULO DEL DISEÑO
# =====================================================================

def _calcular_ops(page, valores, fuentes, log=print):
    """Calcula las líneas de texto a dibujar y las zonas a borrar."""
    spans = _leer_spans(page)
    words = page.get_text("words")
    drawings = page.get_drawings()
    ancho_pagina = page.rect.width

    ops = []
    redacts = []
    avisos = []
    caja = _caja_informacion(drawings)
    centro_caja = (caja.x0 + caja.x1) / 2.0
    ancho_caja = max(40.0, caja.width - 28.0)

    # ---------- Cabecera: "{{tipo}} en {{municipio}}" ----------
    header_span = None
    for s in spans:
        if "{{tipo}}" in s["text"] and "{{municipio}}" in s["text"]:
            header_span = s
            break

    tipo_txt = (valores.get("{{tipo}}") or "").strip()
    municipio_txt = (valores.get("{{municipio}}") or "").strip()
    texto_header = " en ".join(p for p in (tipo_txt, municipio_txt) if p)

    if header_span:
        redacts.append(_zona_redaccion([header_span], spans, avisos))
        ops.append({
            "texto": texto_header,
            "x": (header_span["bbox"].x0 + header_span["bbox"].x1) / 2.0,
            "linea_base": header_span["origin"].y,
            "tam": header_span["size"],
            "color": header_span["color"],
            "rol": "bold" if _es_negrita(header_span["font"]) else "cond",
            "alineacion": "center",
            "ancho_max": ancho_pagina - 40.0,
        })
    else:
        rects = page.search_for("{{tipo}}") + page.search_for("{{municipio}}")
        if rects:
            union = pymupdf.Rect(rects[0])
            for r in rects[1:]:
                union |= r
            redacts.append(union)
            ops.append({
                "texto": texto_header,
                "x": (union.x0 + union.x1) / 2.0,
                "linea_base": union.y1 - 7.0,
                "tam": 27.94,
                "color": 0x1D1D1B,
                "rol": "bold",
                "alineacion": "center",
                "ancho_max": ancho_pagina - 40.0,
            })
            log("⚠️ Cabecera sin span único; se usó el respaldo geométrico.")

    # ---------- Precio (centrado entre "Precio:" y "pesos") ----------
    geo = _geo_placeholder(page, spans, "{{precio}}", avisos)
    if geo:
        redacts.append(geo["redact"])
        u = geo["union"]
        etiqueta_izq = None
        etiqueta_der = None
        for w in words:
            txt = w[4].strip().lower()
            cy = (w[1] + w[3]) / 2.0
            if cy < u.y0 - 12 or cy > u.y1 + 12:
                continue
            if txt.startswith("precio"):
                etiqueta_izq = pymupdf.Rect(w[:4])
            elif txt.startswith("pesos"):
                etiqueta_der = pymupdf.Rect(w[:4])

        if etiqueta_izq and etiqueta_der:
            centro = (etiqueta_izq.x1 + etiqueta_der.x0) / 2.0
            ancho_max = max(20.0, (etiqueta_der.x0 - etiqueta_izq.x1) - 10.0)
        else:
            centro = (u.x0 + u.x1) / 2.0
            ancho_max = max(20.0, ancho_pagina - 60.0)

        ops.append({
            "texto": (valores.get("{{precio}}") or "").strip(),
            "x": centro,
            "linea_base": geo["principal"]["origin"].y,
            "tam": geo["tam"],
            "color": geo["color"],
            "rol": geo["rol"],
            "alineacion": "center",
            "ancho_max": ancho_max,
        })

    # ---------- Código (dentro de la cinta de color, junto a "Código:") ----------
    geo = _geo_placeholder(page, spans, "{{codigo}}", avisos)
    if geo:
        redacts.append(geo["redact"])
        u = geo["union"]
        etiqueta = None
        for w in words:
            txt = w[4].strip().lower()
            cy = (w[1] + w[3]) / 2.0
            if cy < u.y0 - 12 or cy > u.y1 + 12:
                continue
            if txt.startswith("código") or txt.startswith("codigo"):
                etiqueta = pymupdf.Rect(w[:4])
                break

        cinta = None
        punto = pymupdf.Point(u.x0 + 2.0, u.y1 - 3.0)
        for d in drawings:
            r = d.get("rect")
            if not r or d.get("fill") is None:
                continue
            if r.contains(punto) and r.x1 < 200:
                cinta = pymupdf.Rect(r)
                break

        if etiqueta:
            x = etiqueta.x1 + 3.0
        else:
            x = geo["principal"]["origin"].x
        if cinta:
            ancho_max = max(12.0, cinta.x1 - 1.5 - x)
        else:
            ancho_max = 45.0

        ops.append({
            "texto": (valores.get("{{codigo}}") or "").strip(),
            "x": x,
            "linea_base": geo["principal"]["origin"].y,
            "tam": geo["tam"],
            "color": geo["color"],
            "rol": geo["rol"],
            "alineacion": "left",
            "ancho_max": ancho_max,
        })

    # ---------- Barrio ----------
    geo = _geo_placeholder(page, spans, "{{barrio}}", avisos)
    if geo:
        redacts.append(geo["redact"])
        x = geo["principal"]["origin"].x
        ops.append({
            "texto": (valores.get("{{barrio}}") or "").strip(),
            "x": x,
            "linea_base": geo["principal"]["origin"].y,
            "tam": geo["tam"],
            "color": geo["color"],
            "rol": geo["rol"],
            "alineacion": "left",
            "ancho_max": max(20.0, ancho_pagina - 20.0 - x),
        })

    # ---------- Piso ----------
    geo = _geo_placeholder(page, spans, "{{piso}}", avisos)
    if geo:
        redacts.append(geo["redact"])
        ops.append({
            "texto": (valores.get("{{piso}}") or "").strip(),
            "x": centro_caja,
            "linea_base": geo["principal"]["origin"].y,
            "tam": geo["tam"],
            "color": geo["color"],
            "rol": geo["rol"],
            "alineacion": "center",
            "ancho_max": ancho_caja,
        })

    # ---------- Tipo de vivienda ----------
    geo_tipo = _geo_placeholder(page, spans, "{{tipo_vivienda}}", avisos)
    if geo_tipo:
        redacts.append(geo_tipo["redact"])
        ops.append({
            "texto": (valores.get("{{tipo_vivienda}}") or "").strip(),
            "x": centro_caja,
            "linea_base": geo_tipo["principal"]["origin"].y,
            "tam": geo_tipo["tam"],
            "color": geo_tipo["color"],
            "rol": geo_tipo["rol"],
            "alineacion": "center",
            "ancho_max": ancho_caja,
        })

    # ---------- Datos generales (con punto final; se ajusta en varias líneas) ----------
    geo_datos = _geo_datos(page, spans, avisos)
    if geo_datos:
        redacts.append(geo_datos["redact"])
        datos = (valores.get("{{datos_generales}}") or "").strip()
        texto_datos = datos + "." if datos else "."
        base_original = geo_datos["principal"]["origin"].y
        tam_original = geo_datos["tam"]
        fuente_cond = fuentes["cond"]["font"]

        if geo_tipo:
            banda_sup = geo_tipo["principal"]["origin"].y + 0.25 * geo_tipo["tam"] + 5.5
        else:
            banda_sup = base_original - 20.0

        tope_consultar = None
        for w in words:
            if w[4].strip() == "Consultar" and w[0] >= caja.x0 and w[2] <= caja.x1 and w[1] > base_original - 40:
                if tope_consultar is None or w[1] < tope_consultar:
                    tope_consultar = w[1]
        if tope_consultar is not None:
            banda_inf = tope_consultar - 3.5
        else:
            banda_inf = base_original + 24.0
        alto_banda = max(16.0, banda_inf - banda_sup)

        tam = tam_original
        while True:
            lineas = _envolver_texto(texto_datos, fuente_cond, tam, ancho_caja)
            alto_bloque = (len(lineas) - 1) * 1.18 * tam + tam
            ancho_lineas = max(fuente_cond.text_length(l, tam) for l in lineas)
            if (alto_bloque <= alto_banda and ancho_lineas <= ancho_caja) or tam <= 7.5:
                break
            tam = max(7.5, tam - 0.35)

        if len(lineas) == 1:
            ops.append({
                "texto": lineas[0],
                "x": centro_caja,
                "linea_base": base_original,
                "tam": tam,
                "color": geo_datos["color"],
                "rol": geo_datos["rol"],
                "alineacion": "center",
                "ancho_max": ancho_caja,
            })
        else:
            alto_bloque = (len(lineas) - 1) * 1.18 * tam + tam
            y_arriba = banda_sup + max(0.0, (alto_banda - alto_bloque) / 2.0)
            base_primera = y_arriba + 0.75 * tam
            for i, linea in enumerate(lineas):
                ops.append({
                    "texto": linea,
                    "x": centro_caja,
                    "linea_base": base_primera + i * 1.18 * tam,
                    "tam": tam,
                    "color": geo_datos["color"],
                    "rol": geo_datos["rol"],
                    "alineacion": "center",
                    "ancho_max": None,
                })

    # ---------- Área ----------
    geo = _geo_placeholder(page, spans, "{{area}}", avisos)
    if geo:
        redacts.append(geo["redact"])
        x = geo["principal"]["origin"].x
        ops.append({
            "texto": (valores.get("{{area}}") or "").strip(),
            "x": x,
            "linea_base": geo["principal"]["origin"].y,
            "tam": geo["tam"],
            "color": geo["color"],
            "rol": geo["rol"],
            "alineacion": "left",
            "ancho_max": max(20.0, caja.x1 - 5.0 - x),
        })

    for aviso in avisos:
        log(aviso)

    return ops, redacts


# =====================================================================
# DIBUJO Y GUARDADO
# =====================================================================

def _dibujar_texto(page, op, fuentes):
    datos_fuente = fuentes[op["rol"]]
    fuente = datos_fuente["font"]
    tam = _ajustar_tamano(op["texto"], fuente, op["tam"], op.get("ancho_max"), op.get("tam_min", 6.0))
    ancho = fuente.text_length(op["texto"], tam)
    x = op["x"]
    if op["alineacion"] == "center":
        x -= ancho / 2.0
    elif op["alineacion"] == "right":
        x -= ancho
    page.insert_text(
        (x, op["linea_base"]),
        op["texto"],
        fontname=datos_fuente["alias"],
        fontsize=tam,
        color=_rgb(op["color"]),
    )


def _reemplazar_imagenes(page, ruta_portada, ruta_qr, log=print):
    if ruta_portada and not os.path.isfile(ruta_portada):
        log(f"⚠️ No existe la imagen de portada: {ruta_portada}; se conserva la de la plantilla.")
        ruta_portada = None
    if ruta_qr and not os.path.isfile(ruta_qr):
        log(f"⚠️ No existe el código QR: {ruta_qr}; se conserva el de la plantilla.")
        ruta_qr = None
    if not ruta_portada and not ruta_qr:
        return

    for img in page.get_images(full=True):
        xref, ancho, alto = img[0], img[2], img[3]
        ruta = None
        if ancho == alto:
            ruta = ruta_qr
            etiqueta = "QR"
        else:
            ruta = ruta_portada
            etiqueta = "portada"
        if not ruta:
            continue
        try:
            page.replace_image(xref, filename=ruta)
            log(f"✅ Imagen de {etiqueta} reemplazada: {os.path.basename(ruta)}")
        except Exception as e:
            raise RuntimeError(f"No se pudo reemplazar la imagen de {etiqueta} ({ruta}): {e}") from e


def _guardar_pdf(doc, carpeta_salida, codigo):
    """Guarda Ficha-{codigo}.pdf; si está abierto/bloqueado usa (2), (3), ..."""
    n = 1
    ultimo_error = None
    for _ in range(60):
        nombre = f"Ficha-{codigo}.pdf" if n == 1 else f"Ficha-{codigo} ({n}).pdf"
        ruta = os.path.join(carpeta_salida, nombre)
        try:
            doc.save(ruta, garbage=4, deflate=True)
            return ruta
        except Exception as e:
            ultimo_error = e
            texto = str(e).lower()
            bloqueado = any(k in texto for k in ("permission", "denied", "remove", "rename", "sharing", "utilizado", "acceso"))
            if not (bloqueado and os.path.exists(ruta)):
                raise
            n += 1
    raise RuntimeError(f"No se pudo guardar la ficha en {carpeta_salida}: {ultimo_error}")


def generar_ficha_pdf(
    codigo,
    estado,
    carpeta_salida,
    ruta_portada=None,
    ruta_qr=None,
    reemplazos=None,
    es_local=False,
    plantilla=None,
    log=print,
):
    """Genera la ficha de vitrina en PDF y devuelve la ruta del archivo creado.

    codigo, estado: código del inmueble y "arriendo"/"venta".
    carpeta_salida: carpeta donde guardar Ficha-{codigo}.pdf.
    ruta_portada, ruta_qr: imágenes opcionales para reemplazar las de la plantilla.
    reemplazos: dict con las claves {{tipo}}, {{municipio}}, {{precio}}, ...
    es_local: True si el inmueble es local (para elegir PLANTILLA_LOCAL.ai).
    plantilla: ruta a una plantilla .ai/.pdf concreta (opcional).
    """
    valores = dict(reemplazos or {})
    valores.setdefault("{{codigo}}", str(codigo))

    carpeta_salida = os.path.normpath(os.path.abspath(carpeta_salida))
    os.makedirs(carpeta_salida, exist_ok=True)

    if not plantilla:
        plantilla = elegir_plantilla(estado, es_local)
    if not os.path.isfile(plantilla):
        raise RuntimeError(f"No se encontró la plantilla: {plantilla}")

    if ruta_portada:
        ruta_portada = os.path.normpath(os.path.abspath(ruta_portada))
    if ruta_qr:
        ruta_qr = os.path.normpath(os.path.abspath(ruta_qr))

    doc = pymupdf.open(plantilla)
    try:
        page = doc[0]
        fuentes = resolver_fuentes(list(valores.values()) + [" en ", ".", "-"])
        if log:
            log(f"🔤 Fuentes: {fuentes['nombre']}")

        ops, redacts = _calcular_ops(page, valores, fuentes, log=log)

        # Borrar los marcadores de la plantilla sin tocar imágenes ni trazos
        for rect in redacts:
            page.add_redact_annot(rect, fill=False)
        page.apply_redactions(
            images=pymupdf.PDF_REDACT_IMAGE_NONE,
            graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
        )

        # apply_redactions limpia los recursos de fuente: registrarlas después
        for rol, alias in (("cond", "ADNCond"), ("bold", "ADNBold")):
            fuentes[rol]["alias"] = alias
            page.insert_font(fontname=alias, fontbuffer=fuentes[rol]["buffer"])

        for op in ops:
            if not op["texto"]:
                continue
            _dibujar_texto(page, op, fuentes)

        _reemplazar_imagenes(page, ruta_portada, ruta_qr, log=log)

        try:
            metadatos = doc.metadata or {}
            metadatos.update({
                "title": f"Ficha de vitrina {codigo}",
                "author": "Arrendamientos del Norte",
                "creator": "Arrendamientos del Norte - Generador PDF",
                "producer": "PyMuPDF",
            })
            doc.set_metadata(metadatos)
        except Exception:
            pass

        ruta_salida = _guardar_pdf(doc, carpeta_salida, codigo)
    finally:
        doc.close()

    if log:
        log(f"✅ PDF generado: {ruta_salida}")
    return ruta_salida
