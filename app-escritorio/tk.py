import os
import webbrowser
import threading
import time
import traceback
import re
import subprocess
from PIL import Image, ImageDraw, ImageEnhance
import qrcode
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QLineEdit, QFileDialog, QListWidget, QMessageBox,
    QComboBox, QFrame, QStackedWidget, QScrollArea, QGridLayout, QGraphicsOpacityEffect,
    QDialog, QTextEdit
)
from PyQt5.QtGui import QPixmap, QIcon, QColor, QFont
from PyQt5.QtCore import Qt, QPropertyAnimation, QEasingCurve, QPoint, QParallelAnimationGroup, pyqtSignal, QObject, QSize, QTimer, QSequentialAnimationGroup
import ctypes
import sys
from urllib.parse import urlparse

if sys.platform == "win32":
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("com.arrendamientos.delnorte.app")

# --- CONEXIÓN CON LOS MÓDULOS DEL PROYECTO ---
try:
    from bot import start_bot_illustrator, preparar_ficha, construir_url as construir_url_bot
    from main import ejecutar_bot_buscar_codigo
except ImportError:
    def start_bot_illustrator(*args, **kwargs): import time; time.sleep(2)
    def preparar_ficha(codigo, estado): raise RuntimeError("bot.py no disponible")
    def construir_url_bot(codigo, estado, tipo_inmueble): return None
    def ejecutar_bot_buscar_codigo(*args, **kwargs):
        import time; time.sleep(2)
        return ["1021", "2055", "3099", "4012"]

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS  # PyInstaller
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def validar_campos_qr(self):
    if not self.in_url.text():
        return "❌ Ingresa una URL"
    if not self.ruta_qr:
        return "❌ Selecciona una carpeta"
    return "✅ Todo listo para generar"

def extraer_codigo_desde_url(url):
    try:
        # Se ignora query string (#, ?utm=...) y barra final
        ruta = urlparse((url or "").strip()).path.rstrip("/")
        ultimo = ruta.split("/")[-1] if ruta else ""

        # "venta5818" → "5818", "arriendo7939" → "7939", "7716" → "7716"
        m = re.search(r"(\d+)$", ultimo)
        if m:
            return m.group(1)

        return "codigo_qr_generado"
    except Exception:
        return "codigo_qr_generado"

def detectar_estado_desde_url(url):
    """Detecta si una URL de propiedad es de venta o arriendo."""
    url_lower = (url or "").lower()
    if (
        "/venta/" in url_lower
        or url_lower.rstrip("/").endswith("/venta")
        or "concepto=venta" in url_lower
    ):
        return "venta"
    return "arriendo"

# --- FOTOS DE PORTADA EN RED ADN ---
RED_ADN_UNC = r"\\192.168.0.201\RED ADN"
RUTAS_FOTOS_RED_ADN = {
    "arriendo": (
        r"3.arrendamientos",
        r"05. FOTOS Y VIDEOS\03. Arrendamientos",
        r"03. Arrendamientos",
        r"3. Arrendamientos",
    ),
    "venta": (
        r"4.ventas",
        r"05. FOTOS Y VIDEOS\04. Ventas",
        r"04. Ventas",
        r"4. Ventas",
    ),
}


def obtener_raices_red_adn():
    """Devuelve las raíces disponibles de la unidad de red RED ADN.
    Busca primero las unidades mapeadas cuyo destino sea RED ADN y, si no hay,
    usa la ruta UNC directa del servidor."""
    raices = []
    if sys.platform == "win32":
        try:
            from ctypes import wintypes
            mpr = ctypes.WinDLL("mpr", use_last_error=True)
            mpr.WNetGetConnectionW.argtypes = [
                wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
            ]
            mpr.WNetGetConnectionW.restype = wintypes.DWORD
            for letra in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                buffer = ctypes.create_unicode_buffer(1024)
                tamano = wintypes.DWORD(len(buffer))
                if mpr.WNetGetConnectionW(f"{letra}:", buffer, ctypes.byref(tamano)) == 0:
                    if "red adn" in buffer.value.lower():
                        raiz = f"{letra}:\\"
                        if os.path.isdir(raiz):
                            raices.append(raiz)
        except Exception as e:
            print(f"⚠️ No se pudieron consultar las unidades de red: {e}")
    if not raices and os.path.isdir(RED_ADN_UNC):
        raices.append(RED_ADN_UNC)
    return raices


def resolver_carpeta_fotos(estado, raices=None):
    """Ubica la carpeta de fotos dentro de RED ADN según el estado del
    inmueble: 3.arrendamientos (o 05. FOTOS Y VIDEOS\03. Arrendamientos) para
    arriendo y 4.ventas (o 05. FOTOS Y VIDEOS\04. Ventas) para venta."""
    clave = "venta" if (estado or "").strip().lower() == "venta" else "arriendo"
    if raices is None:
        raices = obtener_raices_red_adn()
    for raiz in raices:
        for relativa in RUTAS_FOTOS_RED_ADN[clave]:
            ruta = os.path.join(raiz, relativa)
            if os.path.isdir(ruta):
                return ruta
    return ""


def abrir_documento(ruta):
    """Abre un archivo con la aplicación predeterminada de Windows (para
    revisar o imprimir la ficha recién generada). Devuelve True si lo lanzó."""
    if not ruta or not os.path.isfile(ruta):
        return False
    try:
        if hasattr(os, "startfile"):
            os.startfile(ruta)
        else:
            webbrowser.open("file:///" + os.path.abspath(ruta).replace("\\", "/"))
        return True
    except Exception as e:
        print(f"⚠️ No se pudo abrir automáticamente la ficha: {e}")
        return False


def escribir_en_buscador_dialogo(titulo, texto, espera_max=10.0):
    """Escribe `texto` en el buscador de la ventana nativa de Windows "Abrir"
    cuyo título es `titulo`. Windows no permite llenar ese buscador por
    código, así que se simula el teclado: Ctrl+F (enfoca el buscador) y luego
    el texto. Corre en un hilo aparte mientras la ventana está abierta."""
    if sys.platform != "win32" or not texto:
        return

    def tarea():
        try:
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
            user32.FindWindowW.restype = wintypes.HWND
            user32.IsWindowVisible.argtypes = [wintypes.HWND]
            user32.IsWindowVisible.restype = wintypes.BOOL
            user32.GetForegroundWindow.restype = wintypes.HWND
            user32.SetForegroundWindow.argtypes = [wintypes.HWND]
            user32.SetForegroundWindow.restype = wintypes.BOOL
            user32.keybd_event.argtypes = [
                wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t
            ]
            user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
            user32.VkKeyScanW.restype = ctypes.c_short

            fin = time.time() + espera_max
            hwnd = 0
            while time.time() < fin:
                hwnd = user32.FindWindowW("#32770", titulo)
                if hwnd and user32.IsWindowVisible(hwnd):
                    break
                time.sleep(0.1)
            else:
                return

            time.sleep(0.8)  # dejar que la ventana termine de cargar la carpeta
            if user32.GetForegroundWindow() != hwnd:
                try:
                    user32.SetForegroundWindow(hwnd)
                except Exception:
                    return
                time.sleep(0.1)
            if user32.GetForegroundWindow() != hwnd:
                return  # el usuario cambió de ventana: no escribir en otra

            def tecla(vk, soltar=False):
                user32.keybd_event(int(vk), 0, 0x0002 if soltar else 0, 0)

            VK_CONTROL = 0x11
            tecla(VK_CONTROL)
            tecla(0x46)  # F
            tecla(0x46, True)
            tecla(VK_CONTROL, True)
            time.sleep(0.3)

            for ch in texto:
                if user32.GetForegroundWindow() != hwnd:
                    return
                vk = user32.VkKeyScanW(ch)
                if vk == -1:
                    continue
                vk = vk & 0xFF
                tecla(vk)
                tecla(vk, True)
                time.sleep(0.02)
        except Exception as e:
            print(f"⚠️ No se pudo escribir en el buscador: {e}")

    threading.Thread(target=tarea, daemon=True).start()

