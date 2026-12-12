"""Logging estructurado sencillo (una línea por evento, fácil de leer y de parsear)."""

from __future__ import annotations

import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
    # Silenciamos librerías ruidosas
    for noisy in ("httpx", "httpcore", "aiohttp", "multipart"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
