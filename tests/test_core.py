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
