"""Stack Exchange technical Q&A provider (no API key required)."""

from __future__ import annotations

import html
import re

from ..models import SearchResult, utcnow
from .base import BaseProvider

TAG_RE = re.compile(r"<[^>]+>")


class StackExchangeProvider(BaseProvider):
    name = "stackexchange"
    source_type = "question"

    def __init__(self, api_base: str, user_agent: str, site: str = "stackoverflow") -> None:
        super().__init__(api_base, user_agent)
        self.site = site

    def _search_sync(self, query: str, *, limit: int, timeout: float) -> list[SearchResult]:
        payload = self._get_json(
            "/search/advanced",
            {
                "order": "desc",
                "sort": "relevance",
                "q": query,
                "site": self.site,
                "pagesize": min(limit, 20),
                "filter": "default",
            },
            timeout,
        )
        results: list[SearchResult] = []
        for rank, item in enumerate(payload.get("items", [])[:limit], start=1):
            link = item.get("link")
            if not link:
                continue
            results.append(
                SearchResult(
                    url=link,
                    title=html.unescape(item.get("title") or link),
                    snippet=html.unescape(TAG_RE.sub(" ", item.get("body") or ""))[:400],
                    source=self.name,
                    source_type="question",
                    external_id=str(item.get("question_id")) if item.get("question_id") else None,
                    raw_rank=rank,
                    retrieved_at=utcnow(),
                    metadata={
                        "site": item.get("site") or self.site,
                        "score": item.get("score"),
                        "answer_count": item.get("answer_count"),
                        "is_answered": item.get("is_answered"),
                        "accepted_answer_id": item.get("accepted_answer_id"),
                        "tags": item.get("tags") or [],
                    },
                )
            )
        return results
