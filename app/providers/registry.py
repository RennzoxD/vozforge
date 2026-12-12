"""Registro de proveedores: único lugar donde se construyen e inyectan las dependencias."""

from __future__ import annotations

from collections.abc import Iterable

import httpx

from app.core.config import Settings
from app.core.errors import NotFoundError, ProviderUnavailableError
from app.providers.base import TTSProvider


class ProviderRegistry:
    def __init__(self, providers: Iterable[TTSProvider]) -> None:
        self._providers: dict[str, TTSProvider] = {p.id: p for p in providers}

    def all(self) -> list[TTSProvider]:
        return list(self._providers.values())

    def get(self, provider_id: str) -> TTSProvider:
        try:
            return self._providers[provider_id]
        except KeyError:
            raise NotFoundError(f"Proveedor desconocido: '{provider_id}'.") from None

    def get_available(self, provider_id: str) -> TTSProvider:
        provider = self.get(provider_id)
        available, reason = provider.availability()
        if not available:
            raise ProviderUnavailableError(f"{provider.name} no está disponible: {reason}")
        return provider

    async def aclose(self) -> None:
        for provider in self._providers.values():
            await provider.aclose()


def build_default_registry(settings: Settings, http_client: httpx.AsyncClient) -> ProviderRegistry:
    # Importaciones locales: así los tests pueden construir registros con fakes
    # sin tocar dependencias de red.
    from app.providers.chatterbox_local import ChatterboxProvider
    from app.providers.edge import EdgeTTSProvider
    from app.providers.elevenlabs import ElevenLabsProvider
    from app.providers.fish import FishAudioProvider
    from app.providers.kokoro_local import KokoroProvider

    def secret(value) -> str | None:
        return value.get_secret_value() if value else None

    return ProviderRegistry(
        [
            EdgeTTSProvider(),
            FishAudioProvider(http_client, secret(settings.fish_api_key), settings.fish_model, settings.fish_base_url),
            ElevenLabsProvider(
                http_client,
                secret(settings.elevenlabs_api_key),
                settings.elevenlabs_model,
                settings.elevenlabs_base_url,
            ),
            KokoroProvider(settings.kokoro_enabled, settings.local_device),
            ChatterboxProvider(settings.chatterbox_enabled, settings.local_device),
        ]
    )
