# -*- coding: utf-8 -*-
"""Pruebas de las mejoras de app-sin-illustrator:
- La foto de portada se busca en RED ADN según el estado (arriendo / venta).
- Al generar la ficha PDF, se abre automáticamente para imprimirla.
"""
import os
import shutil
import sys
import tempfile
import time

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app-sin-illustrator")
sys.path.insert(0, APP)
os.chdir(APP)
sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tk

resultados = []


def check(nombre, cond, detalle=""):
    print(("OK    " if cond else "FALLA "), nombre, detalle)
    resultados.append((nombre, bool(cond)))
    return bool(cond)


# ---------------------------------------------------------------------------
# 1. Resolución de carpetas de fotos en RED ADN (con raíces simuladas)
# ---------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    anidada_arr = os.path.join(tmp, "05. FOTOS Y VIDEOS", "03. Arrendamientos")
    anidada_ven = os.path.join(tmp, "05. FOTOS Y VIDEOS", "04. Ventas")
    os.makedirs(anidada_arr)
    os.makedirs(anidada_ven)

    ruta_arr = tk.resolver_carpeta_fotos("arriendo", [tmp])
    ruta_ven = tk.resolver_carpeta_fotos("venta", [tmp])
    check("red: encuentra 05. FOTOS Y VIDEOS/03. Arrendamientos", ruta_arr == anidada_arr, ruta_arr)
    check("red: encuentra 05. FOTOS Y VIDEOS/04. Ventas", ruta_ven == anidada_ven, ruta_ven)

    directa_arr = os.path.join(tmp, "3.arrendamientos")
    directa_ven = os.path.join(tmp, "4.ventas")
    os.makedirs(directa_arr)
    os.makedirs(directa_ven)
    check("red: prioriza 3.arrendamientos si existe", tk.resolver_carpeta_fotos("arriendo", [tmp]) == directa_arr)
    check("red: prioriza 4.ventas si existe", tk.resolver_carpeta_fotos("venta", [tmp]) == directa_ven)
    check("red: estado vacío usa arriendo", tk.resolver_carpeta_fotos("", [tmp]) == directa_arr)

    vacia = os.path.join(tmp, "vacia")
    os.makedirs(vacia)
    check("red: devuelve vacío si no hay carpeta", tk.resolver_carpeta_fotos("arriendo", [vacia]) == "")

    # Varias raíces: usa la primera que contenga la carpeta
    check(
        "red: recorre varias raíces",
        tk.resolver_carpeta_fotos("venta", [vacia, tmp]) == directa_ven,
    )

# RED ADN real de este equipo (si está conectada)
raices = tk.obtener_raices_red_adn()
print("Raíces RED ADN detectadas:", raices)
check("red: detecta la unidad RED ADN en este equipo", len(raices) >= 1)
if raices:
    ruta_arr_real = tk.resolver_carpeta_fotos("arriendo")
    ruta_ven_real = tk.resolver_carpeta_fotos("venta")
    check("red: carpeta real de arrendamientos existe", os.path.isdir(ruta_arr_real), ruta_arr_real)
    check("red: carpeta real de ventas existe", os.path.isdir(ruta_ven_real), ruta_ven_real)
    check("red: carpeta real de arriendo es de arrendamientos", "arrendamiento" in ruta_arr_real.lower(), ruta_arr_real)
    check("red: carpeta real de venta es de ventas", "venta" in ruta_ven_real.lower(), ruta_ven_real)

# ---------------------------------------------------------------------------
# 2. abrir_documento: usa la aplicación predeterminada solo si el archivo existe
# ---------------------------------------------------------------------------
llamadas_startfile = []
original_startfile = getattr(os, "startfile", None)
if hasattr(os, "startfile"):
    os.startfile = lambda ruta: llamadas_startfile.append(ruta)
try:
    inexistente = os.path.join(tempfile.gettempdir(), "ficha_inexistente_xyz.pdf")
    check("abrir: archivo inexistente devuelve False", tk.abrir_documento(inexistente) is False)
    check("abrir: archivo inexistente no llama a startfile", llamadas_startfile == [])

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        ruta_pdf_tmp = f.name
    try:
        ok = tk.abrir_documento(ruta_pdf_tmp)
        check("abrir: archivo existente llama a startfile", ok and llamadas_startfile == [ruta_pdf_tmp], str(llamadas_startfile))
    finally:
        os.remove(ruta_pdf_tmp)
finally:
    if original_startfile is not None:
        os.startfile = original_startfile

# ---------------------------------------------------------------------------
# 3. Interfaz: botón de portada y flujo de generación con apertura automática
# ---------------------------------------------------------------------------
from PyQt5.QtWidgets import QApplication, QMessageBox, QPushButton

app = QApplication.instance() or QApplication(sys.argv)
ex = tk.App()
ex.stack.setCurrentIndex(4)  # vista "Generador de Fichas Vitrina"
app.processEvents()

