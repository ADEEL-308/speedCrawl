"""Provider interface and query intent model."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .models import ProviderHealth, SearchResult


class QueryIntent:
    CODE_DISCOVERY = "code_discovery"
    TECHNICAL_QA = "technical_qa"
    KNOWLEDGE = "knowledge"
    GENERAL = "general"


@runtime_checkable
class SearchProvider(Protocol):
    name: str
    source_type: str

    async def search(self, query: str, *, limit: int = 10, timeout: float = 5.0) -> list[SearchResult]:
        ...

    async def healthcheck(self) -> ProviderHealth:
        ...
