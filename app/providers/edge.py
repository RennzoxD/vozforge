"""Microsoft Edge TTS: 100 % gratis, sin API key, +400 voces neuronales y subtítulos.

Usa la librería open source `edge-tts` (github.com/rany2/edge-tts), que habla con
el mismo servicio que usa la función "Leer en voz alta" del navegador Edge.
"""

from __future__ import annotations

import logging
import time

import edge_tts

from app.core.errors import ProviderRequestError
from app.domain.models import (
    AudioFormat,
    ProviderCapabilities,
    SynthesisJob,
    SynthesisResult,
    Voice,
    VoiceQuery,
)
from app.providers.base import TTSProvider, filter_voices
from app.services.text import speed_to_percent

logger = logging.getLogger(__name__)

_VOICE_CACHE_TTL = 6 * 3600  # el catálogo casi no cambia: 6 h


class EdgeTTSProvider(TTSProvider):
    id = "edge"
    name = "Microsoft Edge TTS"
    description = "Gratis e ilimitado, sin API key. +400 voces neuronales (incluye es-PE) y subtítulos SRT."
    homepage = "https://github.com/rany2/edge-tts"
    default_voice = "es-PE-CamilaNeural"

    def __init__(self) -> None:
        self._voices: list[Voice] = []
        self._voices_loaded_at = 0.0

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            formats=(AudioFormat.MP3,),
            max_chars=20_000,
            subtitles=True,
            speed=True,
            pitch=True,
            volume=True,
            voice_search=True,
        )

    async def _load_voices(self) -> list[Voice]:
        if self._voices and time.monotonic() - self._voices_loaded_at < _VOICE_CACHE_TTL:
            return self._voices
        try:
            raw = await edge_tts.list_voices()
        except Exception as exc:  # aiohttp lanza muchos tipos distintos
            raise ProviderRequestError(f"No se pudo obtener el catálogo de Edge TTS: {exc}") from exc

        voices = []
        for item in raw:
            short = item.get("ShortName", "")
            personalities = item.get("VoiceTag", {}).get("VoicePersonalities", [])
            # "es-PE-CamilaNeural" -> "Camila"
            pretty = short.split("-")[-1].replace("Neural", "").replace("Multilingual", " Multilingüe")
            voices.append(
                Voice(
                    id=short,
                    name=f"{pretty.strip()} ({item.get('Locale', '')})",
                    provider=self.id,
                    language=item.get("Locale"),
                    gender=item.get("Gender"),
                    description=", ".join(personalities) or item.get("FriendlyName"),
                    tags=tuple(personalities),
                )
            )
        voices.sort(key=lambda v: (v.language or "", v.name))
        self._voices, self._voices_loaded_at = voices, time.monotonic()
        logger.info("Catálogo Edge TTS cargado: %d voces", len(voices))
        return voices

    async def list_voices(self, query: VoiceQuery) -> list[Voice]:
        return filter_voices(await self._load_voices(), query)

    async def synthesize(self, job: SynthesisJob) -> SynthesisResult:
        opts = job.options
        communicate = edge_tts.Communicate(
            job.text,
            job.voice_id or self.default_voice,
            rate=speed_to_percent(opts.speed),
            pitch=f"{int(opts.pitch):+d}Hz",
            volume=f"{int(opts.volume):+d}%",
            boundary="SentenceBoundary",
        )
        submaker = edge_tts.SubMaker() if opts.subtitles else None
        audio = bytearray()
        try:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio.extend(chunk["data"])
                elif submaker and chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                    submaker.feed(chunk)
        except Exception as exc:
            raise ProviderRequestError(f"Edge TTS falló: {exc}") from exc

        if not audio:
            raise ProviderRequestError("Edge TTS no devolvió audio. ¿La voz existe?")
        return SynthesisResult(
            audio=bytes(audio),
            format=AudioFormat.MP3,
            subtitles_srt=submaker.get_srt() if submaker else None,
        )
