"""Offline tests for /search and /crawl."""

from __future__ import annotations

import base64
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import requests

from speedcrawl.crawler import crawl
from speedcrawl.errors import FetchError
from speedcrawl.scraper import ScrapeResult
from speedcrawl.search import decode_bing_url, search

ENCODED = base64.urlsafe_b64encode(b"https://example.com/").decode().rstrip("=")
BING_HTML = f"""
<ul>
  <li class="b_algo">
    <h2><a href="https://www.bing.com/ck/a?u=a1{ENCODED}">Example Home</a></h2>
    <div class="b_caption"><p>First snippet from Bing.</p></div>
  </li>
  <li class="b_algo">
    <h2><a href="https://site2.example/page">Second Result</a></h2>
    <p>Second snippet from Bing.</p>
  </li>
</ul>
"""


def fake_get(*, text: str = BING_HTML, payload: dict | None = None, status: int = 200):
    resp = MagicMock()
    resp.status_code = status
    resp.text = text
    resp.json.return_value = payload or {}
    return resp


def fake_page(url: str, html: str = "", markdown: str = "content") -> ScrapeResult:
    return ScrapeResult(
        url=url,
        final_url=url,
        status_code=200,
        title="Test Page",
        markdown=markdown,
        text="content",
        word_count=1,
        html=html,
    )


class SearchTests(unittest.TestCase):
    def test_decode_bing_url(self):
        self.assertEqual(decode_bing_url(f"https://www.bing.com/ck/a?u=a1{ENCODED}"), "https://example.com/")
        self.assertEqual(decode_bing_url("https://direct.example/x"), "https://direct.example/x")

    def test_bing_parser(self):
        with patch("speedcrawl.search.requests.get", return_value=fake_get()):
            hits = search("test query", provider="bing", use_cache=False)
        self.assertEqual(hits.provider, "bing")
        self.assertEqual(hits.result_count, 2)
        self.assertEqual(hits.results[0]["title"], "Example Home")
        self.assertEqual(hits.results[0]["url"], "https://example.com/")
        self.assertEqual(hits.results[1]["snippet"], "Second snippet from Bing.")

    def test_searxng_parser(self):
        payload = {
            "results": [
                {"title": "Local Result", "url": "https://local.example/a", "content": "Local snippet", "engine": "google"}
            ]
        }
        with patch("speedcrawl.search.requests.get", return_value=fake_get(payload=payload)):
            hits = search("test", provider="searxng", use_cache=False)
        self.assertEqual(hits.provider, "searxng")
        self.assertEqual(hits.results[0]["source"], "google")

    def test_searxng_uses_google_engine(self):
        payload = {"results": [{"title": "G", "url": "https://g.example", "engine": "google"}]}
        with patch("speedcrawl.search.requests.get", return_value=fake_get(payload=payload)) as mocked:
            hits = search("query", provider="searxng", engines="google", use_cache=False)
        self.assertEqual(hits.provider, "searxng")
        self.assertEqual(hits.results[0]["source"], "google")
        self.assertEqual(mocked.call_args.kwargs["params"]["engines"], "google")
        self.assertNotIn("language", mocked.call_args.kwargs["params"])

    def test_duckduckgo_provider_alias(self):
        payload = {"results": [{"title": "DDG", "url": "https://ddg.example", "engine": "duckduckgo"}]}
        with patch("speedcrawl.search.requests.get", return_value=fake_get(payload=payload)) as mocked:
            hits = search("query", provider="duckduckgo", use_cache=False)
        self.assertEqual(hits.provider, "searxng")
        self.assertEqual(mocked.call_args.kwargs["params"]["engines"], "duckduckgo")
        self.assertEqual(hits.results[0]["source"], "duckduckgo")

    def test_searxng_retries_other_engines_when_empty(self):
        empty = fake_get(payload={"results": []})
        filled = fake_get(payload={"results": [{"title": "B", "url": "https://b.example", "engine": "bing"}]})
        with patch("speedcrawl.search.requests.get", side_effect=[empty, filled]) as mocked:
            hits = search("query", provider="searxng", engines="google", use_cache=False)
        self.assertEqual(mocked.call_count, 2)
        self.assertNotIn("engines", mocked.call_args_list[1].kwargs["params"])
        self.assertEqual(hits.results[0]["source"], "bing")

    def test_auto_falls_back_to_bing(self):
        with (
            patch("speedcrawl.search.search_searxng", side_effect=requests.ConnectionError("not running")),
            patch("speedcrawl.search.search_bing", return_value=[{"title": "B", "url": "https://b.example"}]),
        ):
            hits = search("test", provider="auto", use_cache=False)
        self.assertEqual(hits.provider, "bing")

    def test_all_providers_fail_raises(self):
        with (
            patch("speedcrawl.search.search_searxng", side_effect=requests.ConnectionError()),
            patch("speedcrawl.search.search_bing", side_effect=requests.ConnectionError()),
        ):
            with self.assertRaises(FetchError):
                search("test", provider="auto", use_cache=False)

    def test_cache(self):
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "cache.sqlite3"
            with patch("speedcrawl.search.requests.get", return_value=fake_get()) as mocked:
                first = search("hello", provider="bing", cache_path=db)
                second = search("hello", provider="bing", cache_path=db)
            self.assertFalse(first.from_cache)
            self.assertTrue(second.from_cache)
            self.assertEqual(mocked.call_count, 1)

    def test_scrape_enrichment(self):
        fake = fake_page("https://example.com/", markdown="# Full article")
        with (
            patch("speedcrawl.search.search_bing", return_value=[{"title": "A", "url": "https://example.com/", "snippet": "", "source": "bing"}]),
            patch("speedcrawl.search.scrape", return_value=fake),
        ):
            hits = search("test", provider="bing", use_cache=False, scrape_results=True, scrape_limit=1)
        self.assertEqual(hits.results[0]["markdown"], "# Full article")

    def test_empty_query(self):
        with self.assertRaises(ValueError):
            search("   ", use_cache=False)


