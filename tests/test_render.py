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
