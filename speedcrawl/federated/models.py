"""Shared result and response models for federated search."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class SearchResult:
    url: str
    title: str
    snippet: str
    source: str
    source_type: str
    published_at: datetime | None = None
    updated_at: datetime | None = None
    author: str | None = None
    external_id: str | None = None
    raw_rank: int | None = None
    canonical_url: str | None = None
    retrieved_at: datetime | None = None
    provider_latency_ms: float | None = None
    content_hash: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    rrf_score: float = 0.0
    bm25_score: float = 0.0
    final_score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key in ("published_at", "updated_at", "retrieved_at"):
            value = data.get(key)
            if isinstance(value, datetime):
                data[key] = value.isoformat()
            elif not value:
                data[key] = None
        return data


@dataclass
class ProviderStatus:
    name: str
    status: str = "healthy"
    latency_ms: float | None = None
    result_count: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FederatedSearchResponse:
    query: str
    intent: str
    results: list[dict[str, Any]] = field(default_factory=list)
    provider_status: dict[str, dict[str, Any]] = field(default_factory=dict)
    partial_results: bool = False
    cached: bool = False
    elapsed_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ProviderHealth:
    name: str
    state: str = "healthy"
    requests: int = 0
    successes: int = 0
    failures: int = 0
    timeouts: int = 0
    rate_limited: int = 0
    empty_results: int = 0
    latencies: list[float] = field(default_factory=list)
    last_success: float | None = None
    last_failure: float | None = None

    @property
    def median_latency_ms(self) -> float | None:
        if not self.latencies:
            return None
        ordered = sorted(self.latencies)
        mid = len(ordered) // 2
        return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "state": self.state,
            "requests": self.requests,
            "successes": self.successes,
            "failures": self.failures,
            "timeouts": self.timeouts,
            "rate_limited": self.rate_limited,
            "empty_results": self.empty_results,
            "median_latency_ms": self.median_latency_ms,
            "last_success": self.last_success,
            "last_failure": self.last_failure,
        }


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
