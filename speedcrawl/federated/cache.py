"""SQLite cache for federated search provider responses."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .config import SearchConfig

SCHEMA = """
CREATE TABLE IF NOT EXISTS search_cache (
    cache_key TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    normalized_query TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_search_cache_expires_at ON search_cache(expires_at);
"""


class SearchCache:
    def __init__(self, config: SearchConfig, path: str | Path | None = None) -> None:
        self.config = config
        self.path = Path(path or os.environ.get("SPEEDCRAWL_CACHE") or Path.home() / ".speedcrawl" / "cache.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=5)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def key(provider: str, query: str, params: dict[str, Any]) -> str:
        payload = provider + "\x00" + query.strip().lower() + "\x00" + json.dumps(params, sort_keys=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> tuple[list[dict[str, Any]], bool] | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT response_json, expires_at, created_at FROM search_cache WHERE cache_key = ?", (key,)
            ).fetchone()
        if row is None:
            return None
        payload, expires_at, created_at = row
        try:
            return json.loads(payload), time.time() > expires_at
        except (TypeError, ValueError):
            return None

    def set(self, key: str, provider: str, query: str, results: list[dict[str, Any]], ttl: int) -> None:
        now = time.time()
        with self._connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO search_cache "
                "(cache_key, provider, normalized_query, response_json, created_at, expires_at, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (key, provider, query.strip().lower(), json.dumps(results), now, now + ttl, "ok"),
            )
