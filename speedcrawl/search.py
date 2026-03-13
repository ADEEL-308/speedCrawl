"""Local web search.

Providers:
  - searxng : self-hosted SearXNG (free, private, no external API key)
  - bing    : HTML scrape fallback so search works with zero setup
  - auto    : try SearXNG first, fall back to Bing if it is not running
"""

from __future__ import annotations

import base64
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup

from .cache import Cache
from .errors import FetchError
from .scraper import DEFAULT_USER_AGENT, scrape

BING_URL = "https://www.bing.com/search"
DEFAULT_SEARXNG_URL = "http://127.0.0.1:8080"


@dataclass
class SearchResponse:
    query: str
    provider: str
    results: list[dict[str, Any]] = field(default_factory=list)
    result_count: int = 0
    elapsed_ms: int = 0
    from_cache: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
