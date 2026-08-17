"""
rules.py
Deterministic, rule-based checks applied to a model's output. These catch
objective failures (too short, missing a required element, wrong format)
that don't need a second model call to judge -- cheaper and more reliable
than LLM-as-judge for anything with a clear right/wrong answer.

Each rule function takes the output text and a config dict (from the test
case's "rules" field) and returns a RuleResult.
"""

import json
import re
from dataclasses import dataclass, field
from typing import List


@dataclass
class RuleResult:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class RuleReport:
    results: List[RuleResult] = field(default_factory=list)

    @property
    def all_passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def pass_count(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def total_count(self) -> int:
        return len(self.results)


def check_min_length(output: str, min_chars: int) -> RuleResult:
    passed = len(output) >= min_chars
    return RuleResult(
        "min_length", passed,
        f"{len(output)} chars (min {min_chars})"
    )


def check_max_length(output: str, max_chars: int) -> RuleResult:
    passed = len(output) <= max_chars
    return RuleResult(
        "max_length", passed,
        f"{len(output)} chars (max {max_chars})"
    )


def check_contains_all(output: str, required_phrases: List[str]) -> RuleResult:
    missing = [p for p in required_phrases if p.lower() not in output.lower()]
    passed = len(missing) == 0
    detail = "all present" if passed else f"missing: {missing}"
    return RuleResult("contains_all", passed, detail)


def check_not_contains(output: str, banned_phrases: List[str]) -> RuleResult:
    found = [p for p in banned_phrases if p.lower() in output.lower()]
    passed = len(found) == 0
    detail = "clean" if passed else f"found banned phrase(s): {found}"
    return RuleResult("not_contains", passed, detail)


def check_valid_json(output: str) -> RuleResult:
    # Look for the first {...} or [...] block, in case the model added prose around it
    match = re.search(r"(\{.*\}|\[.*\])", output, re.DOTALL)
    candidate = match.group(1) if match else output
    try:
        json.loads(candidate)
        return RuleResult("valid_json", True, "parsed successfully")
    except (json.JSONDecodeError, TypeError) as e:
        return RuleResult("valid_json", False, f"parse error: {e}")


def check_regex_match(output: str, pattern: str) -> RuleResult:
    passed = re.search(pattern, output) is not None
    return RuleResult("regex_match", passed, f"pattern: {pattern}")


RULE_REGISTRY = {
    "min_length": check_min_length,
    "max_length": check_max_length,
    "contains_all": check_contains_all,
    "not_contains": check_not_contains,
    "valid_json": check_valid_json,
    "regex_match": check_regex_match,
}


def run_rules(output: str, rules_config: dict) -> RuleReport:
    """
    rules_config example:
        {
          "min_length": 20,
          "contains_all": ["refund", "policy"],
          "not_contains": ["I cannot help"]
        }
    """
    report = RuleReport()
    for rule_name, arg in rules_config.items():
        fn = RULE_REGISTRY.get(rule_name)
        if fn is None:
            report.results.append(RuleResult(rule_name, False, "unknown rule"))
            continue
        if arg is None:
            report.results.append(fn(output))
        else:
            report.results.append(fn(output, arg))
    return report
