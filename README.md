# 🎙️ VozForge — Estudio de texto a voz multi-motor

VozForge convierte texto en voz natural combinando **5 motores** en una sola interfaz:
servicios en la nube (gratis o con plan gratuito) y modelos **open source que corren en tu PC**.
Incluye clonación de voz, subtítulos `.srt`, historial, caché y una API REST documentada.

| Motor | Tipo | Costo | Lo mejor |
|---|---|---|---|
| **Microsoft Edge TTS** | Nube | **Gratis, sin API key** | +400 voces neuronales (incluye **es-PE**), tono/velocidad/volumen, subtítulos SRT |
| **Fish Audio** | Nube | Plan gratis (`s2.1-pro-free`) | Calidad de estudio, +200k voces de la comunidad, **emociones**, **clonación instantánea** |
| **ElevenLabs** | Nube | Plan gratis con cuota mensual | Voces premium multilingües |
| **Kokoro-82M** | Local | Gratis e ilimitado | Rápido incluso en CPU, Apache 2.0, sin internet |
| **Chatterbox** | Local | Gratis e ilimitado | **Clonación local** con 5–20 s de audio, 23 idiomas, MIT |

> **¿Por qué "mejor"?** No dependes de un solo servicio: si se acaba una cuota cambias de motor con un clic;
> los motores locales no tienen límites; la caché evita pagar dos veces por el mismo audio;
> y los subtítulos sincronizados salen listos para tus videos.

---

## ⚡ Inicio rápido (5 minutos)

> 📘 Guía detallada para el día a día en VS Code (backend + frontend, reinicios, problemas): [`COMO_EJECUTAR.md`](COMO_EJECUTAR.md)

### Requisitos
- **Python 3.11 o 3.12** → <https://www.python.org/downloads/> (en Windows marca **"Add python.exe to PATH"**).
  *3.13 funciona para el modo básico, pero los modelos locales necesitan 3.11/3.12.*
- VS Code (recomendado) y conexión a internet (para Edge/Fish/ElevenLabs).

### Windows
1. Descomprime el ZIP y abre la carpeta `vozforge` en VS Code (`Archivo → Abrir carpeta`).
2. Doble clic en **`scripts\setup.bat`** (o en la terminal de VS Code: `scripts\setup.bat`).
3. Doble clic en **`scripts\run.bat`**. Se abrirá <http://127.0.0.1:8000> en tu navegador.

### Linux / macOS
```bash
./scripts/setup.sh
./scripts/run.sh
```

### Manual (cualquier sistema)
```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate      Linux/macOS:  source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env        # en Linux/macOS: cp .env.example .env
python -m app
```

¡Listo! Con **Edge TTS ya puedes generar voces gratis sin configurar nada.**

### Desde VS Code
- **F5** → arranca el servidor con depurador (pon breakpoints en `app/`).
- **Ctrl+Shift+B** → tarea "VozForge: iniciar".
- Instala las extensiones recomendadas (VS Code te lo sugerirá) y abre **`api.http`** para probar la API con un clic.

---

## 🔑 Activar Fish Audio (recomendado)

Fish Audio ofrece su modelo **S2.1 Pro gratis por API** bajo el identificador `s2.1-pro-free`
(uso justo / *Fair Use*, por un periodo promocional; sin garantías de latencia y pueden usar las
solicitudes para mejorar su modelo). Verifica la fecha vigente en su blog antes de depender de ello.

1. Crea una cuenta gratis en <https://fish.audio>.
2. Genera una key en <https://fish.audio/app/api-keys>.
3. Abre `.env` y pega: `FISH_API_KEY=tu_key_aqui`  (deja `FISH_MODEL=s2.1-pro-free`).
4. Reinicia VozForge. Fish Audio aparecerá como **activo** y verás tus créditos debajo del botón.

**Trucos de Fish Audio**
- Busca voces de la comunidad escribiendo en "Buscar voz" (ej.: `narrador`, `anime`, `documental`).
- Usa **etiquetas de emoción** dentro del texto: `[susurrando] tengo un secreto… [riendo] ¡es broma!`
  (hay botones rápidos debajo del editor).
- **Clonación instantánea:** pestaña *Clonar voz* → graba/sube 10–30 s → elige Fish Audio → selecciona tu voz.

