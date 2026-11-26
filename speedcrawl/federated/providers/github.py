"""GitHub repository and issue discovery provider (no API key required)."""

from __future__ import annotations

import re
from datetime import datetime

from ..models import SearchResult, utcnow
from .base import BaseProvider

TROUBLESHOOT = re.compile(r"\b(error|timeout|fix|traceback|429|403|failed|bug)\b", re.I)


class GitHubProvider(BaseProvider):
    name = "github"
    source_type = "repository"

    def __init__(self, api_base: str, user_agent: str, api_version: str = "2022-11-28") -> None:
        super().__init__(api_base, user_agent)
        self.session.headers.update({
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": api_version,
        })

    def _search_sync(self, query: str, *, limit: int, timeout: float) -> list[SearchResult]:
        results: list[SearchResult] = []
        repositories = self._get_json(
            "/search/repositories",
            {"q": query, "sort": "stars", "order": "desc", "per_page": min(limit, 20), "page": 1},
            timeout,
        )
        for rank, item in enumerate(repositories.get("items", [])[:limit], start=1):
            results.append(
                SearchResult(
                    url=item.get("html_url", ""),
                    title=item.get("full_name") or item.get("name") or item.get("html_url", ""),
                    snippet=item.get("description") or "",
                    source=self.name,
                    source_type="repository",
                    author=(item.get("owner") or {}).get("login"),
                    external_id=str(item.get("id")) if item.get("id") else None,
                    raw_rank=rank,
                    retrieved_at=utcnow(),
                    metadata={
                        "stars": item.get("stargazers_count"),
                        "forks": item.get("forks_count"),
                        "language": item.get("language"),
                        "license": (item.get("license") or {}).get("spdx_id"),
                        "default_branch": item.get("default_branch"),
                    },
                )
            )
        if TROUBLESHOOT.search(query):
            issues = self._get_json(
                "/search/issues",
                {"q": query + " is:issue", "per_page": min(limit, 20), "page": 1},
                timeout,
            )
            for offset, item in enumerate(issues.get("items", [])[:limit], start=1):
                if not item.get("html_url"):
                    continue
                results.append(
                    SearchResult(
                        url=item["html_url"],
                        title=item.get("title") or item["html_url"],
                        snippet=(item.get("body") or "")[:400],
                        source=self.name,
                        source_type="question",
                        author=(item.get("user") or {}).get("login"),
                        external_id=str(item.get("id")) if item.get("id") else None,
                        raw_rank=len(results) + offset,
                        published_at=self._parse_date(item.get("created_at")),
                        updated_at=self._parse_date(item.get("updated_at")),
                        retrieved_at=utcnow(),
                        metadata={"state": item.get("state"), "comments": item.get("comments")},
                    )
                )
        return [r for r in results if r.url]

    @staticmethod
    def _parse_date(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
