"""
runner.py
Loads a test case file, runs each prompt through the target client,
applies rule-based checks, optionally runs LLM-as-judge scoring, and
returns a structured list of results for reporting.
"""

import json
import time
from dataclasses import dataclass, field
from typing import List, Optional

from src.client import LLMClient
from src.rules import run_rules, RuleReport
from src.judge import judge_response, JudgeResult


@dataclass
class CaseResult:
    case_id: str
    prompt: str
    output: str
    rule_report: Optional[RuleReport]
    judge_result: Optional[JudgeResult]
    latency_seconds: float
    category: str = ""


def load_test_cases(path: str) -> List[dict]:
    with open(path, "r") as f:
        return json.load(f)


def run_harness(
    test_cases_path: str,
    target_client: LLMClient,
    judge_client: Optional[LLMClient] = None,
    judge_criteria=None,
) -> List[CaseResult]:
    """
    target_client: the model/prompt being evaluated
    judge_client: the model scoring the output (can be the same or a
                  different, stronger model -- using a different model
                  reduces self-preference bias)
    """
    cases = load_test_cases(test_cases_path)
    results = []

    for case in cases:
        case_id = case.get("id", "unnamed")
        prompt = case["prompt"]
        system = case.get("system_prompt")

        start = time.time()
        output = target_client.complete(prompt, system=system)
        latency = round(time.time() - start, 3)

        rules_config = case.get("rules")
        rule_report = run_rules(output, rules_config) if rules_config else None

        judge_result = None
        if judge_client is not None and case.get("use_judge", True):
            judge_result = judge_response(
                judge_client, prompt, output,
                criteria=case.get("judge_criteria", judge_criteria),
            )

        results.append(CaseResult(
            case_id=case_id,
            prompt=prompt,
            output=output,
            rule_report=rule_report,
            judge_result=judge_result,
            latency_seconds=latency,
            category=case.get("category", ""),
        ))

    return results


def summarize(results: List[CaseResult]) -> dict:
    total = len(results)
    rule_evaluated = [r for r in results if r.rule_report is not None]
    rule_passed = [r for r in rule_evaluated if r.rule_report.all_passed]

    judged = [r for r in results if r.judge_result is not None and r.judge_result.parsed_ok]
    avg_judge_score = (
        round(sum(r.judge_result.average_score for r in judged) / len(judged), 2)
        if judged else None
    )
    avg_latency = round(sum(r.latency_seconds for r in results) / total, 3) if total else 0.0

    return {
        "total_cases": total,
        "rule_pass_rate": f"{len(rule_passed)}/{len(rule_evaluated)}" if rule_evaluated else "n/a",
        "average_judge_score": avg_judge_score,
        "average_latency_seconds": avg_latency,
    }
