# Recursos investigados: APIs, modelos y herramientas de texto a voz

Investigación realizada en octubre de 2026. Precios, cuotas y licencias cambian seguido:
**verifica siempre la página oficial antes de usar algo comercialmente.**

## 1. Integrados en VozForge

| Recurso | Tipo | Licencia / costo | Notas |
|---|---|---|---|
| [edge-tts](https://github.com/rany2/edge-tts) | Librería Python → servicio de Microsoft Edge | Librería LGPL-3; servicio gratis no oficial | Sin API key, +400 voces, subtítulos por oración/palabra. Puede cambiar sin aviso. |
| [Fish Audio API](https://docs.fish.audio) | API en la nube | Plan gratuito; modelo `s2.1-pro-free` gratis bajo *Fair Use* (promoción por tiempo limitado) | Cabecera `model` elige el modelo. JSON para `reference_id`, **MessagePack** para clonar con audio en línea. Emociones con `[corchetes]` (S2) o `(paréntesis)` (S1). Endpoints: `/v1/tts`, `/model`, `/v1/asr`, `/wallet/self/api-credit`, WebSocket `/v1/tts/live`. |
| [ElevenLabs API](https://elevenlabs.io/docs) | API en la nube | Plan gratis con cuota mensual de caracteres | `xi-api-key`, `/v1/text-to-speech/{voice_id}`, `output_format` (mp3/pcm). |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Modelo local | Apache 2.0 | 82M parámetros, rápido en CPU. `pip install kokoro`; español `lang_code='e'` (voces `ef_dora`, `em_alex`, `em_santa`). Necesita espeak-ng. |
| [Chatterbox](https://github.com/resemble-ai/chatterbox) | Modelo local | MIT | Clonación zero-shot, versión multilingüe (23 idiomas). `ChatterboxMultilingualTTS.generate(text, language_id, audio_prompt_path)`. Marca de agua Perth. |

## 2. Otras APIs con capa gratuita (candidatas a nuevos proveedores)

| Servicio | Qué ofrece | Comentario |
|---|---|---|
| Azure AI Speech | Voces neuronales oficiales de Microsoft (las mismas familias que Edge), SSML completo | Capa gratuita mensual (F0). La opción "oficial" para producción. |
| Google Cloud Text-to-Speech | Voces Standard, WaveNet, Neural2, Chirp | Cuota gratuita mensual por tipo de voz. |
| Amazon Polly | Voces estándar y neuronales | Capa gratuita los primeros 12 meses. |
| Hugging Face Inference / Spaces | Ejecutar modelos alojados por la comunidad | Spaces gratis con colas; `gradio_client` permite llamarlos desde Python (sus APIs cambian a menudo). |

## 3. Modelos open source para explorar

| Modelo | Fortaleza | Licencia (verificar) |
|---|---|---|
| [Fish Speech / OpenAudio](https://github.com/fishaudio/fish-speech) | El modelo abierto de Fish Audio; clonación multilingüe | Pesos con licencia propia (revisar uso comercial) |
| [F5-TTS](https://github.com/SWivid/F5-TTS) | Clonación zero-shot muy natural (flow matching) | Código MIT; pesos base CC-BY-NC |
| [CosyVoice 2](https://github.com/FunAudioLLM/CosyVoice) | Multilingüe, streaming, clonación | Apache 2.0 |
| [XTTS-v2 (Coqui)](https://huggingface.co/coqui/XTTS-v2) | Clonación con 6 s, 17 idiomas incl. español | Coqui Public Model License (no comercial) |
| [Dia](https://github.com/nari-labs/dia) | Diálogos con risas, pausas, varios hablantes | Apache 2.0 (principalmente inglés) |
| [Orpheus TTS](https://github.com/canopyai/Orpheus-TTS) | Gran rango emocional (basado en Llama) | Apache 2.0 + licencia Llama |
| [Piper](https://github.com/OHF-Voice/piper1-gpl) | Ultrarrápido, corre hasta en Raspberry Pi, voces es_ES/es_MX | GPL-3 (versión actual) |
| [StyleTTS 2](https://github.com/yl4579/StyleTTS2) | Base de Kokoro; muy natural en inglés | MIT |
| [Parler-TTS](https://github.com/huggingface/parler-tts) | Describes la voz con texto ("voz grave, lenta…") | Apache 2.0 |
| [Zonos](https://github.com/Zyphra/Zonos) | Control fino de emoción y velocidad | Apache 2.0 |

Para comparar calidad a oído: **TTS Arena** en Hugging Face (ranking por votos ciegos).

## 4. Herramientas de apoyo

| Herramienta | Uso en un flujo de voz |
|---|---|
| [Whisper / faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Transcribir la muestra de clonación automáticamente; generar subtítulos de cualquier audio |
| [FFmpeg](https://ffmpeg.org) | Convertir formatos, normalizar volumen (`loudnorm`), unir pistas |
| [Demucs](https://github.com/facebookresearch/demucs) | Separar voz de música/ruido antes de clonar |
| [Audacity](https://www.audacityteam.org) | Recortar y limpiar muestras manualmente |
| [kokoro-fastapi](https://github.com/remsky/Kokoro-FastAPI) | Servidor Kokoro compatible con la API de OpenAI (alternativa para desplegar aparte) |

## 5. Consejos para mejores resultados

- **Muestras para clonar:** 10–30 s, una sola persona, sin música, sin eco, volumen constante, y su transcripción exacta.
- **Textos largos:** usa puntuación; los puntos y comas crean pausas naturales. Escribe números en letras si suenan raros.
- **Videos (YouTube/TikTok):** Edge TTS + subtítulos `.srt` → importa ambos en CapCut/DaVinci/Premiere.
- **Créditos:** la caché de VozForge evita regenerar el mismo audio; prueba primero con frases cortas.
