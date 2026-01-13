"""Exceptions raised by speedCrawl."""


class speedCrawlError(Exception):
    """Base class for all speedCrawl errors."""


class FetchError(speedCrawlError):
    """The page could not be downloaded."""
