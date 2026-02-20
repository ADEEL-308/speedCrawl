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


def normalize_url(url: str) -> str:
    """Add a scheme if the user forgot it, and reject obviously bad input."""
    url = url.strip()
    if not url:
        raise ValueError("URL must not be empty")
    if not urlparse(url).scheme:
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Not a valid http(s) URL: {url!r}")
    return url


def _make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=0.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def robots_allowed(url: str, user_agent: str = DEFAULT_USER_AGENT, timeout: float = 10) -> bool:
    """Check /robots.txt. Network failures are treated as 'allowed'."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        response = _make_session().get(robots_url, timeout=timeout, headers={"User-Agent": user_agent})
        if response.status_code >= 400:
            return True
        parser.parse(response.text.splitlines())
    except requests.RequestException:
        return True
    return parser.can_fetch(user_agent, url)


def _get_title(soup: BeautifulSoup) -> str | None:
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
        if title:
            return title
    og = soup.find("meta", attrs={"property": "og:title"})
    if og and og.get("content"):
        return og["content"].strip()
    h1 = soup.find("h1")
    if h1:
        text = h1.get_text(" ", strip=True)
        if text:
            return text
    return None
