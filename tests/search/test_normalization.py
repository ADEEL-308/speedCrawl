"""Offline tests for URL normalization, deduplication and query routing."""

from __future__ import annotations

import unittest

from speedcrawl.federated.config import SearchConfig
from speedcrawl.federated.deduplication import deduplicate
from speedcrawl.federated.models import SearchResult
from speedcrawl.federated.normalization import canonicalize_url, tokenize
from speedcrawl.federated.router import classify, select_providers
from speedcrawl.federated.protocol import QueryIntent


class NormalizationTests(unittest.TestCase):
    def test_canonicalize(self):
        self.assertEqual(
            canonicalize_url("https://Example.com:443/path/?utm_source=x&b=2&a=1#frag"),
            "https://example.com/path?a=1&b=2",
        )
        self.assertEqual(canonicalize_url("http://example.com"), "http://example.com/")

    def test_rejects_non_http(self):
        with self.assertRaises(ValueError):
            canonicalize_url("ftp://example.com")

    def test_tokens_keep_identifiers(self):
        self.assertIn("fastapi", tokenize("Using FastAPI-like APIs"))
        self.assertIn("trafilatura", tokenize("Trafilatura documentation"))


class DedupTests(unittest.TestCase):
    def test_exact_canonical_dedup_keeps_provenance(self):
        a = SearchResult(url="https://example.com/a?utm_source=x", title="A", snippet="short", source="github", source_type="repository", raw_rank=1)
        b = SearchResult(url="https://example.com/a", title="Better title", snippet="longer snippet here", source="wikipedia", source_type="knowledge", raw_rank=2)
        results, stats = deduplicate([a, b])
        self.assertEqual(len(results), 1)
        self.assertIn("wikipedia", results[0].metadata["providers"])
        self.assertEqual(results[0].title, "Better title")
        self.assertEqual(stats["near_duplicate_pairs"], 0)


class RouterTests(unittest.TestCase):
    def test_intents(self):
        self.assertEqual(classify("What is BM25?"), QueryIntent.KNOWLEDGE)
        self.assertEqual(classify("Python requests read timeout how to fix"), QueryIntent.TECHNICAL_QA)
        self.assertEqual(classify("open source Python library for scraping"), QueryIntent.CODE_DISCOVERY)

    def test_routing_is_priority_not_exclusion(self):
        selected = select_providers("What is BM25?", SearchConfig())
        self.assertEqual(selected[0], "wikipedia")
        self.assertEqual(set(selected), {"github", "stackexchange", "wikipedia"})


if __name__ == "__main__":
    unittest.main()
