# FICHA_VITRINA_LAB — Laboratorio de fichas de vitrina

Todo el trabajo de este laboratorio vive dentro de `FICHA_VITRINA_LAB/`. La
carpeta original `automatizacion-fichas-adn-main/automatizacion-fichas-adn-main/`
**no fue modificada** (se comprobó que conserva sus fechas del 2026-12-07 y que
plantillas, iconos e imágenes son idénticos por SHA-256 a los de las copias).

## Estructura

| Carpeta | Contenido |
| --- | --- |
| `app-escritorio/` | Copia mejorada de la app original. **Sigue usando Adobe Illustrator** vía COM (`win32com`) para generar la ficha `.ai` con `bot.start_bot_illustrator`. |
| `app-sin-illustrator/` | Copia con **motor PDF propio (`motor_pdf.py`)** basado en PyMuPDF. No requiere Illustrator, ni `pywin32`, ni COM. Genera `Ficha-{codigo}.pdf`. |
| `docs/` | Copia de referencia de `AGENTS-original.md` y `plan_migracion.md` del proyecto original. |
| `pruebas/` | Scripts de prueba funcional y de humo (no forman parte de la app). |
| `scratch/` | Evidencia de pruebas: logs, PDFs generados, renders PNG y scripts de apoyo. Es desechable. |
| `.venv/` | Python 3.12.10 con todas las dependencias (PyQt5, PyMuPDF 2.3, PyInstaller 6.22.3, gspread, playwright, etc.). |
| `App *.lnk`, `Abrir App *.bat` | Accesos directos y lanzadores de doble clic para ambas versiones. |
| `scripts/crear_accesos_directos.ps1` + `Recrear accesos directos.bat` | Regeneran los accesos directos del laboratorio y del Escritorio. |
| `distribucion/` | **Entregables finales**: 2 instaladores `.exe`, 2 ZIP portables, `LEEME.txt` y `SHA256SUMS.txt`. |
| `instaladores/` | Scripts `.iss` de Inno Setup 6 para generar los instaladores. |
| `empaquetado/` | Textos `LEEME-*.txt` y `ANTES-*.txt` que se incluyen en los entregables. |
| `dist/` | Compilaciones PyInstaller (carpetas `FichasADN-*` con su `.exe` y `_internal`). Salida intermedia. |
| `scripts/empaquetar_todo.ps1`, `scripts/empaquetar_portables.py` | Reconstruyen todo el empaquetado (PyInstaller + Inno Setup + ZIP + checksums). |

La guía propia de la variante PDF está en `app-sin-illustrator/README.md` y
`app-sin-illustrator/AGENTS.md`.

## Inicio rápido (doble clic)

No hace falta abrir una terminal ni activar el entorno:

- **En el Escritorio** ya hay dos accesos directos con el icono de la app:
  - `Fichas ADN - Con Illustrator` → abre `app-escritorio` (requiere Illustrator instalado).
  - `Fichas ADN - Sin Illustrator (PDF)` → abre `app-sin-illustrator` (genera PDF, no requiere Illustrator).