def generar_qr_con_logo(url, carpeta_destino, nombre_archivo=None):
    """Genera un código QR con el logo de la empresa superpuesto y lo guarda
    en carpeta_destino. Devuelve la ruta del archivo generado."""
    if not nombre_archivo:
        codigo = extraer_codigo_desde_url(url)
        estado = detectar_estado_desde_url(url)
        nombre_archivo = f"{'venta' if estado == 'venta' else ''}{codigo}"

    ruta_guardado = os.path.join(carpeta_destino, f"QR-{nombre_archivo}.png")

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8.5,
        border=1,
    )

    qr.add_data(url)
    qr.make(fit=True)

    qr_img = qr.make_image(fill_color="#1A1A1A", back_color="white").convert('RGB')

    # --- LOGO ---
    logo = Image.open(resource_path("Logo Tipográfico.png")).convert("RGBA")

    enhancer_bright = ImageEnhance.Brightness(logo)
    logo = enhancer_bright.enhance(2.0)

    enhancer_contrast = ImageEnhance.Contrast(logo)
    logo = enhancer_contrast.enhance(1.3)

    qr_width, qr_height = qr_img.size

    rect_width = int(qr_width // 2.0)
    rect_height = int(qr_height // 3.9)

    rect = Image.new("RGBA", (rect_width, rect_height), (255, 255, 255, 255))

    radius = 4
    mask = Image.new("L", (rect_width, rect_height), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, rect_width, rect_height), radius=radius, fill=255)
    rect.putalpha(mask)

    max_logo_width = int(rect_width * 0.95)
    max_logo_height = int(rect_height * 0.85)

    logo.thumbnail((max_logo_width, max_logo_height), Image.LANCZOS)

    logo_pos = (
        (rect_width - logo.width) // 2,
        (rect_height - logo.height) // 2
    )

    rect.paste(logo, logo_pos, mask=logo)

    pos = (
        (qr_width - rect_width) // 2,
        (qr_height - rect_height) // 2
    )

    qr_img.paste(rect, pos, mask=rect)

    qr_img.save(ruta_guardado)

    return ruta_guardado

def mensaje_amigable_error(tecnico: str) -> str:
    """Traduce un error técnico a un mensaje entendible para el usuario final."""
    t = tecnico.lower()
    if "no se pudo consultar el inmueble" in t:
        return "No se pudieron traer los datos del inmueble desde la web. Revisa la URL o tu conexión a internet."
    if "no se pudo generar la ficha" in t or "no se pudo guardar la ficha" in t or "plantilla" in t or "pymupdf" in t or "pdf" in t:
        return "No se pudo generar la ficha en PDF. Verifica que las plantillas .ai y las imágenes estén disponibles e intenta de nuevo."
    if "playwright" in t or "timeout" in t or "chromium" in t or "net::err" in t or "target closed" in t:
        return "No se pudo conectar con el sitio web. Verifica tu conexión a internet e intenta de nuevo."
    if "gspread" in t or "spreadsheet" in t or "service_account" in t or "google" in t:
        return "No se pudo conectar con la hoja de Google Sheets. Verifica tu conexión o los permisos de acceso."
    if "filenotfounderror" in t or "no such file" in t or "permissionerror" in t:
        return "No se encontró o no se pudo acceder a un archivo necesario para esta acción."
    return "Ocurrió un error inesperado al ejecutar la acción."

# --- MANEJO DE SEÑALES ---
class BotWorker(QObject):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)
    update_list = pyqtSignal(list, str)
    success_extra = pyqtSignal(object)

# --- ESTILOS: SIDEBAR AMARILLO & CONTENIDO DARK ---
COLOR_AMARILLO = "#FEEF00"
COLOR_GRIS_OSCURO = "#1A1A1A"
COLOR_FONDO_CONTENIDO = "#0F0F0F"
COLOR_BORDE = "#252525"
COLOR_ACCENT = "#1E88E5"
COLOR_ACCENT_LIGHT = "#42A5F5"

STYLE_SHEET = f"""
    QWidget {{ 
        background-color: {COLOR_FONDO_CONTENIDO}; 
        color: white; 
        font-family: 'Segoe UI', sans-serif; 
    }}
    
    /* SIDEBAR AMARILLO */
    QFrame#Sidebar {{ 
        background-color: {COLOR_AMARILLO}; 
        border: none;
    }}

    /* OPCIONES DEL MENU (SideBar) */
    QPushButton#MenuBtn {{
        background-color: transparent; 
        color: {COLOR_GRIS_OSCURO}; 
        padding: 10px 12px;
        text-align: left; 
        border: none; 
        border-radius: 15px; 
        font-size: 13px; 
        font-weight: 800;
        margin: 4px 10px;
        transition: all 0.3s ease;
    }}
    
    /* Cuando la opción está seleccionada (Activa) */
    QPushButton#MenuBtn:checked {{ 
        background-color: {COLOR_GRIS_OSCURO}; 
        color: {COLOR_AMARILLO};
        box-shadow: 0 8px 16px rgba(0, 0, 0, 0.3);
    }}
    
    /* Cuando pasas el mouse por encima */
    QPushButton#MenuBtn:hover:!checked {{
        background-color: rgba(26, 26, 26, 0.15);
        color: black;
    }}

    /* Logo Texto (Si no hay imagen) */
    QLabel#LogoTexto {{
        font-weight: 900;
        font-size: 22px;
    }}

    /* INPUTS Y SELECTS EN EL AREA DARK */
    QLineEdit, QComboBox {{
        background-color: #1E1E1E; 
        border: 2px solid {COLOR_BORDE};
        border-radius: 12px; 
        padding: 15px; 
        font-size: 15px;
        color: white;
        transition: all 0.3s ease;
    }}
    
    QLineEdit:focus, QComboBox:focus {{ 
        border: 2px solid {COLOR_AMARILLO};
        background-color: #252525;
        box-shadow: 0 0 12px rgba(254, 239, 0, 0.2);
    }}

    /* BOTÓN PRINCIPAL */
    QPushButton#BtnPrincipal {{
        background-color: {COLOR_AMARILLO}; 
        color: black; 
        padding: 10px 20px;  /* Bajamos de 20 a 10 */
        border-radius: 15px; 
        font-size: 16px; 
        font-weight: 900;
        text-transform: uppercase;
        border: none;
    }}
    
    QPushButton#BtnPrincipal:hover {{
        background-color: #FFD600;
        transform: translateY(-2px);
        box-shadow: 0 12px 24px rgba(254, 239, 0, 0.3);
    }}
    
    QPushButton#BtnPrincipal:pressed {{
        transform: translateY(0px);
        box-shadow: 0 6px 12px rgba(254, 239, 0, 0.2);
    }}
    
    QPushButton#BtnPrincipal:disabled {{ 
        background-color: #333; 
        color: #666;
        box-shadow: none;
    }}

    QListWidget {{ 
        background-color: transparent; 
        border: none; 
    }}
    
    QListWidget::item {{ 
        background: transparent;
        padding: 0px;
        margin: 0px;
        border: none;
    }}
    
    QLabel#Contador {{
        color: {COLOR_AMARILLO};
        font-weight: bold;
        font-size: 14px;
        text-align: center;
    }}

    /* BOTÓN SECUNDARIO */
    QPushButton#BtnSecundario {{
        background-color: #1E1E1E;
        border: 2px solid {COLOR_AMARILLO};
        border-radius: 15px;
        padding: 8px 18px; /* Bajamos de 18 a 8 */
        font-size: 15px;
        font-weight: 700;
        color: {COLOR_AMARILLO};
    }}

    QPushButton#BtnSecundario:hover {{
        background-color: {COLOR_AMARILLO};
        color: black;
        box-shadow: 0 12px 24px rgba(254, 239, 0, 0.2);
        transform: translateY(-2px);
    }}
    
    QPushButton#BtnSecundario:pressed {{
        transform: translateY(0px);
        box-shadow: 0 6px 12px rgba(254, 239, 0, 0.1);
    }}

    /* LABELS DE RUTA BONITOS */
    QLabel#LabelRuta {{
        background-color: #1A1A1A;
        border: 2px solid #252525;
        border-radius: 12px;
        padding: 15px;
        font-size: 13px;
        color: #aaa;
        transition: all 0.3s ease;
    }}
    
    QLabel#LabelRuta:hover {{
        border: 2px solid {COLOR_AMARILLO};
        background-color: #1E1E1E;
    }}
    
    /* TARJETAS DE CÓDIGO */
    QFrame#CodigoCard {{
        background-color: #1A1A1A;
        border: 2px solid {COLOR_BORDE};
        border-radius: 15px;
        padding: 5px; /* Reducimos el padding general de la tarjeta */
    }}
    
    QFrame#CodigoCard:hover {{
        background-color: #252525;
        border: 2px solid {COLOR_AMARILLO};
        box-shadow: 0 8px 20px rgba(254, 239, 0, 0.2);
    }}

    /* DIALOGO DE ERROR CONTROLADO */
    QPushButton#BtnDetalles {{
        background: transparent;
        border: none;
        color: {COLOR_AMARILLO};
        font-size: 12px;
        font-weight: 700;
        text-align: left;
        padding: 0px;
    }}

    QPushButton#BtnDetalles:hover {{
        color: #FFD600;
        text-decoration: underline;
    }}

    /* VISTA PREVIA DE LA FICHA */
    QFrame#Preview {{
        background-color: #161616;
        border: 2px solid {COLOR_BORDE};
        border-radius: 15px;
    }}
    QFrame#Preview QWidget, QFrame#Preview QLabel {{
        background: transparent;
        border: none;
    }}
    QLabel#PrevEstado {{ color: #8A8A8A; font-size: 13px; }}
    QLabel#PrevMeta {{ color: #9A9A9A; font-size: 13px; }}
    QLabel#PrevTitulo {{ color: white; font-size: 20px; font-weight: 700; }}
    QLabel#PrevPrecio {{
        color: {COLOR_AMARILLO};
        font-size: 36px;
        font-weight: 900;
    }}
    QLabel#PrevEtiqueta {{ color: #8A8A8A; font-size: 12px; }}
    QLabel#PrevValor {{ color: white; font-size: 15px; font-weight: 600; }}
    QLabel#PrevIncluye {{ color: #DDDDDD; font-size: 14px; }}
    QLabel#PrevPie {{ color: #777; font-size: 12px; }}
    QFrame#Preview QFrame#PrevDivisor {{
        background-color: {COLOR_BORDE};
        border: none;
        max-height: 1px;
        min-height: 1px;
    }}
    QFrame#Preview QLabel#PrevAviso {{
        color: #FFB020;
        background-color: rgba(255, 176, 32, 0.08);
        border: 1px solid rgba(255, 176, 32, 0.35);
        border-radius: 8px;
        padding: 8px 10px;
        font-size: 13px;
    }}
    QFrame#Preview QLabel#PrevError {{ color: #FF6B6B; font-size: 13px; }}

    QTextEdit#TerminalDetalle {{
        background-color: #0A0A0A;
        color: #33FF66;
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 12px;
        border: 1px solid {COLOR_BORDE};
        border-radius: 8px;
        padding: 10px;
    }}
"""

