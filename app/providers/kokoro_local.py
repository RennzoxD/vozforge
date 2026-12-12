"""Kokoro-82M (hexgrad/Kokoro-82M, Apache 2.0): modelo pequeño (82M parámetros),
rápido incluso en CPU y de muy buena calidad. Corre 100 % local.

Instalación: pip install -r requirements-kokoro.txt  (+ espeak-ng para español).
"""

from __future__ import annotations

import threading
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

SAMPLE_RATE = 24_000
REPO_ID = "hexgrad/Kokoro-82M"

# Prefijo de la voz -> código de idioma de Kokoro y locale legible.
_LANGS = {
    "a": ("a", "en-US"),
    "b": ("b", "en-GB"),
    "e": ("e", "es"),
    "f": ("f", "fr"),
    "h": ("h", "hi"),
    "i": ("i", "it"),
    "j": ("j", "ja"),
    "p": ("p", "pt-BR"),
    "z": ("z", "zh"),
}

_VOICES: tuple[tuple[str, str], ...] = (
    ("ef_dora", "Dora"),
    ("em_alex", "Alex"),
    ("em_santa", "Santa"),
    ("af_heart", "Heart"),
    ("af_bella", "Bella"),
    ("af_nicole", "Nicole"),
    ("af_sarah", "Sarah"),
    ("am_michael", "Michael"),
    ("am_fenrir", "Fenrir"),
    ("am_puck", "Puck"),
    ("bf_emma", "Emma"),
    ("bf_isabella", "Isabella"),
    ("bm_george", "George"),
    ("bm_fable", "Fable"),
    ("ff_siwis", "Siwis"),
    ("if_sara", "Sara"),
    ("im_nicola", "Nicola"),
    ("pf_dora", "Dora PT"),
    ("pm_alex", "Alex PT"),
    ("jf_alpha", "Alpha JA"),
    ("zf_xiaobei", "Xiaobei"),
    ("hf_alpha", "Alpha HI"),
)


class KokoroProvider(LocalModelProvider):
    id = "kokoro"
    name = "Kokoro-82M (local)"
    description = (
        "Open source (Apache 2.0). Corre en tu PC, gratis e ilimitado, rápido en CPU. 9 idiomas incl. español."
    )
    homepage = "https://huggingface.co/hexgrad/Kokoro-82M"
    default_voice = "ef_dora"
    required_modules = ("kokoro", "soundfile", "numpy")
    install_hint = "Instala con: pip install -r requirements-kokoro.txt"
    enable_flag = "KOKORO_ENABLED"

    def __init__(self, enabled: bool, device: str = "cpu") -> None:
        super().__init__(enabled, device)
        self._pipelines: dict[str, Any] = {}
        self._pipelines_lock = threading.Lock()

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(formats=(AudioFormat.WAV,), max_chars=20_000, speed=True)

    async def list_voices(self, query: VoiceQuery) -> list[Voice]:
        voices = [
            Voice(
                id=voice_id,
                name=f"{label} ({_LANGS[voice_id[0]][1]})",
                provider=self.id,
                language=_LANGS[voice_id[0]][1],
                gender="Female" if voice_id[1] == "f" else "Male",
            )
            for voice_id, label in _VOICES
        ]
        return filter_voices(voices, query)

    def _load_model(self) -> Any:
        from kokoro import KModel

        return KModel(repo_id=REPO_ID).to(self._device).eval()

    def _pipeline_for(self, voice_id: str) -> Any:
        from kokoro import KPipeline

        lang_code = _LANGS.get(voice_id[:1], ("a", ""))[0]
        with self._pipelines_lock:
            if lang_code not in self._pipelines:
                self._pipelines[lang_code] = KPipeline(lang_code=lang_code, model=False, repo_id=REPO_ID)
            return self._pipelines[lang_code]

    def _generate(self, model: Any, text: str, voice_id: str, speed: float) -> bytes:
        import numpy as np

        pipeline = self._pipeline_for(voice_id)
        pieces = []
        for result in pipeline(text, voice=voice_id, speed=speed, split_pattern=r"\n+", model=model):
            audio = result.audio if hasattr(result, "audio") else result[2]
            if audio is None:
                continue
            pieces.append(audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio))
        if not pieces:
            raise ValidationError("Kokoro no generó audio para este texto.")
        return float_array_to_wav(np.concatenate(pieces), SAMPLE_RATE)

    async def synthesize(self, job: SynthesisJob) -> SynthesisResult:
        model = await self.get_model()
        voice_id = job.voice_id or self.default_voice
        if voice_id[:1] not in _LANGS:
            raise ValidationError(f"Voz de Kokoro desconocida: {voice_id}")
        audio = await self.run_inference(self._generate, model, job.text, voice_id, job.options.speed)
        return SynthesisResult(audio=audio, format=AudioFormat.WAV)
