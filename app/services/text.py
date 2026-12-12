"""Procesamiento de texto: limpieza y segmentación para síntesis de textos largos."""

from __future__ import annotations

import re

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MANY_NEWLINES = re.compile(r"\n{3,}")
_SPACES = re.compile(r"[ \t]+")
_SENTENCE_END = re.compile(r"(?<=[.!?¡¿…;:])\s+")


def normalize_text(text: str) -> str:
    """Quita caracteres de control, espacios repetidos y saltos de línea excesivos."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS.sub("", text)
    text = "\n".join(_SPACES.sub(" ", line).strip() for line in text.split("\n"))
    text = _MANY_NEWLINES.sub("\n\n", text)
    return text.strip()


def split_into_chunks(text: str, max_chars: int = 300) -> list[str]:
    """Divide el texto en trozos <= max_chars respetando párrafos y oraciones.

    Los modelos locales (p. ej. Chatterbox) generan como máximo ~40 s por llamada,
    así que los textos largos se sintetizan por trozos y luego se concatenan.
    """
    if max_chars < 20:
        raise ValueError("max_chars debe ser >= 20")

    chunks: list[str] = []
    for paragraph in (p.strip() for p in text.split("\n") if p.strip()):
        current = ""
        for sentence in _SENTENCE_END.split(paragraph):
            sentence = sentence.strip()
            if not sentence:
                continue
            # Oración más larga que el máximo: se corta por palabras.
            while len(sentence) > max_chars:
                cut = sentence.rfind(" ", 0, max_chars)
                cut = cut if cut > 0 else max_chars
                if current:
                    chunks.append(current)
                    current = ""
                chunks.append(sentence[:cut].strip())
                sentence = sentence[cut:].strip()
            if not sentence:
                continue
            candidate = f"{current} {sentence}".strip()
            if len(candidate) <= max_chars:
                current = candidate
            else:
                chunks.append(current)
                current = sentence
        if current:
            chunks.append(current)
    return chunks


def speed_to_percent(speed: float) -> str:
    """1.0 -> '+0%', 1.25 -> '+25%', 0.8 -> '-20%' (formato de Edge TTS)."""
    return f"{round((speed - 1.0) * 100):+d}%"