# 3a. Botón "Seleccionar foto de portada"
class FakeQFileDialog:
    ExistingFile = 1

    def __init__(self, parent=None, titulo=""):
        self.titulo = titulo
        self.directorio = None
        self.archivo_modo = None
        self.filtro = None
        dialogos.append(self)

    def setFileMode(self, modo):
        self.archivo_modo = modo

    def setNameFilter(self, filtro):
        self.filtro = filtro

    def setDirectory(self, directorio):
        self.directorio = directorio

    def exec_(self):
        return 0

    def selectedFiles(self):
        return []


dialogos = []
tecleos = []
avisos = []
original_filedialog = tk.QFileDialog
original_escribir = tk.escribir_en_buscador_dialogo
original_resolver = tk.resolver_carpeta_fotos
original_warning = QMessageBox.warning

tk.QFileDialog = FakeQFileDialog
tk.escribir_en_buscador_dialogo = lambda titulo, texto, *a, **k: tecleos.append((titulo, texto))
carpetas_por_estado = {
    "arriendo": r"Z:\PRUEBA\RED ADN\3.arrendamientos",
    "venta": r"Z:\PRUEBA\RED ADN\4.ventas",
}
tk.resolver_carpeta_fotos = lambda estado, raices=None: carpetas_por_estado.get(estado, "")
QMessageBox.warning = staticmethod(lambda *a, **k: (avisos.append(a), QMessageBox.Ok)[1])

try:
    btn_portada = next(b for b in ex.findChildren(QPushButton) if "Seleccionar foto de portada" in b.text())
    casos_portada = [
        ("https://arrendamientosdelnorte.com/propiedades/arriendo/local/barrio/municipio/10894/", "arriendo", "10894"),
        ("https://arrendamientosdelnorte.com/propiedades/venta/terreno/barrio/municipio/venta3926/", "venta", "3926"),
    ]
    for url, estado, codigo in casos_portada:
        ex.in_url_ficha.blockSignals(True)
        ex.in_url_ficha.setText(url)
        ex.in_url_ficha.blockSignals(False)
        btn_portada.click()
        dialogo = dialogos[-1]
        check(f"portada: abre en carpeta RED ADN de {estado}", dialogo.directorio == carpetas_por_estado[estado], str(dialogo.directorio))
        check(f"portada: título incluye el código {codigo}", codigo in dialogo.titulo, dialogo.titulo)
        check(f"portada: escribe el código {codigo} en el buscador", tecleos[-1][1] == codigo, str(tecleos[-1]))
        check(f"portada: no muestra aviso de RED ADN en {estado}", len(avisos) == 0)

    # Sin RED ADN disponible: avisa y abre el diálogo sin carpeta fija
    tk.resolver_carpeta_fotos = lambda estado, raices=None: ""
    ex.in_url_ficha.blockSignals(True)
    ex.in_url_ficha.setText("https://arrendamientosdelnorte.com/propiedades/venta/casa/barrio/municipio/venta77/")
    ex.in_url_ficha.blockSignals(False)
    btn_portada.click()
    check("portada: avisa si RED ADN no está disponible", len(avisos) == 1 and dialogos[-1].directorio is None)
finally:
    tk.QFileDialog = original_filedialog
    tk.escribir_en_buscador_dialogo = original_escribir
    tk.resolver_carpeta_fotos = original_resolver
    QMessageBox.warning = original_warning

# 3b. Generar ficha: crea el PDF, lo abre automáticamente y lo informa
ficha_fake = {
    "codigo": "10894",
    "estado": "arriendo",
    "url": "https://arrendamientosdelnorte.com/propiedades/arriendo/local/barrio/municipio/10894/",
    "tipo_inmueble": "Local",
    "es_local": True,
    "reemplazos": {
        "{{tipo}}": "Local",
        "{{municipio}}": "Bello",
        "{{precio}}": "$1’000.000",
        "{{codigo}}": "10894",
        "{{barrio}}": "Centro",
        "{{area}}": "50 m²",
        "{{piso}}": "1",
        "{{datos_generales}}": "Sala",
        "{{tipo_vivienda}}": "En Edificación",
    },
    "faltantes": [],
}

