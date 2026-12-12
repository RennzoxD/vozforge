# Arquitectura de VozForge

## 1. Vista general

```
┌─────────────────────────────── Navegador ───────────────────────────────┐
│ web/index.html + css/ + js/ (módulos ES, sin frameworks)                 │
│  app.js (UI) ── api.js (fetch) ── audio.js (onda, grabadora, WAV)        │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ JSON / multipart  (mismo origen)
┌───────────────────────────────▼─────────────────────────────────────────┐
│ API  (app/api)        FastAPI · Pydantic · middlewares · manejo errores  │
├──────────────────────────────────────────────────────────────────────────┤
│ Servicios (app/services)   TTSService · VoiceService · text · audio      │
├───────────────────────────────┬──────────────────────────────────────────┤
│ Proveedores (app/providers)    │ Persistencia (app/storage)               │
│ TTSProvider (interfaz)         │ SQLite (WAL, migraciones)                │
│  ├─ EdgeTTSProvider            │ GenerationRepository                     │
│  ├─ FishAudioProvider          │ ClonedVoiceRepository                    │
│  ├─ ElevenLabsProvider         │ FileStorage (data/audio, data/voices)    │
│  ├─ KokoroProvider (local)     │                                          │
│  └─ ChatterboxProvider (local) │                                          │
├───────────────────────────────┴──────────────────────────────────────────┤
│ Dominio (app/domain/models.py) — dataclasses puras, sin dependencias     │
│ Núcleo  (app/core) — config 12-factor, errores, logging, seguridad       │
└──────────────────────────────────────────────────────────────────────────┘
```

Regla de dependencias: **las capas de arriba conocen a las de abajo, nunca al revés.**
El dominio no importa FastAPI, httpx ni sqlite3. Esto permite probar cada capa por separado.

## 2. Flujo de `POST /api/tts`

1. **API** valida el JSON con `SynthesizeRequest` (rangos de velocidad, tono, formato…).
2. Dependencia `enforce_rate_limit` aplica la ventana deslizante por IP.
3. Se construye un `SynthesizeCommand` (objeto de dominio) y se llama a `TTSService.synthesize`.
4. `TTSService`:
   - obtiene el proveedor del `ProviderRegistry` y comprueba que esté disponible;
   - normaliza el texto (`services/text.py`) y aplica el límite efectivo `min(MAX_TEXT_CHARS, proveedor)`;
   - adapta opciones a las capacidades (p. ej. formato no soportado → el primero soportado, con nota);
   - si hay voz clonada, carga la muestra (`VoiceService.get_reference`);
   - calcula la **clave de caché** SHA-256 y, si existe el audio, lo devuelve sin llamar al proveedor;
   - llama a `provider.synthesize(job)`, guarda archivo(s) y registra la `Generation`.
