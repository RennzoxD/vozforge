"""Caso de uso principal: texto -> audio.

Orquesta validación, caché, selección de proveedor, clonación y persistencia.
No sabe nada de HTTP: la API solo traduce peticiones a `SynthesizeCommand`.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationError
from app.domain.models import (
    Generation,
    ReferenceSample,
    SynthesisJob,
    SynthesisOptions,
)
from app.providers.registry import ProviderRegistry
from app.services.text import normalize_text
from app.services.voice_service import VoiceService
from app.storage.files import FileStorage
from app.storage.repositories import GenerationRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SynthesizeCommand:
    text: str
    provider_id: str
    voice_id: str | None = None
    voice_name: str | None = None
    cloned_voice_id: str | None = None
    language: str | None = None
    options: SynthesisOptions = SynthesisOptions()
    preview: bool = False


@dataclass(frozen=True, slots=True)
class SynthesisOutcome:
    generation: Generation
    cached: bool
    elapsed_ms: int
    notes: tuple[str, ...] = ()


class TTSService:
    def __init__(
        self,
        settings: Settings,
        registry: ProviderRegistry,
        generations: GenerationRepository,
        audio_storage: FileStorage,
        voices: VoiceService,
    ) -> None:
        self._settings = settings
        self._registry = registry
        self._generations = generations
        self._audio = audio_storage
        self._voices = voices

    @staticmethod
    def cache_key(cmd: SynthesizeCommand, text: str, options: SynthesisOptions) -> str:
        payload = {
            "provider": cmd.provider_id,
            "voice": cmd.voice_id,
            "cloned": cmd.cloned_voice_id,
            "language": cmd.language,
            "preview": cmd.preview,
            "text": text,
            "options": {k: str(v) for k, v in asdict(options).items()},
        }
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
        return hashlib.sha256(raw).hexdigest()

    async def synthesize(self, cmd: SynthesizeCommand) -> SynthesisOutcome:
        started = time.perf_counter()
        provider = self._registry.get_available(cmd.provider_id)
        caps = provider.capabilities()
        notes: list[str] = []

        # 1) Validación y normalización del texto
        text = normalize_text(cmd.text)
        if not text:
            raise ValidationError("El texto está vacío.")
        limit = min(self._settings.max_text_chars, caps.max_chars)
        if len(text) > limit:
            raise ValidationError(f"El texto tiene {len(text)} caracteres; el máximo para {provider.name} es {limit}.")

        # 2) Ajustar opciones a lo que el proveedor realmente soporta
        options = cmd.options
        if options.format not in caps.formats:
            notes.append(f"{provider.name} no exporta {options.format.value}; se usó {caps.formats[0].value}.")
            options = replace(options, format=caps.formats[0])
        if options.subtitles and not caps.subtitles:
            notes.append(f"{provider.name} no genera subtítulos.")
            options = replace(options, subtitles=False)

        # 3) Voz clonada (muestra de referencia)
        references: tuple[ReferenceSample, ...] = ()
        if cmd.cloned_voice_id:
            if not caps.voice_cloning:
                raise ValidationError(f"{provider.name} no soporta clonación de voz. Usa Fish Audio o Chatterbox.")
            references = (await self._voices.get_reference(cmd.cloned_voice_id),)

        # 4) Caché: mismo texto + misma voz + mismas opciones = mismo audio, sin gastar créditos
        key = self.cache_key(cmd, text, options)
        cached = await self._generations.find_by_cache_key(key)
        if (
            cached
            and self._audio.exists(cached.audio_file)
            and (not options.subtitles or (cached.subtitles_file and self._audio.exists(cached.subtitles_file)))
        ):
            logger.info("Cache hit %s (%s)", cached.id, provider.id)
            return SynthesisOutcome(cached, True, self._elapsed(started), tuple(notes))

        # 5) Síntesis
        job = SynthesisJob(
            text=text, voice_id=cmd.voice_id, options=options, references=references, language=cmd.language
        )
        result = await provider.synthesize(job)
        if not result.audio:
            raise ValidationError("El proveedor devolvió un audio vacío.")

        # 6) Persistencia
        gen_id = uuid.uuid4().hex
        audio_file = f"{gen_id}.{result.format.extension}"
        await self._audio.write(audio_file, result.audio)
        subtitles_file = None
        if result.subtitles_srt:
            subtitles_file = f"{gen_id}.srt"
            await self._audio.write(subtitles_file, result.subtitles_srt)

        generation = Generation(
            id=gen_id,
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
            provider=provider.id,
            voice_id=cmd.voice_id,
            voice_name=cmd.voice_name or cmd.voice_id,
            text=text,
            format=result.format,
            audio_file=audio_file,
            subtitles_file=subtitles_file,
            size_bytes=len(result.audio),
            cache_key=key,
            cloned_voice_id=cmd.cloned_voice_id,
            is_preview=cmd.preview,
        )
        await self._generations.add(generation)
        elapsed = self._elapsed(started)
        logger.info("Generado %s con %s en %d ms (%d bytes)", gen_id, provider.id, elapsed, len(result.audio))
        return SynthesisOutcome(generation, False, elapsed, tuple(notes))

    async def history(self, limit: int, offset: int) -> tuple[list[Generation], int]:
        return await self._generations.list(limit, offset)

    async def get(self, gen_id: str) -> Generation:
        generation = await self._generations.get(gen_id)
        if not generation:
            raise NotFoundError("Generación no encontrada.")
        return generation

    async def delete(self, gen_id: str) -> None:
        generation = await self.get(gen_id)
        await self._audio.delete(generation.audio_file)
        await self._audio.delete(generation.subtitles_file)
        await self._generations.delete(gen_id)

    def file_path(self, filename: str) -> Path:
        path = self._audio.path(filename)
        if not path.is_file():
            raise NotFoundError("El archivo ya no existe en disco.")
        return path

    @staticmethod
    def _elapsed(started: float) -> int:
        return int((time.perf_counter() - started) * 1000)
