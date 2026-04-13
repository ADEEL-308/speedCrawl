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


def crawl(
    url: str,
    *,
    max_pages: int = 10,
    max_depth: int = 1,
    delay: float = 0.5,
    include: str | None = None,
    exclude: str | None = None,
    allow_external: bool = False,
    check_robots: bool = False,
    raw: bool = False,
    timeout: float = 20.0,
    use_cache: bool = True,
    user_agent: str = DEFAULT_USER_AGENT,
    output_dir: str | None = None,
    render: bool = False,
    render_wait_ms: int = 1500,
    render_wait_until: str = "domcontentloaded",
    render_scroll: bool = False,
) -> CrawlResponse:
    """Crawl a site starting at `url`, collecting Markdown for each page.

    Args:
        max_pages: hard cap on successfully scraped pages.
        max_depth: 0 = start page only, 1 = start + direct links, etc.
        delay: polite pause between pages, in seconds.
        include/exclude: regex filters applied to each candidate URL.
        allow_external: follow links leaving the start domain when True.
        check_robots: skip URLs disallowed by robots.txt.
        output_dir: optional directory to save each page as <index>.md.
        render: execute JavaScript with Playwright before extracting each page.
        render_wait_ms / render_wait_until / render_scroll: Playwright options.
    """
    start = normalize_url(url)
    start_host = urlparse(start).netloc
    include_re = re.compile(include) if include else None
    exclude_re = re.compile(exclude) if exclude else None

    queue: deque[tuple[str, int]] = deque([(start, 0)])
    queued: set[str] = {_canonical(start)}
    visited: set[str] = set()
    robots_cache: dict[str, bool] = {}
    pages: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []
    started = time.monotonic()

    destination = Path(output_dir).expanduser() if output_dir else None
    if destination is not None:
        destination.mkdir(parents=True, exist_ok=True)

    while queue and len(pages) < max(1, max_pages):
        current, depth = queue.popleft()
        key = _canonical(current)
        if key in visited:
            continue
        visited.add(key)

        parsed = urlparse(current)
        if parsed.scheme not in {"http", "https"}:
            continue
        if not allow_external and parsed.netloc != start_host:
            continue
        if include_re and not include_re.search(current):
            continue
        if exclude_re and exclude_re.search(current):
            continue
        if SKIP_EXT.search(parsed.path):
            continue
        if check_robots:
            allowed = robots_cache.get(parsed.netloc)
            if allowed is None:
                allowed = robots_allowed(current, user_agent=user_agent, timeout=min(timeout, 10))
                robots_cache[parsed.netloc] = allowed
            if not allowed:
                continue

        try:
            result = scrape(
                current,
                timeout=timeout,
                use_cache=use_cache,
                raw=raw,
                user_agent=user_agent,
                return_html=True,
                render=render,
                render_wait_ms=render_wait_ms,
                render_wait_until=render_wait_until,
                render_scroll=render_scroll,
            )
        except speedCrawlError as exc:
            failed.append({"url": current, "error": str(exc)})
            continue

        page = {k: v for k, v in result.to_dict().items() if k != "html"}
        page["depth"] = depth
        pages.append(page)

        if destination is not None:
            (destination / f"{len(pages):03d}.md").write_text(result.markdown, encoding="utf-8")

        if depth < max_depth:
            for link in _links_from_html(result.html, result.final_url or current):
                if link not in queued:
                    queued.add(link)
                    queue.append((link, depth + 1))
            if len(queued) > 10000:  # safety valve for huge sites
                break

        if delay > 0:
            time.sleep(delay)

    return CrawlResponse(
        start_url=start,
        pages=pages,
        failed=failed,
        pages_crawled=len(pages),
        errors=len(failed),
        elapsed_ms=int((time.monotonic() - started) * 1000),
        output_dir=str(destination.resolve()) if destination else None,
    )
