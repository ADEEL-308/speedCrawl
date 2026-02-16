"""The core: download a URL and turn it into clean, LLM-ready Markdown."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import trafilatura

from .cache import Cache, default_cache_path
from .errors import FetchError, RobotsDenied

DEFAULT_USER_AGENT = "speedCrawl/1.0 (+https://github.com/ADEEL-308/speedCrawl; free local web scraper)"