class CrawlTests(unittest.TestCase):
    def _mock_pages(self):
        pages = {
            "https://example.com/": '<a href="/a">A</a><a href="/b">B</a>'
            '<a href="https://other.example/x">X</a><a href="/manual.pdf">PDF</a>',
            "https://example.com/a": '<a href="/deep">Deep</a>',
            "https://example.com/b": "",
            "https://example.com/deep": "",
        }

        def fetch(url, **kwargs):
            if url not in pages:
                raise FetchError(f"HTTP 404 for {url}")
            return fake_page(url, html=pages[url])

        return fetch

    def test_bfs_depth_and_same_domain(self):
        with patch("speedcrawl.crawler.scrape", side_effect=self._mock_pages()):
            result = crawl("https://example.com/", max_pages=10, max_depth=2, delay=0)
        urls = [p["url"] for p in result.pages]
        self.assertIn("https://example.com/", urls)
        self.assertIn("https://example.com/a", urls)
        self.assertIn("https://example.com/deep", urls)
        self.assertNotIn("https://other.example/x", urls)  # external skipped
        self.assertNotIn("https://example.com/manual.pdf", urls)  # file skipped
        depths = {p["url"]: p["depth"] for p in result.pages}
        self.assertEqual(depths["https://example.com/deep"], 2)
        self.assertEqual(result.pages_crawled, 4)

    def test_max_pages(self):
        with patch("speedcrawl.crawler.scrape", side_effect=self._mock_pages()):
            result = crawl("https://example.com/", max_pages=2, max_depth=3, delay=0)
        self.assertEqual(result.pages_crawled, 2)

    def test_include_exclude(self):
        with patch("speedcrawl.crawler.scrape", side_effect=self._mock_pages()):
            result = crawl("https://example.com/", max_pages=10, max_depth=1, delay=0, exclude=r"/b$")
        self.assertNotIn("https://example.com/b", [p["url"] for p in result.pages])

    def test_failed_pages_recorded(self):
        def fetch(url, **kwargs):
            if url == "https://example.com/b":
                raise FetchError("boom")
            return fake_page(url, html='<a href="/b">B</a>')

        with patch("speedcrawl.crawler.scrape", side_effect=fetch):
            result = crawl("https://example.com/", max_pages=5, max_depth=1, delay=0)
        self.assertEqual(result.errors, 1)
        self.assertIn("boom", result.failed[0]["error"])

    def test_output_dir_writes_markdown(self):
        with TemporaryDirectory() as tmp:
            with patch("speedcrawl.crawler.scrape", side_effect=self._mock_pages()):
                result = crawl("https://example.com/", max_pages=2, max_depth=1, delay=0, output_dir=tmp)
            files = sorted(Path(tmp).glob("*.md"))
            self.assertEqual(len(files), 2)
            self.assertEqual(files[0].read_text(), "content")
            self.assertTrue(Path(result.output_dir).is_dir())


if __name__ == "__main__":
    unittest.main()
