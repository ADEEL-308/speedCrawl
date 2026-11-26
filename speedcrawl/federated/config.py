"""Configuration for the federated search subsystem."""

from __future__ import annotations

import os
from dataclasses import dataclass

from .errors import ConfigError

PROVIDER_NAMES = ("github", "stackexchange", "wikipedia")


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from exc


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class SearchConfig:
    enabled: bool = True
    providers: tuple[str, ...] = PROVIDER_NAMES
    routing_enabled: bool = True
    timeout: float = 5.0
    max_concurrency: int = 3
    limit: int = 10
    provider_limit: int = 20
    rrf_k: int = 60
    rrf_weight: float = 0.65
    bm25_weight: float = 0.35
    bm25_k1: float = 1.2
    bm25_b: float = 0.75
    mmr_lambda: float = 0.80
    max_domain_results: int = 3
    failure_threshold: int = 3
    circuit_cooldown: float = 60.0
    cache_enabled: bool = True
    ttls: dict[str, int] | None = None
    empty_ttl: int = 300
    github_api_base: str = "https://api.github.com"
    stackexchange_api_base: str = "https://api.stackexchange.com/2.3"
    stackexchange_site: str = "stackoverflow"
    wikipedia_api_url: str = "https://en.wikipedia.org/w/api.php"
    user_agent: str = "speedCrawl/1.0 (+https://github.com/ADEEL-308/speedCrawl)"

    def __post_init__(self) -> None:
        if not self.providers:
            raise ConfigError("At least one search provider must be configured")
        for name in self.providers:
            if name not in PROVIDER_NAMES:
                raise ConfigError(f"Unknown search provider {name!r}; choose from {', '.join(PROVIDER_NAMES)}")
        if self.limit < 1 or self.limit > 50:
            raise ConfigError("SPEEDCRAWL_SEARCH_LIMIT must be between 1 and 50")
        if self.timeout <= 0:
            raise ConfigError("SPEEDCRAWL_SEARCH_TIMEOUT must be positive")
        if not 0 <= self.mmr_lambda <= 1:
            raise ConfigError("SPEEDCRAWL_SEARCH_MMR_LAMBDA must be between 0 and 1")

    def ttl_for(self, provider: str, result_count: int) -> int:
        if result_count == 0:
            return self.empty_ttl
        return (self.ttls or {}).get(provider, 3600)


def load_config() -> SearchConfig:
    raw = os.environ.get("SPEEDCRAWL_SEARCH_PROVIDERS", ",".join(PROVIDER_NAMES))
    providers = tuple(p.strip().lower() for p in raw.split(",") if p.strip())
    return SearchConfig(
        enabled=_env_bool("SPEEDCRAWL_SEARCH_ENABLED", True),
        providers=providers or PROVIDER_NAMES,
        routing_enabled=_env_bool("SPEEDCRAWL_SEARCH_ROUTING_ENABLED", True),
        timeout=_env_float("SPEEDCRAWL_SEARCH_TIMEOUT", 5.0),
        max_concurrency=max(1, _env_int("SPEEDCRAWL_SEARCH_MAX_CONCURRENCY", 3)),
        limit=_env_int("SPEEDCRAWL_SEARCH_LIMIT", 10),
        provider_limit=max(1, _env_int("SPEEDCRAWL_SEARCH_PROVIDER_LIMIT", 20)),
        rrf_k=_env_int("SPEEDCRAWL_SEARCH_RRF_K", 60),
        rrf_weight=_env_float("SPEEDCRAWL_SEARCH_RRF_WEIGHT", 0.65),
        bm25_weight=_env_float("SPEEDCRAWL_SEARCH_BM25_WEIGHT", 0.35),
        bm25_k1=_env_float("SPEEDCRAWL_SEARCH_BM25_K1", 1.2),
        bm25_b=_env_float("SPEEDCRAWL_SEARCH_BM25_B", 0.75),
        mmr_lambda=_env_float("SPEEDCRAWL_SEARCH_MMR_LAMBDA", 0.80),
        max_domain_results=max(1, _env_int("SPEEDCRAWL_SEARCH_MAX_DOMAIN_RESULTS", 3)),
        failure_threshold=max(1, _env_int("SPEEDCRAWL_SEARCH_FAILURE_THRESHOLD", 3)),
        circuit_cooldown=max(1.0, _env_float("SPEEDCRAWL_SEARCH_CIRCUIT_COOLDOWN", 60.0)),
        cache_enabled=_env_bool("SPEEDCRAWL_SEARCH_CACHE_ENABLED", True),
        ttls={
            "github": _env_int("SPEEDCRAWL_SEARCH_GITHUB_TTL", 21600),
            "stackexchange": _env_int("SPEEDCRAWL_SEARCH_STACKEXCHANGE_TTL", 3600),
            "wikipedia": _env_int("SPEEDCRAWL_SEARCH_WIKIPEDIA_TTL", 86400),
        },
        empty_ttl=_env_int("SPEEDCRAWL_SEARCH_EMPTY_TTL", 300),
        github_api_base=os.environ.get("SPEEDCRAWL_GITHUB_API_BASE", "https://api.github.com"),
        stackexchange_api_base=os.environ.get(
            "SPEEDCRAWL_STACKEXCHANGE_API_BASE", "https://api.stackexchange.com/2.3"
        ),
        stackexchange_site=os.environ.get("SPEEDCRAWL_STACKEXCHANGE_SITE", "stackoverflow"),
        wikipedia_api_url=os.environ.get("SPEEDCRAWL_WIKIPEDIA_API_URL", "https://en.wikipedia.org/w/api.php"),
        user_agent=os.environ.get("SPEEDCRAWL_WIKIPEDIA_USER_AGENT", "speedCrawl/1.0 (+https://github.com/ADEEL-308/speedCrawl)"),
    )
