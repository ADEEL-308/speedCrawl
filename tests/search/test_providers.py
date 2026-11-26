"""Offline provider tests using recorded-shape fixtures (mocked HTTP)."""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch

from speedcrawl.federated.config import SearchConfig
from speedcrawl.federated.providers import GitHubProvider, StackExchangeProvider, WikipediaProvider


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.status_code = 200
        self._payload = payload

    def json(self) -> dict:
        return self._payload


GITHUB_PAYLOAD = {
    "items": [{
        "html_url": "https://github.com/adbar/trafilatura", "full_name": "adbar/trafilatura",
        "description": "Extract main text from web pages", "id": 1, "stargazers_count": 5000,
        "forks_count": 300, "language": "Python", "license": {"spdx_id": "MIT"},
        "default_branch": "master", "owner": {"login": "adbar"},
    }]
}
SE_PAYLOAD = {
    "items": [{
        "title": "How to fix &lt;timeout&gt;", "link": "https://stackoverflow.com/questions/1",
        "body": "<p>Use a larger timeout</p>", "question_id": 1, "score": 5,
        "answer_count": 2, "is_answered": True, "tags": ["python"],
    }]
}
WIKI_PAYLOAD = {
    "query": {"search": [{
        "title": "Okapi BM25", "snippet": "<span>Relevance</span> ranking",
        "pageid": 42, "timestamp": "2026-01-01T00:00:00Z", "size": 1000,
        "wordcount": 120, "ns": 0,
    }]}
}


class ProviderTests(unittest.TestCase):
    def test_github_parses_repository(self):
        provider = GitHubProvider("https://api.github.com", "test")
        with patch.object(provider, "_get_json", return_value=GITHUB_PAYLOAD):
            results = asyncio.run(provider.search("trafilatura", limit=5))
        self.assertEqual(results[0].url, "https://github.com/adbar/trafilatura")
        self.assertEqual(results[0].metadata["license"], "MIT")

    def test_stackexchange_parses_question(self):
        provider = StackExchangeProvider("https://api.stackexchange.com/2.3", "test")
        with patch.object(provider, "_get_json", return_value=SE_PAYLOAD):
            results = asyncio.run(provider.search("timeout", limit=5))
        self.assertEqual(results[0].title, "How to fix <timeout>")
        self.assertEqual(results[0].source_type, "question")

    def test_wikipedia_builds_page_url(self):
        provider = WikipediaProvider("https://en.wikipedia.org/w/api.php", "test")
        with patch.object(provider, "_get_json", return_value=WIKI_PAYLOAD):
            results = asyncio.run(provider.search("BM25", limit=5))
        self.assertEqual(results[0].url, "https://en.wikipedia.org/wiki/Okapi_BM25")
        self.assertEqual(results[0].external_id, "42")


if __name__ == "__main__":
    unittest.main()
