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


class RenderPageTests(unittest.TestCase):
    def test_renders_html_and_status(self):
        manager, page, browser = playwright_mock()
        with patch("playwright.sync_api.sync_playwright", return_value=manager):
            result = render_page("https://example.com", extra_wait_ms=10)
        self.assertIn("injected by JavaScript", result.html)
        self.assertEqual(result.final_url, "https://example.com/app")
        self.assertEqual(result.status_code, 200)
        page.goto.assert_called_once()
        page.wait_for_timeout.assert_called()
        browser.close.assert_called_once()

    def test_scroll(self):
        manager, page, _browser = playwright_mock()
        with patch("playwright.sync_api.sync_playwright", return_value=manager):
            render_page("https://example.com", extra_wait_ms=10, scroll=True)
        page.evaluate.assert_called_once()

    def test_render_inside_asyncio_loop(self):
        """MCP/FastAPI run an event loop; Playwright sync must move to a thread."""
        manager, _page, _browser = playwright_mock()

        async def run():
            with patch("playwright.sync_api.sync_playwright", return_value=manager):
                return render_page("https://example.com", extra_wait_ms=10)

        result = asyncio.run(run())
        self.assertIn("injected by JavaScript", result.html)

    def test_invalid_wait_until(self):
        with self.assertRaises(RenderError):
            render_page("https://example.com", wait_until="sometimes")

    def test_missing_browser_gives_install_hint(self):
        manager, _page, _browser = playwright_mock(error=Exception("Executable doesn't exist, run playwright install"))
        with patch("playwright.sync_api.sync_playwright", return_value=manager):
            with self.assertRaises(RenderError) as ctx:
                render_page("https://example.com")
        self.assertIn("playwright install chromium", str(ctx.exception))


class ScrapeRenderTests(unittest.TestCase):
    def test_scrape_uses_renderer(self):
        rendered = RenderedPage(html=JS_HTML, final_url="https://example.com/app", status_code=200)
        with (
            patch("speedcrawl.render.render_page", return_value=rendered) as mocked,
            patch("speedcrawl.scraper._make_session", side_effect=AssertionError("HTTP must not be used")),
        ):
            result = scrape("https://example.com", render=True, use_cache=False)
        self.assertIn("This paragraph only exists after the browser runs", result.markdown)
        self.assertEqual(result.final_url, "https://example.com/app")
        mocked.assert_called_once()

    def test_render_and_plain_cache_are_separate(self):
        rendered = RenderedPage(html=JS_HTML, final_url="https://example.com/app", status_code=200)
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "cache.sqlite3"
            with (
                patch("speedcrawl.render.render_page", return_value=rendered),
                patch("speedcrawl.scraper._make_session") as session,
            ):
                session.return_value.get.return_value = MagicMock(
                    status_code=200,
                    text="<html><body><p>Plain HTTP content here, long enough to be extracted as an article paragraph by the library.</p></body></html>",
                    url="https://example.com",
                    headers={"Content-Type": "text/html"},
                    encoding="utf-8",
                )
                js_result = scrape("https://example.com", render=True, cache_path=db)
                plain_result = scrape("https://example.com", render=False, cache_path=db)
                js_cached = scrape("https://example.com", render=True, cache_path=db)
        self.assertTrue(js_cached.from_cache)
        self.assertIn("This paragraph only exists after the browser runs", js_result.markdown)
        self.assertNotIn("This paragraph only exists after the browser runs", plain_result.markdown)
        self.assertEqual(session.return_value.get.call_count, 1)

    def test_render_error_propagates(self):
        with patch("speedcrawl.render.render_page", side_effect=RenderError("install chromium")):
            with self.assertRaises(RenderError):
                scrape("https://example.com", render=True, use_cache=False)


if __name__ == "__main__":
    unittest.main()
