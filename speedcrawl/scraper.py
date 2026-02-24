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


def _fallback_markdown(soup: BeautifulSoup) -> str:
    """Used when trafilatura can't find article content (e.g. docs pages)."""
    blocks: list[str] = []
    seen: set[int] = set()
    for node in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "blockquote", "pre"]):
        if id(node) in seen:
            continue
        if node.find_parent(["pre", "blockquote"]) and node.name not in {"pre", "blockquote"}:
            continue
        text = node.get_text(" ", strip=True) if node.name != "pre" else node.get_text("\n", strip=True)
        if not text:
            continue
        if node.name.startswith("h"):
            level = int(node.name[1])
            blocks.append(f"{'#' * level} {text}")
        elif node.name == "li":
            blocks.append(f"- {text}")
        elif node.name == "blockquote":
            blocks.append("\n".join("> " + line for line in text.splitlines()))
        elif node.name == "pre":
            blocks.append("```\n" + text + "\n```")
        else:
            blocks.append(text)
        seen.add(id(node))
    return "\n\n".join(blocks)


def extract(html: str, url: str | None = None, *, raw: bool = False) -> tuple[str, str, dict[str, str | None]]:
    """Return (markdown, plain_text, metadata) from raw HTML."""
    soup = BeautifulSoup(html, "html.parser")
    metadata: dict[str, str | None] = {
        "title": _get_title(soup),
        "author": None,
        "published_at": None,
        "description": None,
    }

    og_desc = soup.find("meta", attrs={"property": "og:description"}) or soup.find("meta", attrs={"name": "description"})
    if og_desc and og_desc.get("content"):
        metadata["description"] = og_desc["content"].strip()

    try:
        meta = trafilatura.extract_metadata(html, default_url=url)
        if meta is not None:
            metadata["title"] = meta.title or metadata["title"]
            metadata["author"] = meta.author
            metadata["published_at"] = meta.date
            metadata["description"] = meta.description or metadata["description"]
    except (ValueError, TypeError):
        pass

    if raw:
        return html, soup.get_text(" ", strip=True), metadata

    markdown = trafilatura.extract(
        html,
        output_format="markdown",
        include_comments=False,
        include_tables=True,
        include_links=True,
        favor_recall=True,
        url=url,
    )
    text = trafilatura.extract(
        html,
        output_format="txt",
        include_comments=False,
        include_tables=True,
        favor_recall=True,
        url=url,
    )
    if not markdown or not markdown.strip():
        markdown = _fallback_markdown(soup)
    if not text or not text.strip():
        text = soup.get_text(" ", strip=True)
    return markdown.strip(), text.strip(), metadata
