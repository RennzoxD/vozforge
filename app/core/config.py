"""Configuración centralizada (12-factor): todo se lee de variables de entorno / .env.

Nunca escribas claves en el código. Copia `.env.example` a `.env` y rellénalo.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Aplicación -------------------------------------------------------
    app_name: str = "VozForge"
    environment: Literal["development", "production", "test"] = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "INFO"
    open_browser: bool = False
    data_dir: Path = BASE_DIR / "data"
    web_dir: Path = BASE_DIR / "web"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://127.0.0.1:8000", "http://localhost:8000"])

    # --- Límites y seguridad ---------------------------------------------
    max_text_chars: int = Field(default=5000, ge=1, le=100_000)
    max_upload_mb: int = Field(default=15, ge=1, le=200)
    rate_limit_per_minute: int = Field(default=30, ge=1)
    default_provider: str = "edge"
    http_timeout_seconds: float = 180.0

    # --- Fish Audio (nube) -----------------------------------------------
    fish_api_key: SecretStr | None = None
    fish_model: str = "s2.1-pro-free"
    fish_base_url: str = "https://api.fish.audio"

    # --- ElevenLabs (nube) -----------------------------------------------
    elevenlabs_api_key: SecretStr | None = None
    elevenlabs_model: str = "eleven_multilingual_v2"
    elevenlabs_base_url: str = "https://api.elevenlabs.io"

    # --- Modelos locales (opcionales, requieren instalar extras) ----------
    kokoro_enabled: bool = False
    chatterbox_enabled: bool = False
    local_device: str = "cpu"  # cpu | cuda | mps

    @field_validator("fish_api_key", "elevenlabs_api_key", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        """Una línea `FISH_API_KEY=` vacía en el .env equivale a "no configurada"."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def audio_dir(self) -> Path:
        return self.data_dir / "audio"

    @property
    def voices_dir(self) -> Path:
        return self.data_dir / "voices"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "vozforge.db"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.audio_dir, self.voices_dir):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
