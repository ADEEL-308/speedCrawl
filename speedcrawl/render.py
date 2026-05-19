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


def _render_sync(
    url: str,
    *,
    wait_until: str = "domcontentloaded",
    extra_wait_ms: int = 1500,
    scroll: bool = False,
    timeout_ms: int = 30000,
    user_agent: str | None = None,
) -> RenderedPage:
    """Load `url` in headless Chromium and return the fully rendered HTML."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RenderError(INSTALL_HINT) from exc

    if wait_until not in {"load", "domcontentloaded", "networkidle", "commit"}:
        raise RenderError(f"Unknown wait_until value {wait_until!r}")

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    user_agent=user_agent or "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
                    viewport={"width": 1280, "height": 800},
                )
                page = context.new_page()
                response = page.goto(url, wait_until=wait_until, timeout=timeout_ms)
                status = response.status if response is not None else 200
                if extra_wait_ms > 0:
                    page.wait_for_timeout(extra_wait_ms)
                if scroll:
                    page.evaluate(
                        "() => window.scrollTo(0, document.body.scrollHeight)"
                    )
                    page.wait_for_timeout(min(extra_wait_ms, 800))
                return RenderedPage(
                    html=page.content(),
                    final_url=page.url or url,
                    status_code=status or 200,
                )
            finally:
                browser.close()
    except RenderError:
        raise
    except Exception as exc:
        message = str(exc).strip() or type(exc).__name__
        if "Executable doesn't exist" in message or "playwright install" in message.lower():
            raise RenderError(INSTALL_HINT) from exc
        raise RenderError(f"Failed to render {url} with Playwright: {message[:400]}") from exc


def render_page(
    url: str,
    *,
    wait_until: str = "domcontentloaded",
    extra_wait_ms: int = 1500,
    scroll: bool = False,
    timeout_ms: int = 30000,
    user_agent: str | None = None,
) -> RenderedPage:
    """Public renderer. Safe to call from CLI, FastAPI or an async MCP server.

    Playwright's sync API refuses to run in a thread that already has an asyncio
    loop (MCP/FastAPI). In that case we run the browser in a fresh worker thread.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return _render_sync(
            url,
            wait_until=wait_until,
            extra_wait_ms=extra_wait_ms,
            scroll=scroll,
            timeout_ms=timeout_ms,
            user_agent=user_agent,
        )

    outcome: dict[str, object] = {}

    def worker() -> None:
        try:
            outcome["value"] = _render_sync(
                url,
                wait_until=wait_until,
                extra_wait_ms=extra_wait_ms,
                scroll=scroll,
                timeout_ms=timeout_ms,
                user_agent=user_agent,
            )
        except BaseException as exc:  # re-raised on the calling thread
            outcome["error"] = exc

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    thread.join()
    if "error" in outcome:
        raise outcome["error"]  # type: ignore[misc]
    return outcome["value"]  # type: ignore[return-value]