## 🔑 Activar ElevenLabs (opcional)
Key en <https://elevenlabs.io/app/settings/api-keys> → `ELEVENLABS_API_KEY=...` en `.env` → reinicia.

---

## 🖥️ Motores locales (sin internet, sin límites)

> Necesitan **Python 3.11/3.12** y bastante espacio. Instálalos dentro del mismo `.venv`.

### Kokoro-82M (ligero, ~350 MB, funciona bien en CPU)
1. Instala **espeak-ng** (lo usa para pronunciar español):
   - Windows: descarga el `.msi` de <https://github.com/espeak-ng/espeak-ng/releases> e instálalo.
   - Ubuntu/Debian: `sudo apt install espeak-ng` · macOS: `brew install espeak-ng`
2. `pip install -r requirements-kokoro.txt`
3. En `.env`: `KOKORO_ENABLED=true` → reinicia. La primera generación descarga el modelo de Hugging Face.

Voces en español: `ef_dora` (femenina), `em_alex` y `em_santa` (masculinas).

### Chatterbox Multilingual (clonación local, pesado)
1. **Con GPU NVIDIA** (muy recomendado), instala primero PyTorch con CUDA:
   `pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124`
2. `pip install -r requirements-chatterbox.txt`
3. En `.env`: `CHATTERBOX_ENABLED=true` y `LOCAL_DEVICE=cuda` (o `cpu`, será lento) → reinicia.

La primera vez descarga ~3 GB. Cada audio lleva una marca de agua inaudible (Perth) para uso responsable.

> Si Kokoro y Chatterbox entran en conflicto de versiones, crea un segundo entorno virtual para uno de ellos.

---

## 🧭 Cómo usar la interfaz

| Pestaña | Qué haces |
|---|---|
| **Generar** | Escribe el texto, elige motor y voz, ajusta velocidad/tono/volumen/expresividad, formato y subtítulos. **Ctrl+Enter** genera. Clic en la onda para saltar en el audio. |
| **Clonar voz** | Lee el texto sugerido y graba (o sube un archivo). La transcripción se completa sola. Requiere confirmar consentimiento. |
| **Historial** | Escucha, descarga (audio y SRT), reusa el texto o elimina generaciones anteriores. |
| **Motores** | Estado de cada motor, qué soporta y por qué está inactivo. |

---

## 🔌 API REST

Documentación interactiva (Swagger) en **<http://127.0.0.1:8000/docs>**.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/health` | Estado y motores activos |
| GET | `/api/providers` | Motores, capacidades y disponibilidad |
| GET | `/api/providers/{id}/voices?q=&language=` | Buscar voces |
| GET | `/api/providers/{id}/account` | Créditos/cuota (Fish, ElevenLabs) |
| POST | `/api/tts` | **Generar audio** |
| GET | `/api/generations` | Historial paginado |
| GET | `/api/generations/{id}/audio[?download=true]` | Audio |
| GET | `/api/generations/{id}/subtitles` | Subtítulos `.srt` |
| DELETE | `/api/generations/{id}` | Borrar |
| GET/POST/DELETE | `/api/voices` | Voces clonadas (multipart: `name`, `transcript`, `consent`, `audio`) |

Ejemplo (PowerShell):
```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/tts -ContentType "application/json" `
  -Body '{"text":"Hola desde Puno","provider":"edge","voice_id":"es-PE-CamilaNeural","subtitles":true}'
```
Ejemplo (curl):
```bash
curl -X POST http://127.0.0.1:8000/api/tts -H "Content-Type: application/json" \
  -d '{"text":"Hola desde Puno","provider":"edge","voice_id":"es-PE-AlexNeural"}'
```

---

## 🏗️ Arquitectura (resumen)

```
web/ (HTML+CSS+JS)  ──HTTP──▶  api/ (FastAPI: rutas, validación, errores)
                                  │
                                  ▼
                           services/ (casos de uso: TTSService, VoiceService, texto, audio)
                             │                         │
                             ▼                         ▼
                 providers/ (Strategy)          storage/ (SQLite + archivos)
     Edge · Fish · ElevenLabs · Kokoro · Chatterbox