class PreviewSignals(QObject):
    # (codigo, estado, ficha | None, error | "")
    listo = pyqtSignal(str, str, object, str)


def _unir_lista(items):
    """['a', 'b', 'c'] -> 'a, b y c'"""
    if len(items) > 1:
        return ", ".join(items[:-1]) + " y " + items[-1]
    return items[0] if items else ""


class VistaPreviaFicha(QFrame):
    """Tarjeta con los textos exactos que se escribirán en la ficha,
    para revisarlos antes de generar."""

    def __init__(self, on_reconsultar):
        super().__init__()
        self.setObjectName("Preview")
        self._url_web = ""

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(0)

        # --- Estado (vacío / consultando / error) ---
        self.caja_estado = QWidget()
        le = QHBoxLayout(self.caja_estado)
        le.setContentsMargins(0, 0, 0, 0)
        self.lbl_estado = QLabel()
        self.lbl_estado.setObjectName("PrevEstado")
        self.lbl_estado.setWordWrap(True)
        self.btn_reintentar = QPushButton("Reintentar")
        self.btn_reintentar.setObjectName("BtnDetalles")
        self.btn_reintentar.setCursor(Qt.PointingHandCursor)
        self.btn_reintentar.clicked.connect(on_reconsultar)
        le.addWidget(self.lbl_estado, 1)
        le.addWidget(self.btn_reintentar, 0, Qt.AlignRight)
        raiz.addWidget(self.caja_estado)

        # --- Datos ---
        self.caja_datos = QWidget()
        ld = QVBoxLayout(self.caja_datos)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.setSpacing(4)

        self.lbl_meta = QLabel(); self.lbl_meta.setObjectName("PrevMeta")
        self.lbl_titulo = QLabel(); self.lbl_titulo.setObjectName("PrevTitulo")
        self.lbl_titulo.setWordWrap(True)
        self.lbl_precio = QLabel(); self.lbl_precio.setObjectName("PrevPrecio")
        ld.addWidget(self.lbl_meta)
        ld.addWidget(self.lbl_titulo)
        ld.addWidget(self.lbl_precio)

        ld.addSpacing(10)
        ld.addWidget(self._divisor())
        ld.addSpacing(12)

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(2)
        self.valores = {}
        for col, (clave, etiqueta) in enumerate((("area", "Área"), ("piso", "Piso"), ("vivienda", "Tipo de vivienda"))):
            e = QLabel(etiqueta); e.setObjectName("PrevEtiqueta")
            v = QLabel(); v.setObjectName("PrevValor")
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(e, 0, col)
            grid.addWidget(v, 1, col)
            grid.setColumnStretch(col, 1)
            self.valores[clave] = v
        ld.addLayout(grid)

        ld.addSpacing(14)
        e = QLabel("Incluye"); e.setObjectName("PrevEtiqueta")
        self.lbl_incluye = QLabel(); self.lbl_incluye.setObjectName("PrevIncluye")
        self.lbl_incluye.setWordWrap(True)
        self.lbl_incluye.setTextInteractionFlags(Qt.TextSelectableByMouse)
        ld.addWidget(e)
        ld.addWidget(self.lbl_incluye)

        self.lbl_aviso = QLabel(); self.lbl_aviso.setObjectName("PrevAviso")
        self.lbl_aviso.setWordWrap(True)
        ld.addSpacing(12)
        ld.addWidget(self.lbl_aviso)

        ld.addSpacing(12)
        ld.addWidget(self._divisor())
        ld.addSpacing(8)

        pie = QHBoxLayout()
        self.lbl_plantilla = QLabel(); self.lbl_plantilla.setObjectName("PrevPie")
        btn_reconsultar = QPushButton("Volver a consultar")
        btn_reconsultar.setObjectName("BtnDetalles")
        btn_reconsultar.setCursor(Qt.PointingHandCursor)
        btn_reconsultar.clicked.connect(on_reconsultar)
        btn_web = QPushButton("Abrir en la web")
        btn_web.setObjectName("BtnDetalles")
        btn_web.setCursor(Qt.PointingHandCursor)
        btn_web.clicked.connect(lambda: self._url_web and webbrowser.open(self._url_web))
        pie.addWidget(self.lbl_plantilla, 1)
        pie.addWidget(btn_reconsultar)
        pie.addSpacing(16)
        pie.addWidget(btn_web)
        ld.addLayout(pie)

        raiz.addWidget(self.caja_datos)
        self.mostrar_vacio()

    def _divisor(self):
        d = QFrame(); d.setObjectName("PrevDivisor")
        return d

    def _estado(self, texto, error=False, reintentar=False):
        self.caja_datos.hide()
        self.lbl_estado.setObjectName("PrevError" if error else "PrevEstado")
        self.lbl_estado.style().unpolish(self.lbl_estado)
        self.lbl_estado.style().polish(self.lbl_estado)
        self.lbl_estado.setText(texto)
        self.btn_reintentar.setVisible(reintentar)
        self.caja_estado.show()

    def mostrar_vacio(self):
        self._estado("Pega la URL de la propiedad para ver aquí los datos que llevará la ficha.")

    def mostrar_url_invalida(self):
        self._estado("Esta URL no tiene código de inmueble. Copia la URL completa desde la página de la propiedad.", error=True)

    def mostrar_cargando(self, codigo):
        self._estado(f"Consultando el inmueble {codigo}…")

    def mostrar_error(self, codigo):
        self._estado(
            f"No se pudieron traer los datos del código {codigo}. Revisa la URL o tu conexión a internet.",
            error=True, reintentar=True,
        )

    def mostrar_ficha(self, ficha, url_web):
        r = ficha["reemplazos"]
        estado = "venta" if ficha["estado"] == "venta" else "arriendo"
        # Se abre exactamente la URL que pegó el usuario
        self._url_web = url_web

        self.lbl_meta.setText(f"{r['{{tipo}}']} en {estado}, código {ficha['codigo']}")
        ubicacion = ", ".join(x for x in (r["{{barrio}}"], r["{{municipio}}"]) if x.strip())
        self.lbl_titulo.setText(ubicacion or "Sin barrio ni municipio")
        self.lbl_precio.setText(r["{{precio}}"])

        for clave, valor in (("area", r["{{area}}"]), ("piso", r["{{piso}}"]), ("vivienda", r["{{tipo_vivienda}}"])):
            lbl = self.valores[clave]
            lbl.setText(valor.strip() or "—")
            lbl.setStyleSheet("" if valor.strip() else "color: #FFB020;")

        self.lbl_incluye.setText(r["{{datos_generales}}"] or "—")

        faltantes = ficha.get("faltantes") or []
        if faltantes:
            n = len(faltantes)
            self.lbl_aviso.setText(
                f"⚠️ Falta en la web: {_unir_lista(faltantes)}. "
                f"{'Quedará' if n == 1 else 'Quedarán'} en blanco en la ficha si no se corrige{'' if n == 1 else 'n'}."
            )
            self.lbl_aviso.show()
        else:
            self.lbl_aviso.hide()

        if ficha["estado"] == "venta":
            plantilla = "venta"
        elif ficha.get("es_local"):
            plantilla = "local"
        else:
            plantilla = "arriendo"
        self.lbl_plantilla.setText(f"Se usará la plantilla de {plantilla}")

        self.caja_estado.hide()
        self.caja_datos.show()


