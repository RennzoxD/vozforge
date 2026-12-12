"""Utilidades de audio sin dependencias pesadas (solo librería estándar)."""

from __future__ import annotations

import io
import wave


def pcm16_to_wav(pcm: bytes, sample_rate: int, channels: int = 1) -> bytes:
    """Envuelve PCM 16-bit little-endian crudo en un contenedor WAV."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)
    return buffer.getvalue()


def float_array_to_wav(samples, sample_rate: int) -> bytes:  # samples: numpy.ndarray
    """Convierte un array float32 [-1, 1] (salida de modelos locales) en WAV 16-bit."""
    import numpy as np  # import diferido: numpy solo es necesario para motores locales

    clipped = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
    pcm = (clipped * 32767.0).astype("<i2").tobytes()
    return pcm16_to_wav(pcm, sample_rate)
