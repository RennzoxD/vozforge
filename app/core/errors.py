"""Jerarquía de errores de dominio.

Las capas internas lanzan estas excepciones; la capa HTTP las traduce a
respuestas JSON uniformes: {"error": {"code": ..., "message": ...}}.
"""

from __future__ import annotations


class AppError(Exception):
    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class UnsupportedMediaError(AppError):
    status_code = 415
    code = "unsupported_media"


class RateLimitError(AppError):
    status_code = 429
    code = "rate_limited"


class ProviderUnavailableError(AppError):
    status_code = 503
    code = "provider_unavailable"


class ProviderAuthError(AppError):
    """La API key del proveedor falta o es inválida."""

    status_code = 401
    code = "provider_auth"


class ProviderQuotaError(AppError):
    """Sin créditos / cuota agotada en el proveedor."""

    status_code = 402
    code = "provider_quota"


class ProviderRequestError(AppError):
    """Fallo genérico al hablar con el proveedor (red, 5xx, respuesta inesperada)."""

    status_code = 502
    code = "provider_error"
