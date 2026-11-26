"""CLI runner for the offline search benchmark."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .evaluate import evaluate_all


def load_results(path: Path) -> dict[str, list[dict]]:
    results: dict[str, list[dict]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        results[row["id"]] = row.get("results", [])
    return results


def render_markdown(report: dict) -> str:
    metrics = report["metrics"]
    lines = [
        "# speedCrawl Search Benchmark — M0",
        "",
        f"- Version: `{report['version']}`",
        f"- Queries: {report['query_count']}",
        f"- Mode: `{report['mode']}`",
        "",
        "| Metric | Score |",
        "|---|---:|",
    ]
    for key, value in metrics.items():
        lines.append(f"| {key} | {value} |")
    lines += ["", "## By category", "", "| Category | P@5 | Recall@10 | MRR | nDCG@10 |", "|---|---:|---:|---:|---:|"]
    for category, scores in report["categories"].items():
        lines.append(
            f"| {category} | {scores['precision_at_5']} | {scores['recall_at_10']} | "
            f"{scores['mrr']} | {scores['ndcg_at_10']} |"
        )
    failures = report["failures"]
    lines += ["", f"Queries with no results: {len(failures)}" + (f" ({', '.join(failures)})" if failures else "")]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="speedcrawl-benchmark")
    parser.add_argument("--dataset", type=Path, default=Path("tests/search/fixtures/gold/queries.json"))
    parser.add_argument("--mode", choices=["offline"], default="offline")
    parser.add_argument("--system", default="current")
    parser.add_argument("--input", type=Path, default=Path("tests/search/fixtures/baseline/current_search.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("benchmark-results/m0-current.json"))
    args = parser.parse_args(argv)

    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    ids = [entry["id"] for entry in dataset["queries"]]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        parser.error("benchmark dataset must contain exactly 50 unique query IDs")
    results = load_results(args.input)
    report = evaluate_all(dataset, results)
    report["system"] = args.system
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path = args.output.with_suffix(".md")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    print(f"Wrote {args.output} and {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
