"""Offline unit tests - no network calls."""

from __future__ import annotations

import io
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from speedcrawl.cache import Cache
from speedcrawl.errors import FetchError, RobotsDenied
from speedcrawl.scraper import extract, normalize_url, scrape

SAMPLE_HTML = """
<html><head>
  <title>speedCrawl Test Article</title>
  <meta name="description" content="A test description for the article.">
</head><body>
  <nav><a href="/home">Home</a> | <a href="/about">About</a></nav>
  <article>
    <h1>speedCrawl Test Article</h1>
    <p>Published by the speedCrawl test suite. This article explains how a local scraper
    turns ordinary web pages into clean Markdown that large language models can read
    easily, without paying for a hosted service or sending data to a third party.</p>
    <p>The first paragraph is long enough for the extraction library to recognise it as
    article content. We add a second paragraph with a <a href="https://example.com">link</a>
    to check that links survive the conversion to Markdown output.</p>
    <h2>Why local scraping matters</h2>
    <p>Running the scraper on your own machine keeps the data private and avoids API
    keys, usage limits, and monthly bills. It also lets you customise every step of
    the pipeline, from the HTTP headers to the Markdown formatting rules.</p>
    <ul><li>First bullet point about privacy.</li><li>Second bullet point about cost.</li></ul>
  </article>
</body></html>
"""


def fake_response(status: int = 200, html: str = SAMPLE_HTML, url: str = "https://example.com/article"):
    resp = MagicMock()
    resp.status_code = status
    resp.text = html
    resp.url = url
    resp.headers = {"Content-Type": "text/html; charset=utf-8"}
    resp.encoding = "utf-8"
    return resp


class NormalizeUrlTests(unittest.TestCase):
    def test_adds_scheme(self):
        self.assertEqual(normalize_url("example.com/a"), "https://example.com/a")

    def test_rejects_bad_url(self):
        with self.assertRaises(ValueError):
            normalize_url("ftp://example.com")

    def test_rejects_empty(self):
        with self.assertRaises(ValueError):
            normalize_url("   ")


class ExtractTests(unittest.TestCase):
    def test_clean_markdown(self):
        md, text, meta = extract(SAMPLE_HTML, "https://example.com/article")
        self.assertIn("speedCrawl Test Article", md)
        self.assertIn("Why local scraping matters", md)
        self.assertIn("[link](https://example.com)", md)
        self.assertIn("privacy", text)
        self.assertEqual(meta["title"], "speedCrawl Test Article")
        self.assertEqual(meta["description"], "A test description for the article.")

    def test_raw_keeps_html(self):
        md, _text, _meta = extract(SAMPLE_HTML, raw=True)
        self.assertIn("<html>", md)
        self.assertIn("<article>", md)

    def test_fallback_for_sparse_page(self):
        md, _text, _meta = extract("<html><body><p>Short note here.</p></body></html>")
        self.assertIn("Short note here.", md)


class CacheTests(unittest.TestCase):
    def test_roundtrip_and_expiry(self):
        with TemporaryDirectory() as tmp:
            cache = Cache(Path(tmp) / "cache.sqlite3")
            payload = {"markdown": "hello", "word_count": 1}
            cache.set("https://example.com", payload)
            self.assertEqual(cache.get("https://example.com", 60), payload)
            self.assertEqual(cache.get("https://example.com", -1), payload)

            with cache._connection() as conn:
                conn.execute(
                    "UPDATE scrape_cache SET fetched_at = ?", (time.time() - 100,)
                )
            self.assertIsNone(cache.get("https://example.com", 10))
            self.assertIsNotNone(cache.get("https://example.com", -1))
            self.assertEqual(cache.clear(), 1)


class ScrapeTests(unittest.TestCase):
    def test_scrape_happy_path_and_cache(self):
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "cache.sqlite3"
            session = MagicMock()
            session.get.return_value = fake_response()
            with patch("speedcrawl.scraper._make_session", return_value=session):
                first = scrape("example.com/article", cache_path=db)
                self.assertFalse(first.from_cache)
                self.assertEqual(first.status_code, 200)
                self.assertIn("speedCrawl Test Article", first.markdown)
                self.assertGreater(first.word_count, 20)

                second = scrape("https://example.com/article", cache_path=db)
                self.assertTrue(second.from_cache)
                self.assertEqual(second.markdown, first.markdown)
            self.assertEqual(session.get.call_count, 1)

    def test_refresh_bypasses_read_but_writes(self):
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "cache.sqlite3"
            session = MagicMock()
            session.get.return_value = fake_response()
            with patch("speedcrawl.scraper._make_session", return_value=session):
                scrape("https://example.com/article", cache_path=db)
                fresh = scrape("https://example.com/article", cache_path=db, refresh=True)
                self.assertFalse(fresh.from_cache)
                self.assertEqual(session.get.call_count, 2)

    def test_http_error_raises_fetch_error(self):
        session = MagicMock()
        session.get.return_value = fake_response(status=404)
        with patch("speedcrawl.scraper._make_session", return_value=session):
            with self.assertRaises(FetchError):
                scrape("https://example.com/missing", use_cache=False)

    def test_robots_denied(self):
        with patch("speedcrawl.scraper.robots_allowed", return_value=False):
            with self.assertRaises(RobotsDenied):
                scrape("https://example.com", use_cache=False, check_robots=True)


class CliTests(unittest.TestCase):
    def test_cli_prints_markdown(self):
        from speedcrawl.cli import main

        fake = MagicMock()
        fake.markdown = "# Hello from CLI"
        with patch("speedcrawl.cli.scrape", return_value=fake):
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["scrape", "https://example.com", "--no-cache"])
        self.assertEqual(code, 0)
        self.assertIn("# Hello from CLI", out.getvalue())


if __name__ == "__main__":
    unittest.main()
