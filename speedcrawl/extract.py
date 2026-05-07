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


@dataclass
class ExtractionResponse:
    url: str
    mode: str  # "agent" (Mode A) or "llm" (Mode B)
    provider: str
    schema: dict[str, Any]
    instruction: str
    markdown: str = ""
    data: dict[str, Any] | list[Any] | None = None
    raw_output: str | None = None
    word_count: int = 0
    elapsed_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def resolve_provider(provider: str | None = None) -> str:
    chosen = (provider or os.environ.get("SPEEDCRAWL_LLM_PROVIDER", "none")).strip().lower()
    if chosen not in PROVIDERS:
        raise ExtractionError(f"Unknown LLM provider {chosen!r}; choose one of: {', '.join(PROVIDERS)}")
    return chosen


def normalize_schema(schema: dict[str, Any] | str) -> dict[str, Any]:
    """Accept a dict or a JSON string; make sure it is an object schema."""
    if isinstance(schema, str):
        try:
            schema = json.loads(schema)
        except ValueError as exc:
            raise ExtractionError(f"Schema is not valid JSON: {exc}") from exc
    if not isinstance(schema, dict):
        raise ExtractionError("Schema must be a JSON object")
    if not schema:
        raise ExtractionError("Schema must not be empty")
    schema.setdefault("type", "object")
    return schema


def build_prompt(schema: dict[str, Any], markdown: str, instruction: str | None) -> str:
    parts = [
        "You are a precise data extraction assistant.",
        "Extract the requested information from the web page text below.",
        "Return ONLY valid JSON that conforms to this JSON Schema:",
        json.dumps(schema, ensure_ascii=False, indent=2),
    ]
    if instruction:
        parts.append("Additional instruction: " + instruction)
    parts.append("Web page text:\n" + markdown)
    parts.append("JSON output:")
    return "\n\n".join(parts)


