"""Offline tests for Playwright rendering (browser is mocked)."""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from speedcrawl.errors import RenderError
from speedcrawl.render import RenderedPage, render_page
from speedcrawl.scraper import scrape

JS_HTML = """
<html><head><title>JS Rendered Page</title></head><body>
<div id="app">
  <h1>Content injected by JavaScript</h1>
  <p>This paragraph only exists after the browser runs the page scripts. It is long
  enough to be recognised as article content by trafilatura, so the Markdown output
  should contain it when JavaScript rendering is enabled.</p>
  <p>A second paragraph adds more detail about client-side rendering and why a plain
  HTTP fetch cannot see this text without executing JavaScript in a real browser.</p>
</div>
</body></html>
"""
