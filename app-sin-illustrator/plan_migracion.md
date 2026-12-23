# Plan de migración a web (FastAPI + Vercel + Agente local)

## 1. Objetivo

Migrar el sistema actual (`tk.py`, PyQt5, un solo PC) a una versión web usable por
varios trabajadores desde el navegador, **manteniendo el comportamiento actual**:
cada ficha se sigue generando abriendo Adobe Illustrator de verdad y guardando el
`.ai` con la plantilla correspondiente.

Restricción de fondo (no negociable, es una limitación de seguridad de los
navegadores y de las redes, no de este código): un backend en la nube (Render)
**no puede controlar directamente la PC de un trabajador**. Para que Illustrator
se siga abriendo en la PC de cada trabajador, esa PC necesita un **agente local**
que se conecte hacia afuera al backend y ejecute los trabajos que le llegan.

Decisión tomada con el usuario (11/2026): sí se instalará un agente local ligero
en cada PC de trabajador que tenga Illustrator. No hay problema de autorización
porque son PCs de la propia empresa.

## 2. Arquitectura general

```mermaid
flowchart LR
    subgraph Vercel["Frontend (Vercel)"]
        UI[Web app]
    end

    subgraph Render["Backend (Render / FastAPI)"]
        API[API REST]
        WS[WebSocket hub]
        Q[Cola de trabajos]
        DB[(DB: usuarios, agentes, trabajos)]
    end

    subgraph PC1["PC Trabajador 1 (Windows + Illustrator)"]
        AG1[Agente local]
        ILL1[Illustrator COM]
    end

    subgraph PC2["PC Trabajador 2 (Windows + Illustrator)"]
        AG2[Agente local]
        ILL2[Illustrator COM]
    end

    UI -- HTTPS --> API
    API --> DB
    API --> Q
    Q --> WS
    AG1 <-- WebSocket saliente --> WS
    AG2 <-- WebSocket saliente --> WS
    AG1 --> ILL1
    AG2 --> ILL2
    AG1 -- sube resultado --> API
    AG2 -- sube resultado --> API
```

Puntos clave:

- La conexión siempre la abre el **agente hacia el backend**, nunca al revés
  (así se evita el problema de NAT/firewall en la PC del trabajador).
- El backend no sabe "abrir Illustrator"; solo sabe encolar un trabajo y
  asignarlo al agente correcto.
- El frontend nunca habla directo con los agentes, todo pasa por el backend.

## 3. Qué pasa con cada archivo actual

| Archivo actual | Destino | Notas |
|---|---|---|
| `tk.py` (GUI PyQt5) | Se reemplaza por el **frontend web** + endpoints FastAPI | La lógica de negocio de `App`/`BotWorker` se reparte entre backend (orquestación) y agente (ejecución) |
| `bot.py` (`obtener_datos_inmueble`, `start_bot_illustrator`, `construir_url`) | Se mueve **tal cual** al agente local | Es la parte que necesita Illustrator y Playwright/requests locales, no puede vivir en Render |
| `main.py` (`ejecutar_bot_buscar_codigo`, `buscar_en_paginas`) | Se mueve al **backend** (Render) | Scraping con Playwright no depende de Illustrator, puede correr en un contenedor Linux normal |
| `extraer_codigos.py` (Google Sheets) | Se mueve al **backend** | Gspread no depende del SO, funciona igual en Render |
| `generar_qr.py` / `generar_qr_con_logo` | Puede ir en **backend o frontend** | Es generación de imagen pura, sin dependencias de Windows |
| `service_account_keys.json` | Vive como **variable de entorno/secret en Render**, no en el repo | Ya está gitignored hoy, en Render se sube como Environment Variable/Secret File |
| `PLANTILLA_*.ai` | Viven en **cada PC con el agente** (no en Render) | Illustrator los necesita localmente para abrirlos por COM |
| `ms-playwright/` (Chromium bundle) | Vive en el **backend** (Render) | El scraping de `main.py` se ejecuta ahí, no en la PC del trabajador |

## 4. Backend (FastAPI en Render)

Responsabilidades:

1. **Auth de usuarios** (login del trabajador en la web).
2. **Auth de agentes** (cada PC/agente tiene su propio token, distinto del login de usuario).
3. **API REST** para lo que hoy hace `main.py`/`extraer_codigos.py`:
   - `GET /codigos?sede=&tipo=&estado=` → lista de códigos desde Sheets.
   - `POST /buscar-codigos` → dispara `ejecutar_bot_buscar_codigo` en el backend.
4. **Cola de trabajos de Illustrator**:
   - `POST /fichas` → crea un trabajo `{codigo, estado, sede, tipo}` y lo encola.
   - `GET /fichas/{id}` → estado del trabajo (`pendiente`, `en_proceso`, `listo`, `error`).
5. **WebSocket hub** (`/ws/agente`) que:
   - Acepta la conexión entrante de cada agente (con su token).
   - Mantiene un registro de qué agentes están conectados y libres/ocupados.
   - Empuja el siguiente trabajo pendiente al agente disponible.
   - Recibe progreso/errores del agente y actualiza el estado del trabajo.
6. **Almacenamiento del resultado**: el agente sube el `.ai`/PDF generado
   (`POST /fichas/{id}/resultado`, multipart) a un storage (S3, Render Disk, o
   similar) y el backend guarda el link para que el usuario lo descargue desde la web.

## 5. Frontend (Vercel)

- Reemplaza la ventana de `App(QWidget)` de `tk.py`.
- Pantallas equivalentes a lo que ya existe hoy:
  - Selección de sede/tipo/estado y botón "Buscar códigos nuevos" (hoy: pestaña de `main.py`).
  - Selección de código y botón "Generar ficha" (hoy: pestaña de `bot.py`).
  - Generador de QR (hoy: función embebida en `tk.py`).
