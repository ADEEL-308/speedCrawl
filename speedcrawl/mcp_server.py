"""MCP server exposing speedCrawl to any MCP-capable LLM client.

Works with Claude Code, OpenCode, Cursor, VS Code, and other MCP clients.
Run: python -m speedcrawl.mcp_server   (stdio transport)
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from .crawler import crawl
from .errors import speedCrawlError
from .extract import extract
from .scraper import scrape
from .search import search

mcp = FastMCP("speedcrawl")
