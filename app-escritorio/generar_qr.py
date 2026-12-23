import qrcode
import os

def generar_qr(enlace, nombre_archivo):
    """
    Genera un QR con un enlace sin logo.
    
    enlace: URL o texto a codificar
    nombre_archivo: nombre del archivo final (sin extensión)
    """
    nombre = nombre_archivo + ".png"
    print("Creando QR...")

    try:
        qr = qrcode.QRCode(
            version=1,       # tamaño básico del QR
            box_size=5,     # tamaño de cada cuadro
            border=0         # margen del QR
        )
        qr.add_data(enlace)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        img.save(nombre)
        ruta = os.path.abspath(nombre)

        print("QR creado")
        print("Guardado en:", ruta)

    except Exception as e:
        print("Ocurrió un error:", e)
# ==========================
# Ejemplo de uso interactivo
# ==========================
print("== Generador de QR ==")
while True:
    enlace = input("\nPega un link (o escribe 'salir'): ")
    if enlace.lower() == "salir":
        print("Programa terminado")
        break
    if enlace == "":
        print("No escribir nada")
        continue

    nombre = input("Nombre del archivo: ")
    generar_qr(enlace, nombre)