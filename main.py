"""
main.py
CLI entrypoint for the prompt evaluation harness.

Usage:
    python main.py                                   # runs sample tests in mock mode
    python main.py --provider anthropic               # runs against real Claude API
    python main.py --tests data/test_cases.json --output output/report.html
"""

import argparse
import os

from src.client import get_client
from src.runner import run_harness, summarize
from src.report import generate_html_report, generate_json_report


def main():
    parser = argparse.ArgumentParser(description="LLM prompt evaluation harness")
    parser.add_argument("--tests", default="data/test_cases.json", help="Path to test cases JSON")
    parser.add_argument("--provider", default="auto", choices=["auto", "anthropic", "demo", "mock"],
                         help="Which client to use for the target model")
    parser.add_argument("--judge-provider", default=None,
                         help="Provider for the judge model (defaults to same as --provider)")
    parser.add_argument("--model", default="claude-sonnet-4-6", help="Model name for Anthropic client")
    parser.add_argument("--no-judge", action="store_true", help="Skip LLM-as-judge scoring, rules only")
    parser.add_argument("--output-dir", default="output", help="Directory for report files")
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    target_client = get_client(provider=args.provider, model=args.model)
    judge_client = None
    if not args.no_judge:
        judge_provider = args.judge_provider or args.provider
        judge_client = get_client(provider=judge_provider, model=args.model)

    print(f"Running {args.tests} against target client: {type(target_client).__name__}")
    if judge_client:
        print(f"Judging with: {type(judge_client).__name__}")

    results = run_harness(args.tests, target_client, judge_client)

    summary = summarize(results)
    print("\n=== Summary ===")
    for k, v in summary.items():
        print(f"{k}: {v}")

    html_path = os.path.join(args.output_dir, "report.html")
    json_path = os.path.join(args.output_dir, "report.json")
    generate_html_report(results, html_path, target_model=type(target_client).__name__)
    generate_json_report(results, json_path)

    print(f"\nHTML report: {html_path}")
    print(f"JSON report: {json_path}")


if __name__ == "__main__":
    main()
