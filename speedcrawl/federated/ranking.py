"""Cross-provider rank fusion and local BM25 relevance ranking."""

from __future__ import annotations

import math
from collections import Counter

from .config import SearchConfig
from .models import SearchResult
from .normalization import domain_of, tokenize


def rrf_scores(results: list[SearchResult], k: int = 60) -> None:
    groups: dict[str, list[SearchResult]] = {}
    for result in results:
        groups.setdefault(result.source, []).append(result)
    for group in groups.values():
        group.sort(key=lambda r: r.raw_rank if r.raw_rank is not None else 10**6)
        for rank, result in enumerate(group, start=1):
            result.rrf_score += 1.0 / (k + rank)


def _bm25(query_tokens: list[str], docs: list[list[str]], k1: float, b: float) -> list[float]:
    if not docs:
        return []
    n = len(docs)
    avgdl = sum(len(d) for d in docs) / n or 1.0
    df = Counter(token for doc in docs for token in set(doc))
    idf = {
        token: math.log(1.0 + (n - count + 0.5) / (count + 0.5))
        for token, count in df.items()
    }
    scores = []
    for doc in docs:
        tf = Counter(doc)
        dl = len(doc) or 1
        score = 0.0
        for token in query_tokens:
            if token not in tf:
                continue
            freq = tf[token]
            score += idf.get(token, 0.0) * (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * dl / avgdl))
        scores.append(score)
    return scores


def percentile_scores(values: list[float]) -> list[float]:
    if not values:
        return []
    ordered = sorted(values)
    n = len(ordered)
    result = []
    for value in values:
        lower = sum(1 for v in ordered if v < value)
        equal = sum(1 for v in ordered if v == value)
        result.append((lower + (equal - 1) / 2) / max(1, n - 1))
    return result


def exact_phrase_bonus(query: str, result: SearchResult) -> float:
    tokens = tokenize(query)
    if len(tokens) < 2:
        return 0.0
    haystack = set(tokenize(result.title + " " + result.snippet))
    pairs = list(zip(tokens, tokens[1:]))
    if not pairs:
        return 0.0
    matched = sum(1 for a, b in pairs if a in haystack and b in haystack)
    return min(0.30, 0.10 * matched)


def rank_results(query: str, results: list[SearchResult], config: SearchConfig) -> list[SearchResult]:
    if not results:
        return []
    rrf_scores(results, config.rrf_k)
    docs = [tokenize(r.title + " " + r.snippet) for r in results]
    raw_bm25 = _bm25(tokenize(query), docs, config.bm25_k1, config.bm25_b)
    p_rrf = percentile_scores([r.rrf_score for r in results])
    p_bm25 = percentile_scores(raw_bm25)
    for result, bm25, rrf_p, bm25_p in zip(results, raw_bm25, p_rrf, p_bm25):
        result.bm25_score = bm25
        result.final_score = (
            config.rrf_weight * rrf_p
            + config.bm25_weight * bm25_p
            + exact_phrase_bonus(query, result)
        )
    return sorted(results, key=lambda r: (-r.final_score, r.raw_rank or 10**6, r.url))
