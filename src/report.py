"""
report.py
Generates a standalone HTML report (no external dependencies/CDN needed --
everything inlined) plus a raw JSON export, from a list of CaseResult.
"""

import json
from datetime import datetime, timezone
from typing import List

from src.runner import CaseResult, summarize

STYLE = """
:root {
  --bg: #0b0f0e;
  --panel: #10716;
  --panel: #101615;
  --line: #22302c;
  --text: #d8e6df;
  --dim: #7d9188;
  --accent: #4ee6a3;
  --warn: #e6b34e;
  --bad: #e6604e;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: 'IBM Plex Mono', 'Courier New', monospace;
  line-height: 1.6;
}
header {
  border-bottom: 1px solid var(--line);
  padding: 24px 32px;
}
header h1 { margin: 0 0 4px; font-size: 1.3rem; letter-spacing: 0.02em; }
header .sub { color: var(--dim); font-size: 0.85rem; }
main { max-width: 980px; margin: 0 auto; padding: 32px; }

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 36px;
}
.summary-card {
  border: 1px solid var(--line);
  padding: 16px;
  background: #0e1413;
}
.summary-card .label { color: var(--dim); font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; }
.summary-card .value { font-size: 1.5rem; color: var(--accent); margin-top: 4px; }

.case {
  border: 1px solid var(--line);
  margin-bottom: 20px;
  background: #0e1413;
}
.case-head {
  padding: 12px 18px;
  border-bottom: 1px solid var(--line);
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.case-id { color: var(--accent); font-weight: 600; }
.category-tag {
  font-size: 0.7rem;
  color: var(--dim);
  border: 1px solid var(--line);
  padding: 2px 8px;
  border-radius: 2px;
}
.case-body { padding: 16px 18px; }
.field-label { color: var(--dim); font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 4px; }
.field-value { white-space: pre-wrap; margin: 0 0 16px; font-size: 0.88rem; }
.field-value.output { color: var(--text); border-left: 2px solid var(--accent); padding-left: 12px; }

.rules-list { list-style: none; padding: 0; margin: 0 0 16px; font-size: 0.85rem; }
.rules-list li { padding: 3px 0; }
.pass { color: var(--accent); }
.fail { color: var(--bad); }

.judge-scores { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 8px; }
.judge-score { font-size: 0.85rem; }
.judge-score .num { color: var(--warn); font-weight: 600; }
.judge-reasoning { color: var(--dim); font-size: 0.82rem; font-style: italic; }

.latency { color: var(--dim); font-size: 0.78rem; }
"""


def _rule_html(rule_report) -> str:
    if rule_report is None:
        return "<p class='field-label'>Rules</p><p class='field-value'>none configured</p>"
    items = "".join(
        f"<li class=\"{'pass' if r.passed else 'fail'}\">"
        f"{'✓' if r.passed else '✗'} {r.name} — {r.detail}</li>"
        for r in rule_report.results
    )
    return f"<p class='field-label'>Rule Checks ({rule_report.pass_count}/{rule_report.total_count})</p><ul class='rules-list'>{items}</ul>"


def _judge_html(judge_result) -> str:
    if judge_result is None:
        return ""
    if not judge_result.parsed_ok:
        return (
            "<p class='field-label'>Judge Score</p>"
            f"<p class='field-value fail'>Could not parse judge output: {judge_result.parse_error}</p>"
        )
    scores_html = "".join(
        f"<div class='judge-score'>{k}: <span class='num'>{v}/5</span></div>"
        for k, v in judge_result.scores.items()
    )
    return (
        f"<p class='field-label'>Judge Score (avg {judge_result.average_score}/5)</p>"
        f"<div class='judge-scores'>{scores_html}</div>"
        f"<p class='judge-reasoning'>{judge_result.reasoning}</p>"
    )


def generate_html_report(results: List[CaseResult], output_path: str, target_model: str = "") -> str:
    summary = summarize(results)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    summary_cards = f"""
    <div class="summary-grid">
      <div class="summary-card"><div class="label">Test Cases</div><div class="value">{summary['total_cases']}</div></div>
      <div class="summary-card"><div class="label">Rule Pass Rate</div><div class="value">{summary['rule_pass_rate']}</div></div>
      <div class="summary-card"><div class="label">Avg Judge Score</div><div class="value">{summary['average_judge_score'] or '—'}/5</div></div>
      <div class="summary-card"><div class="label">Avg Latency</div><div class="value">{summary['average_latency_seconds']}s</div></div>
    </div>
    """

    cases_html = ""
    for r in results:
        cases_html += f"""
        <div class="case">
          <div class="case-head">
            <span class="case-id">{r.case_id}</span>
            <span class="category-tag">{r.category or 'uncategorized'}</span>
            <span class="latency">{r.latency_seconds}s</span>
          </div>
          <div class="case-body">
            <p class="field-label">Prompt</p>
            <p class="field-value">{r.prompt}</p>
            <p class="field-label">Output</p>
            <p class="field-value output">{r.output}</p>
            {_rule_html(r.rule_report)}
            {_judge_html(r.judge_result)}
          </div>
        </div>
        """

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Prompt Evaluation Report</title>
<style>{STYLE}</style>
</head>
<body>
<header>
  <h1>Prompt Evaluation Report</h1>
  <div class="sub">Target model: {target_model or 'unspecified'} &middot; Generated {timestamp}</div>
</header>
<main>
  {summary_cards}
  {cases_html}
</main>
</body>
</html>"""

    with open(output_path, "w") as f:
        f.write(html)
    return output_path


def generate_json_report(results: List[CaseResult], output_path: str) -> str:
    data = []
    for r in results:
        data.append({
            "case_id": r.case_id,
            "category": r.category,
            "prompt": r.prompt,
            "output": r.output,
            "latency_seconds": r.latency_seconds,
            "rules": [
                {"name": rr.name, "passed": rr.passed, "detail": rr.detail}
                for rr in (r.rule_report.results if r.rule_report else [])
            ],
            "judge": {
                "scores": r.judge_result.scores,
                "average_score": r.judge_result.average_score,
                "reasoning": r.judge_result.reasoning,
                "parsed_ok": r.judge_result.parsed_ok,
            } if r.judge_result else None,
        })

    with open(output_path, "w") as f:
        json.dump({"summary": summarize(results), "results": data}, f, indent=2)
    return output_path
