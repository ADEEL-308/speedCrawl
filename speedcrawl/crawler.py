"""Breadth-first crawler: follow same-domain links and scrape each page."""

from __future__ import annotations

import re
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup

from .errors import speedCrawlError
from .scraper import DEFAULT_USER_AGENT, normalize_url, robots_allowed, scrape

SKIP_EXT = re.compile(
    r"\.(?:pdf|docx?|xlsx?|pptx?|zip|tar|gz|rar|7z|png|jpe?g|gif|svg|webp|"
    r"mp[34]|avi|mov|exe|dmg|apk|bin|iso|css|js|json|xml|rss|atom)(?:\?|$)",
    re.IGNORECASE,
)
SKIP_SCHEMES = ("javascript:", "mailto:", "tel:", "data:", "#")


@dataclass
class CrawlResponse:
    start_url: str
    pages: list[dict[str, Any]] = field(default_factory=list)
    failed: list[dict[str, str]] = field(default_factory=list)
    pages_crawled: int = 0
    errors: int = 0
    elapsed_ms: int = 0
    output_dir: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _canonical(url: str) -> str:
    return urldefrag(url)[0]


def _links_from_html(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links: list[str] = []
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href or href.lower().startswith(SKIP_SCHEMES):
            continue
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        if parsed.scheme not in {"http", "https"}:
            continue
        if SKIP_EXT.search(parsed.path):
            continue
        links.append(_canonical(absolute))
    return links
