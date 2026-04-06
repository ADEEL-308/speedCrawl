"""Breadth-first crawler: follow same-domain links and scrape each page."""

from __future__ import annotations

import re
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup

from .errors import speedCrawlError
from .scraper import DEFAULT_USER_AGENT, normalize_url, robots_allowed, scrape
