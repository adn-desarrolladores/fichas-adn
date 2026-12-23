# Arrendamientos del Norte — Generador de fichas de vitrina (sin Illustrator)

Esta versión de la aplicación genera las fichas de vitrina como **PDF** usando
PyMuPDF, sin necesitar Adobe Illustrator ni `pywin32`.

## Cómo funciona

1. La interfaz (`tk.py`) pide la URL de la propiedad y la foto de portada. Al
   pulsar **«Seleccionar foto de portada»**, el diálogo se abre en RED ADN
   (`05. FOTOS Y VIDEOS\03. Arrendamientos` para arriendo o
   `05. FOTOS Y VIDEOS\04. Ventas` para venta, según el estado detectado en la
   URL) y escribe el código en el buscador. La unidad de red se localiza por su
   nombre (`RED ADN`) y no por una letra fija.
2. `preparar_ficha()` en `bot.py` consulta la API pública
   (`https://arrendamientosdelnorte.com/wp-json/anorte/v1/inmueble`) y arma los
   textos de la ficha (tipo, municipio, precio, barrio, piso, tipo de vivienda,
   datos generales y área).
3. `tk.py` genera el código QR con el logo en la subcarpeta `ARR {codigo}` o
   `VEN {codigo}`.
4. `motor_pdf.generar_ficha_pdf()` abre la plantilla `.ai` como PDF, localiza los
   marcadores `{{...}}` en la propia plantilla, los borra e inserta los datos
   reales, reemplaza la portada y el QR, y guarda `Ficha-{codigo}.pdf`.
5. La foto de portada se copia junto al PDF generado.
6. Al terminar, `tk.py` abre automáticamente el PDF generado con el visor
   predeterminado de Windows (`os.startfile`) para que se pueda imprimir; el
   mensaje de éxito indica si se abrió o, si falló, dónde encontrarlo.

Plantillas usadas: `PLANTILLA_LOCAL.ai` (arriendos de tipo local),
`PLANTILLA_VENTA.ai` (venta) y `PLANTILLA_ARRIENDO.ai` (resto de arriendos).

## Fuentes

El motor busca fuentes en este orden y usa el primer par disponible que cubra
todos los caracteres del texto:

1. Myriad Pro Condensed / Bold Condensed (`MYRIADPRO-COND.OTF` y
   `MYRIADPRO-BOLDCOND.OTF`) en la carpeta de la app, en `fuentes/`, en
   `%LOCALAPPDATA%\Microsoft\Windows\Fonts` o en `C:\Windows\Fonts`.
2. Arial Narrow (`arialn.ttf` / `arialnb.ttf`).
3. Arial (`arial.ttf` / `arialbd.ttf`).
4. Helvetica base del PDF (siempre disponible, se incrusta con PyMuPDF).

## Requisitos e instalación

```powershell
py -m venv venv
venv\Scripts\python.exe -m pip install -r requeriments.txt
venv\Scripts\python.exe tk.py
```

- Para el diagnóstico contra Google Sheets (`main.py` / `extraer_codigos.py`),
  coloca `service_account_keys.json` en esta carpeta. No se distribuye aquí.
- Playwright es opcional: solo se usa como respaldo si la API fallara. Si se
  desea el navegador empaquetado, crear `ms-playwright/` con Chromium; si no,
  `main.py` intenta usar Chrome o Edge del sistema.

## Salida

- `Ficha-{codigo}.pdf` dentro de la carpeta `ARR {codigo}` / `VEN {codigo}`.
- Si el archivo está abierto/bloqueado se guarda como `Ficha-{codigo} (2).pdf`,
  `(3)`, etc.
- El PDF incrusta las fuentes y las imágenes (portada y QR) y conserva el texto
  estático de la plantilla.
- Al generarse, el PDF se abre automáticamente en el visor predeterminado de
  Windows para imprimirlo. Si el equipo no tiene visor asociado o falla la
  apertura, la ficha queda igualmente guardada y el mensaje de éxito lo indica.

## Empaquetado (PyInstaller)

```powershell
venv\Scripts\python.exe -m PyInstaller --noconfirm --clean tk.spec
```

El `.spec` solo incluye recursos que existan en el momento de compilar
(`ms-playwright/`, `ICONOS/`, `service_account_keys.json`, imágenes, logos,
plantillas `.ai` y una carpeta opcional `fuentes/`). `build.py` asume que el
entorno virtual está en `venv/`.

## Pruebas

Las pruebas del laboratorio están en `../pruebas/` (no forman parte de la app):

- `probar_motor_pdf.py` — genera PDFs reales y sintéticos, verifica texto
  estático, marcadores, fuentes e imágenes.
- `probar_redaccion.py` — verifica que los marcadores se borran sin dañar
  etiquetas estáticas en las tres plantillas.
- `smoke_tk_sin_illustrator.py` - arranque de la interfaz en modo offscreen.
- `probar_mejoras_pdf.py` - resolución de RED ADN/carpetas por estado, diálogo
  de portada y apertura automática del PDF generado (30/30).
