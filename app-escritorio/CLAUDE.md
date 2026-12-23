# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Windows-only Python app for Arrendamientos del Norte. Automates real-estate fact-sheet generation from Google Sheets → web scraping → Adobe Illustrator `.ai` output.

## Commands

```powershell
# Setup (venv must live at venv/, deps from requeriments.txt — note the misspelling)
python -m venv venv
venv\Scripts\pip install -r requeriments.txt

# Run the app
venv\Scripts\python tk.py

# Build the Windows executable (wraps pyinstaller tk.spec, uses venv/Scripts/python.exe)
python build.py
```

No tests, no linter, no formatter configured in this repo.

## Entrypoints

- `tk.py` — PyQt5 GUI app (main user entrypoint). Launches `QApplication` directly.
- `main.py` — Bot to find new/missing/removed codes. Called by `tk.py` via `ejecutar_bot_buscar_codigo`.
- `bot.py` — Scrapes individual property pages + generates Illustrator `.ai` files via COM. Called by `tk.py` via `start_bot_illustrator`.
- `extraer_codigos.py` — Reads Google Sheets (gspread) by sede/tipo/estado. Caches the spreadsheet client globally for 55 min.
- `generar_qr.py` — Standalone CLI script (separate from tk.py's built-in QR generator).

## Critical dependencies

- **Adobe Illustrator must be installed** — `bot.py` uses `win32com.client.Dispatch("Illustrator.Application")` to open `.ai` templates, replace text frames and linked images, then `SaveAs`.
- **Google Sheets API** — uses service account (`service_account_keys.json`, gitignored). Sheet must be shared with `sheet-reader-129@sheet-reader-495313.iam.gserviceaccount.com`. No OAuth flow needed.
- **Playwright with bundled Chromium** — Chromium is shipped manually at `ms-playwright/` (gitignored). The app auto-discovers `chrome.exe` inside a `chromium-*` subfolder. Do NOT use `playwright install`.
- **Windows-only**: pywin32, PyQt5, Illustrator COM, Chrome launch paths.

## Data source

Google Sheet: `1TUgroh2YY5xqAn0L6uhyGKqHIwWPledZlM4O-ITdgPM`
6 sheet tabs indexed 0–5: Bello, Niquia, Copacabana, Girardota, Medellin1, Medellin2.
Cell ranges per sede/tipo/estado are hardcoded in `extraer_codigos.py:SEDE_RANGES`. The `"todos"` estado maps to a union range covering multiple columns.

## Web scraping targets

- Listing search: `arrendamientosdelnorte.com/buscar/` — parses `.vc_grid-item-mini` cards.
- Individual property: `arrendamientosdelnorte.com/propiedades/...` — detects type from `h1` and `#tipo_lugar .title_text`, extracts fields from `#detalles span.uavc-list-desc`.
- Resource blocking: all image/font requests are aborted for speed (non-navigation requests).

## Illustrator template system

3 templates shipped as `.ai` files (not gitignored — tracked in repo):
- `PLANTILLA_ARRIENDO.ai` — default for arriendo
- `PLANTILLA_LOCAL.ai` — used when tipo contains "local"
- `PLANTILLA_VENTA.ai` — for venta

Text replacement uses `{{placeholder}}` patterns in text frames. Image replacement: `3.jpg` → portada, `captura.png` → QR code. Pauses (`time.sleep`) between COM operations are required for reliability.

## PyInstaller build

Spec (`tk.spec`) bundles: `ms-playwright/`, `ICONOS/`, `service_account_keys.json`, `3.jpg`, `captura.png`, all `.ai` templates, logo images. One-folder mode (`dist/tk/`) — copy the entire folder to target PCs. The `.exe` uses `sys._MEIPASS` for resource paths; helper `resource_path()` in each of `tk.py`, `bot.py`, `main.py` handles this.

**Important**: target PCs need Adobe Illustrator installed for the fact-sheet generation feature. No Python or other dependencies needed.

## Style & conventions

- Spanish: all UI strings, variable names in context of domain, commit messages.
- No tests, no linting, no type hints, no formatter config.
- Commit history is unstructured.
- venv path: `venv/` (gitignored). Dependencies in `requeriments.txt`.

## Common pitfalls

- `extraer_codigos.py` uses service account auth — no user login needed. Key file at `service_account_keys.json`.
- Google Sheets caching (`_CACHED_CLIENT`) — call `limpiar_cache()` if you need fresh data.
- Sede `"copa cabana"` is normalized to `"copacabana"` at the UI layer (`tk.py:737`, `tk.py:851`).
- Property code URL construction differs between arriendo (numeric code) and venta (prefixed `venta<code>`).
- `bot.py:construir_url` has hardcoded assumptions about URL patterns (apartamento/laureles for arriendo, terreno/maraya/pereira for venta).
