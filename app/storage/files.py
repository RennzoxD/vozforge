"""Almacenamiento de archivos. Los nombres son siempre generados por el servidor
(UUID + extensión), así que no hay riesgo de path traversal con nombres del usuario."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

from app.core.errors import NotFoundError

_SAFE_NAME = re.compile(r"^[a-f0-9]{32}(\.[a-z0-9]{2,5})+$")


class FileStorage:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, name: str) -> Path:
        if not _SAFE_NAME.match(name):
            raise NotFoundError("Archivo no encontrado.")
        return self.root / name

    def exists(self, name: str) -> bool:
        try:
            return self.path(name).is_file()
        except NotFoundError:
            return False

    async def write(self, name: str, data: bytes | str) -> Path:
        path = self.path(name)
        if isinstance(data, str):
            await asyncio.to_thread(path.write_text, data, encoding="utf-8")
        else:
            await asyncio.to_thread(path.write_bytes, data)
        return path

    async def read(self, name: str) -> bytes:
        path = self.path(name)
        if not path.is_file():
            raise NotFoundError("Archivo no encontrado.")
        return await asyncio.to_thread(path.read_bytes)

    async def delete(self, name: str | None) -> None:
        if name and self.exists(name):
            await asyncio.to_thread(self.path(name).unlink)
