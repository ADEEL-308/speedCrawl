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
