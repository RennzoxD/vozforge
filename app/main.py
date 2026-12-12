"""Punto de entrada: `uvicorn app.main:app` o `python -m app`.

Usa el patrón *application factory*: `create_app()` recibe la configuración y,
opcionalmente, un registro de proveedores (los tests inyectan proveedores falsos).
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.deps import Container
from app.api.middleware import RequestContextMiddleware
from app.api.routes import health, providers, tts, voices
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.core.security import RateLimiter
from app.providers.registry import ProviderRegistry, build_default_registry
from app.services.tts_service import TTSService
from app.services.voice_service import VoiceService
from app.storage.database import Database
from app.storage.files import FileStorage
from app.storage.repositories import ClonedVoiceRepository, GenerationRepository

logger = logging.getLogger("vozforge")


def create_app(settings: Settings | None = None, registry: ProviderRegistry | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.ensure_dirs()
        db = Database(settings.db_path)
        db.migrate()
        http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.http_timeout_seconds, connect=15.0),
            headers={"User-Agent": f"VozForge/{__version__}"},
            follow_redirects=True,
        )
        reg = registry or build_default_registry(settings, http_client)
        voice_service = VoiceService(
            ClonedVoiceRepository(db), FileStorage(settings.voices_dir), settings.max_upload_bytes
        )
        app.state.container = Container(
            settings=settings,
            registry=reg,
            tts=TTSService(settings, reg, GenerationRepository(db), FileStorage(settings.audio_dir), voice_service),
            voices=voice_service,
            rate_limiter=RateLimiter(settings.rate_limit_per_minute),
        )
        ready = [p.id for p in reg.all() if p.availability()[0]]
        logger.info(
            "%s v%s listo en http://%s:%s  | motores activos: %s",
            settings.app_name,
            __version__,
            settings.host,
            settings.port,
            ", ".join(ready),
        )
        try:
            yield
        finally:
            await reg.aclose()
            await http_client.aclose()
            db.close()

    app = FastAPI(
        title=f"{settings.app_name} API",
        version=__version__,
        description="Texto a voz multi-motor: Edge TTS, Fish Audio, ElevenLabs, Kokoro y Chatterbox.",
        lifespan=lifespan,
    )

    # --- Middlewares ---------------------------------------------------
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Request-ID"],
    )

    # --- Manejo uniforme de errores -------------------------------------
    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.warning("%s: %s", exc.code, exc.message)
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message}})

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "validation_error", "message": f"{field}: {first.get('msg', 'inválido')}"}},
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Error no controlado")
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "Error interno. Revisa la consola del servidor."}},
        )

    # --- Rutas ---------------------------------------------------------
    for router in (health.router, providers.router, tts.router, voices.router):
        app.include_router(router)

    # Frontend estático (se monta al final para no tapar /api ni /docs)
    if settings.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.web_dir, html=True), name="web")

    return app


app = create_app()