- **En `FICHA_VITRINA_LAB\`** están los mismos accesos directos:
  - `App con Illustrator.lnk`
  - `App sin Illustrator (PDF).lnk`
- **Lanzadores `.bat` de respaldo** (hacen lo mismo y muestran el error en pantalla si algo falla):
  - `Abrir App con Illustrator.bat`
  - `Abrir App sin Illustrator (PDF).bat`

Los accesos directos usan `pythonw.exe` del `.venv` (sin ventana de consola) y
fijan la carpeta de trabajo en la app correspondiente. Si mueves el laboratorio
de carpeta, vuelve a crearlos con doble clic en `Recrear accesos directos.bat`
(también los recrea en el Escritorio). Si una app no abre con el acceso directo,
ejecuta el `.bat` equivalente para ver el mensaje de error.

## Distribución: instaladores y ZIP portables

Los entregables finales están en `FICHA_VITRINA_LAB\distribucion\` (versión 1.4):

| Archivo | Tamaño | Uso |
| --- | --- | --- |
| `Instalador-FichasADN-ConIllustrator-v1.4.exe` | 73,8 MB | Instala la versión con Illustrator. |
| `Instalador-FichasADN-SinIllustrator-PDF-v1.4.exe` | 128,5 MB | Instala la versión PDF sin Illustrator. |
| `FichasADN-ConIllustrator-v1.4-Portable.zip` | 107,0 MB | Versión con Illustrator sin instalar. |
| `FichasADN-SinIllustrator-PDF-v1.4-Portable.zip` | 172,8 MB | Versión PDF sin Illustrator ni instalar. |
| `LEEME.txt` | — | Resumen para quien recibe los archivos. |
| `SHA256SUMS.txt` | — | Hash SHA-256 de los 4 entregables. |

**Instaladores**

- Se ejecutan con doble clic. Instalan **por usuario** (`PrivilegesRequired=lowest`),
  sin pedir permisos de administrador, en
  `%LOCALAPPDATA%\Programs\FichasADN\FichasADN-ConIllustrator` o
  `...\FichasADN-SinIllustrator` (se puede cambiar la carpeta).
- Crean accesos directos en `Inicio > Fichas ADN` y, si se marca la casilla,
  también en el Escritorio. Incluyen `LEEME.txt` en la carpeta de instalación.
- Se desinstalan desde **Configuración > Aplicaciones** (entrada
  `Fichas ADN - Con Illustrator` o `Fichas ADN - Sin Illustrator (PDF)`).
- Requisitos: Windows 10/11 de 64 bits. La versión con Illustrator requiere
  Adobe Illustrator instalado; la versión PDF no.

**ZIP portables**

- Descomprimir el ZIP completo en una carpeta (disco local o USB) y ejecutar
  `FichasADN-ConIllustrator.exe` o `FichasADN-SinIllustrator.exe` desde la
  carpeta descomprimida. No ejecutar el `.exe` directamente dentro del ZIP.
- Cada ZIP contiene su carpeta `FichasADN-*` con el `.exe`, `_internal/` y
  `LEEME.txt`. No requieren instalación ni registro.

**Clave de Google Sheets (opcional)**

La generación de fichas funciona sin ninguna clave. Solo el diagnóstico de
códigos contra Google Sheets necesita `service_account_keys.json`. Ese archivo
**no se incluye** en los instaladores ni en los ZIP; en el equipo destino se
copia junto al `.exe` (en la carpeta de instalación o en la carpeta portable).
El código busca primero la clave junto al `.exe` y luego dentro de `_internal`.

**Notas**

- Los instaladores y ejecutables no están firmados con un certificado de código,
  por lo que Windows SmartScreen puede mostrar una advertencia la primera vez
  (Más información > Ejecutar de todas formas).
- Verificación automatizada: `pruebas/probar_empaquetado.py` (43/43) comprueba
  checksums, integridad de los ZIP, ausencia de claves, extracción y arranque
  portable, instalación silenciosa, arranque del `.exe` instalado y
  desinstalación limpia.
- Reconstruir todo (PyInstaller + Inno Setup + ZIP + checksums):

  ```powershell
  cd FICHA_VITRINA_LAB
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\empaquetar_todo.ps1
  ```

  Requiere Inno Setup 6 (`ISCC.exe`); en este equipo quedó instalado por usuario
  con `winget install --id JRSoftware.InnoSetup -e --source winget --scope user`.

## 1. Mejoras comunes a ambas copias

### Datos del inmueble (`bot.py`)
- `obtener_datos_inmueble()` consulta directamente la API pública
  `https://arrendamientosdelnorte.com/wp-json/anorte/v1/inmueble` en lugar de
  renderizar la página: `codigo=10894` para arriendo y `codigo=venta3926` para venta.
- `construir_url(codigo, estado, tipo_inmueble)` arma la URL pública real
  (`/propiedades/arriendo/{tipo}/barrio/municipio/{codigo}/` y su equivalente de
  venta). Se usa en lugar del campo `link` de la API, que devuelve 404.
