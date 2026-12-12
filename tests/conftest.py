"""Fixtures compartidas. Los tests NUNCA llaman a servicios reales: usan proveedores falsos."""

from __future__ import annotations

import io
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domain.models import (
    AudioFormat,
    ProviderCapabilities,
    SynthesisJob,
    SynthesisResult,
    Voice,
    VoiceQuery,
)
from app.main import create_app
from app.providers.base import TTSProvider, filter_voices
from app.providers.registry import ProviderRegistry


class FakeProvider(TTSProvider):
    """Proveedor en memoria que registra cada trabajo recibido."""

    id = "fake"
    name = "Fake TTS"
    description = "Proveedor de pruebas"
    homepage = "https://example.com"
    default_voice = "fake-voice"

    def __init__(self, cloning: bool = False, subtitles: bool = True) -> None:
        self.jobs: list[SynthesisJob] = []
        self._cloning = cloning
        self._subtitles = subtitles

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            formats=(AudioFormat.MP3, AudioFormat.WAV),
            max_chars=200,
            voice_cloning=self._cloning,
            subtitles=self._subtitles,
        )

    async def list_voices(self, query: VoiceQuery) -> list[Voice]:
        voices = [
            Voice(id="fake-es", name="Lucía", provider=self.id, language="es-PE"),
            Voice(id="fake-en", name="John", provider=self.id, language="en-US"),
        ]
        return filter_voices(voices, query)

    async def synthesize(self, job: SynthesisJob) -> SynthesisResult:
        self.jobs.append(job)
        srt = "1\n00:00:00,000 --> 00:00:01,000\nhola\n" if job.options.subtitles else None
        return SynthesisResult(audio=b"ID3" + job.text.encode() * 10, format=job.options.format, subtitles_srt=srt)


class CloningProvider(FakeProvider):
    id = "fakeclone"
    name = "Fake Clone"

    def __init__(self) -> None:
        super().__init__(cloning=True, subtitles=False)


class OfflineProvider(FakeProvider):
    id = "offline"
    name = "Offline"

    def availability(self) -> tuple[bool, str | None]:
        return False, "Falta API key"


def make_wav(seconds: float = 1.0, rate: int = 16_000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x01" * int(rate * seconds))
    return buffer.getvalue()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        data_dir=tmp_path / "data",
        rate_limit_per_minute=1000,
        log_level="WARNING",
    )


@pytest.fixture
def providers() -> dict[str, FakeProvider]:
    return {"fake": FakeProvider(), "fakeclone": CloningProvider(), "offline": OfflineProvider()}


@pytest.fixture
def client(settings: Settings, providers: dict[str, FakeProvider]):
    app = create_app(settings, ProviderRegistry(providers.values()))
    with TestClient(app) as test_client:
        yield test_client
