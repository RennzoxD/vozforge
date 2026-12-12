"""Contrato común de todos los motores de voz (patrón Strategy / Adapter).

Agregar un proveedor nuevo = crear una clase que herede de `TTSProvider`
y registrarla en `app/providers/registry.py`. Nada más cambia.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from app.domain.models import (
    ProviderCapabilities,
    ProviderInfo,
    SynthesisJob,
    SynthesisResult,
    Voice,
    VoiceQuery,
)


class TTSProvider(ABC):
    id: ClassVar[str]
    name: ClassVar[str]
    description: ClassVar[str]
    homepage: ClassVar[str]
    is_local: ClassVar[bool] = False
    requires_key: ClassVar[bool] = False
    default_voice: ClassVar[str | None] = None

    @abstractmethod
    def capabilities(self) -> ProviderCapabilities: ...

    def availability(self) -> tuple[bool, str | None]:
        """(disponible, motivo si no lo está). Por defecto, siempre disponible."""
        return True, None

    @abstractmethod
    async def list_voices(self, query: VoiceQuery) -> list[Voice]: ...

    @abstractmethod
    async def synthesize(self, job: SynthesisJob) -> SynthesisResult: ...

    async def account_info(self) -> dict[str, Any]:
        """Información de cuenta/créditos (solo proveedores en la nube)."""
        return {}

    async def aclose(self) -> None:  # noqa: B027 - gancho opcional, no abstracto
        """Libera recursos (clientes HTTP, modelos en memoria...)."""

    def info(self) -> ProviderInfo:
        available, reason = self.availability()
        return ProviderInfo(
            id=self.id,
            name=self.name,
            description=self.description,
            homepage=self.homepage,
            is_local=self.is_local,
            requires_key=self.requires_key,
            available=available,
            reason=reason,
            default_voice=self.default_voice,
            capabilities=self.capabilities(),
        )


def filter_voices(voices: list[Voice], query: VoiceQuery) -> list[Voice]:
    """Filtro en memoria reutilizable para proveedores con catálogo estático."""
    result = voices
    if query.language:
        lang = query.language.lower()
        result = [v for v in result if v.language and v.language.lower().startswith(lang)]
    if query.text:
        needle = query.text.lower()
        result = [
            v
            for v in result
            if needle in v.name.lower() or needle in v.id.lower() or (v.description and needle in v.description.lower())
        ]
    return result[: query.limit]