5. La API responde con URLs (`/api/generations/{id}/audio`) en vez de bytes → respuestas ligeras,
   el navegador hace *streaming*/*range requests* del archivo.

## 3. Decisiones de diseño (ADR resumidos)

| # | Decisión | Por qué | Alternativa descartada |
|---|---|---|---|
| 1 | FastAPI + Python | Ecosistema de IA/TTS está en Python; async nativo; OpenAPI gratis | Node/Express: los modelos locales serían un proceso aparte |
| 2 | Patrón Strategy para motores | Cambiar/añadir motores sin tocar el resto | `if provider == ...` repartidos por el código |
| 3 | Frontend vanilla servido por el backend | Cero build, un solo comando para correr, CSP estricta | React/Vite: más tooling para un estudiante que recién empieza |
| 4 | SQLite + archivos en disco | Cero configuración, portable, suficiente para un usuario | PostgreSQL + S3 (ver §6 para escalar) |
| 5 | Migraciones con `PRAGMA user_version` | Sin dependencias extra | Alembic (excesivo aquí) |
| 6 | Modelos locales con importación y carga diferidas | La app base pesa ~30 MB; torch solo si lo activas | Dependencias obligatorias de varios GB |
| 7 | Candado de inferencia en motores locales | Los modelos no son thread-safe y la RAM/VRAM es limitada | Paralelismo sin control → OOM |
| 8 | Caché por hash de contenido | Ahorra créditos y tiempo | Sin caché |
| 9 | Errores de dominio → JSON uniforme | El frontend muestra mensajes claros en español | Excepciones crudas / 500 genéricos |
| 10 | Grabación convertida a WAV en el navegador | Todos los motores aceptan WAV; evita depender de ffmpeg | Subir WebM/Opus tal cual |

## 4. Cómo agregar un motor nuevo

```python
# app/providers/mi_motor.py
from app.domain.models import AudioFormat, ProviderCapabilities, SynthesisJob, SynthesisResult, Voice, VoiceQuery
from app.providers.base import TTSProvider, filter_voices


class MiMotorProvider(TTSProvider):
    id = "mimotor"
    name = "Mi Motor"
    description = "Descripción corta"
    homepage = "https://..."
    default_voice = "voz-1"

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(formats=(AudioFormat.WAV,), max_chars=2000)

    async def list_voices(self, query: VoiceQuery) -> list[Voice]:
        return filter_voices([Voice(id="voz-1", name="Voz 1", provider=self.id, language="es")], query)

    async def synthesize(self, job: SynthesisJob) -> SynthesisResult:
        audio_bytes = ...  # llama a tu modelo/API
        return SynthesisResult(audio=audio_bytes, format=AudioFormat.WAV)
```

Luego regístralo en `build_default_registry()` (`app/providers/registry.py`) y escribe un test con
`httpx.MockTransport` (ver `tests/test_providers.py`). El frontend lo mostrará automáticamente
(lee capacidades de `/api/providers`).

## 5. Modelo de datos

```
generations(id PK, created_at, provider, voice_id, voice_name, text, format,
            audio_file, subtitles_file, size_bytes, cache_key [idx], cloned_voice_id)
cloned_voices(id PK, name, transcript, audio_file, created_at, size_bytes)
```

## 6. Seguridad

- **Secretos:** solo en `.env` (`SecretStr`); nunca se envían al navegador ni se registran en logs.
- **Entrada:** Pydantic valida tipos y rangos; textos normalizados; límite de caracteres por motor.
- **Archivos:** tamaño máximo, tipo detectado por *magic bytes*, nombres = UUID generados por el servidor,
  regex de nombre seguro antes de tocar el disco (sin *path traversal*).
- **Abuso:** rate limiting por IP en endpoints costosos.
- **Navegador:** CSP `default-src 'self'`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: no-referrer`;
  el DOM se construye con `textContent`/`createElement` (nada de `innerHTML` con datos → sin XSS).
- **Ética:** consentimiento obligatorio para clonar; Chatterbox añade marca de agua.
- **Red:** por defecto escucha solo en `127.0.0.1`. Si lo expones (`HOST=0.0.0.0`), ponlo detrás de un proxy
  con HTTPS y autenticación.

## 7. Cómo escalar (si lo conviertes en SaaS)

| Hoy | Mañana |
|---|---|
| Rate limiter en memoria | Redis (misma interfaz `check(key)`) |
| SQLite | PostgreSQL (los repositorios aíslan el SQL) |
| Archivos en `data/` | S3 / Cloudflare R2 con URLs firmadas |
| Síntesis dentro de la petición | Cola de trabajos (Celery/RQ/Arq) + WebSocket de progreso |
| Sin usuarios | Auth (OAuth/JWT), cuotas por usuario, pagos |
| Un proceso | Contenedores detrás de un balanceador; GPU workers separados para modelos locales |

## 8. Roadmap sugerido

- [ ] *Streaming* en tiempo real con el WebSocket de Fish (`wss://api.fish.audio/v1/tts/live`).
- [ ] Modo **diálogo multi-voz** (Fish S2.1 Pro soporta `<|speaker:0|>`/`<|speaker:1|>`).
- [ ] Transcripción automática de la muestra de clonación (Fish `/v1/asr` o Whisper local).
- [ ] Exportar MP3 desde motores locales (ffmpeg / `lameenc`).
- [ ] Motor F5-TTS u OpenAudio local como alternativa de clonación.
- [ ] Proyectos largos (audiolibros): dividir por capítulos y unir con *crossfade*.
