"""Deterministic query intent classification and provider selection."""

from __future__ import annotations

import re

from .config import SearchConfig
from .protocol import QueryIntent

CODE_TERMS = re.compile(r"\b(github|repository|open source|library|framework|sdk|package)\b", re.I)
QA_TERMS = re.compile(r"\b(error|exception|traceback|how to fix|timeout|troubleshoot|429|403|locked|failed)\b", re.I)
KNOWLEDGE_TERMS = re.compile(r"^(what is|define|definition|difference between|history of|why is)\b", re.I)

PRIMARY = {
    QueryIntent.CODE_DISCOVERY: "github",
    QueryIntent.TECHNICAL_QA: "stackexchange",
    QueryIntent.KNOWLEDGE: "wikipedia",
    QueryIntent.GENERAL: "",
}
SECONDARY = {
    QueryIntent.CODE_DISCOVERY: ("stackexchange", "wikipedia"),
    QueryIntent.TECHNICAL_QA: ("github", "wikipedia"),
    QueryIntent.KNOWLEDGE: ("github", "stackexchange"),
    QueryIntent.GENERAL: ("github", "stackexchange", "wikipedia"),
}


def classify(query: str) -> str:
    if QA_TERMS.search(query):
        return QueryIntent.TECHNICAL_QA
    if KNOWLEDGE_TERMS.match(query.strip()):
        return QueryIntent.KNOWLEDGE
    if CODE_TERMS.search(query):
        return QueryIntent.CODE_DISCOVERY
    return QueryIntent.GENERAL


def select_providers(query: str, config: SearchConfig) -> tuple[str, ...]:
    if not config.routing_enabled:
        return config.providers
    intent = classify(query)
    primary = PRIMARY[intent]
    ordered = ([primary] if primary else []) + list(SECONDARY[intent])
    selected = [name for name in ordered if name in config.providers]
    selected += [name for name in config.providers if name not in selected]
    return tuple(dict.fromkeys(selected))
