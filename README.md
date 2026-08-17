# Prompt Evaluation Harness

A tool for systematically testing and scoring LLM prompts — runs a batch of test cases against a target model, checks outputs against deterministic rules (length, required content, format), and uses a second model as an LLM-judge to score qualities rules can't capture (tone, reasoning quality, helpfulness). Outputs a readable HTML report plus raw JSON.

Built to generalize the prompt engineering and evaluation work from an AI Prompting internship, where refining and testing prompts against consistent criteria was a core part of the role.

## Why this exists

"The prompt works" isn't a testable claim on its own — it needs to work across a range of inputs, consistently, against defined criteria. This harness turns ad-hoc prompt testing into something repeatable: define test cases once, rerun them whenever the prompt changes, and see exactly what regressed.

## Features

- **Two-layer evaluation** — cheap, deterministic rule checks (min/max length, required phrases, banned phrases, valid JSON, regex match) catch objective failures; LLM-as-judge scoring handles subjective quality (accuracy, helpfulness, clarity, reasoning) on a 1–5 rubric.
- **Provider-agnostic client** — built against Anthropic's Claude API, with a clean `LLMClient` interface so swapping providers means writing one new class, not rewriting the harness.
- **Offline demo mode** — runs end-to-end without any API key using a canned demo client, so the tool can be evaluated without burning API credits.
- **Structured reports** — standalone HTML report (no CDN dependencies) plus JSON export for programmatic use.
- **Judge-model flexibility** — can use a different (stronger) model as judge than the one being tested, reducing self-preference bias.

## Tech stack

| Layer | Tech |
|---|---|
| LLM client | Anthropic Python SDK |
| Evaluation logic | Pure Python |
| Reports | Hand-written HTML/CSS |
| Tests | pytest |

## Project structure

```
prompt-eval-harness/
├── main.py                 # CLI entrypoint
├── src/
│   ├── client.py             # LLMClient interface + Anthropic/demo/mock implementations
│   ├── rules.py               # Deterministic rule checks
│   ├── judge.py                # LLM-as-judge scoring
│   ├── runner.py                # Orchestrates test execution
│   └── report.py                 # HTML/JSON report generation
├── data/test_cases.json          # Sample mixed instruction-following test set
└── tests/test_rules.py            # Unit tests for rule logic
```

## Running it

```bash
pip install -r requirements.txt

# Offline demo (no API key needed)
python main.py --provider demo

# Against real Claude API
export ANTHROPIC_API_KEY=your-key-here
python main.py --provider anthropic

# Custom test file, rules-only (skip judge scoring)
python main.py --tests my_tests.json --no-judge
```

Reports are written to `output/report.html` and `output/report.json`.

## Running tests

```bash
pytest tests/ -v
```

## Test case format

```json
{
  "id": "classification_001",
  "category": "classification",
  "prompt": "Classify the sentiment...",
  "rules": {
    "max_length": 50,
    "regex_match": "(?i)(POSITIVE|NEGATIVE|NEUTRAL)"
  },
  "judge_criteria": ["accuracy", "instruction_following"]
}
```

Available rules: `min_length`, `max_length`, `contains_all`, `not_contains`, `valid_json`, `regex_match`.

## Sample test set

`data/test_cases.json` covers 8 mixed instruction-following tasks: summarization, structured extraction, classification, code generation, rewriting, reasoning, a safety-boundary case, and strict instruction-following — representative of the range a real prompt library needs to hold up across.

## Future improvements

- Side-by-side prompt comparison (A/B two prompt variants against the same test set)
- Historical run tracking (store results over time to catch prompt regressions)
- Cost/token tracking per run
- Support for additional providers (OpenAI, local models via Ollama)
