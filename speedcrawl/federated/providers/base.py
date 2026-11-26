"""Shared HTTP plumbing for search providers."""

from __future__ import annotations

import asyncio
from typing import Any

import requests

from ..models import ProviderHealth, SearchResult
from ..errors import ProviderError, ProviderParseError, ProviderRateLimited, ProviderTimeout

DEFAULT_HEADERS = {"Accept": "application/json"}


class BaseProvider:
    name = "base"
    source_type = "general"

    def __init__(self, api_base: str, user_agent: str) -> None:
        self.api_base = api_base.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, **DEFAULT_HEADERS})

    def _get_json(self, path: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
        url = self.api_base + path
        try:
            response = self.session.get(url, params=params, timeout=timeout)
        except requests.Timeout as exc:
            raise ProviderTimeout(f"Timeout calling {self.name}: {exc}") from exc
        except requests.RequestException as exc:
            raise ProviderError(f"Request to {self.name} failed: {exc}") from exc
        if response.status_code == 429:
            raise ProviderRateLimited(f"{self.name} rate limited")
        if response.status_code >= 500:
            raise ProviderError(f"{self.name} returned HTTP {response.status_code}")
        if response.status_code >= 400:
            raise ProviderError(f"{self.name} returned HTTP {response.status_code}")
        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderParseError(f"{self.name} returned invalid JSON") from exc
        if not isinstance(payload, dict):
            raise ProviderParseError(f"{self.name} returned an unexpected payload")
        return payload

    async def search(self, query: str, *, limit: int = 10, timeout: float = 5.0) -> list[SearchResult]:
        return await asyncio.to_thread(self._search_sync, query, limit=limit, timeout=timeout)

    def _search_sync(self, query: str, *, limit: int, timeout: float) -> list[SearchResult]:
        raise NotImplementedError

    async def healthcheck(self) -> ProviderHealth:
        return ProviderHealth(name=self.name)
