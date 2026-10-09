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


def playwright_mock(html: str = JS_HTML, status: int = 200, error: Exception | None = None):
    """Build a mocked sync_playwright context manager."""
    response = MagicMock()
    response.status = status
    page = MagicMock()
    page.goto.return_value = response
    page.content.return_value = html
    page.url = "https://example.com/app"
    context = MagicMock()
    context.new_page.return_value = page
    browser = MagicMock()
    browser.new_context.return_value = context
    playwright = MagicMock()
    playwright.chromium.launch.return_value = browser

    manager = MagicMock()
    if error is not None:
        manager.__enter__.side_effect = error
    else:
        manager.__enter__.return_value = playwright
    return manager, page, browser