class DetalleErrorDialog(QDialog):
    """Muestra un mensaje de error controlado, con los detalles técnicos ocultos
    detrás de un enlace 'Ver más detalles' para no asustar al usuario final."""

    def __init__(self, parent, mensaje, detalle):
        super().__init__(parent)
        self.setWindowTitle("Error")
        self.setMinimumWidth(440)
        self.setStyleSheet(STYLE_SHEET)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 20)
        layout.setSpacing(14)

        cabecera = QHBoxLayout()
        cabecera.setSpacing(12)
        lbl_icono = QLabel("⚠️")
        lbl_icono.setStyleSheet("font-size: 28px;")
        lbl_mensaje = QLabel(mensaje)
        lbl_mensaje.setWordWrap(True)
        lbl_mensaje.setStyleSheet("font-size: 15px; font-weight: 600;")
        cabecera.addWidget(lbl_icono)
        cabecera.addWidget(lbl_mensaje, 1)
        layout.addLayout(cabecera)

        self.btn_detalles = QPushButton("Ver más detalles ▾")
        self.btn_detalles.setObjectName("BtnDetalles")
        self.btn_detalles.setCursor(Qt.PointingHandCursor)
        self.btn_detalles.clicked.connect(self.toggle_detalles)
        layout.addWidget(self.btn_detalles, alignment=Qt.AlignLeft)

        self.txt_detalle = QTextEdit()
        self.txt_detalle.setObjectName("TerminalDetalle")
        self.txt_detalle.setReadOnly(True)
        self.txt_detalle.setPlainText(detalle or "Sin información técnica adicional.")
        self.txt_detalle.setFixedHeight(160)
        self.txt_detalle.setVisible(False)
        layout.addWidget(self.txt_detalle)

        btn_ok = QPushButton("Aceptar")
        btn_ok.setObjectName("BtnPrincipal")
        btn_ok.setMinimumHeight(45)
        btn_ok.clicked.connect(self.accept)
        layout.addWidget(btn_ok)

    def toggle_detalles(self):
        mostrar = not self.txt_detalle.isVisible()
        self.txt_detalle.setVisible(mostrar)
        self.btn_detalles.setText("Ocultar detalles ▴" if mostrar else "Ver más detalles ▾")
        self.adjustSize()

