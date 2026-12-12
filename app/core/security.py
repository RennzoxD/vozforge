"""Utilidades de seguridad: rate limiting y validación de audio subido."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from app.core.errors import RateLimitError, UnsupportedMediaError


class RateLimiter:
    """Ventana deslizante en memoria, por clave (IP del cliente).

    Suficiente para una app local o una sola instancia. En producción con varias
    réplicas se reemplazaría por Redis (misma interfaz).
    """

    def __init__(self, max_requests: int, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.max_requests:
                retry = int(self.window - (now - hits[0])) + 1
                raise RateLimitError(f"Demasiadas solicitudes. Intenta de nuevo en {retry} s.")
            hits.append(now)


# Firmas (magic bytes) de los formatos de audio aceptados para clonación.
_AUDIO_SIGNATURES: tuple[tuple[str, int, bytes], ...] = (
    ("wav", 8, b"WAVE"),  # RIFF....WAVE
    ("flac", 0, b"fLaC"),
    ("ogg", 0, b"OggS"),
    ("mp3", 0, b"ID3"),
    ("m4a", 4, b"ftyp"),
    ("webm", 0, b"\x1a\x45\xdf\xa3"),
)


def detect_audio_format(data: bytes) -> str:
    """Devuelve la extensión del audio según su contenido (no según el nombre)."""
    for ext, offset, signature in _AUDIO_SIGNATURES:
        if data[offset : offset + len(signature)] == signature:
            return ext
    # MP3 sin etiqueta ID3: comienza con un frame sync 0xFFE
    if len(data) > 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return "mp3"
    raise UnsupportedMediaError("Formato de audio no soportado. Usa WAV, MP3, FLAC, OGG, M4A o WEBM.")
