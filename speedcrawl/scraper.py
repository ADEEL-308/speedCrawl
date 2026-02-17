"""The core: download a URL and turn it into clean, LLM-ready Markdown."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import trafilatura

from .cache import Cache, default_cache_path
from .errors import FetchError, RobotsDenied

DEFAULT_USER_AGENT = "speedCrawl/1.0 (+https://github.com/ADEEL-308/speedCrawl; free local web scraper)"


@dataclass
class ScrapeResult:
    url: str
    final_url: str
    status_code: int
    title: str | None = None
    author: str | None = None
    published_at: str | None = None
    description: str | None = None
    markdown: str = ""
    text: str = ""
    html: str = ""  # only populated when return_html=True; never cached
    word_count: int = 0
    fetched_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    elapsed_ms: int = 0
    from_cache: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
