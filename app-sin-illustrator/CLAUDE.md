# CLAUDE.md

Guía para trabajar en `app-sin-illustrator` (Arrendamientos del Norte).

Aplicación Windows en Python que genera **fichas de vitrina en PDF** a partir de
Google Sheets → consulta de la API pública → llenado de plantillas `.ai` con
**PyMuPDF**. **No requiere Adobe Illustrator, COM ni `pywin32`.**

Ver también `AGENTS.md` y `README.md` en esta misma carpeta, y
`../README.md` para el panorama completo del laboratorio.

## Comandos

```powershell
# Crear entorno e instalar dependencias (nota: el archivo se llama requeriments.txt)
python -m venv venv
venv\Scripts\python.exe -m pip install -r requeriments.txt

# Ejecutar la app
venv\Scripts\python.exe tk.py

# Compilar con PyInstaller (build.py asume venv/Scripts/python.exe)
python build.py
```

## Puntos de entrada

- `tk.py` - interfaz PyQt5. Llama a `bot.start_bot_pdf` (alias de
  `bot.start_bot_illustrator`) y a `main.ejecutar_bot_buscar_codigo`.
  - «Seleccionar foto de portada» resuelve RED ADN en tiempo de ejecución
    (unidad mapeada hacia `\\192.168.0.201\RED ADN`, con respaldo de la UNC) y
    abre `05. FOTOS Y VIDEOS\03. Arrendamientos` (arriendo) o
    `05. FOTOS Y VIDEOS\04. Ventas` (venta); también acepta `3.arrendamientos` /
    `4.ventas` en la raíz. El código se teclea en el buscador del diálogo con
    `ctypes` (sin `pywin32`).
  - Al terminar `start_bot_pdf`, abre el PDF con `os.startfile` (visor
    predeterminado) para imprimir; si falla, lo indica en el mensaje de éxito.
- `bot.py` — consulta la API pública (`preparar_ficha`, `obtener_datos_inmueble`),
  arma la URL real (`construir_url`) y delega el PDF en `motor_pdf`.
- `motor_pdf.py` — motor PDF: abre las plantillas `.ai` como PDF, localiza y
  borra los marcadores `{{...}}` de forma dinámica, inserta los textos con
  fuentes alternativas (Myriad Pro Cond → Arial Narrow → Arial → Helvetica base)
  y reemplaza portada/QR.
- `main.py` — diagnóstico de códigos: API primero, Playwright como respaldo.
- `extraer_codigos.py` — lectura de Google Sheets por sede/tipo/estado.
- `generar_qr.py` — script CLI de QR.

## Plantillas

- `PLANTILLA_ARRIENDO.ai` — arriendos en general.
- `PLANTILLA_LOCAL.ai` — arriendos de tipo local.
- `PLANTILLA_VENTA.ai` — ventas.

Las plantillas siguen siendo compatibles con el flujo original de Illustrator.
La salida de esta copia es `Ficha-{codigo}.pdf` (si está bloqueada:
`Ficha-{codigo} (2).pdf`, etc.).

## Pruebas

No hay pruebas dentro de la app; las del laboratorio están en `../pruebas/`:
`probar_motor_pdf.py`, `probar_motor_pdf_extra.py`, `probar_redaccion.py`,
`probar_mejoras_pdf.py` y `smoke_tk_sin_illustrator.py`.