- `preparar_ficha()` sigue armando los mismos textos de la ficha y ahora devuelve
  también `tipo_inmueble`, `es_local`, `url`, `reemplazos` y `faltantes`.
- En `app-escritorio`, `start_bot_illustrator()` devuelve la ruta del archivo
  generado y copia la foto de portada a la carpeta de salida.

### Búsqueda de códigos (`main.py`)
- Diagnóstico (`nuevos`, `verificar`, `faltantes`) **primero por API**
  (`/buscador`, paginado, con verificación de completitud) y Playwright solo como
  respaldo.
- Si no existe la carpeta `ms-playwright/`, usa Chrome o Edge instalados en el
  sistema en vez de fallar.

### Interfaz (`tk.py`)
- Limpieza de `?query` y `#fragmento` al extraer el código desde la URL.
- Detección de venta también por `/venta/`, `…/venta` o `concepto=venta`.
- Al abrir una tarjeta del inventario se usa el tipo real de esa tarjeta.
- Se eliminó código muerto (`abrir_codigo_web`).
- Mensaje de éxito con la ruta generada y botón
  **«📂 Abrir carpeta de la última ficha generada»** en la vista de generación.
- Versión visible: `Version 1.4 - 2026` en `app-escritorio` y
  `Version 1.4 PDF - 2026` en `app-sin-illustrator`.
- En `app-sin-illustrator`, los mensajes de error y la llamada usan el generador
  PDF (`bot.start_bot_pdf`, alias de `bot.start_bot_illustrator`).
- En `app-sin-illustrator`, **«Seleccionar foto de portada»** resuelve RED ADN
  en tiempo de ejecución: busca la unidad de red mapeada cuyo destino contiene
  `RED ADN` (en este equipo `Z:` → `\\192.168.0.201\RED ADN`; si no hay unidad
  mapeada usa directamente esa ruta UNC). Abre el diálogo en
  `05. FOTOS Y VIDEOS\03. Arrendamientos` si la URL es de arriendo o en
  `05. FOTOS Y VIDEOS\04. Ventas` si es de venta (también acepta
  `3.arrendamientos` / `4.ventas`, y `03. Arrendamientos` / `04. Ventas`, en la
  raíz de RED ADN). El código se escribe en el buscador del diálogo nativo con la
  API de Windows vía `ctypes` (sin `pywin32`). Si RED ADN no está disponible,
  avisa y abre el selector en la última ubicación usada.
- En `app-sin-illustrator`, al generar la ficha, el PDF recién creado se **abre
  automáticamente** con el visor predeterminado de Windows (`os.startfile`) para
  buscar la opción de imprimir. El diálogo de éxito indica que se abrió o, si no
  se pudo, que se busque en la carpeta de la ficha. El botón «Abrir carpeta de la
  última ficha generada» sigue disponible.

### Empaquetado (`tk.spec`)
- Solo incluye recursos opcionales que existan al compilar (`ms-playwright/`,
  `ICONOS/`, `service_account_keys.json`, imágenes, logos, plantillas `.ai`).
- `app-escritorio/tk.spec` mantiene `win32com` y `pythoncom` en `hiddenimports`.
- `app-sin-illustrator/tk.spec` quita `win32com`/`pythoncom`, agrega `pymupdf` y
  permite incluir opcionalmente una carpeta `fuentes/`.

## 2. Motor PDF sin Illustrator (`app-sin-illustrator/motor_pdf.py`)

- Abre las plantillas `.ai` como PDF con PyMuPDF (son PDF 1.6 compatibles).
- **No hay coordenadas fijas**: descubre los marcadores `{{...}}` y deduce de la
  propia plantilla tamaño, color, negrita/condensada, línea base y anclas
  (cabecera, precio entre «Precio:» y «pesos», cinta del código, «Barrio:»,
  recuadro de información, «Área:», etc.).
- Borra únicamente los glifos de los marcadores con redacción ajustada, sin dañar
  las etiquetas estáticas vecinas, y conserva imágenes y trazos.
- Inserta los textos reales con ajuste automático de tamaño; los datos generales
  se parten en varias líneas centradas dentro del recuadro si no caben.
