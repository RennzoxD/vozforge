"""Contenedor de dependencias e inyección en los endpoints (FastAPI Depends)."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from app.core.config import Settings
from app.core.security import RateLimiter
from app.providers.registry import ProviderRegistry
from app.services.tts_service import TTSService
from app.services.voice_service import VoiceService


@dataclass
class Container:
    settings: Settings
    registry: ProviderRegistry
    tts: TTSService
    voices: VoiceService
    rate_limiter: RateLimiter


def get_container(request: Request) -> Container:
    return request.app.state.container


def client_key(request: Request) -> str:
    return request.client.host if request.client else "anonymous"


def enforce_rate_limit(request: Request) -> None:
    get_container(request).rate_limiter.check(client_key(request))
