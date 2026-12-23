# AGENTS.md — app-sin-illustrator (Arrendamientos del Norte)

Windows-only Python app for Arrendamientos del Norte. Generates real-estate
showcase fact sheets (fichas de vitrina) as **PDF** from Google Sheets → API/web
lookup → PyMuPDF fill of the shipped `.ai` templates. **Adobe Illustrator is NOT
required.**

This folder is the "sin Illustrator" variant inside `FICHA_VITRINA_LAB/`. The
untouched original project lives outside the lab and must not be modified.

## Entrypoints

- `tk.py` — PyQt5 GUI app (main user entrypoint). Launches `QApplication` directly.
  The cover-photo dialog resolves RED ADN at runtime (mapped drive pointing to
  `\\192.168.0.201\RED ADN`, UNC fallback) and starts in
  `05. FOTOS Y VIDEOS\03. Arrendamientos` (arriendo) or `04. Ventas` (venta);
  `3.arrendamientos` / `4.ventas` at the share root are also accepted. It types
  the property code into the native dialog search box via `ctypes` (no pywin32).
  After generating, it auto-opens the PDF with `os.startfile` so the user can
  print it; a failure is reported in the success message without losing the PDF.
- `main.py` — Diagnostics bot to find new/missing/removed property codes. Uses the
  public API first (`/wp-json/anorte/v1/buscador`) and Playwright only as fallback.
  Called by `tk.py` via `ejecutar_bot_buscar_codigo`.
- `bot.py` — Queries the public API (`obtener_datos_inmueble`, `preparar_ficha`),
  builds the real public URL (`construir_url`) and calls `motor_pdf` through
  `start_bot_illustrator` / alias `start_bot_pdf`.
- `motor_pdf.py` — PDF engine. Opens `.ai` templates as PDF with PyMuPDF,
  discovers `{{placeholders}}` dynamically from the template geometry, redacts
  only the placeholder glyphs, inserts real text with resolved fonts and replaces
  the square QR image / cover image via `page.replace_image`.
- `extraer_codigos.py` — Reads Google Sheets (gspread) by sede/tipo/estado.
- `generar_qr.py` — Standalone CLI script for QR generation.

## Critical dependencies

- **PyMuPDF (`pymupdf`)** — PDF engine. No COM, no pywin32, no Illustrator.
- **PyQt5** — desktop GUI, QR drawing and preview.
- **Google Sheets API** — service account (`service_account_keys.json`) for the
  diagnostics/inventory features. Do not bundle real secrets in version control.
- **Playwright (optional fallback)** — `main.py` imports it lazily; if bundled
  Chromium (`ms-playwright/`) is absent it uses system Chrome/Edge.

## Templates and PDF engine

3 templates shipped as `.ai` files (PDF-1.6 compatible, tracked in repo):
- `PLANTILLA_ARRIENDO.ai` — default for arriendo
- `PLANTILLA_LOCAL.ai` — when the property type contains "local" (arriendo)
- `PLANTILLA_VENTA.ai` — for venta

The engine reads font size, color, baseline, alignment anchors and the info-box
rectangle from the template itself (`get_text("rawdict")`, `get_drawings`), so
editing the templates changes the layout automatically. Output is saved as
`Ficha-{codigo}.pdf` inside the chosen output folder (if locked: `(2)`, `(3)`…).
A copy of the cover photo is placed next to the PDF.

Font resolution order: Myriad Pro Condensed/BoldCond files (app folder, optional
`fuentes/`, `%LOCALAPPDATA%\Microsoft\Windows\Fonts`, Windows Fonts) → Arial
Narrow → Arial → base-14 Helvetica embedded via PyMuPDF.

## PyInstaller build

```powershell
pyinstaller tk.spec
```

Spec bundles optional existing resources only (`ms-playwright/`, `ICONOS/`,
`service_account_keys.json`, default images, logos, all `.ai` templates and an
optional `fuentes/` folder). One-folder mode (`dist/tk/`). `build.py` expects
`venv/Scripts/python.exe` (not the lab's `.venv`).

## Style & conventions

- Spanish: all UI strings and user-facing messages.
- No tests in repo, no linting, no type hints, no formatter config. External lab
  test scripts live in `../pruebas/`.
- `.ai` templates must stay compatible with the original Illustrator workflow.

## Common pitfalls

- The API `link` fields (`/arriendo/arriendoXXXX`) return 404; real URLs are built
  as `https://arrendamientosdelnorte.com/propiedades/{arriendo|venta}/{tipo}/barrio/municipio/{codigo|venta+codigo}/`.
- Venta detail queries need `codigo=venta<numero>`; plain numeric codes only work
  for arriendo and for the listing search filter.
- `page.apply_redactions()` wipes page font resources; register fonts afterwards
  with `page.insert_font(fontname=alias, fontbuffer=...)` and give redaction
  rectangles tight to placeholder glyphs so neighbouring static labels survive.
- `page.insert_font(fontfile=...)` fails with these OTF paths; use `fontbuffer`.