- Reemplaza en la plantilla la imagen cuadrada por el QR y la rectangular por la
  portada.
- Elige plantilla: `PLANTILLA_VENTA.ai` (venta), `PLANTILLA_LOCAL.ai` (arriendo
  de tipo local) y `PLANTILLA_ARRIENDO.ai` (resto).
- Fuentes en orden: Myriad Pro Condensed/BoldCond → Arial Narrow → Arial →
  Helvetica base del PDF (incrustada con PyMuPDF). Si Myriad no está instalada en
  el equipo, funciona igual con las alternativas.
- Guarda `Ficha-{codigo}.pdf` con fuentes e imágenes incrustadas. Si el archivo
  está bloqueado/abierto, guarda `Ficha-{codigo} (2).pdf`, `(3)`, etc. sin tocar
  el original.
- La foto de portada se copia junto al PDF.

## 3. Cómo ejecutar

Desde la carpeta de la app correspondiente (la interfaz usa rutas relativas al
directorio actual):

```powershell
cd FICHA_VITRINA_LAB\app-sin-illustrator
..\.venv\Scripts\python.exe tk.py
```

```powershell
cd FICHA_VITRINA_LAB\app-escritorio
..\.venv\Scripts\python.exe tk.py
```

- Para una instalación nueva: `pip install -r requeriments.txt`.
- Para el diagnóstico con Google Sheets, colocar `service_account_keys.json` en
  la carpeta de la app (no se incluyó en el laboratorio; en las pruebas se
  reemplaza la ruta por la del backend).
- En `app-sin-illustrator`, el motor PDF no necesita Illustrator. En
  `app-escritorio`, sí se requiere Adobe Illustrator instalado.

### Compilar con PyInstaller

```powershell
cd FICHA_VITRINA_LAB\app-sin-illustrator
..\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean tk.spec
```

