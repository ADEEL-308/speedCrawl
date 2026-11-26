"""Wikipedia / MediaWiki knowledge provider (no API key required)."""

from __future__ import annotations

import html
import re
from datetime import datetime
from urllib.parse import quote

from ..models import SearchResult, utcnow
from .base import BaseProvider

TAG_RE = re.compile(r"<[^>]+>")


def wikipedia_url(title: str) -> str:
    slug = quote(title.replace(" ", "_"))
    return f"https://en.wikipedia.org/wiki/{slug}"


class WikipediaProvider(BaseProvider):
    name = "wikipedia"
    source_type = "knowledge"

    def _search_sync(self, query: str, *, limit: int, timeout: float) -> list[SearchResult]:
        payload = self._get_json(
            "",
            {
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": min(limit, 20),
                "format": "json",
            },
            timeout,
        )
        results: list[SearchResult] = []
        pages = ((payload.get("query") or {}).get("search") or [])
        for rank, item in enumerate(pages[:limit], start=1):
            title = item.get("title")
            if not title:
                continue
            updated = None
            if item.get("timestamp"):
                try:
                    updated = datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00"))
                except ValueError:
                    updated = None
            results.append(
                SearchResult(
                    url=wikipedia_url(title),
                    title=title,
                    snippet=html.unescape(TAG_RE.sub(" ", item.get("snippet") or ""))[:400],
                    source=self.name,
                    source_type="knowledge",
                    external_id=str(item.get("pageid")) if item.get("pageid") else None,
                    raw_rank=rank,
                    updated_at=updated,
                    retrieved_at=utcnow(),
                    metadata={
                        "wiki": "enwiki",
                        "page_id": item.get("pageid"),
                        "namespace": item.get("ns"),
                        "word_count": item.get("wordcount"),
                        "size": item.get("size"),
                    },
                )
            )
        return results