class App(QWidget):
    def __init__(self):
        super().__init__()
        self.ruta_destino = ""
        self.worker = BotWorker()
        self.loading_timer = None
        self.is_animating = False  # 🔥 Flag para prevenir clicks durante animación
        
        self.worker.finished.connect(self.mostrar_exito)
        self.worker.error.connect(self.mostrar_error)
        self.worker.update_list.connect(self.llenar_lista)
        self.worker.success_extra.connect(lambda callback: callback())
        
        self.resultados_crudos = []
        self.destino_actual = "nuevos"
        
        self.init_ui()

    def normalizar_tipo(self, tipo_inmueble):
        """Normaliza el nombre del tipo de inmueble para coincidir con el sistema"""
        tipo_lower = tipo_inmueble.lower()
        normalizacion = {
            "apartamento": "apartamentos",
            "casa": "casas",
            "local": "locales",
            "apartaestudio": "apartaestudios",
        }
        return normalizacion.get(tipo_lower, tipo_lower)

    def init_ui(self):
        self.setWindowTitle("Arrendamientos del Norte - Corporate Suite")
        self.setMinimumSize(900, 850)
        self.setStyleSheet(STYLE_SHEET)
        self.setWindowIcon(QIcon(resource_path("logo-arr-del-norte-removebg-preview.ico")))
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # --- SIDEBAR AMARILLO ---
        sidebar = QFrame(); sidebar.setObjectName("Sidebar"); sidebar.setFixedWidth(300)
        s_layout = QVBoxLayout(sidebar); s_layout.setContentsMargins(10, 50, 10, 50)
        
        # --- LOGO SIN FONDO (Transparente) ---
        self.logo_label = QLabel()
        self.logo_label.setStyleSheet("background: transparent;")
        
        # Intenta cargar el archivo .png con transparencia
        nombre_logo = "logo-arr-del-norte.png" # Asegúrate de que este archivo sea .png transparente
        pix = QPixmap(resource_path(nombre_logo))
        
        # Si el primer logo no se carga, intenta con el nombre anterior
        if pix.isNull():
            nombre_logo = "logo-arr-del-norte-removebg-preview.png"
            pix = QPixmap(resource_path(nombre_logo))
        
        if not pix.isNull():
            # Escalado suave para que se vea nítido
            anchura_logo = 240
            altura_logo = 240
            self.logo_label.setMinimumSize(anchura_logo, altura_logo)
            self.logo_label.setPixmap(pix.scaled(anchura_logo, altura_logo, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.logo_label.setText("ARR. DEL NORTE")
            self.logo_label.setObjectName("LogoTexto")
            self.logo_label.setMinimumHeight(120)
        
        self.logo_label.setAlignment(Qt.AlignCenter)
        s_layout.addWidget(self.logo_label)
        s_layout.addSpacing(40)

        self.btn_1 = self.crear_menu_btn("�️ Inventario Fichas Vitrina", 0)
        self.btn_2 = self.crear_menu_btn("📊 Diagnóstico de Códigos \n      Faltantes en Vitrina", 1)
        self.btn_3 = self.crear_menu_btn("📊 Diagnóstico de Códigos \n      Retirados en Vitrina", 2)
        self.btn_4 = self.crear_menu_btn("🔳 Generador de QR", 3)
        self.btn_5 = self.crear_menu_btn("🏠 Generador de Fichas \n      Vitrina", 4)
        
        self.btn_1.setChecked(True)
        s_layout.addWidget(self.btn_1)
        s_layout.addWidget(self.btn_2)
        s_layout.addWidget(self.btn_3)
        s_layout.addWidget(self.btn_4)
        s_layout.addWidget(self.btn_5)
        s_layout.addStretch()
        
        # Footer con versión
        version_label = QLabel("Version 1.4 Escritorio (Illustrator) - 2026 © Arrendamientos Del Norte")
        version_label.setStyleSheet("color: #1A1A1A; font-size: 11px; text-align: center; font-weight: bold; background: transparent; padding-bottom: 15px;")
        version_label.setAlignment(Qt.AlignCenter)
        s_layout.addWidget(version_label)
        
        layout.addWidget(sidebar)

        # --- CONTENEDOR PRINCIPAL DARK ---
        self.stack = QStackedWidget()
        self.stack.addWidget(self.vista_inventario())                    # index 0 - btn_1 Inventario
        self.stack.addWidget(self.vista_ficha())                           # index 1 - btn_2 Faltantes
        self.stack.addWidget(self.vista_diagnostico_retirados())         # index 2 - btn_3 Retirados
        self.stack.addWidget(self.vista_qr())                           # index 3 - btn_4 QR
        self.stack.addWidget(self.vista_codigo())                       # index 4 - btn_5 Fichas
        layout.addWidget(self.stack)

    def crear_menu_btn(self, texto, index):
        btn = QPushButton(texto); btn.setObjectName("MenuBtn")
        btn.setCheckable(True); btn.setAutoExclusive(True); btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda: self.switch_page(index))
        return btn

    def switch_page(self, index):
        """Animación suave de slide + fade entre páginas - con protección contra clicks rápidos"""
        # 🔥 Prevenir clicks rápidos durante animación
        if self.is_animating or self.stack.currentIndex() == index:
            return
        
        self.is_animating = True
        
        # Desactivar botones de menú durante la animación
        for btn in [self.btn_1, self.btn_2, self.btn_3, self.btn_4, self.btn_5]:
            btn.setEnabled(False)
        
        current_idx = self.stack.currentIndex()
        out_w = self.stack.currentWidget()
        in_w = self.stack.widget(index)
        width = self.stack.width()
        
        # Cancelar animación anterior si existe
        if hasattr(self, 'anim_group') and self.anim_group and self.anim_group.state() == self.anim_group.Running:
            self.anim_group.stop()
            # Limpiar efectos del widget anterior
            if out_w:
                out_w.setGraphicsEffect(None)
        
        # Configurar posición inicial del widget entrante
        slide_distance = int(width * 0.08)  # Distancia de slide pequeña (8%)
        direction = 1 if index > current_idx else -1  # 1 = izquierda, -1 = derecha
        
        in_w.move(slide_distance * direction, 0)
        in_w.show()
        in_w.raise_()
        
        # Crear grupo de animaciones paralelas
        self.anim_group = QParallelAnimationGroup()
        
        # ===== ANIMACIÓN: WIDGET SALIENTE (outgoing) =====
        # Posición: se desliza hacia afuera
        anim_out_pos = QPropertyAnimation(out_w, b"pos")
        anim_out_pos.setDuration(300)  # 🔥 Más rápido: 300ms
        anim_out_pos.setEasingCurve(QEasingCurve.InQuad)
        anim_out_pos.setStartValue(QPoint(0, 0))
        anim_out_pos.setEndValue(QPoint(-slide_distance * direction, 0))
        
        # Opacidad: desvanece
        effect_out = QGraphicsOpacityEffect()
        out_w.setGraphicsEffect(effect_out)
        anim_out_opacity = QPropertyAnimation(effect_out, b"opacity")
        anim_out_opacity.setDuration(300)
        anim_out_opacity.setEasingCurve(QEasingCurve.InQuad)
        anim_out_opacity.setStartValue(1.0)
        anim_out_opacity.setEndValue(0.2)
        
        # ===== ANIMACIÓN: WIDGET ENTRANTE (incoming) =====
        # Posición: se desliza hacia el centro
        anim_in_pos = QPropertyAnimation(in_w, b"pos")
        anim_in_pos.setDuration(300)
        anim_in_pos.setEasingCurve(QEasingCurve.OutQuad)
        anim_in_pos.setStartValue(QPoint(slide_distance * direction, 0))
        anim_in_pos.setEndValue(QPoint(0, 0))
        
        # Opacidad: aparece
        effect_in = QGraphicsOpacityEffect()
        in_w.setGraphicsEffect(effect_in)
        anim_in_opacity = QPropertyAnimation(effect_in, b"opacity")
        anim_in_opacity.setDuration(300)
        anim_in_opacity.setEasingCurve(QEasingCurve.OutQuad)
        anim_in_opacity.setStartValue(0.2)
        anim_in_opacity.setEndValue(1.0)
        
        # Agregar todas las animaciones al grupo
        self.anim_group.addAnimation(anim_out_pos)
        self.anim_group.addAnimation(anim_out_opacity)
        self.anim_group.addAnimation(anim_in_pos)
        self.anim_group.addAnimation(anim_in_opacity)
        
        # Al finalizar, actualizar el índice del stack
        def on_animation_finished():
            self.stack.setCurrentIndex(index)
            out_w.setGraphicsEffect(None)  # Remover efecto del widget saliente
            in_w.setGraphicsEffect(None)   # Remover efecto del widget entrante
            
            # Re-activar botones y flag
            for btn in [self.btn_1, self.btn_2, self.btn_3, self.btn_4, self.btn_5]:
                btn.setEnabled(True)
            self.is_animating = False
        
        self.anim_group.finished.connect(on_animation_finished)
        self.anim_group.start()

    def llenar_lista(self, items, destino="faltantes"):
        # Guardar resultados para filtrar después
        self.resultados_crudos = items
        self.destino_actual = destino

        # Mostrar filtro por tipo solo cuando se seleccionó "Todos"
        if destino == "nuevos":
            es_todos = self.cb_tipo.currentText().lower() == "todos"
            self.filtro_tipo.setVisible(es_todos)
            if es_todos:
                self._poblar_filtro_tipo(items)
                items = self._filtrar_items(items)

        if destino == "retirados":
            layout = self.scroll_retirados
            estado = self.cb_estado_ret.currentText().lower()
            tipo_filtro = self.cb_tipo_ret.currentText().lower()
        else:
            layout = self.scroll_contenido
            estado = self.cb_estado.currentText().lower()
            tipo_filtro = self.cb_tipo.currentText().lower()

        # Limpiar
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        iconos = {
            "casa": resource_path("ICONOS/Casa.jpg"),
            "local": resource_path("ICONOS/Local.jpg"),
            "apartamento": resource_path("ICONOS/Apartamento.jpg"),
            "apartaestudio": resource_path("ICONOS/Apartaestudio.jpg"),
            "finca": resource_path("ICONOS/Finca.jpg"),
            "hotel": resource_path("ICONOS/Hotel.jpg"),
            "bodega": resource_path("ICONOS/Bodega.jpg"),
            "lote": resource_path("ICONOS/Lote.jpg"),
            "negocio": resource_path("ICONOS/Negocio.jpg"),
            "oficina": resource_path("ICONOS/Oficina.jpg"),
            "parqueadero": resource_path("ICONOS/Parqueadero.jpg"),
            "terraza": resource_path("ICONOS/Terraza.jpg"),
            "cuarto util": resource_path("ICONOS/Cuarto ùtil.jpg"),
            "casa-finca": resource_path("ICONOS/Casa-Finca.jpg"),
            "casa-local": resource_path("ICONOS/Casa-Local.jpg"),
            "casa-lote": resource_path("ICONOS/Casa-Lote.jpg"),
            "retirados": resource_path("ICONOS/No-Disponible.png"),
        }

        # Actualizar el contador correspondiente
        if destino == "retirados":
            self.lbl_contador_ret.setText(f"✅ {len(items)} códigos encontrados")
        else:
            self.lbl_contador.setText(f"✅ {len(items)} códigos encontrados")

        for item in items:
            # El bot devuelve tuplas (código, tipo)
            if isinstance(item, tuple):
                codigo, tipo_item = item
            else:
                codigo = item
                tipo_item = "Desconocido"

            icono = iconos.get(tipo_item.lower(), resource_path("ICONOS/Casa.jpg"))
            card = self.crear_tarjeta_codigo(icono, codigo, tipo_item, estado, tipo_filtro)
            layout.addWidget(card)

        layout.addStretch()

    def _poblar_filtro_tipo(self, items):
        tipos = set()
        for item in items:
            if isinstance(item, tuple):
                tipos.add(item[1].capitalize())
        current = self.filtro_tipo.currentText()
        self.filtro_tipo.blockSignals(True)
        self.filtro_tipo.clear()
        self.filtro_tipo.addItem("Todos")
        for t in sorted(tipos):
            self.filtro_tipo.addItem(t)
        if current in [self.filtro_tipo.itemText(i) for i in range(self.filtro_tipo.count())]:
            self.filtro_tipo.setCurrentText(current)
        self.filtro_tipo.blockSignals(False)

    def _filtrar_items(self, items):
        filtro = self.filtro_tipo.currentText()
        if not filtro or filtro == "Todos":
            return items
        return [item for item in items if isinstance(item, tuple) and item[1].lower() == filtro.lower()]

    def _aplicar_filtro_tipo(self):
        if self.resultados_crudos:
            self.llenar_lista(self.resultados_crudos, self.destino_actual)

    def crear_tarjeta_codigo(self, icono, codigo, tipo, estado, tipo_filtro):
        """Crea una tarjeta bonita para cada código"""
        card = QFrame()
        card.setObjectName("CodigoCard")
        card.setMinimumHeight(90)
        card.setCursor(Qt.PointingHandCursor)
        
        layout = QHBoxLayout(card)
        layout.setContentsMargins(20, 15, 20, 15)
        layout.setSpacing(15)
        
        # Icono grande desde archivo
        lbl_icono = QLabel()
        if os.path.exists(icono):
            pixmap = QPixmap(icono).scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            lbl_icono.setPixmap(pixmap)
        else:
            lbl_icono.setText("🏠")
            lbl_icono.setStyleSheet("font-size: 40px; background: transparent;")
        lbl_icono.setAlignment(Qt.AlignCenter)
        lbl_icono.setFixedWidth(60)
        
        # Contenedor de texto
        texto_layout = QVBoxLayout()
        
        lbl_codigo = QLabel(f"Código: {codigo}")
        lbl_codigo.setStyleSheet("font-size: 18px; font-weight: 800; color: #FEEF00; background: transparent;")
        
        lbl_tipo = QLabel(f"Tipo: {tipo}")
        lbl_tipo.setStyleSheet("font-size: 13px; color: #bbb; background: transparent;")
        
        texto_layout.addWidget(lbl_codigo)
        texto_layout.addWidget(lbl_tipo)
        
        layout.addWidget(lbl_icono)
        layout.addLayout(texto_layout, 1)
        
        # Flecha indicadora
        lbl_flecha = QLabel("→")
        lbl_flecha.setStyleSheet("font-size: 24px; color: #FEEF00; background: transparent;")
        lbl_flecha.setAlignment(Qt.AlignCenter)
        lbl_flecha.setFixedWidth(30)
        layout.addWidget(lbl_flecha)
        
        # Click para abrir: usa el tipo real del inmueble (el de la tarjeta)
        def abrir():
            try:
                tipo_busca = (tipo or "").strip().lower()
                if tipo_busca in ("", "retirados", "desconocido"):
                    tipo_busca = (tipo_filtro or "").strip().lower()
                if tipo_busca in ("", "todos"):
                    tipo_busca = "apartamento"

                # Misma URL real que usa la ficha (el tipo de la tarjeta manda)
                url = construir_url_bot(codigo, estado, tipo_busca) if construir_url_bot else None
                if not url:
                    if estado == "arriendo":
                        url = f"https://arrendamientosdelnorte.com/propiedades/arriendo/{tipo_busca}/barrio/municipio/{codigo}/"
                    else:
                        url = f"https://arrendamientosdelnorte.com/propiedades/venta/{tipo_busca}/barrio/municipio/venta{codigo}/"

                print("ABRIENDO:", url)
                webbrowser.open(url)
            except Exception:
                DetalleErrorDialog(self, "No se pudo abrir la ficha en el navegador.", traceback.format_exc()).exec_()
        
        card.mousePressEvent = lambda e: abrir()
        
        return card

    def mostrar_exito(self, m): QMessageBox.information(self, "¡Éxito!", m)

    def mostrar_error(self, m):
        DetalleErrorDialog(self, mensaje_amigable_error(m), m).exec_()

    def ejecutar_accion(self, boton, func_bot, msg_exito, on_success=None):
        orig_text = boton.text()
        boton.setEnabled(False)
        boton.setText("El bot está trabajando 🤖")

        def thread_func():
            try:
                resultado = func_bot()
                mensaje = msg_exito(resultado) if callable(msg_exito) else msg_exito
                self.worker.finished.emit(mensaje)
                if on_success:
                    self.worker.success_extra.emit(on_success)
            except Exception:
                self.worker.error.emit(traceback.format_exc())
            finally:
                boton.setText(orig_text)
                boton.setEnabled(True)

        threading.Thread(target=thread_func, daemon=True).start()

    # --- VISTAS ---
    def vista_ficha(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(70, 50, 70, 50)
        l.setSpacing(25)
        
        # Título con efecto
        titulo = QLabel("Diagnóstico de Códigos\nFaltantes en Vitrina")
        titulo.setStyleSheet("font-size: 28px; font-weight: 800; color: #FEEF00; line-height: 1.2;")
        titulo.setAlignment(Qt.AlignCenter)
        l.addWidget(titulo)
        
        # Subtítulo
        subtitulo = QLabel("Selecciona los criterios de búsqueda")
        subtitulo.setStyleSheet("color: #888; font-size: 13px; text-align: center;")
        subtitulo.setAlignment(Qt.AlignCenter)
        l.addWidget(subtitulo)
        
        l.addSpacing(10)
        
        # Filtros en grid
        filtros_layout = QHBoxLayout()
        filtros_layout.setSpacing(20)
        
        # Cede
        lbl_cede = QLabel("🏘️ Sedes")
        lbl_cede.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 16px;")
        self.cb_cede = QComboBox()
        self.cb_cede.addItems(["Bello", "Niquia", "Girardota", "Copa Cabana", "Medellin1", "Medellin2"])
        self.cb_cede.setMinimumHeight(45)

        # Tipo de Inmueble
        lbl_tipo = QLabel("🏘️ Tipo de Inmueble")
        lbl_tipo.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 16px;")
        self.cb_tipo = QComboBox()
        self.cb_tipo.addItems(["Apartamento", "Casa", "Apartaestudio", "Local", "Todos"])
        self.cb_tipo.setMinimumHeight(45)
        
        cede_col = QVBoxLayout()
        cede_col.addWidget(lbl_cede)
        cede_col.addWidget(self.cb_cede)
        filtros_layout.addLayout(cede_col)

        tipo_col = QVBoxLayout()
        tipo_col.addWidget(lbl_tipo)
        tipo_col.addWidget(self.cb_tipo)
        filtros_layout.addLayout(tipo_col)
        
        # Estado
        lbl_estado = QLabel("💰 Estado de inmueble")
        lbl_estado.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 16px;")
        self.cb_estado = QComboBox()
        self.cb_estado.addItems(["Arriendo", "Venta"])
        self.cb_estado.setMinimumHeight(45)
        
        estado_col = QVBoxLayout()
        estado_col.addWidget(lbl_estado)
        estado_col.addWidget(self.cb_estado)
        filtros_layout.addLayout(estado_col)
        
        l.addLayout(filtros_layout)
        
        # Botón de búsqueda
        btn = QPushButton("🔍 OBTENER LISTADO DE CÓDIGOS")
        btn.setObjectName("BtnPrincipal")
        btn.setMinimumHeight(55)
        
        # Contador/Estado
        self.lbl_contador = QLabel("🔍 Esperando búsqueda...")
        self.lbl_contador.setObjectName("Contador")

        # Filtro por tipo (visible solo cuando se selecciona "Todos")
        self.filtro_tipo = QComboBox()
        self.filtro_tipo.setMinimumHeight(40)
        self.filtro_tipo.setVisible(False)
        self.filtro_tipo.currentIndexChanged.connect(self._aplicar_filtro_tipo)

        # Área de resultados con scroll
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; } QScrollBar { background-color: #1A1A1A; width: 8px; } QScrollBar::handle { background-color: #FEEF00; border-radius: 4px; }")
        
        scroll_widget = QWidget()
        self.scroll_contenido = QVBoxLayout(scroll_widget)
        self.scroll_contenido.setSpacing(12)
        self.scroll_contenido.setContentsMargins(0, 0, 0, 0)
        
        scroll.setWidget(scroll_widget)
        
        def logica():
            tip_seleccionado = self.cb_estado.currentText().lower()  # "arriendo" o "venta"
            sede_seleccionada = self.cb_cede.currentText().lower()    # "bello", "niquia", etc.
            inmueble_ui = self.cb_tipo.currentText().lower()          # "apartamento", "casa", etc.

            # Normalizar el tipo de inmueble
            inmueble = self.normalizar_tipo(inmueble_ui)

            # Buscar códigos FALTANTES en la vitrina (en hoja pero NO en web)
            # Parámetros: (tipo_transaccion, tipo_inmueble_específico, sede, modo="faltantes")
            if sede_seleccionada == "copa cabana":
                sede_seleccionada = "copacabana"
            cods = ejecutar_bot_buscar_codigo(tip_seleccionado, inmueble, sede_seleccionada, modo="faltantes")
            self.worker.update_list.emit(cods, "nuevos")
        
        btn.clicked.connect(lambda: self.ejecutar_accion(btn, logica, "Diagnóstico de faltantes finalizado."))
        
        l.addWidget(btn)
        l.addWidget(self.lbl_contador)
        l.addWidget(self.filtro_tipo)
        l.addWidget(scroll)
        
        return w
    
    def vista_diagnostico_retirados(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(70, 50, 70, 50)
        l.setSpacing(25)

        # --- TÍTULO ---
        titulo = QLabel("Diagnóstico de Códigos\nRetirados en Vitrina")
        titulo.setStyleSheet("font-size: 28px; font-weight: 800; color: #FEEF00; line-height: 1.2;")
        titulo.setAlignment(Qt.AlignCenter)
        l.addWidget(titulo)

        subtitulo = QLabel("Detecta códigos que ya no existen en la web")
        subtitulo.setStyleSheet("color: #888; font-size: 13px; text-align: center;")
        subtitulo.setAlignment(Qt.AlignCenter)
        l.addWidget(subtitulo)

        l.addSpacing(10)

        # --- FILTROS ---
        filtros_layout = QHBoxLayout()
        filtros_layout.setSpacing(20)

        # Cede
        lbl_cede = QLabel("🏘️ Sedes")
        lbl_cede.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 16px;")

        self.cb_cede_ret = QComboBox()
        self.cb_cede_ret.addItems(["Bello", "Niquia", "Girardota", "Copa Cabana", "Medellin1", "Medellin2"])
        self.cb_cede_ret.setMinimumHeight(45)

        cede_col = QVBoxLayout()
        cede_col.addWidget(lbl_cede)
        cede_col.addWidget(self.cb_cede_ret)
        filtros_layout.addLayout(cede_col)

        # Tipo de Inmueble
        lbl_tipo = QLabel("🏘️ Tipo de Inmueble")
        lbl_tipo.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 16px;")

        self.cb_tipo_ret = QComboBox()
        self.cb_tipo_ret.addItems(["Apartamento", "Casa", "Apartaestudio", "Local", "Todos"])
        self.cb_tipo_ret.setMinimumHeight(45)

        tipo_col = QVBoxLayout()
        tipo_col.addWidget(lbl_tipo)
        tipo_col.addWidget(self.cb_tipo_ret)
        filtros_layout.addLayout(tipo_col)

        # Estado
        lbl_estado = QLabel("💰 Estado")
        lbl_estado.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 16px;")

        self.cb_estado_ret = QComboBox()
        self.cb_estado_ret.addItems(["Arriendo", "Venta"])
        self.cb_estado_ret.setMinimumHeight(45)

        estado_col = QVBoxLayout()
        estado_col.addWidget(lbl_estado)
        estado_col.addWidget(self.cb_estado_ret)
        filtros_layout.addLayout(estado_col)

        l.addLayout(filtros_layout)

        # --- BOTÓN ---
        btn = QPushButton("🧾 OBTENER CÓDIGOS RETIRADOS")
        btn.setObjectName("BtnPrincipal")
        btn.setMinimumHeight(55)

        # Contador/Estado
        self.lbl_contador_ret = QLabel("🔍 Esperando búsqueda...")
        self.lbl_contador_ret.setObjectName("Contador")

        # --- SCROLL DE RESULTADOS ---
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background-color: transparent; border: none; }
            QScrollBar { background-color: #1A1A1A; width: 8px; }
            QScrollBar::handle { background-color: #FEEF00; border-radius: 4px; }
        """)

        scroll_widget = QWidget()
        self.scroll_retirados = QVBoxLayout(scroll_widget)  # 🔥 CLAVE
        self.scroll_retirados.setSpacing(12)
        self.scroll_retirados.setContentsMargins(0, 0, 0, 0)

        scroll.setWidget(scroll_widget)

        # --- LÓGICA DEL BOTÓN ---
        def logica():
            tip_seleccionado = self.cb_estado_ret.currentText().lower()  # "arriendo" o "venta"
            sede_seleccionado = self.cb_cede_ret.currentText().lower()   # "bello", "niquia", etc.
            inmueble_ui = self.cb_tipo_ret.currentText().lower()         # "apartamento", "casa", etc.

            # Normalizar tipo de inmueble para parámetro
            inmueble = self.normalizar_tipo(inmueble_ui)

            # Buscar códigos FALTANTES en la BD pero no en web
            # Parámetros: (tipo_transaccion, tipo_inmueble_específico, sede, modo="faltantes")
            if sede_seleccionado == "copa cabana":
                sede_seleccionado = "copacabana"
            cods = ejecutar_bot_buscar_codigo(tip_seleccionado, inmueble, sede_seleccionado, modo="faltantes")

            # Cambiar el tipo a "Retirados" para esta vista
            cods_retirados = [(codigo, "Retirados") for codigo, _ in cods]

            print(f"✅ Cede: {sede_seleccionado} | Códigos retirados encontrados: {len(cods_retirados)}")

            self.worker.update_list.emit(cods_retirados, "retirados")

        btn.clicked.connect(lambda: self.ejecutar_accion(
            btn,
            logica,
            "Diagnóstico de retirados finalizado."
        ))

        # --- AGREGAR TODO ---
        l.addWidget(btn)
        l.addWidget(self.lbl_contador_ret)
        l.addWidget(scroll)

        return w

    def vista_codigo(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(70, 50, 70, 50)
        l.setSpacing(25)

        # Título
        titulo = QLabel("Generador de Fichas Vitrina")
        titulo.setStyleSheet("font-size: 32px; font-weight: 800; color: #FEEF00;")
        titulo.setAlignment(Qt.AlignCenter)
        l.addWidget(titulo)

        # Subtítulo
        subtitulo = QLabel("Completa todos los campos para generar la ficha")
        subtitulo.setStyleSheet("color: #888; font-size: 13px; text-align: center;")
        subtitulo.setAlignment(Qt.AlignCenter)
        l.addWidget(subtitulo)
        
        l.addSpacing(10)

        # --- SECCIÓN 1: DATOS BÁSICOS ---
        seccion1_titulo = QLabel("📋 Datos Básicos")
        seccion1_titulo.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 15px;")
        l.addWidget(seccion1_titulo)

        self.in_url_ficha = QLineEdit()
        self.in_url_ficha.setPlaceholderText("🔗 Pega la URL de la propiedad...")
        self.in_url_ficha.setMinimumHeight(45)

        l.addWidget(QLabel("URL:"))
        l.addWidget(self.in_url_ficha)

        # --- VISTA PREVIA DE LOS DATOS ---
        self.ficha_preview = None
        self._cache_fichas = {}
        self._clave_preview = None
        self._preview_signals = PreviewSignals()

        def consultar_preview(forzar=False):
            url = self.in_url_ficha.text().strip()
            if not url:
                self._clave_preview = None
                self.ficha_preview = None
                self.preview.mostrar_vacio()
                return
            codigo = extraer_codigo_desde_url(url)
            if not codigo.isdigit():
                self._clave_preview = None
                self.ficha_preview = None
                self.preview.mostrar_url_invalida()
                return
            clave = (codigo, detectar_estado_desde_url(url))
            if clave == self._clave_preview and not forzar:
                return
            self._clave_preview = clave
            self.ficha_preview = None

            if not forzar and clave in self._cache_fichas:
                self.ficha_preview = self._cache_fichas[clave]
                self.preview.mostrar_ficha(self.ficha_preview, url)
                return

            self.preview.mostrar_cargando(codigo)

            def tarea():
                try:
                    ficha = preparar_ficha(*clave)
                    self._preview_signals.listo.emit(clave[0], clave[1], ficha, "")
                except Exception as e:
                    print(f"⚠️ Vista previa {clave}: {e}")
                    self._preview_signals.listo.emit(clave[0], clave[1], None, str(e) or "error")

            threading.Thread(target=tarea, daemon=True).start()

        def preview_lista(codigo, estado, ficha, error):
            clave = (codigo, estado)
            if ficha is not None:
                self._cache_fichas[clave] = ficha
            # Ignorar respuestas de una URL que ya se cambió
            if clave != self._clave_preview:
                return
            if ficha is None:
                self.preview.mostrar_error(codigo)
            else:
                self.ficha_preview = ficha
                self.preview.mostrar_ficha(ficha, self.in_url_ficha.text().strip())

        self._preview_signals.listo.connect(preview_lista)

        self.preview = VistaPreviaFicha(lambda: consultar_preview(forzar=True))
        l.addWidget(self.preview)

        # Consultar medio segundo después de que se deje de escribir/pegar
        timer_preview = QTimer(w)
        timer_preview.setSingleShot(True)
        timer_preview.setInterval(500)
        timer_preview.timeout.connect(consultar_preview)
        self.in_url_ficha.textChanged.connect(lambda _: timer_preview.start())

        # --- SECCIÓN 2: CARPETA ---
        seccion2_titulo = QLabel("📁 Ubicación de Guardado")
        seccion2_titulo.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 15px;")
        l.addWidget(seccion2_titulo)

        btn_dir = QPushButton("📁 Seleccione la carpeta donde desea guardar")
        btn_dir.setObjectName("BtnSecundario")
        btn_dir.setMinimumHeight(45)

        self.lbl_r = QLabel("📂 Ninguna carpeta seleccionada")
        self.lbl_r.setObjectName("LabelRuta")

        def seleccionar_carpeta():
            ruta = QFileDialog.getExistingDirectory(self)
            if ruta:
                self.ruta_destino = ruta
                self.lbl_r.setText(f"📂 {ruta}")

        btn_dir.clicked.connect(seleccionar_carpeta)
        l.addWidget(btn_dir)
        l.addWidget(self.lbl_r)

        # --- SECCIÓN 3: IMÁGENES ---
        seccion3_titulo = QLabel("🖼️ Imágenes")
        seccion3_titulo.setStyleSheet("color: #FEEF00; font-weight: bold; font-size: 15px;")
        l.addWidget(seccion3_titulo)

        btn_img1 = QPushButton("🖼️ Seleccionar foto de portada")
        btn_img1.setObjectName("BtnSecundario")
        btn_img1.setMinimumHeight(45)

        self.ruta_img1 = ""
        self.lbl_img1 = QLabel("Sin imagen de portada")
        self.lbl_img1.setObjectName("LabelRuta")

        def seleccionar_img1():
            url = self.in_url_ficha.text().strip()
            estado = detectar_estado_desde_url(url)
            ruta_base = resolver_carpeta_fotos(estado)

            codigo = extraer_codigo_desde_url(url) if url else ""
            titulo = f"Seleccionar foto de portada - código {codigo}" if codigo.isdigit() else "Seleccionar foto de portada"
            dialogo = QFileDialog(self, titulo)
            dialogo.setFileMode(QFileDialog.ExistingFile)
            dialogo.setNameFilter("Imágenes (*.jpg *.jpeg *.png *.tif *.tiff);;Todos los archivos (*)")
            if ruta_base:
                dialogo.setDirectory(ruta_base)
            else:
                subcarpeta = "4.ventas (04. Ventas)" if estado == "venta" else "3.arrendamientos (03. Arrendamientos)"
                QMessageBox.warning(
                    self,
                    "RED ADN no disponible",
                    f"No se encontró la carpeta de fotos {subcarpeta} en RED ADN.\n\n"
                    "Verifica que la unidad de red RED ADN esté conectada. "
                    "El selector se abrirá en la última ubicación usada.",
                )

            # Escribir el código en el buscador de la ventana apenas se abra
            if codigo.isdigit():
                escribir_en_buscador_dialogo(titulo, codigo)

            if dialogo.exec_() and dialogo.selectedFiles():
                self.ruta_img1 = dialogo.selectedFiles()[0]
                self.lbl_img1.setText(f"🖼️ {self.ruta_img1}")

        btn_img1.clicked.connect(seleccionar_img1)
        l.addWidget(btn_img1)
        l.addWidget(self.lbl_img1)

        # --- BOTÓN PRINCIPAL ---
        btn_run = QPushButton("🚀 Generar ficha de vitrina")
        btn_run.setObjectName("BtnPrincipal")
        btn_run.setMinimumHeight(55)

        self._ultima_carpeta = ""
        self._ultima_ficha = ""
        self._ficha_abierta = False
        btn_carpeta = QPushButton("📂 Abrir carpeta de la última ficha generada")
        btn_carpeta.setObjectName("BtnSecundario")
        btn_carpeta.setMinimumHeight(45)
        btn_carpeta.setVisible(False)
        self.btn_ultima_carpeta = btn_carpeta

        def generar_ficha(url, codigo, estado, ruta_portada, ficha):
            # Crear subcarpeta "ARR 1234" / "VEN 1234" dentro de la carpeta elegida
            prefijo = "VEN" if estado == "venta" else "ARR"
            carpeta_ficha = os.path.join(self.ruta_destino, f"{prefijo} {codigo}")
            os.makedirs(carpeta_ficha, exist_ok=True)

            nombre_qr = f"{'venta' if estado == 'venta' else ''}{codigo}"
            ruta_qr = generar_qr_con_logo(url, carpeta_ficha, nombre_archivo=nombre_qr)

            ruta_ficha = start_bot_illustrator(codigo, estado, carpeta_ficha, ruta_portada, ruta_qr, ficha=ficha)
            self._ultima_carpeta = carpeta_ficha
            self._ultima_ficha = ruta_ficha or ""
            self._ficha_abierta = False
            # Abrir automáticamente la ficha para que el usuario pueda imprimirla
            if ruta_ficha and os.path.isfile(ruta_ficha):
                self._ficha_abierta = abrir_documento(ruta_ficha)
            return ruta_ficha or carpeta_ficha

        def mensaje_generacion(ruta):
            if not ruta:
                return "Ficha generada."
            if getattr(self, "_ficha_abierta", False):
                return f"Ficha generada y abierta automáticamente para imprimir:\n\n{ruta}"
            return (
                f"Ficha generada:\n\n{ruta}\n\n"
                "No se pudo abrir automáticamente; búscala en la carpeta de la ficha."
            )

        def limpiar_campos_ficha():
            self.in_url_ficha.clear()
            self.ruta_destino = ""
            self.lbl_r.setText("📂 Ninguna carpeta seleccionada")
            self.ruta_img1 = ""
            self.lbl_img1.setText("Sin imagen de portada")
            hay_carpeta = bool(self._ultima_carpeta and os.path.isdir(self._ultima_carpeta))
            self.btn_ultima_carpeta.setVisible(hay_carpeta)

        def abrir_ultima_carpeta():
            if self._ultima_carpeta and os.path.isdir(self._ultima_carpeta):
                try:
                    os.startfile(self._ultima_carpeta)
                except Exception:
                    DetalleErrorDialog(self, "No se pudo abrir la carpeta.", traceback.format_exc()).exec_()
            else:
                QMessageBox.warning(self, "Carpeta no disponible", "Genera una ficha primero o vuelve a seleccionar la carpeta.")

        btn_carpeta.clicked.connect(abrir_ultima_carpeta)

        def iniciar_generacion():
            url = self.in_url_ficha.text().strip()
            if not url:
                QMessageBox.warning(self, "Falta la URL", "Pega la URL de la propiedad antes de continuar.")
                return
            if not self.ruta_destino:
                QMessageBox.warning(self, "Falta la carpeta", "Selecciona la carpeta donde deseas guardar antes de continuar.")
                return
            if not self.ruta_img1:
                QMessageBox.warning(self, "Falta la portada", "Selecciona la foto de portada antes de continuar.")
                return
            codigo = extraer_codigo_desde_url(url)
            if not codigo.isdigit():
                QMessageBox.warning(self, "URL no válida", "No se encontró el código del inmueble en la URL. Revisa que sea la URL de la propiedad.")
                return
            estado = detectar_estado_desde_url(url)
            ruta_portada = self.ruta_img1
            # Reutilizar los datos de la vista previa (el generador PDF
            # vuelve a consultar si no corresponden al mismo código)
            ficha = self.ficha_preview

            self.ejecutar_accion(
                btn_run,
                lambda: generar_ficha(url, codigo, estado, ruta_portada, ficha),
                mensaje_generacion,
                on_success=limpiar_campos_ficha,
            )

        btn_run.clicked.connect(iniciar_generacion)

        l.addWidget(btn_run)
        l.addWidget(btn_carpeta)
        l.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; } QScrollBar:vertical { background-color: #1A1A1A; width: 8px; } QScrollBar::handle:vertical { background-color: #FEEF00; border-radius: 4px; }")
        scroll.setWidget(w)
        return scroll

    def vista_qr(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(70, 50, 70, 50)
        l.setSpacing(25)

        l.addWidget(QLabel("Generador de Códigos QR", styleSheet="font-size: 32px; font-weight: 800; color: #FEEF00;"))

        self.in_url = QLineEdit()
        self.in_url.setPlaceholderText("Pegue la URL aquí...")

        # 📁 CARPETA DESTINO QR
        btn_dir_qr = QPushButton("📁 Seleccionar carpeta para guardar QR")
        btn_dir_qr.setObjectName("BtnSecundario")

        self.ruta_qr = ""
        self.lbl_ruta_qr = QLabel("📂 Ninguna carpeta seleccionada")
        self.lbl_ruta_qr.setObjectName("LabelRuta")

        def seleccionar_carpeta_qr():
            ruta = QFileDialog.getExistingDirectory(self)
            if ruta:
                self.ruta_qr = ruta
                self.lbl_ruta_qr.setText(f"📂 {ruta}")

        btn_dir_qr.clicked.connect(seleccionar_carpeta_qr)

        # Imagen QR
        self.img_qr = QLabel()
        self.img_qr.setFixedSize(350, 350)
        self.img_qr.setStyleSheet("""
            QLabel {
                background-color: white;
                border: 3px solid #FEEF00;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        self.img_qr.setAlignment(Qt.AlignCenter)
        self.img_qr.setScaledContents(False)

        btn_qr = QPushButton("🚀 Generar QR")
        btn_qr.setObjectName("BtnPrincipal")

        def generar_qr_pro():
            if not self.in_url.text():
                raise Exception("Ingrese una URL.")

            if not self.ruta_qr:
                raise Exception("Seleccione una carpeta de destino.")

            url = self.in_url.text().strip()
            ruta_guardado = generar_qr_con_logo(url, self.ruta_qr)

            # 🖼️ MOSTRAR EN UI
            self.img_qr.setPixmap(
                QPixmap(ruta_guardado).scaled(330, 330, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )

            print(f"QR guardado en: {ruta_guardado}")

        def click_generar_qr():
            try:
                generar_qr_pro()
                QMessageBox.information(self, "Éxito", "Código QR generado correctamente.")
            except Exception:
                DetalleErrorDialog(self, "No se pudo generar el código QR.", traceback.format_exc()).exec_()

        btn_qr.clicked.connect(click_generar_qr)

        # 📦 LAYOUT
        l.addWidget(self.in_url)
        l.addWidget(btn_dir_qr)
        l.addWidget(self.lbl_ruta_qr)
        l.addWidget(btn_qr)
        l.addWidget(self.img_qr, alignment=Qt.AlignCenter)
        l.addStretch()

        return w

    def vista_inventario(self):
        """Vista del Inventario de Fichas Vitrina"""
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(70, 50, 70, 50)
        l.setSpacing(25)

        # Título
        titulo = QLabel("Inventario de Fichas Vitrina")
        titulo.setStyleSheet("font-size: 32px; font-weight: 800; color: #FEEF00;")
        titulo.setAlignment(Qt.AlignCenter)
        l.addWidget(titulo)

        # Subtítulo
        subtitulo = QLabel("Accede a la hoja de cálculo del inventario")
        subtitulo.setStyleSheet("color: #888; font-size: 13px; text-align: center;")
        subtitulo.setAlignment(Qt.AlignCenter)
        l.addWidget(subtitulo)

        l.addSpacing(20)

        # Descripción
        descripcion = QLabel(
            "📊 Esta es la hoja de cálculo maestra del inventario de todas las fichas de vitrina.\n\n"
            "✏️ Puedes editar, agregar y administrar todas las fichas desde aquí.\n\n"
            "🔗 Presiona el botón de abajo para abrir en Google Chrome."
        )
        descripcion.setStyleSheet("color: #ccc; font-size: 14px; text-align: center; line-height: 1.8;")
        descripcion.setAlignment(Qt.AlignCenter)
        l.addWidget(descripcion)

        l.addSpacing(30)

        # Botón principal
        btn_abrir = QPushButton("🌐 Abrir Inventarios de Fichas Vitrinas")
        btn_abrir.setObjectName("BtnPrincipal")
        btn_abrir.setMinimumHeight(55)
        btn_abrir.setMinimumWidth(300)

        def abrir_inventario():
            try:
                url_inventario = "https://docs.google.com/spreadsheets/d/1TUgroh2YY5xqAn0L6uhyGKqHIwWPledZlM4O-ITdgPM/edit?gid=1244912432#gid=1244912432"
                print(f"🌐 Abriendo inventario: {url_inventario}")
                # Abrir directamente en Chrome en Windows
                if sys.platform == "win32":
                    # Buscar Chrome en las rutas comunes de Windows
                    chrome_paths = [
                        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
                        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
                        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
                    ]
                    chrome_found = None
                    for path in chrome_paths:
                        if os.path.exists(path):
                            chrome_found = path
                            break
                    
                    if chrome_found:
                        subprocess.Popen([chrome_found, url_inventario])
                    else:
                        # Si Chrome no está instalado, usar webbrowser
                        webbrowser.open(url_inventario)
                else:
                    webbrowser.open(url_inventario)
            except Exception as e:
                print(f"Error al abrir inventario: {e}")
                # Fallback a webbrowser si subprocess falla
                try:
                    webbrowser.open(url_inventario)
                except Exception:
                    DetalleErrorDialog(self, "No se pudo abrir el inventario.", traceback.format_exc()).exec_()

        btn_abrir.clicked.connect(abrir_inventario)
        
        # Agregar botón centrado
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(btn_abrir)
        btn_layout.addStretch()
        l.addLayout(btn_layout)

        l.addSpacing(20)

        # Info adicional
        info = QLabel(
            "💡 Tip: Asegúrate de tener Google Chrome instalado en tu sistema.\n"
            "Si no se abre automáticamente, copia y pega el enlace en tu navegador."
        )
        info.setStyleSheet("color: #777; font-size: 12px; text-align: center; font-style: italic;")
        info.setAlignment(Qt.AlignCenter)
        l.addWidget(info)

        l.addStretch()

        return w

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(resource_path("logo-arr-del-norte-removebg-preview.ico")))
    ex = App(); ex.show()
    sys.exit(app.exec_())