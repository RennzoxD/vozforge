from __future__ import annotations

from fastapi import APIRouter, Depends

from app import __version__
from app.api.deps import Container, get_container
from app.api.schemas import HealthOut

router = APIRouter(prefix="/api", tags=["Sistema"])


@router.get("/health", response_model=HealthOut, summary="Estado del servicio")
async def health(c: Container = Depends(get_container)) -> HealthOut:
    available = [p.id for p in c.registry.all() if p.availability()[0]]
    return HealthOut(status="ok", app=c.settings.app_name, version=__version__, providers_available=available)
