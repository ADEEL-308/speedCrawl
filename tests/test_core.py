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