```

- **Arquitectura en capas / hexagonal:** el dominio (`domain/models.py`) no depende de FastAPI ni de SQL.
- **Patrón Strategy + Adapter:** cada motor implementa `TTSProvider`. Agregar uno nuevo = 1 archivo + 1 línea en `registry.py`.
- **Inyección de dependencias** con *application factory* (`create_app`) → los tests usan proveedores falsos.
- **Configuración 12-factor** con `pydantic-settings` (`.env`), secretos con `SecretStr` (nunca llegan al navegador).
- **Seguridad:** rate limiting por IP, validación de audio por *magic bytes*, nombres de archivo generados por el servidor
  (sin *path traversal*), CSP estricta, `nosniff`, `X-Frame-Options`, DOM sin `innerHTML` (anti-XSS), límites de tamaño.
- **Caché por hash** (texto + voz + opciones): repetir una generación es instantáneo y no gasta créditos.
- **Calidad:** 37 tests (`pytest`), lint/format con `ruff`, CI en GitHub Actions, Docker con usuario no-root y healthcheck.

Detalle completo en [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md). Catálogo de herramientas investigadas en
[`docs/RECURSOS.md`](docs/RECURSOS.md).

### Estructura
```
vozforge/
├── app/
│   ├── main.py              # application factory, middlewares, errores
│   ├── core/                # config, errores, logging, seguridad
│   ├── domain/models.py     # entidades puras
│   ├── providers/           # edge, fish, elevenlabs, kokoro_local, chatterbox_local, registry
│   ├── services/            # tts_service, voice_service, text, audio
│   ├── storage/             # SQLite (migraciones), repositorios, archivos
│   └── api/                 # rutas, esquemas Pydantic, dependencias
├── web/                     # frontend (index.html, css/, js/)
├── tests/                   # pytest
├── docs/                    # arquitectura y recursos
├── scripts/                 # setup/run para Windows y Linux/macOS
├── data/                    # (se crea solo) audios, voces y base de datos
├── .env.example  Dockerfile  docker-compose.yml  api.http
└── requirements*.txt
```

---

## 🧪 Calidad
```bash
python -m pytest -v          # tests
python -m ruff check app tests
python -m ruff format app tests
```

## 🐳 Docker (opcional)
```bash
cp .env.example .env   # pon tus keys
docker compose up --build
```
Abre <http://localhost:8000>. Los datos persisten en el volumen `vozforge-data`.

---

## 🩺 Solución de problemas

| Problema | Solución |
|---|---|
| `python` no se reconoce | Reinstala Python marcando *Add to PATH*, o usa `py` en lugar de `python`. |
| PowerShell bloquea `activate` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, o usa los `.bat`. |
| Edge TTS: "No server date in headers" / error de red | Revisa tu internet, firewall o proxy. Actualiza: `pip install -U edge-tts`. |
| Fish: *API key inválida* (401) | Copia la key completa sin espacios en `.env` y reinicia. |
| Fish: *sin créditos* (402) | Usa `FISH_MODEL=s2.1-pro-free` o recarga créditos. |
| Puerto 8000 ocupado | Cambia `PORT=8001` en `.env`. |
| Kokoro no pronuncia bien el español | Falta `espeak-ng` en el sistema. |
| Chatterbox muy lento | Es normal en CPU; usa GPU (`LOCAL_DEVICE=cuda`). |
| El micrófono no graba | Permite el micrófono en el navegador; usa `http://127.0.0.1` o `localhost` (no la IP de red). |

---

## ⚖️ Uso responsable
- Clona **solo tu voz** o la de alguien que te dio **permiso explícito**. Suplantar a otra persona para engañar
  o estafar es ilegal en muchos países (incluido Perú) y viola los términos de todos los proveedores.
- Revisa los términos comerciales de cada motor antes de monetizar audios (p. ej. el plan gratis de Fish tiene
  restricciones para productos grandes; las voces de la comunidad pueden tener sus propias licencias).
- Edge TTS es un servicio no oficial de Microsoft: ideal para proyectos personales; para producción comercial
  considera Azure Speech (tiene capa gratuita) o los motores locales.

## 📜 Licencia
MIT — ver [`LICENSE`](LICENSE). Cada motor/modelo conserva su propia licencia (ver `docs/RECURSOS.md`).
