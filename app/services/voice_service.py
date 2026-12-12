"""Gestión de voces propias (muestras para clonación)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.core.errors import NotFoundError, ValidationError
from app.core.security import detect_audio_format
from app.domain.models import ClonedVoice, ReferenceSample
from app.storage.files import FileStorage
from app.storage.repositories import ClonedVoiceRepository

MIN_SAMPLE_BYTES = 8 * 1024  # menos de ~8 KB no puede ser una muestra útil


class VoiceService:
    def __init__(self, repo: ClonedVoiceRepository, storage: FileStorage, max_bytes: int) -> None:
        self._repo = repo
        self._storage = storage
        self._max_bytes = max_bytes

    async def create(self, name: str, transcript: str, audio: bytes, consent: bool) -> ClonedVoice:
        if not consent:
            raise ValidationError("Debes confirmar que la voz es tuya o que tienes permiso explícito de la persona.")
        name = name.strip()
        if not 1 <= len(name) <= 60:
            raise ValidationError("El nombre debe tener entre 1 y 60 caracteres.")
        transcript = transcript.strip()
        if len(transcript) > 1000:
            raise ValidationError("La transcripción no puede superar 1000 caracteres.")
        if len(audio) > self._max_bytes:
            raise ValidationError(f"El audio supera el máximo de {self._max_bytes // (1024 * 1024)} MB.")
        if len(audio) < MIN_SAMPLE_BYTES:
            raise ValidationError("El audio es demasiado corto. Usa entre 10 y 30 segundos de voz clara.")

        extension = detect_audio_format(audio)  # valida por contenido, no por nombre
        voice_id = uuid.uuid4().hex
        filename = f"{voice_id}.{extension}"
        await self._storage.write(filename, audio)
        voice = ClonedVoice(
            id=voice_id,
            name=name,
            transcript=transcript,
            audio_file=filename,
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
            size_bytes=len(audio),
        )
        await self._repo.add(voice)
        return voice

    async def list(self) -> list[ClonedVoice]:
        return await self._repo.list()

    async def get(self, voice_id: str) -> ClonedVoice:
        voice = await self._repo.get(voice_id)
        if not voice:
            raise NotFoundError("Voz clonada no encontrada.")
        return voice

    async def get_reference(self, voice_id: str) -> ReferenceSample:
        voice = await self.get(voice_id)
        audio = await self._storage.read(voice.audio_file)
        return ReferenceSample(audio=audio, text=voice.transcript, path=self._storage.path(voice.audio_file))

    async def delete(self, voice_id: str) -> None:
        voice = await self.get(voice_id)
        await self._storage.delete(voice.audio_file)
        await self._repo.delete(voice_id)

    def audio_path(self, voice: ClonedVoice):
        return self._storage.path(voice.audio_file)
