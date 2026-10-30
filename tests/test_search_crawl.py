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
