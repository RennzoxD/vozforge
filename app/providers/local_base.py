"""Base para motores que corren en TU computadora (sin internet, sin límites, sin costo).

- Importación diferida: torch/kokoro/chatterbox solo se cargan si los activas.
- Carga perezosa del modelo: se descarga/carga la primera vez que generas.
- Un candado serializa la inferencia (los modelos no son thread-safe y la RAM es finita).
"""

from __future__ import annotations

import asyncio
import importlib.util
from typing import Any, ClassVar

from app.core.errors import ProviderUnavailableError
from app.providers.base import TTSProvider


class LocalModelProvider(TTSProvider):
    is_local = True
    required_modules: ClassVar[tuple[str, ...]] = ()
    install_hint: ClassVar[str] = ""
    enable_flag: ClassVar[str] = ""

    def __init__(self, enabled: bool, device: str = "cpu") -> None:
        self._enabled = enabled
        self._device = device
        self._model: Any = None
        self._load_lock = asyncio.Lock()
        self._infer_lock = asyncio.Lock()

    def availability(self) -> tuple[bool, str | None]:
        if not self._enabled:
            return False, f"Desactivado. Pon {self.enable_flag}=true en .env. {self.install_hint}"
        missing = [m for m in self.required_modules if importlib.util.find_spec(m) is None]
        if missing:
            return False, f"Faltan paquetes ({', '.join(missing)}). {self.install_hint}"
        return True, None

    def _ensure_available(self) -> None:
        available, reason = self.availability()
        if not available:
            raise ProviderUnavailableError(f"{self.name}: {reason}")

    def _load_model(self) -> Any:  # se ejecuta en un hilo aparte
        raise NotImplementedError

    async def get_model(self) -> Any:
        self._ensure_available()
        if self._model is None:
            async with self._load_lock:
                if self._model is None:
                    self._model = await asyncio.to_thread(self._load_model)
        return self._model

    async def run_inference(self, fn, *args, **kwargs):
        async with self._infer_lock:
            return await asyncio.to_thread(fn, *args, **kwargs)

    async def aclose(self) -> None:
        self._model = None
