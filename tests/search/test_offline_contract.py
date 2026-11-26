"""Offline contract checks for the frozen M0 benchmark."""

from __future__ import annotations

import json
import unittest
from collections import Counter
from pathlib import Path

from benchmarks.search.evaluate import evaluate_all
from benchmarks.search.run_benchmark import load_results

ROOT = Path(__file__).resolve().parents[2]


class OfflineContractTests(unittest.TestCase):
    def test_dataset_has_50_unique_queries_balanced(self):
        data = json.loads((ROOT / "tests/search/fixtures/gold/queries.json").read_text())
        ids = [q["id"] for q in data["queries"]]
        self.assertEqual(len(ids), 50)
        self.assertEqual(len(set(ids)), 50)
        counts = Counter(q["category"] for q in data["queries"])
        self.assertEqual(set(counts.values()), {10})

    def test_report_runs_without_network(self):
        data = json.loads((ROOT / "tests/search/fixtures/gold/queries.json").read_text())
        results = load_results(ROOT / "tests/search/fixtures/baseline/current_search.jsonl")
        report = evaluate_all(data, results)
        self.assertEqual(report["query_count"], 50)
        self.assertIn("metrics", report)


if __name__ == "__main__":
    unittest.main()
