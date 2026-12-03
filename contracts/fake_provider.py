"""Deterministic fake model: lets tests and CI run with no GPU and no API key."""
from __future__ import annotations

import hashlib

from .models import Message, ModelProfile, ProviderResponse

_QUESTIONS = [
    "What do you expect this function to return for the failing test?",
    "Which line runs just before the error appears?",
    "What is the value of the loop variable on the last iteration?",
    "Can you find a small input where your code gives the wrong result?",
]


class FakeProvider:
    """Always returns a question; same input gives the same output."""

    def __init__(self, name: str = "fake", profile: ModelProfile = "slm") -> None:
        self.name = name
        self.profile = profile

    def complete(self, messages: list[Message], max_tokens: int = 512,
                 temperature: float = 0.2) -> ProviderResponse:
        joined = "\n".join(f"{m.role}:{m.content}" for m in messages)
        idx = int(hashlib.sha256(joined.encode()).hexdigest(), 16) % len(_QUESTIONS)
        text = _QUESTIONS[idx]
        return ProviderResponse(
            text=text,
            model=self.name,
            profile=self.profile,
            latency_ms=0.0,
            input_tokens=len(joined.split()),
            output_tokens=len(text.split()),
            cost_usd=0.0,
        )
