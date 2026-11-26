"""Federated search subsystem."""

from __future__ import annotations

from .config import SearchConfig, load_config
from .models import FederatedSearchResponse, SearchResult
from .orchestrator import FederatedSearcher, search_federated, search_federated_sync
from .ranking import rank_results

__all__ = [
    "SearchConfig",
    "load_config",
    "SearchResult",
    "FederatedSearchResponse",
    "FederatedSearcher",
    "search_federated",
    "search_federated_sync",
    "rank_results",
]
