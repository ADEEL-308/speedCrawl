"""URL and text normalization for federated search."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "gbraid", "wbraid", "mc_cid", "mc_eid", "ref",
}
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")


def canonicalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        raise ValueError(f"Not an http(s) URL: {url!r}")
    scheme = parts.scheme.lower()
    host = parts.netloc.lower()
    host = re.sub(r":(80|443)$", "", host)
    path = parts.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    pairs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() not in TRACKING_PARAMS]
    query = urlencode(sorted(pairs))
    return urlunsplit((scheme, host, path, query, ""))


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text).lower()
    tokens: list[str] = []
    for token in TOKEN_RE.findall(normalized):
        tokens.append(token)
        if "-" in token:
            tokens.extend(part for part in token.split("-") if part)
    return tokens


GENERIC_TERMS = {
    "documentation", "docs", "doc", "tutorial", "guide", "examples", "example",
    "latest", "current", "what", "is", "the", "a", "an", "how", "to", "why",
    "and", "or", "for", "in", "of", "with", "open", "source", "best", "good",
    "free", "library", "framework", "tool", "tools", "difference", "between",
    "does", "do", "use", "used", "why", "where",
}


def core_query(query: str, max_terms: int = 6) -> str:
    kept = [token for token in tokenize(query) if token not in GENERIC_TERMS]
    return " ".join(dict.fromkeys(kept))[:200] or query.strip()


def domain_of(url: str) -> str:
    return urlsplit(url).netloc.lower().removeprefix("www.")


def title_tokens(title: str) -> set[str]:
    return set(tokenize(title))
