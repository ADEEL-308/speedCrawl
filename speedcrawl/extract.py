"""LLM-agnostic structured extraction.

Two modes:

  Mode A (default, "agent"): no external model at all. We scrape the page and return
      the Markdown together with the JSON schema and an instruction. The LLM that is
      already calling us (Claude Code, OpenCode, Cursor, any editor) produces the JSON.
      Works with any model, including free ones, with zero setup or API keys.

  Mode B ("llm"): a configured provider does the extraction itself. Supported:
      none | ollama | opencode | openai-compatible | anthropic
      Selected with SPEEDCRAWL_LLM_PROVIDER. Provider calls use only the standard library.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .errors import ExtractionError
from .scraper import scrape

PROVIDERS = ("none", "ollama", "opencode", "openai-compatible", "anthropic")
DEFAULT_MAX_CHARS = 12000
