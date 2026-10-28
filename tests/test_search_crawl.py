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
