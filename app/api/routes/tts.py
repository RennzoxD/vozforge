from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import FileResponse

from app.api.deps import Container, enforce_rate_limit, get_container
from app.api.mappers import generation_out
from app.api.schemas import HistoryResponse, SynthesizeRequest, SynthesizeResponse
from app.core.errors import NotFoundError
from app.domain.models import SynthesisOptions
from app.services.tts_service import SynthesizeCommand

router = APIRouter(prefix="/api", tags=["Texto a voz"])


@router.post(
    "/tts",
    response_model=SynthesizeResponse,
    dependencies=[Depends(enforce_rate_limit)],
    summary="Convierte texto en voz",
)
async def synthesize(body: SynthesizeRequest, c: Container = Depends(get_container)) -> SynthesizeResponse:
    outcome = await c.tts.synthesize(
        SynthesizeCommand(
            text=body.text,
            provider_id=body.provider,
            voice_id=body.voice_id,
            voice_name=body.voice_name,
            cloned_voice_id=body.cloned_voice_id,
            language=body.language,
            preview=body.preview,
            options=SynthesisOptions(
                speed=body.speed,
                pitch=body.pitch,
                volume=body.volume,
                temperature=body.temperature,
                format=body.format,
                subtitles=body.subtitles,
            ),
        )
    )
    return SynthesizeResponse(
        generation=generation_out(outcome.generation),
        cached=outcome.cached,
        elapsed_ms=outcome.elapsed_ms,
        notes=list(outcome.notes),
    )


@router.get("/generations", response_model=HistoryResponse, summary="Historial de audios generados")
async def history(
    limit: int = Query(30, ge=1, le=200),
    offset: int = Query(0, ge=0),
    c: Container = Depends(get_container),
) -> HistoryResponse:
    items, total = await c.tts.history(limit, offset)
    return HistoryResponse(items=[generation_out(g) for g in items], total=total)


@router.get("/generations/{gen_id}/audio", summary="Descarga/reproduce el audio")
async def get_audio(gen_id: str, download: bool = False, c: Container = Depends(get_container)) -> FileResponse:
    gen = await c.tts.get(gen_id)
    path = c.tts.file_path(gen.audio_file)
    filename = f"vozforge-{gen.created_at[:10]}-{gen.id[:8]}.{gen.format.extension}"
    return FileResponse(
        path,
        media_type=gen.format.media_type,
        filename=filename,
        content_disposition_type="attachment" if download else "inline",
    )


@router.get("/generations/{gen_id}/subtitles", summary="Descarga los subtítulos .srt")
async def get_subtitles(gen_id: str, c: Container = Depends(get_container)) -> FileResponse:
    gen = await c.tts.get(gen_id)
    if not gen.subtitles_file:
        raise NotFoundError("Esta generación no tiene subtítulos.")
    return FileResponse(
        c.tts.file_path(gen.subtitles_file),
        media_type="application/x-subrip",
        filename=f"vozforge-{gen.id[:8]}.srt",
    )


@router.delete("/generations/{gen_id}", status_code=204, summary="Elimina una generación")
async def delete_generation(gen_id: str, c: Container = Depends(get_container)) -> Response:
    await c.tts.delete(gen_id)
    return Response(status_code=204)
