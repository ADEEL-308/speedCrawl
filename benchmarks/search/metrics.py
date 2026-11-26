"""Offline search quality metrics for the M0 benchmark."""

from __future__ import annotations

import math
from collections import Counter

from speedcrawl.federated.normalization import canonicalize_url, tokenize


def _grades_for(results: list[dict], grades: dict[str, int]) -> list[int]:
    values = []
    for result in results:
        url = result.get("url") or ""
        try:
            key = canonicalize_url(url)
        except ValueError:
            key = url
        values.append(grades.get(key, grades.get(url, 0)))
    return values


def precision_at_5(results: list[dict], grades: dict[str, int]) -> float:
    values = _grades_for(results[:5], grades)
    return sum(1 for grade in values if grade >= 2) / 5


def precision_at_5_returned(results: list[dict], grades: dict[str, int]) -> float:
    values = _grades_for(results[:5], grades)
    if not values:
        return 0.0
    return sum(1 for grade in values if grade >= 2) / len(values)


def recall_at_10(results: list[dict], grades: dict[str, int]) -> float:
    relevant_gold = {url for url, grade in grades.items() if grade >= 2}
    if not relevant_gold:
        return 0.0
    retrieved = set()
    for result in results[:10]:
        try:
            key = canonicalize_url(result.get("url") or "")
        except ValueError:
            key = result.get("url") or ""
        if key in relevant_gold:
            retrieved.add(key)
    return len(retrieved) / len(relevant_gold)


def mrr(results: list[dict], grades: dict[str, int]) -> float:
    for rank, grade in enumerate(_grades_for(results, grades), start=1):
        if grade >= 2:
            return 1.0 / rank
    return 0.0


def ndcg_at_10(results: list[dict], grades: dict[str, int]) -> float:
    values = _grades_for(results[:10], grades)
    dcg = sum((2**grade - 1) / math.log2(index + 2) for index, grade in enumerate(values))
    ideal = sorted(grades.values(), reverse=True)[:10]
    idcg = sum((2**grade - 1) / math.log2(index + 2) for index, grade in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def duplicate_rate(results: list[dict]) -> dict[str, float]:
    keys = []
    for result in results:
        try:
            keys.append(canonicalize_url(result.get("url") or ""))
        except ValueError:
            keys.append(result.get("url") or "")
    if not keys:
        return {"exact": 0.0, "top_10": 0.0}
    counts = Counter(keys)
    exact = (len(keys) - len(counts)) / len(keys)
    top = keys[:10]
    top_exact = (len(top) - len(set(top))) / len(top) if top else 0.0
    titles = [frozenset(tokenize(r.get("title") or "")) for r in results[:10]]
    near_pairs = 0
    for i, first in enumerate(titles):
        for second in titles[i + 1:]:
            if first and second:
                similarity = len(first & second) / len(first | second)
                if similarity >= 0.90:
                    near_pairs += 1
    return {
        "exact": round(exact, 4),
        "top_10": round(top_exact, 4),
        "near_duplicate_pairs": near_pairs,
    }


def evaluate_query(results: list[dict], grades: dict[str, int]) -> dict[str, float | dict]:
    return {
        "precision_at_5": round(precision_at_5(results, grades), 4),
        "precision_at_5_returned": round(precision_at_5_returned(results, grades), 4),
        "recall_at_10": round(recall_at_10(results, grades), 4),
        "mrr": round(mrr(results, grades), 4),
        "ndcg_at_10": round(ndcg_at_10(results, grades), 4),
        "duplicates": duplicate_rate(results),
    }
