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