def _http_json(url: str, body: dict[str, Any], headers: dict[str, str] | None = None, timeout: float = 60.0) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8")
    request_headers = {"Content-Type": "application/json", **(headers or {})}
    request = Request(url, data=data, headers=request_headers, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise ExtractionError(f"HTTP {exc.code} from {url}: {detail}") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise ExtractionError(f"Request to {url} failed: {exc}") from exc


def _call_ollama(prompt: str, schema: dict[str, Any], timeout: float) -> str:
    base = os.environ.get("SPEEDCRAWL_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.environ.get("SPEEDCRAWL_OLLAMA_MODEL", "qwen2.5:3b")
    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "format": schema,  # Ollama structured output
        "stream": False,
        "options": {"temperature": 0},
    }
    try:
        result = _http_json(base + "/api/generate", payload, timeout=timeout)
    except ExtractionError:
        # Older Ollama builds may not accept a schema object for `format`.
        payload["format"] = "json"
        result = _http_json(base + "/api/generate", payload, timeout=timeout)
    return str(result.get("response", ""))


def _call_openai_compatible(prompt: str, schema: dict[str, Any], timeout: float, *, opencode: bool = False) -> str:
    if opencode:
        base = os.environ.get("SPEEDCRAWL_OPENCODE_URL", "http://127.0.0.1:4096/v1").rstrip("/")
        model = os.environ.get("SPEEDCRAWL_OPENCODE_MODEL", "")
        key = os.environ.get("SPEEDCRAWL_OPENCODE_API_KEY", "")
    else:
        base = os.environ.get("SPEEDCRAWL_OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = os.environ.get("SPEEDCRAWL_OPENAI_MODEL", "gpt-4o-mini")
        key = os.environ.get("SPEEDCRAWL_OPENAI_API_KEY", "")
    if not model:
        raise ExtractionError(
            "No model configured for this provider. Set SPEEDCRAWL_OPENCODE_MODEL "
            "(or use Mode A, which needs no model)."
        )
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    result = _http_json(
        base + "/chat/completions",
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        },
        headers=headers,
        timeout=timeout,
    )
    try:
        return str(result["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError) as exc:
        raise ExtractionError(f"Unexpected provider response: {str(result)[:300]}") from exc


def _call_anthropic(prompt: str, schema: dict[str, Any], timeout: float) -> str:
    key = os.environ.get("SPEEDCRAWL_ANTHROPIC_API_KEY", "")
    if not key:
        raise ExtractionError("SPEEDCRAWL_ANTHROPIC_API_KEY is not set (or use Mode A, which needs no key).")
    model = os.environ.get("SPEEDCRAWL_ANTHROPIC_MODEL", "claude-haiku-4-5")
    result = _http_json(
        "https://api.anthropic.com/v1/messages",
        {
            "model": model,
            "max_tokens": 2048,
            "system": "Return only valid JSON matching the user's schema. No prose, no markdown fences.",
            "messages": [{"role": "user", "content": prompt}],
        },
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        timeout=timeout,
    )
    try:
        return "".join(block.get("text", "") for block in result["content"] if block.get("type") == "text")
    except (KeyError, TypeError) as exc:
        raise ExtractionError(f"Unexpected Anthropic response: {str(result)[:300]}") from exc


def call_llm(provider: str, prompt: str, schema: dict[str, Any], timeout: float = 60.0) -> str:
    if provider == "none":
        raise ExtractionError("Provider 'none' does not call an LLM; use Mode A.")
    if provider == "ollama":
        return _call_ollama(prompt, schema, timeout)
    if provider == "opencode":
        return _call_openai_compatible(prompt, schema, timeout, opencode=True)
    if provider == "openai-compatible":
        return _call_openai_compatible(prompt, schema, timeout)
    if provider == "anthropic":
        return _call_anthropic(prompt, schema, timeout)
    raise ExtractionError(f"Unknown LLM provider {provider!r}")


def parse_json_output(raw: str) -> dict[str, Any] | list[Any]:
    """Parse JSON from an LLM reply, tolerating markdown fences and extra prose."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.lstrip().startswith("json"):
            text = text.lstrip()[4:]
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if starts:
        text = text[min(starts):]
    ends = [i for i in (text.rfind("}"), text.rfind("]")) if i >= 0]
    if ends:
        text = text[: max(ends) + 1]
    try:
        return json.loads(text)
    except ValueError as exc:
        raise ExtractionError(f"LLM output was not valid JSON: {text[:300]!r}") from exc


def extract(
    url: str,
    schema: dict[str, Any] | str,
    *,
    instruction: str | None = None,
    provider: str | None = None,
    max_chars: int = DEFAULT_MAX_CHARS,
    timeout: float = 60.0,
    scrape_timeout: float = 20.0,
    use_cache: bool = True,
    render: bool = False,
    render_wait_ms: int = 1500,
    render_wait_until: str = "domcontentloaded",
    render_scroll: bool = False,
) -> ExtractionResponse:
    """Scrape a URL and extract structured data.

    provider='none' (default) -> Mode A: returns Markdown + schema + instruction so
    the calling LLM can do the extraction itself, with no extra model or key.
    Any other provider -> Mode B: calls that LLM and returns parsed JSON in `data`.
    """
    started = time.monotonic()
    parsed_schema = normalize_schema(schema)
    chosen = resolve_provider(provider)
    page = scrape(
        url,
        timeout=scrape_timeout,
        use_cache=use_cache,
        render=render,
        render_wait_ms=render_wait_ms,
        render_wait_until=render_wait_until,
        render_scroll=render_scroll,
    )
    markdown = page.markdown
    truncated = len(markdown) > max_chars
    if truncated:
        markdown = markdown[:max_chars] + f"\n\n[...truncated, {len(page.markdown) - max_chars} chars omitted...]"

    agent_instruction = (
        "Return ONLY a valid JSON object matching the schema below, using information "
        "from the Markdown. Do not invent facts. If a field is unknown, use null."
    )
    if instruction:
        agent_instruction += " " + instruction

    response = ExtractionResponse(
        url=page.final_url,
        mode="agent" if chosen == "none" else "llm",
        provider=chosen,
        schema=parsed_schema,
        instruction=agent_instruction,
        markdown=markdown,
        word_count=page.word_count,
    )

    if chosen != "none":
        prompt = build_prompt(parsed_schema, markdown, instruction)
        raw = call_llm(chosen, prompt, parsed_schema, timeout=timeout)
        response.raw_output = raw
        response.data = parse_json_output(raw)

    response.elapsed_ms = int((time.monotonic() - started) * 1000)
    return response
