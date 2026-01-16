"""Exceptions raised by speedCrawl."""


class speedCrawlError(Exception):
    """Base class for all speedCrawl errors."""


class FetchError(speedCrawlError):
    """The page could not be downloaded."""


class RobotsDenied(speedCrawlError):
    """robots.txt disallowed the URL and --robots was enabled."""


class ExtractionError(speedCrawlError):
    """Structured extraction failed (bad schema, provider error, invalid JSON)."""


class RenderError(speedCrawlError):
    """Playwright is missing or the JS page could not be rendered."""
