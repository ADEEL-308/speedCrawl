"""Typed errors for federated search providers."""

from __future__ import annotations


class FederatedSearchError(Exception):
    """Base class for federated search errors."""


class ConfigError(FederatedSearchError):
    """Invalid configuration."""


class ProviderError(FederatedSearchError):
    """A provider request or response failed."""


class ProviderTimeout(ProviderError):
    """A provider did not respond in time."""


class ProviderRateLimited(ProviderError):
    """A provider returned HTTP 429."""


class ProviderParseError(ProviderError):
    """A provider response could not be parsed."""
