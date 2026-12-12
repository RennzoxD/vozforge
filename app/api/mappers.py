"""Conversión dominio -> respuesta HTTP (URLs incluidas)."""

from __future__ import annotations

from dataclasses import asdict

from app.api.schemas import ClonedVoiceOut, GenerationOut, ProviderOut, VoiceOut
from app.domain.models import ClonedVoice, Generation, ProviderInfo, Voice


def generation_out(gen: Generation) -> GenerationOut:
    return GenerationOut(
        id=gen.id,
        created_at=gen.created_at,
        provider=gen.provider,
        voice_id=gen.voice_id,
        voice_name=gen.voice_name,
        text=gen.text,
        format=gen.format,
        size_bytes=gen.size_bytes,
        cloned_voice_id=gen.cloned_voice_id,
        audio_url=f"/api/generations/{gen.id}/audio",
        subtitles_url=f"/api/generations/{gen.id}/subtitles" if gen.subtitles_file else None,
    )


def provider_out(info: ProviderInfo) -> ProviderOut:
    return ProviderOut.model_validate(asdict(info))


def voice_out(voice: Voice) -> VoiceOut:
    data = asdict(voice)
    data["tags"] = list(voice.tags)
    return VoiceOut.model_validate(data)


def cloned_voice_out(voice: ClonedVoice) -> ClonedVoiceOut:
    return ClonedVoiceOut(
        id=voice.id,
        name=voice.name,
        transcript=voice.transcript,
        created_at=voice.created_at,
        size_bytes=voice.size_bytes,
        audio_url=f"/api/voices/{voice.id}/audio",
    )
