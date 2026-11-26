"""Exact, entity-aware and diagnostic near-duplicate handling."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from .models import SearchResult
from .normalization import canonicalize_url, tokenize

GITHUB_REPO_RE = re.compile(r"^/[^/]+/[^/]+/?$")
SE_QUESTION_RE = re.compile(r"^/questions/\d+")


def _entity_key(result: SearchResult) -> str | None:
    parts = urlsplit(result.url)
    host = parts.netloc.lower()
    if "github.com" in host and GITHUB_REPO_RE.match(parts.path):
        return "github:" + parts.path.strip("/").lower()
    if "stackexchange.com" in host or host in {"stackoverflow.com", "superuser.com", "serverfault.com"}:
        match = SE_QUESTION_RE.match(parts.path)
        if match:
            return f"{host}:{match.group(0)}"
    if result.external_id and result.source == "wikipedia":
        return f"wikipedia:{result.external_id}"
    return None


def near_duplicate(a: SearchResult, b: SearchResult, threshold: float = 0.90) -> bool:
    ta, tb = set(tokenize(a.title)), set(tokenize(b.title))
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= threshold


def deduplicate(results: list[SearchResult]) -> tuple[list[SearchResult], dict[str, int]]:
    by_canonical: dict[str, SearchResult] = {}
    by_entity: dict[str, SearchResult] = {}
    ordered: list[SearchResult] = []
    near_pairs = 0

    for result in results:
        try:
            canonical = canonicalize_url(result.url)
        except ValueError:
            continue
        result.canonical_url = canonical
        entity = _entity_key(result)
        key = entity or canonical
        existing = by_entity.get(key) if entity else by_canonical.get(canonical)
        if existing is None:
            by_canonical[canonical] = result
            if entity:
                by_entity[entity] = result
            ordered.append(result)
            continue
        providers = set(existing.metadata.get("providers", [existing.source]))
        providers.add(result.source)
        existing.metadata["providers"] = sorted(providers)
        existing.metadata["duplicate_count"] = existing.metadata.get("duplicate_count", 0) + 1
        if len(result.title) > len(existing.title):
            existing.title = result.title
        if len(result.snippet) > len(existing.snippet):
            existing.snippet = result.snippet

    for i, first in enumerate(ordered):
        for second in ordered[i + 1:]:
            if near_duplicate(first, second):
                near_pairs += 1
                first.metadata.setdefault("near_duplicates", []).append(second.url)

    return ordered, {"near_duplicate_pairs": near_pairs}
