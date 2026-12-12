"""SQLite: cero configuración, un solo archivo, ideal para una app local.

Las migraciones son una lista ordenada de sentencias; `PRAGMA user_version`
guarda cuál se aplicó por última vez (sin dependencias extra como Alembic).
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS: tuple[str, ...] = (
    # v1
    """
    CREATE TABLE IF NOT EXISTS generations (
        id               TEXT PRIMARY KEY,
        created_at       TEXT NOT NULL,
        provider         TEXT NOT NULL,
        voice_id         TEXT,
        voice_name       TEXT,
        text             TEXT NOT NULL,
        format           TEXT NOT NULL,
        audio_file       TEXT NOT NULL,
        subtitles_file   TEXT,
        size_bytes       INTEGER NOT NULL,
        cache_key        TEXT NOT NULL,
        cloned_voice_id  TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_generations_created ON generations(created_at DESC);
    CREATE INDEX IF NOT EXISTS idx_generations_cache   ON generations(cache_key);

    CREATE TABLE IF NOT EXISTS cloned_voices (
        id          TEXT PRIMARY KEY,
        name        TEXT NOT NULL,
        transcript  TEXT NOT NULL,
        audio_file  TEXT NOT NULL,
        created_at  TEXT NOT NULL,
        size_bytes  INTEGER NOT NULL
    );
    """,
    # v2: muestras del probador de voces (se guardan para la caché, pero no se listan)
    """
    ALTER TABLE generations ADD COLUMN is_preview INTEGER NOT NULL DEFAULT 0;
    """,
)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")

    def migrate(self) -> None:
        with self.transaction() as conn:
            current = conn.execute("PRAGMA user_version").fetchone()[0]
            for version, script in enumerate(MIGRATIONS, start=1):
                if version > current:
                    conn.executescript(script)
                    conn.execute(f"PRAGMA user_version = {version}")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def close(self) -> None:
        with self._lock:
            self._conn.close()
