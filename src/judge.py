"""
judge.py
LLM-as-judge scoring: asks a model to grade another model's output against
a rubric, returning structured scores. Useful for qualities rule-based
checks can't capture -- tone, helpfulness, reasoning quality.

The judge is instructed to respond in strict JSON so scores can be parsed
reliably; if parsing fails, the raw response is preserved for manual review
rather than silently discarded.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Dict, Optional

from src.client import LLMClient

DEFAULT_CRITERIA = ["accuracy", "helpfulness", "clarity", "instruction_following"]

JUDGE_SYSTEM_PROMPT = """You are an impartial evaluator scoring an AI assistant's response.
Score the response on each criterion from 1 (poor) to 5 (excellent).
Respond with ONLY valid JSON in this exact shape, no other text:
{"scores": {"<criterion>": <int 1-5>, ...}, "reasoning": "<one or two sentence justification>"}
"""


@dataclass
class JudgeResult:
    scores: Dict[str, int] = field(default_factory=dict)
    reasoning: str = ""
    average_score: float = 0.0
    raw_response: str = ""
    parse_error: Optional[str] = None

    @property
    def parsed_ok(self) -> bool:
        return self.parse_error is None


def _build_judge_prompt(task_prompt: str, model_output: str, criteria) -> str:
    criteria_list = "\n".join(f"- {c}" for c in criteria)
    return f"""Original task given to the assistant:
---
{task_prompt}
---

Assistant's response:
---
{model_output}
---

Score the response on these criteria:
{criteria_list}
"""


def judge_response(
    judge_client: LLMClient,
    task_prompt: str,
    model_output: str,
    criteria=None,
) -> JudgeResult:
    criteria = criteria or DEFAULT_CRITERIA
    judge_prompt = _build_judge_prompt(task_prompt, model_output, criteria)

    raw = judge_client.complete(judge_prompt, system=JUDGE_SYSTEM_PROMPT, max_tokens=300)

    # Be tolerant of a judge model wrapping JSON in prose or code fences
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    candidate = match.group(0) if match else raw

    try:
        parsed = json.loads(candidate)
        scores = {k: int(v) for k, v in parsed.get("scores", {}).items()}
        reasoning = parsed.get("reasoning", "")
        avg = round(sum(scores.values()) / len(scores), 2) if scores else 0.0
        return JudgeResult(scores=scores, reasoning=reasoning, average_score=avg, raw_response=raw)
    except (json.JSONDecodeError, ValueError, ZeroDivisionError) as e:
        return JudgeResult(raw_response=raw, parse_error=str(e))
