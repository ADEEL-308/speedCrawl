"""Greedy diversity-aware reranking of final results."""

from __future__ import annotations

from collections import Counter

from .config import SearchConfig
from .models import SearchResult
from .normalization import domain_of, tokenize


def _similarity(candidate: SearchResult, selected: list[SearchResult]) -> float:
    if not selected:
        return 0.0
    best = 0.0
    cdomain = domain_of(candidate.url)
    ctitle = set(tokenize(candidate.title))
    for item in selected:
        score = 0.0
        if domain_of(item.url) == cdomain:
            score += 0.6
        if item.source_type == candidate.source_type:
            score += 0.2
        ititle = set(tokenize(item.title))
        if ctitle and ititle:
            score += 0.2 * len(ctitle & ititle) / len(ctitle | ititle)
        best = max(best, score)
    return best


def diversify(results: list[SearchResult], config: SearchConfig) -> list[SearchResult]:
    if len(results) <= 1:
        return list(results)
    strengths = [r.final_score for r in results]
    top = max(strengths) or 1.0
    pool = list(results)
    selected: list[SearchResult] = []
    domain_counts: Counter[str] = Counter()
    while pool:
        ranked = sorted(
            pool,
            key=lambda r: (
                config.mmr_lambda * (r.final_score / top)
                - (1 - config.mmr_lambda) * _similarity(r, selected),
                -r.final_score,
            ),
            reverse=True,
        )
        chosen = ranked[0]
        domain = domain_of(chosen.url)
        if domain_counts[domain] >= config.max_domain_results:
            alternative = next(
                (r for r in ranked if domain_of(r.url) != domain and domain_counts[domain_of(r.url)] < config.max_domain_results),
                None,
            )
            if alternative is not None:
                chosen = alternative
                domain = domain_of(chosen.url)
        selected.append(chosen)
        domain_counts[domain] += 1
        pool.remove(chosen)
    return selected
