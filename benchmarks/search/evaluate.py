"""Aggregate M0 evaluation across queries, categories and providers."""

from __future__ import annotations

from collections import defaultdict

from .metrics import evaluate_query
from .relevance import grades_for, mark_hard_negatives

METRIC_KEYS = ("precision_at_5", "precision_at_5_returned", "recall_at_10", "mrr", "ndcg_at_10")


def mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def evaluate_all(dataset: dict, results_by_id: dict[str, list[dict]]) -> dict:
    per_query = []
    by_category: dict[str, list[dict]] = defaultdict(list)
    for entry in dataset["queries"]:
        qid = entry["id"]
        results = results_by_id.get(qid, [])
        grades = mark_hard_negatives(results, grades_for(entry), entry)
        scores = evaluate_query(results, grades)
        row = {"id": qid, "category": entry["category"], "query": entry["query"], "result_count": len(results), **scores}
        per_query.append(row)
        by_category[entry["category"]].append(row)
    categories = {
        category: {key: mean([row[key] for row in rows]) for key in METRIC_KEYS}
        for category, rows in by_category.items()
    }
    metrics = {key: mean([row[key] for row in per_query]) for key in METRIC_KEYS}
    metrics["duplicate_rate"] = mean([row["duplicates"]["exact"] for row in per_query])
    return {
        "benchmark": "speedcrawl-search-m0",
        "version": dataset.get("benchmark_version", "m0-v1"),
        "mode": "offline",
        "query_count": len(per_query),
        "metrics": metrics,
        "categories": categories,
        "providers": {},
        "failures": [row["id"] for row in per_query if row["result_count"] == 0],
        "queries": per_query,
    }
