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


def decode_bing_url(href: str) -> str:
    """Bing wraps result links in /ck/a?u=a1<base64url>."""
    if "/ck/a" not in href:
        return href
    encoded = parse_qs(urlparse(href).query).get("u", [""])[0]
    if encoded.startswith("a1"):
        encoded = encoded[2:]
    if not encoded:
        return href
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        return base64.urlsafe_b64decode(padded).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return href


def _hit(title: str, url: str, snippet: str = "", source: str = "") -> dict[str, Any]:
    return {
        "title": " ".join(title.split()),
        "url": url,
        "snippet": " ".join(snippet.split()),
        "source": source,
    }


def _parse_searxng(payload: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for item in payload.get("results", [])[:limit]:
        url = item.get("url") or ""
        if not url:
            continue
        hits.append(_hit(item.get("title") or url, url, item.get("content") or "", item.get("engine") or "searxng"))
    return hits


def search_searxng(
    query: str,
    *,
    base_url: str = DEFAULT_SEARXNG_URL,
    limit: int = 10,
    timeout: float = 10.0,
    engines: str | None = None,
) -> list[dict[str, Any]]:
    """Query SearXNG. `engines` e.g. 'google' makes Google the primary source."""
    endpoint = base_url.rstrip("/") + "/search"
    # NOTE: sending `language=en` makes SearXNG's duckduckgo engine hit a CAPTCHA.
    # Leave language unset so both google and duckduckgo work.
    params: dict[str, Any] = {"q": query, "format": "json"}
    if engines:
        params["engines"] = engines

    def request(extra: dict[str, Any]) -> dict[str, Any]:
        response = requests.get(
            endpoint,
            params={**params, **extra},
            headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"},
            timeout=timeout,
        )
        response.raise_for_status()
        return response.json()

    payload = request({})
    hits = _parse_searxng(payload, limit)
    # If the preferred engine returned nothing (rate limit/captcha), try all engines.
    if not hits and engines:
        params.pop("engines", None)
        hits = _parse_searxng(request({}), limit)
    return hits


def search_bing(query: str, *, limit: int = 10, timeout: float = 10.0) -> list[dict[str, Any]]:
    response = requests.get(
        BING_URL,
        params={"q": query, "count": min(max(limit, 1), 50)},
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        },
        timeout=timeout,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    hits: list[dict[str, Any]] = []
    for item in soup.select("li.b_algo"):
        link = item.select_one("h2 a")
        if not link or not link.get("href"):
            continue
        snippet_node = item.select_one(".b_caption p") or item.select_one("p")
        hits.append(
            _hit(
                link.get_text(" ", strip=True),
                decode_bing_url(link["href"]),
                snippet_node.get_text(" ", strip=True) if snippet_node else "",
                "bing",
            )
        )
        if len(hits) >= limit:
            break
    return hits


def _provider_chain(provider: str) -> list[str]:
    if provider == "auto":
        return ["searxng", "bing"]
    if provider == "duckduckgo":
        return ["searxng"]
    if provider in {"searxng", "bing"}:
        return [provider]
    raise ValueError(f"Unknown search provider {provider!r}; choose auto, searxng, duckduckgo or bing")


def _enrich(hits: list[dict[str, Any]], scrape_limit: int, timeout: float) -> None:
    """Optionally attach full Markdown from the top N result pages."""
    for hit in hits[:scrape_limit]:
        try:
            result = scrape(hit["url"], timeout=timeout)
            hit["markdown"] = result.markdown
        except Exception as exc:  # a dead result must not kill the whole search
            hit["markdown"] = ""
            hit["scrape_error"] = str(exc)
