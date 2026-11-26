"""Convert gold judgments into canonical-url relevance maps."""

from __future__ import annotations

import re

from speedcrawl.federated.normalization import canonicalize_url


def _key(url: str) -> str:
    try:
        return canonicalize_url(url)
    except ValueError:
        return url


def grades_for(entry: dict) -> dict[str, int]:
    grades: dict[str, int] = {}
    for expected in entry.get("expected", []):
        grades[_key(expected["url"])] = max(grades.get(_key(expected["url"]), 0), int(expected.get("grade", 0)))
    return grades


def mark_hard_negatives(results: list[dict], grades: dict[str, int], entry: dict) -> dict[str, int]:
    grades = dict(grades)
    for negative in entry.get("hard_negatives", []):
        pattern = re.compile(re.escape(negative.get("url_pattern", "")), re.I)
        for result in results:
            url = result.get("url") or ""
            if pattern.search(url):
                grades[_key(url)] = 0
    return grades
