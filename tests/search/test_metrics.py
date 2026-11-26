"""Offline tests for M0 search metrics."""

from __future__ import annotations

import unittest

from benchmarks.search.metrics import (
    duplicate_rate,
    evaluate_query,
    mrr,
    ndcg_at_10,
    precision_at_5,
    precision_at_5_returned,
    recall_at_10,
)


def hit(url: str, title: str = "Result") -> dict:
    return {"url": url, "title": title}


class MetricTests(unittest.TestCase):
    def setUp(self) -> None:
        self.grades = {
            "https://docs.example/a": 3,
            "https://docs.example/b": 2,
            "https://docs.example/c": 1,
        }
        self.results = [hit("https://docs.example/c"), hit("https://docs.example/a"), hit("https://other.example/x")]

    def test_precision_at_5_strict(self):
        self.assertEqual(precision_at_5(self.results, self.grades), 1 / 5)
        self.assertAlmostEqual(precision_at_5_returned(self.results, self.grades), 1 / 3)

    def test_recall_at_10(self):
        self.assertEqual(recall_at_10(self.results, self.grades), 0.5)

    def test_mrr(self):
        self.assertEqual(mrr(self.results, self.grades), 0.5)

    def test_ndcg(self):
        score = ndcg_at_10(self.results, self.grades)
        self.assertGreater(score, 0)
        self.assertLessEqual(score, 1)

    def test_duplicate_rate(self):
        results = [hit("https://docs.example/a?utm_source=x"), hit("https://docs.example/a")]
        rate = duplicate_rate(results)
        self.assertEqual(rate["exact"], 0.5)
        self.assertEqual(rate["top_10"], 0.5)

    def test_evaluate_query(self):
        report = evaluate_query([], self.grades)
        self.assertEqual(report["precision_at_5"], 0.0)


if __name__ == "__main__":
    unittest.main()
