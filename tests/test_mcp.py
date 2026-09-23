"""MCP server smoke tests (no running client needed)."""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import MagicMock, patch

from speedcrawl import mcp_server
from speedcrawl.errors import FetchError
from speedcrawl.scraper import ScrapeResult

SCHEMA = {"type": "object", "properties": {"title": {"type": "string"}}}
