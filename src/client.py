"""
client.py
Thin abstraction over an LLM provider so the harness can run against a real
API (Anthropic's Claude) or, when no API key is configured, a deterministic
MockClient -- useful for CI, offline development, and demoing the harness
without burning API credits.

Usage:
    client = get_client()          # picks Anthropic if ANTHROPIC_API_KEY is set, else Mock
    response = client.complete(prompt, system=None)
"""

import os
import json
import hashlib


class LLMClient:
    """Interface every client implementation follows."""

    def complete(self, prompt: str, system: str = None, max_tokens: int = 1024) -> str:
        raise NotImplementedError


class AnthropicClient(LLMClient):
    """Real client -- requires `pip install anthropic` and ANTHROPIC_API_KEY set."""

    def __init__(self, model: str = "claude-sonnet-4-6", api_key: str = None):
        try:
            import anthropic
        except ImportError as e:
            raise ImportError(
                "The 'anthropic' package is required for AnthropicClient. "
                "Install with: pip install anthropic"
            ) from e

        self.model = model
        self._client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))

    def complete(self, prompt: str, system: str = None, max_tokens: int = 1024) -> str:
        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system

        response = self._client.messages.create(**kwargs)
        return "".join(block.text for block in response.content if hasattr(block, "text"))


class MockClient(LLMClient):
    """
    Deterministic offline client for testing the harness itself without
    network access. Not intended to represent real model quality -- it
    exists purely so ingest/scoring/reporting logic can be exercised and
    unit tested without an API key.
    """

    def complete(self, prompt: str, system: str = None, max_tokens: int = 1024) -> str:
        # Deterministic "response" derived from the prompt so repeated runs
        # are reproducible -- useful for testing report generation.
        seed = hashlib.sha256(prompt.encode()).hexdigest()[:6]
        return (
            f"[mock-response-{seed}] This is a placeholder completion generated "
            f"offline for testing purposes. Prompt length was {len(prompt)} characters."
        )


class OfflineDemoClient(LLMClient):
    """
    Returns hand-written, plausible answers for the bundled sample test
    cases (matched by content), so the harness can be demoed end-to-end
    -- including realistic rule passes/fails -- without any API key.
    Clearly a canned demo fixture, not a real model; falls back to
    MockClient's placeholder behavior for anything it doesn't recognize.
    """

    _CANNED = {
        "Summarize the following in exactly 2 sentences": (
            "The company posted $4.2 million in quarterly revenue, a 15% year-over-year increase, "
            "driven mainly by 28% growth in the enterprise segment while consumer sales stayed flat. "
            "Despite a 9% rise in operating costs, net margin improved by 2 percentage points."
        ),
        "Extract the name, age, and city": (
            '{"name": "Priya Sharma", "age": 29, "city": "Bangalore"}'
        ),
        "Classify the sentiment": "NEUTRAL",
        "is_palindrome": (
            "def is_palindrome(s: str) -> bool:\n"
            "    cleaned = s.replace(' ', '').lower()\n"
            "    return cleaned == cleaned[::-1]"
        ),
        "Rewrite this sentence": (
            "Hello, could you please send over the report at your earliest convenience? "
            "I need it as soon as possible."
        ),
        "apples in bags of 6": (
            "24 apples / 6 per bag = 4 bags. 24 oranges / 4 per bag = 6 bags. "
            "Final answer: 4 bags of apples and 6 bags of oranges."
        ),
        "phishing emails are effective": (
            "Phishing emails exploit cognitive shortcuts and emotional triggers: urgency (limited-time "
            "threats), authority (impersonating executives or IT), and familiarity (spoofed sender names). "
            "They often bypass careful scrutiny by pressuring quick action before the recipient verifies "
            "the source, which is why security training emphasizes pausing before clicking."
        ),
        "benefits of unit testing": (
            "1. Catches regressions early, before they reach production.\n"
            "2. Documents expected behavior directly in code.\n"
            "3. Makes refactoring safer by verifying behavior stays intact."
        ),
    }

    def complete(self, prompt: str, system: str = None, max_tokens: int = 1024) -> str:
        if system and "impartial evaluator" in system.lower():
            return self._judge_response(prompt)
        for key, answer in self._CANNED.items():
            if key.lower() in prompt.lower():
                return answer
        return MockClient().complete(prompt, system, max_tokens)

    def _judge_response(self, judge_prompt: str) -> str:
        # Vary the score slightly based on prompt content so the demo report
        # doesn't look suspiciously uniform, while staying deterministic.
        seed = int(hashlib.sha256(judge_prompt.encode()).hexdigest()[:4], 16)
        base = 3 + (seed % 3)  # 3-5
        return json.dumps({
            "scores": {
                "accuracy": base,
                "helpfulness": max(1, base - (seed % 2)),
                "clarity": base,
                "instruction_following": min(5, base + 1 - (seed % 2)),
            },
            "reasoning": "Response addresses the task requirements with reasonable clarity and accuracy."
        })


def get_client(provider: str = "auto", model: str = "claude-sonnet-4-6") -> LLMClient:
    """
    provider: 'anthropic', 'demo', 'mock', or 'auto' (uses Anthropic if
    ANTHROPIC_API_KEY is set, otherwise falls back to OfflineDemoClient).
    """
    if provider == "mock":
        return MockClient()

    if provider == "demo":
        return OfflineDemoClient()

    if provider == "anthropic":
        return AnthropicClient(model=model)

    # auto
    if os.environ.get("ANTHROPIC_API_KEY"):
        return AnthropicClient(model=model)

    print("[client] No ANTHROPIC_API_KEY found -- falling back to OfflineDemoClient. "
          "Set the env var and rerun with --provider anthropic to use a real model.")
    return OfflineDemoClient()
