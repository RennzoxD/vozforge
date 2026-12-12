from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import Container, get_container
from app.api.mappers import provider_out, voice_out
from app.api.schemas import ProviderOut, VoiceOut
from app.core.errors import ValidationError
from app.domain.models import VoiceQuery

router = APIRouter(prefix="/api/providers", tags=["Proveedores"])


@router.get("", response_model=list[ProviderOut], summary="Lista los motores de voz y su estado")
async def list_providers(c: Container = Depends(get_container)) -> list[ProviderOut]:
    providers = [provider_out(p.info()) for p in c.registry.all()]
    for out in providers:  # el límite efectivo es el menor entre el proveedor y MAX_TEXT_CHARS
        out.capabilities.max_chars = min(out.capabilities.max_chars, c.settings.max_text_chars)
    return providers


@router.get("/{provider_id}/voices", response_model=list[VoiceOut], summary="Busca voces de un proveedor")
async def list_voices(
    provider_id: str,
    q: str | None = Query(None, max_length=100, description="Texto a buscar"),
    language: str | None = Query(None, max_length=10, examples=["es", "es-PE", "en"]),
    mine: bool = Query(False, description="Solo tus voces (Fish Audio)"),
    limit: int = Query(60, ge=1, le=500),
    c: Container = Depends(get_container),
) -> list[VoiceOut]:
    provider = c.registry.get_available(provider_id)
    voices = await provider.list_voices(VoiceQuery(text=q, language=language, mine=mine, limit=limit))
    return [voice_out(v) for v in voices]


@router.get("/{provider_id}/account", summary="Créditos / cuota del proveedor")
async def account(provider_id: str, c: Container = Depends(get_container)) -> dict[str, Any]:
    provider = c.registry.get_available(provider_id)
    if not provider.capabilities().account_info:
        raise ValidationError(f"{provider.name} no tiene información de cuenta.")
    return await provider.account_info()
