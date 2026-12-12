"""Contratos HTTP (Pydantic). Validan la entrada y documentan la API en /docs."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import AudioFormat


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=100_000, examples=["Hola, bienvenido a VozForge."])
    provider: str = Field("edge", examples=["edge", "fish", "elevenlabs", "kokoro", "chatterbox"])
    voice_id: str | None = Field(None, max_length=200, examples=["es-PE-CamilaNeural"])
    voice_name: str | None = Field(None, max_length=200)
    cloned_voice_id: str | None = Field(None, pattern=r"^[a-f0-9]{32}$")
    language: str | None = Field(None, max_length=10)
    speed: float = Field(1.0, ge=0.5, le=2.0)
    pitch: int = Field(0, ge=-50, le=50, description="Hz (Edge TTS)")
    volume: int = Field(0, ge=-50, le=50, description="% en Edge, dB en Fish")
    temperature: float | None = Field(None, ge=0.0, le=1.0)
    format: AudioFormat = AudioFormat.MP3
    subtitles: bool = False
    preview: bool = Field(False, description="Muestra del probador de voces: no se guarda en el historial")


class CapabilitiesOut(ApiModel):
    formats: list[AudioFormat]
    max_chars: int
    voice_cloning: bool
    subtitles: bool
    speed: bool
    pitch: bool
    volume: bool
    temperature: bool
    voice_search: bool
    emotion_tags: bool
    account_info: bool


class ProviderOut(ApiModel):
    id: str
    name: str
    description: str
    homepage: str
    is_local: bool
    requires_key: bool
    available: bool
    reason: str | None
    default_voice: str | None
    capabilities: CapabilitiesOut


class VoiceOut(ApiModel):
    id: str
    name: str
    provider: str
    language: str | None
    gender: str | None
    description: str | None
    preview_url: str | None
    tags: list[str]


class GenerationOut(ApiModel):
    id: str
    created_at: str
    provider: str
    voice_id: str | None
    voice_name: str | None
    text: str
    format: AudioFormat
    size_bytes: int
    cloned_voice_id: str | None
    audio_url: str
    subtitles_url: str | None


class SynthesizeResponse(BaseModel):
    generation: GenerationOut
    cached: bool
    elapsed_ms: int
    notes: list[str]


class HistoryResponse(BaseModel):
    items: list[GenerationOut]
    total: int


class ClonedVoiceOut(ApiModel):
    id: str
    name: str
    transcript: str
    created_at: str
    size_bytes: int
    audio_url: str


class HealthOut(BaseModel):
    status: str
    app: str
    version: str
    providers_available: list[str]
