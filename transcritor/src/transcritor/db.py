"""Persistencia SQLite do Transcritor (thread-safe com lock)."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS eventos (
    event_id TEXT PRIMARY KEY,
    camera TEXT NOT NULL,
    start_time REAL NOT NULL,
    end_time REAL NOT NULL,
    status TEXT NOT NULL,
    error TEXT,
    processed_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS falas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    camera TEXT NOT NULL,
    start_time REAL NOT NULL,
    end_time REAL NOT NULL,
    dia TEXT NOT NULL,
    h TEXT NOT NULL,
    texto TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_falas_dia ON falas(dia);
CREATE INDEX IF NOT EXISTS idx_falas_tempos ON falas(start_time, end_time);
CREATE TABLE IF NOT EXISTS resumos (
    dia TEXT PRIMARY KEY,
    resumo TEXT NOT NULL,
    falas INTEGER NOT NULL,
    generated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS fofocas (
    dia TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    generated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False, timeout=30)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA busy_timeout=30000")
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # meta -----------------------------------------------------------------
    def get_meta(self, chave: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT valor FROM meta WHERE chave = ?", (chave,)
            ).fetchone()
            return str(row["valor"]) if row is not None else None

    def set_meta(self, chave: str, valor: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO meta (chave, valor) VALUES (?, ?) "
                "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
                (chave, str(valor)),
            )
            self._conn.commit()

    # eventos --------------------------------------------------------------
    def event_exists(self, event_id: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM eventos WHERE event_id = ?", (event_id,)
            ).fetchone()
            return row is not None

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM eventos WHERE event_id = ?", (event_id,)
            ).fetchone()
            return dict(row) if row is not None else None

    def record_event(
        self,
        event_id: str,
        camera: str,
        start_time: float,
        end_time: float,
        status: str,
        processed_at: float,
        error: str | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO eventos "
                "(event_id, camera, start_time, end_time, status, error, processed_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(event_id) DO UPDATE SET "
                "camera = excluded.camera, start_time = excluded.start_time, "
                "end_time = excluded.end_time, status = excluded.status, "
                "error = excluded.error, processed_at = excluded.processed_at",
                (event_id, camera, start_time, end_time, status, error, processed_at),
            )
            self._conn.commit()

    # falas ----------------------------------------------------------------
    def insert_fala(
        self,
        event_id: str,
        camera: str,
        start_time: float,
        end_time: float,
        dia: str,
        h: str,
        texto: str,
        created_at: float,
    ) -> int:
        with self._lock:
            cursor = self._conn.execute(
                "INSERT INTO falas "
                "(event_id, camera, start_time, end_time, dia, h, texto, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (event_id, camera, start_time, end_time, dia, h, texto, created_at),
            )
            self._conn.commit()
            return int(cursor.lastrowid)

    def latest_fala(self) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM falas ORDER BY start_time DESC, id DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row is not None else None

    def falas_for_dia(self, dia: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM falas WHERE dia = ? ORDER BY start_time ASC, id ASC",
                (dia,),
            ).fetchall()
            return [dict(row) for row in rows]

    def falas_since(self, desde_dia: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM falas WHERE dia >= ? ORDER BY start_time ASC, id ASC",
                (desde_dia,),
            ).fetchall()
            return [dict(row) for row in rows]

    def candidate_falas(
        self, start_time: float, end_time: float, window_seconds: int
    ) -> list[dict[str, Any]]:
        """Falas com intervalo sobreposto ou inicio a <= window_seconds."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, texto, start_time, end_time FROM falas "
                "WHERE (start_time <= ? AND end_time >= ?) "
                "   OR ABS(start_time - ?) <= ? "
                "ORDER BY start_time ASC, id ASC",
                (end_time, start_time, start_time, window_seconds),
            ).fetchall()
            return [dict(row) for row in rows]

    # resumos --------------------------------------------------------------
    def get_resumo(self, dia: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM resumos WHERE dia = ?", (dia,)
            ).fetchone()
            return dict(row) if row is not None else None

    def insert_resumo(
        self, dia: str, resumo: str, falas: int, generated_at: float
    ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO resumos (dia, resumo, falas, generated_at) "
                "VALUES (?, ?, ?, ?)",
                (dia, resumo, int(falas), generated_at),
            )
            self._conn.commit()

    def list_resumos(self, desde_dia: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM resumos WHERE dia >= ? ORDER BY dia DESC",
                (desde_dia,),
            ).fetchall()
            return [dict(row) for row in rows]

    # fofocas --------------------------------------------------------------
    def get_fofoca(self, dia: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM fofocas WHERE dia = ?", (dia,)
            ).fetchone()
            return dict(row) if row is not None else None

    def insert_fofoca(self, dia: str, payload_json: str, generated_at: float) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO fofocas (dia, payload, generated_at) "
                "VALUES (?, ?, ?)",
                (dia, payload_json, generated_at),
            )
            self._conn.commit()

    def latest_fofoca(self) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM fofocas ORDER BY dia DESC LIMIT 1"
            ).fetchone()
            return str(row["payload"]) if row is not None else None
