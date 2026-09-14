"""Offline tests for LLM-agnostic extraction."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

from speedcrawl.errors import ExtractionError
from speedcrawl.extract import extract, normalize_schema, parse_json_output
from speedcrawl.scraper import ScrapeResult

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "year": {"type": "integer"},
    },
    "required": ["title"],
}


def fake_page(url: str = "https://example.com", markdown: str = "# Example\nPublished 2024.") -> ScrapeResult:
    return ScrapeResult(
        url=url,
        final_url=url,
        status_code=200,
        title="Example",
        markdown=markdown,
        text="Example Published 2024.",
        word_count=3,
    )


class SchemaTests(unittest.TestCase):
    def test_dict_and_json_string(self):
        self.assertEqual(normalize_schema(SCHEMA), SCHEMA)
        self.assertEqual(normalize_schema(json.dumps(SCHEMA)), SCHEMA)

    def test_invalid(self):
        with self.assertRaises(ExtractionError):
            normalize_schema("not json")
        with self.assertRaises(ExtractionError):
            normalize_schema([])

    def test_parse_json_output(self):
        raw = 'Here is the result:\n```json\n{"title": "Demo", "year": 2024}\n```\nThanks.'
        self.assertEqual(parse_json_output(raw), {"title": "Demo", "year": 2024})

    def test_parse_bad_json(self):
        with self.assertRaises(ExtractionError):
            parse_json_output("no json here")


class ExtractTests(unittest.TestCase):
    def test_mode_a_default_no_llm(self):
        with (
            patch("speedcrawl.extract.scrape", return_value=fake_page()),
            patch("speedcrawl.extract.call_llm", side_effect=AssertionError("LLM must not be called")),
        ):
            result = extract("https://example.com", SCHEMA, provider="none")
        self.assertEqual(result.mode, "agent")
        self.assertEqual(result.provider, "none")
        self.assertIsNone(result.data)
        self.assertIn("# Example", result.markdown)
        self.assertIn("schema", result.to_dict())
        self.assertIn("Return ONLY a valid JSON", result.instruction)

    def test_mode_b_ollama(self):
        with (
            patch("speedcrawl.extract.scrape", return_value=fake_page()),
            patch("speedcrawl.extract.call_llm", return_value='{"title": "Demo", "year": 2024}'),
        ):
            result = extract("https://example.com", SCHEMA, provider="ollama")
        self.assertEqual(result.mode, "llm")
        self.assertEqual(result.data, {"title": "Demo", "year": 2024})

    def test_mode_b_parses_fenced_output(self):
        with (
            patch("speedcrawl.extract.scrape", return_value=fake_page()),
            patch("speedcrawl.extract.call_llm", return_value='```json\n{"title": "Fenced"}\n```'),
        ):
            result = extract("https://example.com", SCHEMA, provider="ollama")
        self.assertEqual(result.data, {"title": "Fenced"})

    def test_unknown_provider(self):
        with self.assertRaises(ExtractionError):
            extract("https://example.com", SCHEMA, provider="magic", use_cache=False)

    def test_truncation(self):
        long_md = "word " * 5000
        with patch("speedcrawl.extract.scrape", return_value=fake_page(markdown=long_md)):
            result = extract("https://example.com", SCHEMA, max_chars=500)
        self.assertIn("truncated", result.markdown)
        self.assertLess(len(result.markdown), 700)

    def test_api_endpoint(self):
        from speedcrawl.api import ExtractRequest, extract_data

        with patch("speedcrawl.extract.scrape", return_value=fake_page()):
            response = extract_data(ExtractRequest(url="https://example.com", schema=SCHEMA))
        self.assertTrue(response["success"])
        self.assertEqual(response["data"]["mode"], "agent")

    def test_cli_prints_json(self):
        from speedcrawl.cli import main

        fake = MagicMock()
        fake.to_dict.return_value = {"mode": "agent", "data": None}
        with patch("speedcrawl.extract.extract", return_value=fake):
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["extract", "https://example.com", "--schema", json.dumps(SCHEMA)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["mode"], "agent")


if __name__ == "__main__":
    unittest.main()
