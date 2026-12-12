"""ElevenLabs: referencia comercial de calidad. El plan gratuito incluye una cuota
mensual de caracteres. Documentación: https://elevenlabs.io/docs/api-reference
"""

from __future__ import annotations

from typing import Any

import httpx

from app.domain.models import (
    AudioFormat,
    ProviderCapabilities,
    SynthesisJob,
    SynthesisResult,
    Voice,
    VoiceQuery,
)
from app.providers.base import TTSProvider, filter_voices
from app.providers.http_errors import send
from app.services.audio import pcm16_to_wav

PROVIDER_NAME = "ElevenLabs"
_PCM_RATE = 24_000  # pcm_24000 está disponible en el plan gratuito


class ElevenLabsProvider(TTSProvider):
    id = "elevenlabs"
    name = "ElevenLabs"
    description = "Voces premium multilingües. Requiere API key (plan gratis con cuota mensual)."
    homepage = "https://elevenlabs.io"
    requires_key = True
    default_voice = "21m00Tcm4TlvDq8ikWAM"  # "Rachel", voz pre-hecha

    def __init__(self, client: httpx.AsyncClient, api_key: str | None, model: str, base_url: str) -> None:
        self._client = client
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            formats=(AudioFormat.MP3, AudioFormat.WAV),
            max_chars=5_000,
            speed=True,
            voice_search=True,
            account_info=True,
        )

    def availability(self) -> tuple[bool, str | None]:
        if not self._api_key:
            return False, "Falta ELEVENLABS_API_KEY en el archivo .env."
        return True, None

    def _headers(self) -> dict[str, str]:
        return {"xi-api-key": self._api_key or ""}

    async def list_voices(self, query: VoiceQuery) -> list[Voice]:
        response = await send(
            self._client, PROVIDER_NAME, "GET", f"{self._base_url}/v1/voices", headers=self._headers()
        )
        voices = []
        for item in response.json().get("voices", []):
            labels = item.get("labels") or {}
            voices.append(
                Voice(
                    id=item["voice_id"],
                    name=item.get("name", item["voice_id"]),
                    provider=self.id,
                    language=labels.get("language"),
                    gender=labels.get("gender"),
                    description=", ".join(str(v) for v in labels.values()) or item.get("category"),
                    preview_url=item.get("preview_url"),
                    tags=tuple(str(v) for v in labels.values()),
                )
            )
        # ElevenLabs es multilingüe: no filtramos por idioma, solo por texto.
        return filter_voices(voices, VoiceQuery(text=query.text, limit=query.limit))

    async def synthesize(self, job: SynthesisJob) -> SynthesisResult:
        wants_wav = job.options.format is AudioFormat.WAV
        output_format = f"pcm_{_PCM_RATE}" if wants_wav else "mp3_44100_128"
        payload: dict[str, Any] = {
            "text": job.text,
            "model_id": self._model,
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
                "speed": max(0.7, min(1.2, job.options.speed)),  # rango admitido por la API
            },
        }
        response = await send(
            self._client,
            PROVIDER_NAME,
            "POST",
            f"{self._base_url}/v1/text-to-speech/{job.voice_id or self.default_voice}",
            params={"output_format": output_format},
            headers=self._headers(),
            json=payload,
        )
        audio = pcm16_to_wav(response.content, _PCM_RATE) if wants_wav else response.content
        return SynthesisResult(audio=audio, format=job.options.format)

    async def account_info(self) -> dict[str, Any]:
        response = await send(
            self._client,
            PROVIDER_NAME,
            "GET",
            f"{self._base_url}/v1/user/subscription",
            headers=self._headers(),
        )
        data = response.json()
        used, limit = data.get("character_count"), data.get("character_limit")
        return {
            "tier": data.get("tier"),
            "characters_used": used,
            "characters_limit": limit,
            "credit": (limit - used) if isinstance(used, int) and isinstance(limit, int) else None,
        }
