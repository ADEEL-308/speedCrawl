"""Optional JavaScript rendering with Playwright/Chromium.

Used when a page needs JS execution before its content appears (SPAs, React,
Vue, lazy-loaded articles). Falls back with a clear error if Playwright or the
Chromium browser is not installed.
"""

from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass

from .errors import RenderError

INSTALL_HINT = (
    "JavaScript rendering needs Playwright. Install it with: "
    "pip install -r requirements-js.txt && python -m playwright install chromium"
)


@dataclass
class RenderedPage:
    html: str
    final_url: str
    status_code: int = 200
