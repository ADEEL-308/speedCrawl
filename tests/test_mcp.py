"""MCP server smoke tests (no running client needed)."""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import MagicMock, patch

from speedcrawl import mcp_server
from speedcrawl.errors import FetchError
from speedcrawl.scraper import ScrapeResult

SCHEMA = {"type": "object", "properties": {"title": {"type": "string"}}}


def fake_page() -> ScrapeResult:
    return ScrapeResult(
        url="https://example.com",
        final_url="https://example.com",
        status_code=200,
        title="Example",
        markdown="# Example",
        text="Example",
        word_count=1,
    )


def _fn(tool):
    return getattr(tool, "fn", tool)
