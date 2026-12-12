"""Chatterbox Multilingual (resemble-ai/chatterbox, licencia MIT): clonación de voz
local a partir de unos segundos de audio, 23 idiomas (incluye español).

- Sin muestra de referencia usa su voz por defecto.
- Con una "voz propia" (pestaña Clonar) imita esa voz.
- Añade una marca de agua inaudible (Perth) a cada audio: uso responsable.

Instalación: pip install -r requirements-chatterbox.txt  (descarga ~3 GB la 1.ª vez).
"""

from __future__ import annotations

from typing import Any

from app.core.errors import ValidationError
from app.domain.models import (
    AudioFormat,
    ProviderCapabilities,
    SynthesisJob,
    SynthesisResult,
    Voice,
    VoiceQuery,
)
from app.providers.base import filter_voices
from app.providers.local_base import LocalModelProvider
from app.services.audio import float_array_to_wav
from app.services.text import split_into_chunks

_LANGUAGES = {
    "es": "Español",
    "en": "Inglés",
    "pt": "Portugués",
    "fr": "Francés",
    "it": "Italiano",
    "de": "Alemán",
    "nl": "Neerlandés",
    "pl": "Polaco",
    "ru": "Ruso",
    "tr": "Turco",
    "ar": "Árabe",
    "zh": "Chino",
    "ja": "Japonés",
    "ko": "Coreano",
    "hi": "Hindi",
    "sv": "Sueco",
    "da": "Danés",
    "no": "Noruego",
    "fi": "Finés",
    "el": "Griego",
    "he": "Hebreo",
    "ms": "Malayo",
    "sw": "Suajili",
}
_CHUNK_CHARS = 280  # ~ <40 s de audio por trozo (límite interno del modelo)


class ChatterboxProvider(LocalModelProvider):
    id = "chatterbox"
    name = "Chatterbox (local)"
    description = "Open source (MIT). Clonación de voz en tu PC con 5-20 s de audio, 23 idiomas. Mejor con GPU."
    homepage = "https://github.com/resemble-ai/chatterbox"
    default_voice = "lang:es"
    required_modules = ("chatterbox", "torch", "numpy")
    install_hint = "Instala con: pip install -r requirements-chatterbox.txt"
    enable_flag = "CHATTERBOX_ENABLED"

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            formats=(AudioFormat.WAV,),
            max_chars=5_000,
            voice_cloning=True,
            speed=False,
            temperature=True,
        )

    async def list_voices(self, query: VoiceQuery) -> list[Voice]:
        voices = [
            Voice(
                id=f"lang:{code}",
                name=f"Voz base · {label}",
                provider=self.id,
                language=code,
                description="Usa una voz clonada (pestaña Clonar) para imitar a alguien.",
            )
            for code, label in _LANGUAGES.items()
        ]
        return filter_voices(voices, query)

    def _load_model(self) -> Any:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        model = ChatterboxMultilingualTTS.from_pretrained(device=self._device)
        # Guardamos la voz base: tras usar una voz clonada hay que poder volver a ella.
        self._default_conds = model.conds
        return model

    def _generate(
        self, model: Any, chunks: list[str], language: str, prompt_path: str | None, temperature: float
    ) -> bytes:
        import numpy as np

        if prompt_path is None and getattr(self, "_default_conds", None) is not None:
            model.conds = self._default_conds
        pieces = []
        silence = np.zeros(int(model.sr * 0.25), dtype=np.float32)  # pausa natural entre trozos
        for index, chunk in enumerate(chunks):
            wav = model.generate(
                chunk,
                language_id=language,
                # Las condiciones de voz solo se calculan con el primer trozo; el modelo las reutiliza.
                audio_prompt_path=prompt_path if index == 0 else None,
                temperature=temperature,
            )
            pieces.extend([wav.squeeze(0).cpu().numpy(), silence])
        return float_array_to_wav(np.concatenate(pieces), model.sr)

    async def synthesize(self, job: SynthesisJob) -> SynthesisResult:
        model = await self.get_model()
        voice_id = job.voice_id or self.default_voice
        language = (job.language or voice_id.removeprefix("lang:")).split("-")[0].lower()
        if language not in _LANGUAGES:
            raise ValidationError(f"Idioma no soportado por Chatterbox: {language}")

        prompt_path = None
        if job.references:
            ref = job.references[0]
            if not ref.path:
                raise ValidationError("La voz clonada no tiene archivo de referencia en disco.")
            prompt_path = str(ref.path)

        chunks = split_into_chunks(job.text, _CHUNK_CHARS)
        temperature = job.options.temperature if job.options.temperature is not None else 0.8
        audio = await self.run_inference(self._generate, model, chunks, language, prompt_path, temperature)
        return SynthesisResult(audio=audio, format=AudioFormat.WAV)