original_start_bot = tk.start_bot_pdf
original_generar_qr = tk.generar_qr_con_logo
original_startfile = getattr(os, "startfile", None)
original_info = QMessageBox.information
tmp_generacion = tempfile.mkdtemp(prefix="fichas_mejora_")
try:
    rutas_abiertas = []
    llamadas_bot = []

    def fake_start_bot(codigo, estado, carpeta_salida, img1=None, img2=None, ficha=None):
        ruta_pdf = os.path.join(carpeta_salida, f"Ficha-{codigo}.pdf")
        with open(ruta_pdf, "wb") as f:
            f.write(b"%PDF-1.4\n%prueba apertura automatica\n")
        llamadas_bot.append((codigo, estado, carpeta_salida, img1, img2, ficha))
        return ruta_pdf

    tk.start_bot_pdf = fake_start_bot
    tk.generar_qr_con_logo = lambda url, carpeta_destino, nombre_archivo=None: os.path.join(carpeta_destino, "QR-prueba.png")
    if hasattr(os, "startfile"):
        os.startfile = lambda ruta: rutas_abiertas.append(ruta)

    mensajes_exito = []

    def fake_information(parent, titulo, mensaje, *a, **k):
        mensajes_exito.append((titulo, mensaje))
        return QMessageBox.Ok

    QMessageBox.information = staticmethod(fake_information)
    btn_generar = next(b for b in ex.findChildren(QPushButton) if "Generar ficha de vitrina" in b.text())

    ex.ruta_destino = tmp_generacion
    ex.ruta_img1 = os.path.join(APP, "3.jpg")
    ex.ficha_preview = ficha_fake
    ex.in_url_ficha.blockSignals(True)
    ex.in_url_ficha.setText("https://arrendamientosdelnorte.com/propiedades/arriendo/local/barrio/municipio/10894/")
    ex.in_url_ficha.blockSignals(False)

    btn_generar.click()
    fin = time.time() + 15
    while time.time() < fin and not rutas_abiertas:
        app.processEvents()
        time.sleep(0.05)
    for _ in range(10):
        app.processEvents()
        time.sleep(0.02)

    esperado = os.path.join(tmp_generacion, "ARR 10894", "Ficha-10894.pdf")
    check("generar: invoca el motor PDF con los datos", len(llamadas_bot) == 1 and llamadas_bot[0][0] == "10894", str(llamadas_bot)[:120])
    check("generar: crea Ficha-10894.pdf en ARR 10894", os.path.isfile(esperado), esperado)
    check("generar: abre la ficha automáticamente con startfile", rutas_abiertas == [esperado], str(rutas_abiertas))
    check(
        "generar: el mensaje de éxito indica que se abrió automáticamente",
        any("abierta automáticamente" in msg for _, msg in mensajes_exito),
        str(mensajes_exito),
    )
    check("generar: limpia los campos al terminar", ex.in_url_ficha.text() == "" and ex.ruta_img1 == "")
finally:
    tk.start_bot_pdf = original_start_bot
    tk.generar_qr_con_logo = original_generar_qr
    if original_startfile is not None:
        os.startfile = original_startfile
    QMessageBox.information = original_info
    shutil.rmtree(tmp_generacion, ignore_errors=True)

# 3c. Si falla la apertura, el mensaje lo advierte (sin romper la generación)
try:
    tmp_falla = tempfile.mkdtemp(prefix="fichas_mejora_falla_")
    try:
        def fake_bot_falla(codigo, estado, carpeta_salida, img1=None, img2=None, ficha=None):
            ruta_pdf = os.path.join(carpeta_salida, f"Ficha-{codigo}.pdf")
            with open(ruta_pdf, "wb") as f:
                f.write(b"%PDF-1.4\n")
            return ruta_pdf
        tk.start_bot_pdf = fake_bot_falla
        tk.generar_qr_con_logo = lambda url, carpeta_destino, nombre_archivo=None: os.path.join(carpeta_destino, "QR-prueba.png")
        original_abrir = tk.abrir_documento
        tk.abrir_documento = lambda ruta: False
        mensajes_exito = []
        QMessageBox.information = staticmethod(lambda parent, titulo, mensaje, *a, **k: (mensajes_exito.append(mensaje), QMessageBox.Ok)[1])
        ex.ruta_destino = tmp_falla
        ex.ruta_img1 = os.path.join(APP, "3.jpg")
        ex.ficha_preview = ficha_fake
        ex.in_url_ficha.blockSignals(True)
        ex.in_url_ficha.setText("https://arrendamientosdelnorte.com/propiedades/arriendo/local/barrio/municipio/10894/")
        ex.in_url_ficha.blockSignals(False)
        btn_generar = next(b for b in ex.findChildren(QPushButton) if "Generar ficha de vitrina" in b.text())
        btn_generar.click()
        fin = time.time() + 15
        while time.time() < fin and not mensajes_exito:
            app.processEvents()
            time.sleep(0.05)
        for _ in range(5):
            app.processEvents()
        check(
            "generar: si no se puede abrir, el mensaje lo advierte",
            any("No se pudo abrir automáticamente" in m for m in mensajes_exito),
            str(mensajes_exito),
        )
    finally:
        tk.abrir_documento = original_abrir
        tk.start_bot_pdf = original_start_bot
        QMessageBox.information = original_info
        shutil.rmtree(tmp_falla, ignore_errors=True)
except Exception as e:
    check("generar: prueba de fallo de apertura sin excepciones", False, repr(e))

try:
    ex.close()
except Exception:
    pass

print("\n===== RESUMEN MEJORAS PDF =====")
for nombre, ok in resultados:
    print(f"  {'OK ' if ok else 'FALLA'}  {nombre}")
ok_total = sum(1 for _, ok in resultados if ok)
print(f"TOTAL: {ok_total}/{len(resultados)}")
sys.exit(0 if ok_total == len(resultados) else 1)
