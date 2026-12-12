"""Traducción de respuestas HTTP de proveedores a errores de dominio."""

from __future__ import annotations

import httpx

from app.core.errors import (
    AppError,
    ProviderAuthError,
    ProviderQuotaError,
    ProviderRequestError,
    RateLimitError,
    ValidationError,
)


def _extract_message(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return (response.text or "").strip()[:300] or response.reason_phrase
    if isinstance(data, dict):
        detail = data.get("detail", data)
        if isinstance(detail, dict):
            return str(detail.get("message") or detail.get("status") or detail)
        return str(data.get("message") or detail)
    if isinstance(data, list) and data:  # errores 422 tipo [{loc, msg}]
        first = data[0]
        if isinstance(first, dict):
            return f"{'.'.join(map(str, first.get('loc', [])))}: {first.get('msg', first)}"
    return str(data)[:300]


def raise_for_provider(response: httpx.Response, provider_name: str) -> None:
    if response.is_success:
        return
    message = _extract_message(response)
    status = response.status_code
    lowered = message.lower()

    error: AppError
    if status == 402 or "quota" in lowered or "credit" in lowered or "insufficient" in lowered:
        error = ProviderQuotaError(f"{provider_name}: sin créditos o cuota agotada ({message}).")
    elif status in (401, 403):
        error = ProviderAuthError(f"{provider_name}: API key inválida o sin permisos ({message}).")
    elif status == 429:
        error = RateLimitError(f"{provider_name}: límite de solicitudes alcanzado, espera un momento.")
    elif status in (400, 422):
        error = ValidationError(f"{provider_name} rechazó la solicitud: {message}")
    elif status == 404:
        error = ValidationError(f"{provider_name}: recurso no encontrado (¿ID de voz correcto?).")
    else:
        error = ProviderRequestError(f"{provider_name} respondió {status}: {message}")
    raise error


async def send(client: httpx.AsyncClient, provider_name: str, method: str, url: str, **kwargs) -> httpx.Response:
    """Envía la petición convirtiendo errores de red en errores de dominio."""
    try:
        response = await client.request(method, url, **kwargs)
    except httpx.TimeoutException as exc:
        raise ProviderRequestError(f"{provider_name}: tiempo de espera agotado.") from exc
    except httpx.HTTPError as exc:
        raise ProviderRequestError(f"{provider_name}: error de red ({exc}).") from exc
    raise_for_provider(response, provider_name)
    return response
