"""Command-line interface: `python -m speedcrawl scrape <url>`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .cache import default_cache_path
from .errors import speedCrawlError
from .scraper import DEFAULT_USER_AGENT, scrape
