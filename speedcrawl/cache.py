"""Tiny SQLite cache so repeated scrapes don't hit the network again.

No extra dependency: sqlite3 ships with Python.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


def default_cache_path() -> Path:
    """Cache location, overridable with the SPEEDCRAWL_CACHE env var."""
    override = os.environ.get("SPEEDCRAWL_CACHE")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".speedcrawl" / "cache.sqlite3"


class Cache:
    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else default_cache_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scrape_cache (
                    url_hash   TEXT PRIMARY KEY,
                    url        TEXT NOT NULL,
                    payload    TEXT NOT NULL,
                    fetched_at REAL NOT NULL
                )
                """
            )

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Transaction that also closes the connection (avoids ResourceWarning)."""
        conn = sqlite3.connect(self.path)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def key(url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()

    def get(self, url: str, ttl: float, prefix: str = "") -> dict[str, Any] | None:
        """Return cached payload, or None if missing/expired.

        ttl < 0 means "never expire". `prefix` namespaces different fetch modes
        (e.g. rendered vs plain HTML) without changing the stored URL.
        """
        with self._connection() as conn:
            row = conn.execute(
                "SELECT payload, fetched_at FROM scrape_cache WHERE url_hash = ?",
                (self.key(prefix + url),),
            ).fetchone()
        if row is None:
            return None
        payload, fetched_at = row
        if ttl >= 0 and time.time() - float(fetched_at) > ttl:
            return None
        try:
            return json.loads(payload)
        except (TypeError, ValueError):
            return None

    def set(self, url: str, payload: dict[str, Any], prefix: str = "") -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO scrape_cache
                    (url_hash, url, payload, fetched_at)
                VALUES (?, ?, ?, ?)
                """,
                (self.key(prefix + url), url, json.dumps(payload), time.time()),
            )

    def clear(self) -> int:
        with self._connection() as conn:
            cur = conn.execute("DELETE FROM scrape_cache")
            return cur.rowcount

    def count(self) -> int:
        with self._connection() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM scrape_cache").fetchone()[0])
