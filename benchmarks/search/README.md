# Search benchmark (M0)

Reproducible, offline evaluation of speedCrawl search quality.

## Layout

- `tests/search/fixtures/gold/queries.json` — 50 frozen queries (10 per category), expected URLs and 0–3 grades.
- `tests/search/fixtures/baseline/current_search.jsonl` — captured output of the legacy SearXNG/Bing search path (real run, 28 Nov 2026).
- `tests/search/fixtures/baseline/federated_m1.jsonl` — captured output of federated M1 (real run, 28 Nov 2026).
- `tests/search/fixtures/expected/regression_cases.json` — mandatory trafilatura ranking case.

## Run

```bash
PYTHONPATH=. .venv/bin/python -m benchmarks.search.run_benchmark \
  --input tests/search/fixtures/baseline/federated_m1.jsonl \
  --system federated_m1 --output benchmark-results/m0-federated.json
```

Outputs `benchmark-results/<name>.json` and `.md`. The runner validates exactly 50 unique query IDs before evaluating.

## Metrics

Grades 2 and 3 count as relevant. Precision@5 uses a strict denominator of 5; `precision_at_5_returned` is diagnostic. Recall@10 is relative to the frozen gold set, not the whole internet. MRR uses the first grade ≥ 2 position. nDCG@10 uses graded relevance. Duplicate rate is computed after canonical URL normalization. Provider latency and failure rates are reported separately; an HTTP 200 with zero results is an empty-result outcome, not a failure.

## Measured results on this machine

| System | P@5 | Recall@10 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|
| Legacy SearXNG/Bing | 0.000 | 0.000 | 0.000 | 0.000 |
| Federated M1 | 0.024 | 0.090 | 0.077 | 0.075 |

Federated M1 improves on the legacy path but remains low: the three free structured sources have narrow general-web coverage, and live calls can hit provider rate limits. These numbers are observations, not claims about any hosted service.

## Adding a provider

Add a provider under `speedcrawl/federated/providers/`, implement `SearchProvider`, add fixtures under `tests/search/fixtures/providers/`, extend the gold judgments, then rerun both systems before and after. Never replace the gold set to make a number look better.
