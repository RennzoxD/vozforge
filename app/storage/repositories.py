"""Repositorios: única capa que conoce SQL. Exponen métodos async (ejecutan en hilos)."""

from __future__ import annotations

import asyncio
from dataclasses import asdict

from app.domain.models import AudioFormat, ClonedVoice, Generation
from app.storage.database import Database


class GenerationRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _row(row) -> Generation:
        data = dict(row)
        data["format"] = AudioFormat(data["format"])
        data["is_preview"] = bool(data["is_preview"])
        return Generation(**data)

    def _add(self, gen: Generation) -> None:
        data = asdict(gen)
        data["format"] = gen.format.value
        cols = ", ".join(data)
        marks = ", ".join(f":{k}" for k in data)
        with self._db.transaction() as conn:
            conn.execute(f"INSERT INTO generations ({cols}) VALUES ({marks})", data)

    def _get(self, gen_id: str) -> Generation | None:
        with self._db.transaction() as conn:
            row = conn.execute("SELECT * FROM generations WHERE id = ?", (gen_id,)).fetchone()
        return self._row(row) if row else None

    def _find_by_cache_key(self, key: str) -> Generation | None:
        with self._db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM generations WHERE cache_key = ? ORDER BY created_at DESC LIMIT 1", (key,)
            ).fetchone()
        return self._row(row) if row else None

    def _list(self, limit: int, offset: int) -> tuple[list[Generation], int]:
        with self._db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM generations WHERE is_preview = 0 ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM generations WHERE is_preview = 0").fetchone()[0]
        return [self._row(r) for r in rows], total

    def _delete(self, gen_id: str) -> None:
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM generations WHERE id = ?", (gen_id,))

    async def add(self, gen: Generation) -> None:
        await asyncio.to_thread(self._add, gen)

    async def get(self, gen_id: str) -> Generation | None:
        return await asyncio.to_thread(self._get, gen_id)

    async def find_by_cache_key(self, key: str) -> Generation | None:
        return await asyncio.to_thread(self._find_by_cache_key, key)

    async def list(self, limit: int = 50, offset: int = 0) -> tuple[list[Generation], int]:
        return await asyncio.to_thread(self._list, limit, offset)

    async def delete(self, gen_id: str) -> None:
        await asyncio.to_thread(self._delete, gen_id)


class ClonedVoiceRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def _add(self, voice: ClonedVoice) -> None:
        data = asdict(voice)
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT INTO cloned_voices (id, name, transcript, audio_file, created_at, size_bytes) "
                "VALUES (:id, :name, :transcript, :audio_file, :created_at, :size_bytes)",
                data,
            )

    def _get(self, voice_id: str) -> ClonedVoice | None:
        with self._db.transaction() as conn:
            row = conn.execute("SELECT * FROM cloned_voices WHERE id = ?", (voice_id,)).fetchone()
        return ClonedVoice(**dict(row)) if row else None

    def _list(self) -> list[ClonedVoice]:
        with self._db.transaction() as conn:
            rows = conn.execute("SELECT * FROM cloned_voices ORDER BY created_at DESC").fetchall()
        return [ClonedVoice(**dict(r)) for r in rows]

    def _delete(self, voice_id: str) -> None:
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM cloned_voices WHERE id = ?", (voice_id,))

    async def add(self, voice: ClonedVoice) -> None:
        await asyncio.to_thread(self._add, voice)

    async def get(self, voice_id: str) -> ClonedVoice | None:
        return await asyncio.to_thread(self._get, voice_id)

    async def list(self) -> list[ClonedVoice]:
        return await asyncio.to_thread(self._list)

    async def delete(self, voice_id: str) -> None:
        await asyncio.to_thread(self._delete, voice_id)
