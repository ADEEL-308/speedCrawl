"""Offline fallback and health tests for the federated orchestrator."""

from __future__ import annotations

import asyncio
import unittest

from speedcrawl.federated.config import SearchConfig
from speedcrawl.federated.errors import ProviderError
from speedcrawl.federated.models import SearchResult
from speedcrawl.federated.orchestrator import FederatedSearcher


class FakeProvider:
    def __init__(self, name: str, fail: bool = False) -> None:
        self.name = name
        self.source_type = "knowledge"
        self.fail = fail

    async def search(self, query: str, *, limit: int = 10, timeout: float = 5.0) -> list[SearchResult]:
        if self.fail:
            raise ProviderError("simulated outage")
        return [SearchResult(url=f"https://{self.name}.example/{query.replace(' ', '-')}", title=query, snippet="ok", source=self.name, source_type="knowledge", raw_rank=1)]

    async def healthcheck(self):
        return None


class NoCache:
    def get(self, key):
        return None

    def set(self, *args, **kwargs):
        return None


class FallbackTests(unittest.TestCase):
    def test_one_provider_failure_returns_partial_results(self):
        config = SearchConfig(providers=("github", "wikipedia"), routing_enabled=False)
        providers = {"github": FakeProvider("github", fail=True), "wikipedia": FakeProvider("wikipedia")}
        searcher = FederatedSearcher(config=config, providers=providers, cache=NoCache())
        response = asyncio.run(searcher.search("BM25", include_provider_status=True))
        self.assertEqual(response.partial_results, True)
        self.assertEqual(len(response.results), 1)
        self.assertEqual(response.provider_status["github"]["status"], "failed")

    def test_all_provider_failure_returns_empty_not_exception(self):
        config = SearchConfig(providers=("github",), routing_enabled=False)
        providers = {"github": FakeProvider("github", fail=True)}
        searcher = FederatedSearcher(config=config, providers=providers, cache=NoCache())
        response = asyncio.run(searcher.search("anything", providers=["github"]))
        self.assertEqual(response.results, [])
        self.assertTrue(response.partial_results)


if __name__ == "__main__":
    unittest.main()
