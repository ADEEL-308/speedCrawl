"""Optional FastAPI layer: Firecrawl-style `/scrape` endpoint, running locally."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .crawler import crawl
from .errors import ExtractionError, FetchError, speedCrawlError, RenderError, RobotsDenied
from .extract import extract
from .scraper import scrape
from .search import search

app = FastAPI(
    title="speedCrawl",
    version=__version__,
    description="Free, local URL -> Markdown scraper. No API key, no cloud.",
)
