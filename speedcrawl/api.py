"""Optional FastAPI layer: Firecrawl-style `/scrape` endpoint, running locally."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .crawler import crawl
from .errors import ExtractionError, FetchError, speedCrawlError, RenderError, RobotsDenied
from .federated.errors import ConfigError, FederatedSearchError
from .extract import extract
from .scraper import scrape
from .search import search

app = FastAPI(
    title="speedCrawl",
    version=__version__,
    description="Free, local URL -> Markdown scraper. No API key, no cloud.",
)


class ExtractRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    url: str = Field(..., description="URL to extract from")
    json_schema: dict[str, Any] = Field(..., alias="schema", description="JSON Schema describing the output")
    instruction: str | None = None
    provider: str | None = Field(None, description="none | ollama | opencode | openai-compatible | anthropic")
    max_chars: int = Field(12000, ge=500, le=200000)
    timeout: float = Field(60.0, gt=0, le=600)
    use_cache: bool = True
    render: bool = False
    render_wait_ms: int = Field(1500, ge=0, le=30000)
    render_wait_until: str = "domcontentloaded"
    render_scroll: bool = False


class SearchRequest(BaseModel):
    query: str = Field(..., description="Search query")
    limit: int = Field(10, ge=1, le=50)
    provider: str = Field("auto", description="auto | searxng | duckduckgo | bing")
    searxng_url: str | None = None
    engines: str | None = Field(None, description="SearXNG engine(s), default 'google'")
    timeout: float = Field(10.0, gt=0, le=120)
    use_cache: bool = True
    scrape_results: bool = False
    scrape_limit: int = Field(3, ge=0, le=10)


class FederatedSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(10, ge=1, le=50)
    providers: list[str] | None = None
    include_provider_status: bool = True
    use_cache: bool = True


class CrawlRequest(BaseModel):
    url: str = Field(..., description="Starting URL")
    max_pages: int = Field(10, ge=1, le=200)
    max_depth: int = Field(1, ge=0, le=10)
    delay: float = Field(0.5, ge=0, le=30)
    include: str | None = None
    exclude: str | None = None
    allow_external: bool = False
    check_robots: bool = False
    raw: bool = False
    timeout: float = Field(20.0, gt=0, le=120)
    use_cache: bool = True
    render: bool = False
    render_wait_ms: int = Field(1500, ge=0, le=30000)
    render_wait_until: str = "domcontentloaded"
    render_scroll: bool = False


class ScrapeRequest(BaseModel):
    url: str = Field(..., description="URL to scrape")
    timeout: float = Field(20.0, gt=0, le=300)
    raw: bool = False
    use_cache: bool = True
    refresh: bool = False
    check_robots: bool = False
    cache_ttl: float = 86400.0
    render: bool = False
    render_wait_ms: int = Field(1500, ge=0, le=30000)
    render_wait_until: str = "domcontentloaded"
    render_scroll: bool = False


def _respond(fn: Any, kwargs: dict[str, Any]) -> dict[str, Any]:
    try:
        result = fn(**kwargs)
    except (ValueError, RobotsDenied, ExtractionError, RenderError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except speedCrawlError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"success": True, "data": result.to_dict()}


def _run(**kwargs: Any) -> dict[str, Any]:
    return _respond(scrape, kwargs)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/scrape")
def scrape_page(req: ScrapeRequest) -> dict[str, Any]:
    """Scrape one page. Body: {"url": "https://..."}, optional flags."""
    return _run(
        url=req.url,
        timeout=req.timeout,
        raw=req.raw,
        use_cache=req.use_cache,
        refresh=req.refresh,
        check_robots=req.check_robots,
        cache_ttl=req.cache_ttl,
        render=req.render,
        render_wait_ms=req.render_wait_ms,
        render_wait_until=req.render_wait_until,
        render_scroll=req.render_scroll,
    )


@app.get("/scrape")
def scrape_page_get(
    url: str = Query(..., description="URL to scrape"),
    timeout: float = Query(20.0, gt=0, le=300),
    raw: bool = False,
    use_cache: bool = True,
    refresh: bool = False,
    check_robots: bool = False,
    render: bool = False,
    render_wait_ms: int = Query(1500, ge=0, le=30000),
    render_wait_until: str = "domcontentloaded",
    render_scroll: bool = False,
) -> dict[str, Any]:
    """Same as POST, convenient for curl/browser testing."""
    return _run(
        url=url,
        timeout=timeout,
        raw=raw,
        use_cache=use_cache,
        refresh=refresh,
        check_robots=check_robots,
        render=render,
        render_wait_ms=render_wait_ms,
        render_wait_until=render_wait_until,
        render_scroll=render_scroll,
    )


@app.post("/search")
def search_page(req: SearchRequest) -> dict[str, Any]:
    """Search the web. auto = local SearXNG first, Bing as fallback."""
    return _respond(
        search,
        {
            "query": req.query,
            "limit": req.limit,
            "provider": req.provider,
            "searxng_url": req.searxng_url,
            "engines": req.engines,
            "timeout": req.timeout,
            "use_cache": req.use_cache,
            "scrape_results": req.scrape_results,
            "scrape_limit": req.scrape_limit,
        },
    )


@app.get("/search")
def search_page_get(
    query: str = Query(..., description="Search query"),
    limit: int = Query(10, ge=1, le=50),
    provider: str = "auto",
    scrape_results: bool = False,
    engines: str | None = None,
) -> dict[str, Any]:
    return _respond(
        search,
        {
            "query": query,
            "limit": limit,
            "provider": provider,
            "scrape_results": scrape_results,
            "engines": engines,
        },
    )


@app.post("/search/federated")
def search_federated_page(req: FederatedSearchRequest) -> dict[str, Any]:
    """Federated search across keyless providers with local ranking."""
    from .federated import search_federated_sync

    try:
        response = search_federated_sync(
            req.query,
            limit=req.limit,
            providers=req.providers,
            include_provider_status=req.include_provider_status,
            use_cache=req.use_cache,
        )
    except (ValueError, ConfigError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FederatedSearchError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"success": True, "data": response.to_dict()}


@app.post("/crawl")
def crawl_site(req: CrawlRequest) -> dict[str, Any]:
    """Crawl a domain, returning Markdown for each visited page."""
    return _respond(crawl, req.model_dump())


@app.get("/crawl")
def crawl_site_get(
    url: str = Query(..., description="Starting URL"),
    max_pages: int = Query(10, ge=1, le=200),
    depth: int = Query(1, ge=0, le=10),
    render: bool = False,
    render_wait_ms: int = Query(1500, ge=0, le=30000),
    render_wait_until: str = "domcontentloaded",
    render_scroll: bool = False,
) -> dict[str, Any]:
    return _respond(
        crawl,
        {
            "url": url,
            "max_pages": max_pages,
            "max_depth": depth,
            "render": render,
            "render_wait_ms": render_wait_ms,
            "render_wait_until": render_wait_until,
            "render_scroll": render_scroll,
        },
    )


@app.post("/extract")
def extract_data(req: ExtractRequest) -> dict[str, Any]:
    """Structured extraction. Default mode 'none' needs no LLM or API key."""
    return _respond(extract, req.model_dump(by_alias=True))


@app.get("/extract")
def extract_data_get(
    url: str = Query(..., description="URL to extract from"),
    schema: str = Query(..., description="JSON Schema as a JSON string"),
    instruction: str | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    return _respond(
        extract,
        {
            "url": url,
            "schema": schema,
            "instruction": instruction,
            "provider": provider,
        },
    )
