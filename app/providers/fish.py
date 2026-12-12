"""Fish Audio (fish.audio): voces de altísima calidad, biblioteca enorme de la
comunidad, etiquetas de emoción y clonación instantánea (zero-shot).

Documentación oficial: https://docs.fish.audio
- POST /v1/tts     -> genera audio (JSON o MessagePack si hay audio de referencia)
- GET  /model      -> busca voces en la biblioteca pública o las tuyas
- GET  /wallet/self/api-credit -> créditos restantes

El modelo se elige con la cabecera `model` (por defecto `s2.1-pro-free`, el
modelo pensado para pruebas en el plan gratuito).
"""

from __future__ import annotations

from typing import Any

import httpx
import msgpack

from app.domain.models import (
    AudioFormat,
    ProviderCapabilities,
    SynthesisJob,
    SynthesisResult,
    Voice,
    VoiceQuery,
)
from app.providers.base import TTSProvider
from app.providers.http_errors import send

PROVIDER_NAME = "Fish Audio"


class FishAudioProvider(TTSProvider):
    id = "fish"
    name = "Fish Audio"
    description = (
        "Calidad de estudio, +200k voces de la comunidad, emociones y clonación instantánea. "
        "Requiere API key (plan gratis disponible)."
    )
    homepage = "https://fish.audio"
    requires_key = True
    default_voice = None  # sin reference_id Fish usa una voz por defecto

    def __init__(self, client: httpx.AsyncClient, api_key: str | None, model: str, base_url: str) -> None:
        self._client = client
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            formats=(AudioFormat.MP3, AudioFormat.WAV, AudioFormat.OPUS),
            max_chars=10_000,
            voice_cloning=True,
            speed=True,
            volume=True,
            temperature=True,
            voice_search=True,
            emotion_tags=True,
            account_info=True,
        )

    def availability(self) -> tuple[bool, str | None]:
        if not self._api_key:
            return False, "Falta FISH_API_KEY en el archivo .env (consíguela en fish.audio/app/api-keys)."
        return True, None

    def _headers(self, content_type: str | None = None) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self._api_key}"}
        if content_type:
            headers["Content-Type"] = content_type
        return headers

    # ------------------------------------------------------------------
    async def list_voices(self, query: VoiceQuery) -> list[Voice]:
        params: dict[str, Any] = {
            "page_size": min(query.limit, 100),
            "page_number": 1,
            "sort_by": "score",
        }
        if query.text:
            params["title"] = query.text
        if query.language:
            params["language"] = query.language.split("-")[0].lower()
        if query.mine:
            params["self"] = "true"

        response = await send(
            self._client,
            PROVIDER_NAME,
            "GET",
            f"{self._base_url}/model",
            params=params,
            headers=self._headers(),
        )
        items = response.json().get("items", [])
        return [self._to_voice(item) for item in items if item.get("_id")]

    def _to_voice(self, item: dict[str, Any]) -> Voice:
        languages = item.get("languages") or []
        samples = item.get("samples") or []
        preview = samples[0].get("audio") if samples and isinstance(samples[0], dict) else None
        tags = tuple(str(t) for t in (item.get("tags") or [])[:6])
        return Voice(
            id=item["_id"],
            name=item.get("title") or item["_id"],
            provider=self.id,
            language=languages[0] if languages else None,
            description=(item.get("description") or "")[:200] or None,
            preview_url=preview if isinstance(preview, str) and preview.startswith("http") else None,
            tags=tags,
        )

    # ------------------------------------------------------------------
    def build_payload(self, job: SynthesisJob) -> dict[str, Any]:
        opts = job.options
        payload: dict[str, Any] = {
            "text": job.text,
            "format": opts.format.value,
            "latency": "normal",
            "normalize": True,
            "prosody": {"speed": opts.speed, "volume": opts.volume},
        }
        if opts.format is AudioFormat.MP3:
            payload["mp3_bitrate"] = 128
        if opts.temperature is not None:
            payload["temperature"] = opts.temperature
        if job.references:
            payload["references"] = [{"audio": r.audio, "text": r.text} for r in job.references]
        elif job.voice_id:
            payload["reference_id"] = job.voice_id
        return payload

    async def synthesize(self, job: SynthesisJob) -> SynthesisResult:
        payload = self.build_payload(job)
        headers = {"model": self._model}
        if job.references:
            # El audio crudo no cabe en JSON: Fish exige MessagePack para `references`.
            headers |= self._headers("application/msgpack")
            body = {"content": msgpack.packb(payload, use_bin_type=True)}
        else:
            headers |= self._headers("application/json")
            body = {"json": payload}

        response = await send(
            self._client,
            PROVIDER_NAME,
            "POST",
            f"{self._base_url}/v1/tts",
            headers=headers,
            **body,
        )
        return SynthesisResult(audio=response.content, format=job.options.format)

    # ------------------------------------------------------------------
    async def account_info(self) -> dict[str, Any]:
        response = await send(
            self._client,
            PROVIDER_NAME,
            "GET",
            f"{self._base_url}/wallet/self/api-credit",
            headers=self._headers(),
        )
        data = response.json()
        return {"credit": data.get("credit"), "model": self._model}
