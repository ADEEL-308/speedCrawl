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


class MCPTests(unittest.TestCase):
    def test_four_tools_registered(self):
        tools = asyncio.run(mcp_server.mcp.list_tools())
        names = {tool.name for tool in tools}
        self.assertTrue({"scrape_page", "search_web", "crawl_site", "extract_data"}.issubset(names))

    def test_scrape_tool(self):
        with patch("speedcrawl.mcp_server.scrape", return_value=fake_page()):
            result = _fn(mcp_server.scrape_page)(url="https://example.com")
        self.assertEqual(result["title"], "Example")
        self.assertEqual(result["markdown"], "# Example")

    def test_extract_tool_mode_a(self):
        response = MagicMock()
        response.to_dict.return_value = {"mode": "agent", "provider": "none", "data": None}
        with patch("speedcrawl.mcp_server.extract", return_value=response) as mocked:
            result = _fn(mcp_server.extract_data)(url="https://example.com", schema=SCHEMA)
        self.assertEqual(result["mode"], "agent")
        mocked.assert_called_once()

    def test_errors_are_readable(self):
        with patch("speedcrawl.mcp_server.scrape", side_effect=FetchError("HTTP 404")):
            with self.assertRaises(ValueError) as ctx:
                _fn(mcp_server.scrape_page)(url="https://example.com/missing")
        self.assertIn("HTTP 404", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
