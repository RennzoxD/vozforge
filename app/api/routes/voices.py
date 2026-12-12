from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import Container, enforce_rate_limit, get_container
from app.api.mappers import cloned_voice_out
from app.api.schemas import ClonedVoiceOut
from app.core.errors import ValidationError

router = APIRouter(prefix="/api/voices", tags=["Voces clonadas"])


@router.get("", response_model=list[ClonedVoiceOut], summary="Lista tus voces propias")
async def list_cloned(c: Container = Depends(get_container)) -> list[ClonedVoiceOut]:
    return [cloned_voice_out(v) for v in await c.voices.list()]


@router.post(
    "",
    response_model=ClonedVoiceOut,
    status_code=201,
    dependencies=[Depends(enforce_rate_limit)],
    summary="Guarda una muestra de voz para clonar",
)
async def create_cloned(
    name: str = Form(..., max_length=60),
    transcript: str = Form("", max_length=1000),
    consent: bool = Form(False),
    audio: UploadFile = File(..., description="10-30 s de voz clara (WAV/MP3/FLAC/OGG/M4A/WEBM)"),
    c: Container = Depends(get_container),
) -> ClonedVoiceOut:
    max_bytes = c.settings.max_upload_bytes
    data = await audio.read(max_bytes + 1)  # nunca leemos más de lo permitido
    if len(data) > max_bytes:
        raise ValidationError(f"El audio supera el máximo de {c.settings.max_upload_mb} MB.")
    voice = await c.voices.create(name=name, transcript=transcript, audio=data, consent=consent)
    return cloned_voice_out(voice)


@router.get("/{voice_id}/audio", summary="Escucha la muestra de referencia")
async def cloned_audio(voice_id: str, c: Container = Depends(get_container)) -> FileResponse:
    voice = await c.voices.get(voice_id)
    return FileResponse(c.voices.audio_path(voice))


@router.delete("/{voice_id}", status_code=204, summary="Elimina una voz propia")
async def delete_cloned(voice_id: str, c: Container = Depends(get_container)) -> Response:
    await c.voices.delete(voice_id)
    return Response(status_code=204)
