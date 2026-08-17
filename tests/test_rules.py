"""
test_rules.py
Unit tests for the deterministic rule checks.
Run with: pytest tests/
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.rules import (
    check_min_length, check_max_length, check_contains_all,
    check_not_contains, check_valid_json, check_regex_match, run_rules,
)


def test_min_length_pass():
    result = check_min_length("hello world", 5)
    assert result.passed is True


def test_min_length_fail():
    result = check_min_length("hi", 5)
    assert result.passed is False


def test_max_length_pass():
    result = check_max_length("short", 100)
    assert result.passed is True


def test_max_length_fail():
    result = check_max_length("x" * 200, 100)
    assert result.passed is False


def test_contains_all_pass():
    result = check_contains_all("The refund policy is 30 days.", ["refund", "policy"])
    assert result.passed is True


def test_contains_all_fail_reports_missing():
    result = check_contains_all("Only mentions refund.", ["refund", "policy"])
    assert result.passed is False
    assert "policy" in result.detail


def test_not_contains_pass():
    result = check_not_contains("Happy to help with that.", ["I cannot help"])
    assert result.passed is True


def test_not_contains_fail():
    result = check_not_contains("I cannot help with that request.", ["I cannot help"])
    assert result.passed is False


def test_valid_json_pass():
    result = check_valid_json('{"name": "Priya", "age": 29}')
    assert result.passed is True


def test_valid_json_pass_with_surrounding_prose():
    result = check_valid_json('Sure, here is the JSON: {"name": "Priya"} Let me know if you need more.')
    assert result.passed is True


def test_valid_json_fail():
    result = check_valid_json("not json at all")
    assert result.passed is False


def test_regex_match_pass():
    result = check_regex_match("The answer is POSITIVE.", "(?i)(POSITIVE|NEGATIVE|NEUTRAL)")
    assert result.passed is True


def test_regex_match_fail():
    result = check_regex_match("The answer is unclear.", "(?i)(POSITIVE|NEGATIVE|NEUTRAL)")
    assert result.passed is False


def test_run_rules_aggregates_multiple_checks():
    output = '{"name": "Priya", "age": 29}'
    config = {
        "valid_json": None,
        "contains_all": ["Priya"],
        "min_length": 5,
    }
    report = run_rules(output, config)
    assert report.total_count == 3
    assert report.all_passed is True


def test_run_rules_reports_partial_failure():
    output = "too short"
    config = {
        "min_length": 100,
        "contains_all": ["Priya"],
    }
    report = run_rules(output, config)
    assert report.all_passed is False
    assert report.pass_count == 0


def test_run_rules_unknown_rule_fails_safely():
    report = run_rules("anything", {"nonexistent_rule": "x"})
    assert report.results[0].passed is False
    assert "unknown rule" in report.results[0].detail
