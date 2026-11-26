"""MCP server exposing speedCrawl to any MCP-capable LLM client.

Works with Claude Code, OpenCode, Cursor, VS Code, and other MCP clients.
Run: python -m speedcrawl.mcp_server   (stdio transport)
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from .crawler import crawl
from .errors import speedCrawlError
from .extract import extract
from .federated.errors import FederatedSearchError
from .scraper import scrape
from .search import search

mcp = FastMCP("speedcrawl")


def _call(fn: Any, **kwargs: Any) -> dict[str, Any]:
    """Run a speedCrawl function and give MCP clients a readable error."""
    try:
        return fn(**kwargs)
    except speedCrawlError as exc:
        raise ValueError(str(exc)) from exc


@mcp.tool()
def scrape_page(
    url: str,
    raw: bool = False,
    refresh: bool = False,
    use_cache: bool = True,
    render: bool = False,
    render_wait_ms: int = 1500,
    render_wait_until: str = "domcontentloaded",
    render_scroll: bool = False,
) -> dict[str, Any]:
    """Fetch one URL and return clean, LLM-ready Markdown with metadata.

    Args:
        url: Web page URL (https:// added if omitted).
        raw: Return raw HTML instead of clean Markdown.
        refresh: Bypass the cache and fetch a fresh copy.
        use_cache: Read/write the local SQLite cache.
        render: Run JavaScript in headless Chromium (Playwright) before extraction.
        render_wait_ms: Extra pause after load so JS can settle.
        render_wait_until: 'domcontentloaded', 'load', 'networkidle' or 'commit'.
        render_scroll: Scroll to the bottom to trigger lazy-loaded content.
    """
    return _call(
        scrape,
        url=url,
        raw=raw,
        refresh=refresh,
        use_cache=use_cache,
        render=render,
        render_wait_ms=render_wait_ms,
        render_wait_until=render_wait_until,
        render_scroll=render_scroll,
    ).to_dict()


@mcp.tool()
def search_web(
    query: str,
    limit: int = 10,
    provider: str | None = None,
    scrape_results: bool = False,
    engines: str = "google",
) -> dict[str, Any]:
    """Search the web and return titles, URLs and snippets.

    Args:
        query: Search terms.
        limit: Number of results (1-50).
        provider: 'auto' (local SearXNG then Bing), 'searxng', 'duckduckgo' or 'bing'; omit to use SPEEDCRAWL_SEARCH_PROVIDER or 'auto'.
        scrape_results: Also attach full Markdown for the top results.
        engines: SearXNG engine(s) to use; 'google' by default.
    """
    return _call(
        search,
        query=query,
        limit=limit,
        provider=provider,
        scrape_results=scrape_results,
        engines=engines,
    ).to_dict()


@mcp.tool()
def search_federated(
    query: str,
    limit: int = 10,
    providers: list[str] | None = None,
    include_provider_status: bool = False,
) -> dict[str, Any]:
    """Federated web search across free, keyless sources with local ranking.

    Args:
        query: Search question.
        limit: Number of results (1-50).
        providers: Optional list of github, stackexchange, wikipedia.
        include_provider_status: Include provider health, latency and result counts.
    """
    from .federated import search_federated_sync

    try:
        return search_federated_sync(
            query,
            limit=limit,
            providers=providers,
            include_provider_status=include_provider_status,
        ).to_dict()
    except (ValueError, FederatedSearchError) as exc:
        raise ValueError(str(exc)) from exc


@mcp.tool()
def crawl_site(
    url: str,
    max_pages: int = 10,
    depth: int = 1,
    delay: float = 0.5,
    include: str | None = None,
    exclude: str | None = None,
    allow_external: bool = False,
    render: bool = False,
    render_wait_ms: int = 1500,
    render_wait_until: str = "domcontentloaded",
    render_scroll: bool = False,
) -> dict[str, Any]:
    """Crawl a website and return Markdown for each visited page.

    Args:
        url: Starting URL.
        max_pages: Maximum number of pages to scrape (1-200).
        depth: Link levels to follow; 0 = start page only.
        delay: Seconds to pause between pages (politeness).
        include: Regex; only matching URLs are followed.
        exclude: Regex; matching URLs are skipped.
        allow_external: Follow links to other domains when true.
        render: Run JavaScript on each page with Playwright/Chromium.
        render_wait_ms: Extra pause after load.
        render_wait_until: 'domcontentloaded', 'load', 'networkidle' or 'commit'.
        render_scroll: Scroll to trigger lazy-loaded content.
    """
    return _call(
        crawl,
        url=url,
        max_pages=max_pages,
        max_depth=depth,
        delay=delay,
        include=include,
        exclude=exclude,
        allow_external=allow_external,
        render=render,
        render_wait_ms=render_wait_ms,
        render_wait_until=render_wait_until,
        render_scroll=render_scroll,
    ).to_dict()


@mcp.tool()
def extract_data(
    url: str,
    schema: dict[str, Any],
    instruction: str | None = None,
    provider: str | None = None,
    render: bool = False,
    render_wait_ms: int = 1500,
    render_wait_until: str = "domcontentloaded",
    render_scroll: bool = False,
) -> dict[str, Any]:
    """Extract structured JSON from a web page.

    IMPORTANT (default mode 'none'): the returned payload contains 'markdown',
    'schema' and 'instruction'. YOU (the calling LLM) must produce the final JSON
    object from that Markdown, matching the schema, and return it to the user.
    No external model or API key is needed.

    If the user has configured an LLM provider (ollama/opencode/openai-compatible/
    anthropic) via SPEEDCRAWL_LLM_PROVIDER or the provider argument, this tool calls
    that model and returns the parsed JSON directly in the 'data' field.

    Args:
        url: Page URL to extract from.
        schema: JSON Schema describing the desired output object.
        instruction: Optional extra extraction instruction.
        provider: Optional LLM provider; omit to use the configured default ('none').
        render: Run JavaScript before extraction (Playwright).
        render_wait_ms: Extra pause after load.
        render_wait_until: 'domcontentloaded', 'load', 'networkidle' or 'commit'.
        render_scroll: Scroll to trigger lazy-loaded content.
    """
    return _call(
        extract,
        url=url,
        schema=schema,
        instruction=instruction,
        provider=provider,
        render=render,
        render_wait_ms=render_wait_ms,
        render_wait_until=render_wait_until,
        render_scroll=render_scroll,
    ).to_dict()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
