"""Offline tests for ranking and the mandatory M0 regression."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from speedcrawl.federated.config import SearchConfig
from speedcrawl.federated.models import SearchResult
from speedcrawl.federated.ranking import rank_results


def make(url: str, title: str, snippet: str, source: str, rank: int) -> SearchResult:
    return SearchResult(
        url=url, title=title, snippet=snippet, source=source,
        source_type="documentation", raw_rank=rank,
    )


class RankingTests(unittest.TestCase):
    def test_trafilatura_result_outranks_python_only_result(self):
        fixture = json.loads(
            (Path(__file__).parent / "fixtures/expected/regression_cases.json").read_text()
        )["regressions"][0]
        candidates = [SearchResult(**item) for item in fixture["candidates"]]
        ranked = rank_results(fixture["query"], candidates, SearchConfig())
        self.assertEqual(ranked[0].url, fixture["expected_top_url"])

    def test_multi_provider_rrf_rewards_agreement(self):
        a = make("https://a.example", "A", "alpha beta", "github", 2)
        b = make("https://b.example", "B", "alpha beta", "wikipedia", 3)
        ranked = rank_results("alpha beta", [a, b], SearchConfig())
        self.assertEqual(len(ranked), 2)
        self.assertGreater(ranked[0].final_score, 0)


if __name__ == "__main__":
    unittest.main()
