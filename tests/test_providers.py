"""Tests de los adaptadores contra APIs simuladas (httpx.MockTransport): se verifica
que construimos exactamente las peticiones que documentan Fish Audio y ElevenLabs."""

from __future__ import annotations

import json

import httpx
import msgpack
import pytest

from app.core.errors import ProviderAuthError, ProviderQuotaError
from app.domain.models import AudioFormat, ReferenceSample, SynthesisJob, SynthesisOptions, VoiceQuery
from app.providers.edge import EdgeTTSProvider
from app.providers.elevenlabs import ElevenLabsProvider
from app.providers.fish import FishAudioProvider


def mock_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


# --------------------------------------------------------------- Fish Audio
async def test_fish_json_request_with_reference_id():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["headers"] = request.headers
        seen["body"] = json.loads(request.content)
        seen["url"] = str(request.url)
        return httpx.Response(200, content=b"ID3audio")

    async with mock_client(handler) as client:
        fish = FishAudioProvider(client, "secret", "s2.1-pro-free", "https://api.fish.audio")
        job = SynthesisJob("(happy) Hola!", "model123", SynthesisOptions(speed=1.1, volume=2, temperature=0.6))
        result = await fish.synthesize(job)

    assert result.audio == b"ID3audio"
    assert seen["url"] == "https://api.fish.audio/v1/tts"
    assert seen["headers"]["authorization"] == "Bearer secret"
    assert seen["headers"]["model"] == "s2.1-pro-free"
    assert seen["body"]["reference_id"] == "model123"
    assert seen["body"]["prosody"] == {"speed": 1.1, "volume": 2}
    assert seen["body"]["temperature"] == 0.6
    assert seen["body"]["mp3_bitrate"] == 128


async def test_fish_uses_msgpack_for_zero_shot_cloning():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["ctype"] = request.headers["content-type"]
        seen["body"] = msgpack.unpackb(request.content, raw=False)
        return httpx.Response(200, content=b"RIFFxxxxWAVE")

    async with mock_client(handler) as client:
        fish = FishAudioProvider(client, "k", "s1", "https://api.fish.audio")
        job = SynthesisJob(
            "Clona esto",
            None,
            SynthesisOptions(format=AudioFormat.WAV),
            references=(ReferenceSample(audio=b"\x00\x01raw", text="transcripción"),),
        )
        await fish.synthesize(job)

    assert seen["ctype"] == "application/msgpack"
    assert seen["body"]["references"] == [{"audio": b"\x00\x01raw", "text": "transcripción"}]
    assert "reference_id" not in seen["body"]
    assert "mp3_bitrate" not in seen["body"]


@pytest.mark.parametrize(("status", "error"), [(401, ProviderAuthError), (402, ProviderQuotaError)])
async def test_fish_maps_errors(status, error):
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"status": status, "message": "nope"})

    async with mock_client(handler) as client:
        fish = FishAudioProvider(client, "k", "s1", "https://api.fish.audio")
        with pytest.raises(error):
            await fish.synthesize(SynthesisJob("hola", None))


async def test_fish_voice_search_maps_models():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["language"] == "es"
        assert request.url.params["title"] == "narrador"
        return httpx.Response(
            200,
            json={
                "total": 1,
                "items": [
                    {
                        "_id": "abc",
                        "title": "Narrador épico",
                        "languages": ["es"],
                        "tags": ["narration"],
                        "samples": [{"audio": "https://cdn.fish.audio/s.mp3"}],
                    }
                ],
            },
        )

    async with mock_client(handler) as client:
        fish = FishAudioProvider(client, "k", "s1", "https://api.fish.audio")
        voices = await fish.list_voices(VoiceQuery(text="narrador", language="es-PE"))

    assert voices[0].id == "abc" and voices[0].preview_url.endswith("s.mp3")


def test_fish_unavailable_without_key():
    fish = FishAudioProvider(httpx.AsyncClient(), None, "s1", "https://api.fish.audio")
    available, reason = fish.availability()
    assert not available and "FISH_API_KEY" in reason


# --------------------------------------------------------------- ElevenLabs
async def test_elevenlabs_wav_is_wrapped_from_pcm():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["output_format"] == "pcm_24000"
        assert request.headers["xi-api-key"] == "key"
        assert json.loads(request.content)["voice_settings"]["speed"] == 1.2  # recortado al máximo
        return httpx.Response(200, content=b"\x00\x00" * 50)

    async with mock_client(handler) as client:
        eleven = ElevenLabsProvider(client, "key", "eleven_multilingual_v2", "https://api.elevenlabs.io")
        result = await eleven.synthesize(SynthesisJob("hola", "v1", SynthesisOptions(format=AudioFormat.WAV, speed=2)))

    assert result.audio[:4] == b"RIFF"


# --------------------------------------------------------------- Edge TTS
async def test_edge_builds_prosody_and_subtitles(monkeypatch):
    captured = {}

    class FakeCommunicate:
        def __init__(self, text, voice, **kwargs):
            captured.update(text=text, voice=voice, **kwargs)

        async def stream(self):
            yield {"type": "SentenceBoundary", "offset": 0, "duration": 10_000_000, "text": "Hola Puno"}
            yield {"type": "audio", "data": b"ID3chunk1"}
            yield {"type": "audio", "data": b"chunk2"}

    monkeypatch.setattr("app.providers.edge.edge_tts.Communicate", FakeCommunicate)
    edge = EdgeTTSProvider()
    result = await edge.synthesize(
        SynthesisJob("Hola Puno", "es-PE-AlexNeural", SynthesisOptions(speed=1.5, pitch=-10, volume=5, subtitles=True))
    )

    assert captured["rate"] == "+50%" and captured["pitch"] == "-10Hz" and captured["volume"] == "+5%"
    assert result.audio == b"ID3chunk1chunk2"
    assert "Hola Puno" in result.subtitles_srt and "00:00:01,000" in result.subtitles_srt
