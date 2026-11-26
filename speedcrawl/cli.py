"""Command-line interface: `python -m speedcrawl scrape <url>`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .cache import default_cache_path
from .errors import speedCrawlError
from .scraper import DEFAULT_USER_AGENT, scrape


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="speedcrawl",
        description="speedCrawl - scrape a URL into clean, LLM-ready Markdown (100% local, no API key).",
    )
    parser.add_argument("-V", "--version", action="version", version=f"speedcrawl {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_scrape = sub.add_parser("scrape", help="scrape one URL")
    p_scrape.add_argument("url", help="URL to scrape (https:// added if omitted)")
    p_scrape.add_argument("-o", "--output", type=Path, help="write result to a file")
    p_scrape.add_argument("--json", action="store_true", help="print full JSON result instead of Markdown")
    p_scrape.add_argument("--no-cache", action="store_true", help="do not read or write the cache")
    p_scrape.add_argument("--refresh", action="store_true", help="ignore cached copy, fetch fresh")
    p_scrape.add_argument("--raw", action="store_true", help="keep raw HTML instead of clean Markdown")
    p_scrape.add_argument("--robots", action="store_true", help="honour robots.txt")
    p_scrape.add_argument("--timeout", type=float, default=20.0, help="request timeout in seconds")
    p_scrape.add_argument("--ua", default=DEFAULT_USER_AGENT, help="custom User-Agent")
    p_scrape.add_argument("--js", action="store_true", help="render JavaScript with Playwright/Chromium")
    p_scrape.add_argument("--wait-ms", type=int, default=1500, help="extra wait after JS page load")
    p_scrape.add_argument(
        "--wait-until", default="domcontentloaded",
        choices=["load", "domcontentloaded", "networkidle", "commit"],
    )
    p_scrape.add_argument("--scroll", action="store_true", help="scroll to trigger lazy-loaded content")

    p_search = sub.add_parser("search", help="search the web (SearXNG local, Bing fallback)")
    p_search.add_argument("query", help="search query")
    p_search.add_argument("-n", "--limit", type=int, default=10, help="number of results (default: 10)")
    p_search.add_argument(
        "--provider", choices=["auto", "searxng", "duckduckgo", "bing"], default="auto"
    )
    p_search.add_argument("--searxng-url", default=None, help="SearXNG base URL (default: http://127.0.0.1:8080)")
    p_search.add_argument("--engines", default=None, help="SearXNG engine(s), e.g. google (default: google)")
    p_search.add_argument("--scrape", action="store_true", help="attach full Markdown for the top results")
    p_search.add_argument("--scrape-limit", type=int, default=3, help="how many results to scrape")
    p_search.add_argument("--json", action="store_true", help="print full JSON result")
    p_search.add_argument("-o", "--output", type=Path, help="write result to a file")
    p_search.add_argument("--no-cache", action="store_true")
    p_search.add_argument("--timeout", type=float, default=10.0)
    p_search.add_argument("--federated", action="store_true", help="use federated search providers")
    p_search.add_argument("--providers", default=None, help="comma-separated providers: github,stackexchange,wikipedia")
    p_search.add_argument("--format", choices=["table", "json"], default="table")
    p_search.add_argument("--show-provider-status", action="store_true")

    p_crawl = sub.add_parser("crawl", help="crawl pages on the same domain")
    p_crawl.add_argument("url", help="starting URL")
    p_crawl.add_argument("--max-pages", type=int, default=10)
    p_crawl.add_argument("--depth", type=int, default=1, help="how many link levels to follow")
    p_crawl.add_argument("--delay", type=float, default=0.5, help="seconds between requests")
    p_crawl.add_argument("--include", default=None, help="regex for URLs to include")
    p_crawl.add_argument("--exclude", default=None, help="regex for URLs to skip")
    p_crawl.add_argument("--external", action="store_true", help="allow other domains")
    p_crawl.add_argument("--robots", action="store_true", help="honour robots.txt")
    p_crawl.add_argument("--raw", action="store_true", help="keep raw HTML instead of Markdown")
    p_crawl.add_argument("--json", action="store_true", help="print full JSON result")
    p_crawl.add_argument("-o", "--output", type=Path, help="write result to a file")
    p_crawl.add_argument("--out-dir", type=Path, help="save each page as <index>.md in this directory")
    p_crawl.add_argument("--no-cache", action="store_true")
    p_crawl.add_argument("--timeout", type=float, default=20.0)
    p_crawl.add_argument("--js", action="store_true", help="render JavaScript with Playwright/Chromium")
    p_crawl.add_argument("--wait-ms", type=int, default=1500)
    p_crawl.add_argument(
        "--wait-until", default="domcontentloaded",
        choices=["load", "domcontentloaded", "networkidle", "commit"],
    )
    p_crawl.add_argument("--scroll", action="store_true")

    p_extract = sub.add_parser(
        "extract", help="structured extraction (no LLM by default: calling agent does it)"
    )
    p_extract.add_argument("url", help="URL to extract from")
    p_extract.add_argument("--schema", required=True, help="JSON schema, inline or path to a .json file")
    p_extract.add_argument("--instruction", default=None, help="extra instruction for the extraction")
    p_extract.add_argument(
        "--provider", choices=["none", "ollama", "opencode", "openai-compatible", "anthropic"],
        default=None, help="LLM provider for Mode B (default: none = Mode A)",
    )
    p_extract.add_argument("--model", default=None, help="model name for the chosen provider")
    p_extract.add_argument("-o", "--output", type=Path, help="write JSON to a file")
    p_extract.add_argument("--no-cache", action="store_true")
    p_extract.add_argument("--timeout", type=float, default=60.0)
    p_extract.add_argument("--js", action="store_true", help="render JavaScript before extracting")
    p_extract.add_argument("--wait-ms", type=int, default=1500)
    p_extract.add_argument(
        "--wait-until", default="domcontentloaded",
        choices=["load", "domcontentloaded", "networkidle", "commit"],
    )
    p_extract.add_argument("--scroll", action="store_true")

    p_cache = sub.add_parser("cache", help="manage the local cache")
    cache_sub = p_cache.add_subparsers(dest="cache_command")
    cache_sub.add_parser("clear", help="delete all cached pages")
    cache_sub.add_parser("path", help="show the cache database path")

    p_serve = sub.add_parser("serve", help="run the local HTTP API (FastAPI)")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)

    return parser


def _cmd_scrape(args: argparse.Namespace) -> int:
    result = scrape(
        args.url,
        timeout=args.timeout,
        use_cache=not args.no_cache,
        refresh=args.refresh,
        raw=args.raw,
        check_robots=args.robots,
        user_agent=args.ua,
        render=args.js,
        render_wait_ms=args.wait_ms,
        render_wait_until=args.wait_until,
        render_scroll=args.scroll,
    )
    content = json.dumps(result.to_dict(), indent=2, ensure_ascii=False) if args.json else result.markdown
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content, encoding="utf-8")
        print(
            f"Saved {result.final_url} -> {args.output} "
            f"({result.word_count} words, {result.elapsed_ms} ms, cache={result.from_cache})",
            file=sys.stderr,
        )
    else:
        print(content)
    return 0


def _render_federated(response: Any) -> str:
    lines = [
        "speedCrawl Federated Search",
        "",
        f"Query: {response.query}  |  intent: {response.intent}  |  {len(response.results)} result(s)",
        "",
        "Rank  Source         Title",
        "----  -------------  ---------------------------------",
    ]
    for item in response.results:
        source = str(item.get("source", ""))[:13]
        title = str(item.get("title", ""))[:48]
        lines.append(f"{item.get('rank', 0):<5} {source:<14} {title}")
    if response.provider_status:
        lines += ["", "Providers:"]
        for name, status in response.provider_status.items():
            latency = status.get("latency_ms")
            lines.append(f"  {name:<14} {status.get('status', 'unknown'):<10} {latency if latency is not None else '-'} ms")
    lines += ["", f"Partial: {response.partial_results}  |  Cached: {response.cached}  |  {response.elapsed_ms} ms"]
    return "\n".join(lines) + "\n"


def _cmd_search(args: argparse.Namespace) -> int:
    if args.federated:
        from .federated import search_federated_sync

        providers = [p.strip() for p in args.providers.split(",") if p.strip()] if args.providers else None
        response = search_federated_sync(
            args.query,
            limit=args.limit,
            providers=providers,
            include_provider_status=args.show_provider_status,
        )
        content = json.dumps(response.to_dict(), indent=2, ensure_ascii=False) if (args.json or args.format == "json") else _render_federated(response)
        _emit(content, args.output, response.intent)
        return 0 if response.results or not response.partial_results else 1

    from .search import search

    response = search(
        args.query,
        limit=args.limit,
        provider=args.provider,
        searxng_url=args.searxng_url,
        engines=args.engines,
        timeout=args.timeout,
        use_cache=not args.no_cache,
        scrape_results=args.scrape,
        scrape_limit=args.scrape_limit,
    )
    if args.json:
        content = json.dumps(response.to_dict(), indent=2, ensure_ascii=False)
    else:
        lines = [
            f"Query: {response.query}  |  engine: {response.provider}  |  "
            f"{response.result_count} result(s)  |  {response.elapsed_ms} ms"
            + ("  [cached]" if response.from_cache else ""),
            "",
        ]
        for i, hit in enumerate(response.results, 1):
            lines.append(f"{i}. {hit['title']}")
            lines.append(f"   {hit['url']}")
            if hit.get("snippet"):
                lines.append(f"   {hit['snippet']}")
            if hit.get("markdown") is not None:
                lines.append(f"   markdown: {len(hit['markdown'])} chars")
            lines.append("")
        content = "\n".join(lines)
    _emit(content, args.output, response.provider)
    return 0


def _cmd_crawl(args: argparse.Namespace) -> int:
    from .crawler import crawl

    response = crawl(
        args.url,
        max_pages=args.max_pages,
        max_depth=args.depth,
        delay=args.delay,
        include=args.include,
        exclude=args.exclude,
        allow_external=args.external,
        check_robots=args.robots,
        raw=args.raw,
        timeout=args.timeout,
        use_cache=not args.no_cache,
        output_dir=str(args.out_dir) if args.out_dir else None,
        render=args.js,
        render_wait_ms=args.wait_ms,
        render_wait_until=args.wait_until,
        render_scroll=args.scroll,
    )
    if args.json:
        content = json.dumps(response.to_dict(), indent=2, ensure_ascii=False)
    else:
        lines = [
            f"Crawl: {response.start_url}  |  {response.pages_crawled} page(s)  |  "
            f"{response.errors} error(s)  |  {response.elapsed_ms} ms",
            "",
        ]
        for page in response.pages:
            lines.append(f"- [{page['depth']}] {page['url']}  ({page['word_count']} words)")
            if page.get("title"):
                lines.append(f"    {page['title']}")
        lines.append("")
        lines.append(f"Output directory: {response.output_dir}" if response.output_dir else "")
        content = "\n".join(lines)
    _emit(content, args.output, "crawl")
    return 0


def _emit(content: str, output: Path | None, label: str) -> None:
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content, encoding="utf-8")
        print(f"Saved {label} result -> {output}", file=sys.stderr)
    else:
        print(content)


def _cmd_extract(args: argparse.Namespace) -> int:
    from .extract import extract

    schema_value = args.schema
    schema_file = Path(schema_value).expanduser()
    if schema_file.is_file():
        schema_value = schema_file.read_text(encoding="utf-8")

    provider = args.provider
    if args.model:
        model_env = {
            "ollama": "SPEEDCRAWL_OLLAMA_MODEL",
            "opencode": "SPEEDCRAWL_OPENCODE_MODEL",
            "openai-compatible": "SPEEDCRAWL_OPENAI_MODEL",
            "anthropic": "SPEEDCRAWL_ANTHROPIC_MODEL",
        }
        key = model_env.get(provider or os.environ.get("SPEEDCRAWL_LLM_PROVIDER", "none"))
        if key:
            os.environ[key] = args.model

    response = extract(
        args.url,
        schema_value,
        instruction=args.instruction,
        provider=provider,
        timeout=args.timeout,
        use_cache=not args.no_cache,
        render=args.js,
        render_wait_ms=args.wait_ms,
        render_wait_until=args.wait_until,
        render_scroll=args.scroll,
    )
    content = json.dumps(response.to_dict(), indent=2, ensure_ascii=False)
    _emit(content, args.output, "extract")
    return 0


def _cmd_cache(args: argparse.Namespace) -> int:
    from .cache import Cache

    if args.cache_command == "path":
        print(default_cache_path())
        return 0
    if args.cache_command == "clear":
        removed = Cache().clear()
        print(f"Cleared {removed} cached page(s).")
        return 0
    print("Usage: speedcrawl cache {clear|path}", file=sys.stderr)
    return 2


def _cmd_serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn
    except ImportError:
        print("uvicorn is not installed. Run: pip install -r requirements.txt", file=sys.stderr)
        return 2
    from .api import app

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2

    handlers = {
        "scrape": _cmd_scrape,
        "search": _cmd_search,
        "crawl": _cmd_crawl,
        "extract": _cmd_extract,
        "cache": _cmd_cache,
        "serve": _cmd_serve,
    }
    try:
        return handlers[args.command](args)
    except (speedCrawlError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