- Mientras el trabajo está `en_proceso`, la web hace polling a
  `GET /fichas/{id}` (o escucha un WebSocket propio del backend hacia el
  navegador) para mostrar "Generando en la PC de [usuario]..." y el resultado
  final con el link de descarga.
- Habla siempre con el backend en Render vía HTTPS normal, nunca con el agente directamente.

## 6. Agente local (Windows, una PC por trabajador)

Es la evolución de `bot.py` + partes de `tk.py` (el `BotWorker` que ya corre en
un hilo aparte hoy). Responsabilidades:

1. Al iniciar, se conecta por WebSocket a `wss://.../ws/agente` usando un token
   fijo asignado a esa PC/trabajador (generado una vez desde el backend/admin).
2. Se queda escuchando en reposo (consumo mínimo, sin polling agresivo).
3. Cuando recibe un mensaje `{"tipo": "generar_ficha", "codigo": ..., "estado": ..., "sede": ...}`:
   - Llama a `obtener_datos_inmueble` y `start_bot_illustrator` **tal cual existen hoy en `bot.py`**.
   - Reporta progreso (`{"tipo": "progreso", "mensaje": "..."}`) igual que hoy
     lo hace `BotWorker` con señales de Qt, pero mandado por el WebSocket.
   - Al terminar, sube el archivo generado al backend y manda
     `{"tipo": "listo", "job_id": ..., "archivo_url": ...}`.
   - Si falla, manda `{"tipo": "error", "job_id": ..., "detalle": "..."}`
     (reusa `mensaje_amigable_error` de `tk.py`).
4. Reconexión automática si se cae el WebSocket (Wi-Fi, reinicio de Render, etc.), con backoff.
5. Se empaqueta igual que hoy (`build.py` + `tk.spec`, PyInstaller), como un
   `.exe` que:
   - Corre en la bandeja del sistema (system tray icon), o
   - Se instala como tarea de inicio de Windows / servicio.
6. Recursos: en reposo, solo mantiene una conexión WebSocket abierta
   (≈20-50 MB RAM, CPU ~0%). El consumo real de recursos (Illustrator abierto)
   ocurre solo durante la generación de una ficha, igual que hoy.

### Nota sobre threading/COM

`win32com` requiere ejecutarse en un hilo con apartamento COM de un solo hilo
(STA). El agente debe ejecutar las llamadas a Illustrator en un hilo dedicado
(similar al `QThread` que usa `BotWorker` hoy), nunca directamente sobre el
loop async del WebSocket.

## 7. Protocolo agente ↔ backend (borrador)

Mensajes del backend al agente:

```json
{"tipo": "generar_ficha", "job_id": "abc123", "codigo": "1234", "estado": "arriendo", "tipo_inmueble": "apartamento"}
```

Mensajes del agente al backend:

```json
{"tipo": "progreso", "job_id": "abc123", "mensaje": "Abriendo Illustrator..."}
{"tipo": "listo", "job_id": "abc123"}
{"tipo": "error", "job_id": "abc123", "detalle": "No se encontró el código en la web"}
```

Subida del archivo resultante: `POST /fichas/{job_id}/resultado` (multipart/form-data),
autenticado con el mismo token del agente.

## 8. Multi-usuario / multi-PC

- Cada agente se identifica con un token único por PC (no por persona), generado
  desde un panel de administración simple en el backend.
- Un trabajo se puede:
  - Asignar a un agente específico (si el trabajador pide su propia ficha desde su propia sesión), o
  - Repartir al primer agente libre (si no importa en qué PC se genera).
- El backend lleva registro de qué agentes están `conectado`/`desconectado` y
  `libre`/`ocupado`, para no mandar dos trabajos al mismo agente a la vez.

## 9. Fases de migración sugeridas

1. **Fase 0 — Backend base**: mover `extraer_codigos.py` y `main.py` a FastAPI
   en Render, exponer los mismos datos que hoy consume `tk.py`, sin tocar Illustrator.
2. **Fase 1 — Agente mínimo**: extraer `bot.py` a un agente standalone que se
   conecta por WebSocket a un backend de prueba, ejecutando un solo trabajo manual.
3. **Fase 2 — Cola y multi-agente**: agregar cola de trabajos, asignación a
   agentes, reconexión, subida de resultados.
4. **Fase 3 — Frontend web**: construir en Vercel las pantallas que hoy son
   pestañas de `tk.py`, conectadas al backend de Render.
5. **Fase 4 — Piloto**: correr el agente en 1-2 PCs reales de la oficina en
   paralelo con `tk.py` (sin desinstalarlo todavía), comparar resultados.
6. **Fase 5 — Corte**: una vez validado, reemplazar `tk.py` por el agente +
   web en todas las PCs.

## 10. Riesgos y consideraciones

- Si la PC del trabajador está apagada o el agente cerrado, no se pueden
  generar fichas en esa PC (igual que hoy necesitas la PC prendida).
- Illustrator sigue siendo obligatorio en cada PC con agente — esto no cambia.
- Hay que decidir dónde vive `service_account_keys.json` en producción (secret
  de Render), no debe ir en el agente ni en el frontend.
- Los templates `PLANTILLA_*.ai` deben mantenerse sincronizados en cada PC con
  agente (o descargarse automáticamente desde el backend al iniciar el agente).
- Autenticación de agentes debe ser robusta: un token filtrado permitiría
  mandarle trabajos falsos a la PC de un trabajador.
