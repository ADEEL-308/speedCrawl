"""Parallel provider orchestration, caching, ranking and graceful degradation."""

from __future__ import annotations

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .cache import SearchCache
from .config import SearchConfig, load_config
from .deduplication import deduplicate
from .diversity import diversify
from .errors import ConfigError, FederatedSearchError, ProviderError
from .health import HealthTracker
from .models import FederatedSearchResponse, ProviderStatus, SearchResult
from .normalization import canonicalize_url, core_query
from .protocol import QueryIntent
from .providers import GitHubProvider, StackExchangeProvider, WikipediaProvider
from .ranking import rank_results
from .router import classify, select_providers


class FederatedSearcher:
    def __init__(
        self,
        config: SearchConfig | None = None,
        providers: dict[str, Any] | None = None,
        cache: SearchCache | None = None,
        health: HealthTracker | None = None,
    ) -> None:
        self.config = config or load_config()
        if not self.config.enabled:
            raise ConfigError("Federated search is disabled (SPEEDCRAWL_SEARCH_ENABLED=false)")
        self.providers = providers or self._default_providers(self.config)
        self.cache = cache or SearchCache(self.config)
        self.health = health or HealthTracker(self.config)

    @staticmethod
    def _default_providers(config: SearchConfig) -> dict[str, Any]:
        factories = {
            "github": lambda: GitHubProvider(config.github_api_base, config.user_agent),
            "stackexchange": lambda: StackExchangeProvider(
                config.stackexchange_api_base, config.user_agent, config.stackexchange_site
            ),
            "wikipedia": lambda: WikipediaProvider(config.wikipedia_api_url, config.user_agent),
        }
        return {name: factories[name]() for name in config.providers if name in factories}

    async def search(
        self,
        query: str,
        *,
        limit: int | None = None,
        providers: list[str] | None = None,
        use_cache: bool | None = None,
        include_provider_status: bool = False,
    ) -> FederatedSearchResponse:
        query = query.strip()
        if not query:
            raise ValueError("Search query must not be empty")
        limit = self.config.limit if limit is None else limit
        if not 1 <= int(limit) <= 50:
            raise ValueError("limit must be between 1 and 50")
        if providers is not None:
            if not providers:
                raise ValueError("providers must not be empty when supplied")
            for name in providers:
                if name not in self.providers:
                    raise ValueError(f"Unknown provider {name!r}")
            selected = tuple(dict.fromkeys(providers))
        else:
            selected = select_providers(query, self.config)
        if not selected:
            raise FederatedSearchError("No search providers are configured")

        use_cache = self.config.cache_enabled if use_cache is None else use_cache
        started = time.perf_counter()
        intent = classify(query)
        statuses: dict[str, ProviderStatus] = {}
        collected: list[SearchResult] = []
        failures = 0
        cached = False
        semaphore = asyncio.Semaphore(self.config.max_concurrency)

        async def run_provider(name: str) -> None:
            nonlocal cached
            provider = self.providers[name]
            status = ProviderStatus(name=name, status="healthy")
            statuses[name] = status
            if not self.health.is_available(name):
                status.status = "open"
                status.error = "circuit open"
                return
            key = SearchCache.key(name, query, {"limit": limit})
            if use_cache:
                hit = self.cache.get(key)
                if hit is not None:
                    payload, stale = hit
                    collected.extend(SearchResult(**item) for item in payload)
                    status.result_count = len(payload)
                    status.status = "stale" if stale else "cached"
                    cached = True
                    return
            async with semaphore:
                started_provider = time.perf_counter()
                try:
                    hits = await asyncio.wait_for(
                        provider.search(core_query(query), limit=min(limit, self.config.provider_limit), timeout=self.config.timeout),
                        timeout=self.config.timeout + 1.0,
                    )
                except (asyncio.TimeoutError, ProviderError, FederatedSearchError) as exc:
                    self.health.record_failure(name, exc)
                    status.status = "failed"
                    status.error = str(exc)
                    statuses[name] = status
                    return
                except Exception as exc:
                    self.health.record_failure(name, ProviderError(str(exc)))
                    status.status = "failed"
                    status.error = str(exc)
                    statuses[name] = status
                    return
                latency = (time.perf_counter() - started_provider) * 1000
            status.latency_ms = round(latency, 2)
            status.result_count = len(hits)
            self.health.record_success(name, latency, len(hits))
            if use_cache:
                self.cache.set(key, name, query, [h.to_dict() for h in hits], self.config.ttl_for(name, len(hits)))
            collected.extend(hits)

        outcomes = await asyncio.gather(*(run_provider(name) for name in selected), return_exceptions=True)
        for outcome in outcomes:
            if isinstance(outcome, BaseException):
                failures += 1
        failures += sum(1 for status in statuses.values() if status.status == "failed")

        unique, duplicate_stats = deduplicate(collected)
        ranked = rank_results(query, unique, self.config)[:limit]
        ranked = diversify(ranked, self.config)[:limit]
        provenance: dict[str, dict[str, Any]] = {}
        for result in ranked:
            canonical = canonicalize_url(result.url)
            providers_for_url = provenance.setdefault(canonical, {"providers": [], "original_ranks": {}})
            if result.source not in providers_for_url["providers"]:
                providers_for_url["providers"].append(result.source)
            if result.raw_rank is not None:
                providers_for_url["original_ranks"][result.source] = result.raw_rank
        output = []
        for rank, result in enumerate(ranked, start=1):
            item = result.to_dict()
            item.update(
                {
                    "rank": rank,
                    "score": round(result.final_score, 6),
                    "provenance": provenance.get(result.canonical_url or canonicalize_url(result.url), {}),
                }
            )
            output.append(item)

        return FederatedSearchResponse(
            query=query,
            intent=intent,
            results=output,
            provider_status={name: status.to_dict() for name, status in statuses.items()}
            if include_provider_status
            else {},
            partial_results=failures > 0 or any(s.result_count == 0 for s in statuses.values()),
            cached=cached,
            elapsed_ms=int((time.perf_counter() - started) * 1000),
        )


async def search_federated(query: str, **kwargs: Any) -> FederatedSearchResponse:
    return await FederatedSearcher().search(query, **kwargs)


def search_federated_sync(query: str, **kwargs: Any) -> FederatedSearchResponse:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(search_federated(query, **kwargs))
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, search_federated(query, **kwargs)).result()


__all__ = ["FederatedSearcher", "search_federated", "search_federated_sync", "QueryIntent"]
