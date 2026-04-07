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

SKIP_EXT = re.compile(
    r"\.(?:pdf|docx?|xlsx?|pptx?|zip|tar|gz|rar|7z|png|jpe?g|gif|svg|webp|"
    r"mp[34]|avi|mov|exe|dmg|apk|bin|iso|css|js|json|xml|rss|atom)(?:\?|$)",
    re.IGNORECASE,
)
SKIP_SCHEMES = ("javascript:", "mailto:", "tel:", "data:", "#")
