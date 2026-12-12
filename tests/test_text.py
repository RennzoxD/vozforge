import pytest

from app.core.errors import RateLimitError, UnsupportedMediaError
from app.core.security import RateLimiter, detect_audio_format
from app.services.audio import pcm16_to_wav
from app.services.text import normalize_text, speed_to_percent, split_into_chunks
from tests.conftest import make_wav


def test_normalize_removes_noise():
    raw = "  Hola\t\tmundo \r\n\r\n\r\n\r\nAdiós\x00  "
    assert normalize_text(raw) == "Hola mundo\n\nAdiós"


def test_split_respects_limit_and_keeps_all_text():
    text = "Primera oración corta. " * 30 + "\nSegundo párrafo aquí."
    chunks = split_into_chunks(text, max_chars=100)
    assert all(len(c) <= 100 for c in chunks)
    assert " ".join(chunks).replace("  ", " ").count("Primera") == 30
    assert chunks[-1] == "Segundo párrafo aquí."


def test_split_cuts_very_long_sentence_by_words():
    text = "palabra " * 100
    chunks = split_into_chunks(text.strip(), max_chars=50)
    assert all(0 < len(c) <= 50 for c in chunks)
    assert sum(c.count("palabra") for c in chunks) == 100


@pytest.mark.parametrize(("speed", "expected"), [(1.0, "+0%"), (1.25, "+25%"), (0.8, "-20%"), (2.0, "+100%")])
def test_speed_to_percent(speed, expected):
    assert speed_to_percent(speed) == expected


def test_detect_audio_format():
    assert detect_audio_format(make_wav()) == "wav"
    assert detect_audio_format(b"ID3\x04" + b"\x00" * 20) == "mp3"
    assert detect_audio_format(b"\xff\xfb\x90" + b"\x00" * 20) == "mp3"
    assert detect_audio_format(b"OggS" + b"\x00" * 20) == "ogg"
    with pytest.raises(UnsupportedMediaError):
        detect_audio_format(b"<html>not audio</html>")


def test_pcm_to_wav_has_valid_header():
    wav = pcm16_to_wav(b"\x00\x00" * 100, 24_000)
    assert wav[:4] == b"RIFF" and wav[8:12] == b"WAVE"


def test_rate_limiter_blocks_after_limit():
    limiter = RateLimiter(max_requests=2, window_seconds=60)
    limiter.check("ip")
    limiter.check("ip")
    with pytest.raises(RateLimitError):
        limiter.check("ip")
    limiter.check("otra-ip")  # cada cliente tiene su propio contador
