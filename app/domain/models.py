"""Modelos de dominio puros (sin FastAPI, sin HTTP, sin base de datos).

Son el "idioma común" entre proveedores, servicios y API.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class AudioFormat(StrEnum):
    MP3 = "mp3"
    WAV = "wav"
    OPUS = "opus"

    @property
    def media_type(self) -> str:
        return {
            AudioFormat.MP3: "audio/mpeg",
            AudioFormat.WAV: "audio/wav",
            AudioFormat.OPUS: "audio/ogg",
        }[self]

    @property
    def extension(self) -> str:
        return "ogg" if self is AudioFormat.OPUS else self.value


@dataclass(frozen=True, slots=True)
class Voice:
    id: str
    name: str
    provider: str
    language: str | None = None
    gender: str | None = None
    description: str | None = None
    preview_url: str | None = None
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class VoiceQuery:
    text: str | None = None
    language: str | None = None
    mine: bool = False  # solo voces propias del usuario (si el proveedor lo soporta)
    limit: int = 60


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    formats: tuple[AudioFormat, ...]
    max_chars: int
    voice_cloning: bool = False
    subtitles: bool = False
    speed: bool = True
    pitch: bool = False
    volume: bool = False
    temperature: bool = False
    voice_search: bool = False
    emotion_tags: bool = False
    account_info: bool = False


@dataclass(frozen=True, slots=True)
class ProviderInfo:
    id: str
    name: str
    description: str
    homepage: str
    is_local: bool
    requires_key: bool
    available: bool
    reason: str | None
    default_voice: str | None
    capabilities: ProviderCapabilities


@dataclass(frozen=True, slots=True)
class ReferenceSample:
    """Muestra de voz para clonación zero-shot."""

    audio: bytes
    text: str
    path: Path | None = None  # algunos motores locales necesitan la ruta en disco


@dataclass(frozen=True, slots=True)
class SynthesisOptions:
    speed: float = 1.0  # 0.5 – 2.0
    pitch: int = 0  # Hz (solo proveedores que lo soportan)
    volume: int = 0  # % o dB según proveedor
    temperature: float | None = None
    format: AudioFormat = AudioFormat.MP3
    subtitles: bool = False


@dataclass(frozen=True, slots=True)
class SynthesisJob:
    text: str
    voice_id: str | None
    options: SynthesisOptions = field(default_factory=SynthesisOptions)
    references: tuple[ReferenceSample, ...] = ()
    language: str | None = None


@dataclass(slots=True)
class SynthesisResult:
    audio: bytes
    format: AudioFormat
    subtitles_srt: str | None = None


@dataclass(frozen=True, slots=True)
class Generation:
    """Registro persistido de un audio generado."""

    id: str
    created_at: str
    provider: str
    voice_id: str | None
    voice_name: str | None
    text: str
    format: AudioFormat
    audio_file: str
    subtitles_file: str | None
    size_bytes: int
    cache_key: str
    cloned_voice_id: str | None = None
    is_preview: bool = False  # muestras del probador de voces: no aparecen en el historial


@dataclass(frozen=True, slots=True)
class ClonedVoice:
    """Voz propia guardada localmente (muestra de referencia + transcripción)."""

    id: str
    name: str
    transcript: str
    audio_file: str
    created_at: str
    size_bytes: int