`build.py` asume el entorno en `venv/Scripts/python.exe`; en el laboratorio el
entorno está en `.venv/`, por eso se invoca PyInstaller directamente. El
resultado queda en `dist\FichasADN-SinIllustrator\` (y de forma equivalente en
`dist\FichasADN-ConIllustrator\` para `app-escritorio`). Para regenerar además
los instaladores, los ZIP y los checksums, usa `scripts\empaquetar_todo.ps1`
(ver la sección de distribución y la sección 6).

## 4. Pruebas ejecutadas

| Prueba | Resultado | Qué cubre |
| --- | --- | --- |
| `pruebas/probar_escritorio.py` | OK (exit 0) | `construir_url`, `preparar_ficha` (10894 y 3926), Chrome del sistema, Google Sheets, API y diagnóstico completo. Log en `scratch/probar_escritorio.log`. |
| `pruebas/smoke_tk_escritorio.py` | SMOKE OK | Extracción de código/estado desde URLs y arranque offscreen de la ventana de `app-escritorio`. |
| `pruebas/smoke_tk_sin_illustrator.py` | SMOKE PDF OK | URLs, alias `start_bot_pdf`, mensajes de error PDF y arranque offscreen con etiqueta `Version 1.4 PDF`. |
| `pruebas/probar_mejoras_pdf.py` | 30/30 | Resolución de RED ADN y de las carpetas de fotos por estado (reales y simuladas), diálogo de portada (arriendo/venta y aviso sin RED ADN) y apertura automática del PDF generado (`os.startfile` simulado, éxito y fallo). Log en `scratch/probar_mejoras_pdf.log`. |
| `pruebas/probar_redaccion.py` | OK en las 3 plantillas | Tras borrar marcadores no falta ningún texto estático ni sobran `{{` / `}}`. |
| `pruebas/probar_motor_pdf.py` | 14/14 | 7 casos reales (local 10894, terreno venta 3926, apartamento arriendo/venta, casa arriendo/venta, apartaestudio), 3 casos sintéticos con textos largos y 4 de respaldo de fuentes (Arial Narrow y Helvetica base). |
| `pruebas/probar_motor_pdf_extra.py` | 18/18 | Alias y selección de plantillas, imágenes ausentes, bloqueo real con `(2)` y `(3)` conservando el original, y flujo `start_bot_pdf` sin ficha previa. |
| `pruebas/probar_empaquetado.py` | 43/43 | Checksums, contenido e integridad de ambos ZIP, ausencia de claves, extracción y arranque portable, instalación silenciosa, arranque del exe instalado y desinstalación limpia. Log en `scratch/prueba_empaquetado.log`. |
| `py_compile` | OK | Todos los `.py` y `tk.spec` de `app-sin-illustrator`. |

Ejemplos de salida renderizada (3x) para inspección visual:

- `scratch/salida_pdf/real_local_arriendo_10894/render.png` (plantilla LOCAL)
- `scratch/salida_pdf/real_terreno_venta_3926/render.png` (plantilla VENTA)
- `scratch/salida_pdf/real_apto_arr_arriendo_9112/render.png` (ARRIENDO, 4 líneas de datos)
- `scratch/salida_pdf/sint_arriendo_largo/render.png` (precio millonario y textos largos)
- `scratch/salida_pdf/sint_fuente_base14/render.png` (respaldo Helvetica base)

## 5. Limitaciones y pendientes

- **Respaldo Playwright no probado de extremo a extremo**: falta la carpeta
  `ms-playwright/` con Chromium en la copia. La API es la ruta principal y está
  probada; la resolución de Chrome/Edge del sistema sí se verificó.
- **Flujo COM de `app-escritorio`**: la capa de datos, la interfaz y los `.spec`
  están probados; la generación final en Illustrator no se reejecutó aquí porque
  requiere Illustrator instalado. El flujo y los nombres de funciones originales
  se conservaron.
- **Clave de Google Sheets**: no se copia dentro del laboratorio; debe colocarse
  `service_account_keys.json` en la carpeta de la app en el equipo destino.
- **Fuentes**: si el equipo destino no tiene Myriad Pro Condensed, se usará Arial
  Narrow, Arial o Helvetica, con pequeñas diferencias de anchura. Se pueden
  copiar los `.otf` a una carpeta `fuentes/` para incluirlas en el paquete.
- `app-sin-illustrator` genera **PDF** (`Ficha-{codigo}.pdf`), no un `.ai`
  editable en Illustrator.
- **Entregables sin firma de código**: Windows puede mostrar advertencia de
  SmartScreen; para evitarlo haría falta un certificado de firma autenticado.
- **Prueba COM de `app-escritorio` dentro del `.exe`**: el ejecutable empaquetado
  arranca y la capa de datos/UI está probada, pero la generación final con
  Illustrator no se ejecutó aquí porque este equipo no tiene Illustrator. La
  versión PDF sí está probada de extremo a extremo con el motor real.

## 6. Empaquetado y distribución

- **PyInstaller** (modo carpeta `onedir`) con `tk.spec` de cada app. El `.exe`
  conserva el icono de la app y los recursos quedan en `_internal/`
  (plantillas `.ai`, `ICONOS/`, fuentes, `pymupdf` en la versión PDF, `pywin32`
  en la versión con Illustrator). Nombres: `FichasADN-ConIllustrator.exe` y
  `FichasADN-SinIllustrator.exe`.
- **Inno Setup 6.7.3** (instalado por usuario) con
  `instaladores\FichasADN-ConIllustrator.iss` y `FichasADN-SinIllustrator.iss`.
  Generan instaladores por usuario, en español, con desinstalador y accesos
  directos en Inicio/Escritorio.
- **ZIP portables** con `scripts\empaquetar_portables.py` (compresión DEFLATE
  nivel 6; no copia a temporal para evitar rutas largas de Windows). Se niega a
  empaquetar si encuentra un `service_account_keys.json`.
- **`scripts\empaquetar_todo.ps1`** orquesta todo y escribe `SHA256SUMS.txt`.
- El `.exe` y los instaladores llevan versión `1.4.0.0` / `1.4` y el nombre de
  Arrendamientos del Norte. No se generó un `.exe` de un solo archivo (`onefile`)
  porque las plantillas, iconos y Playwright necesitan la carpeta `_internal`.
