"""Interfaces each team must implement.

Any change to this file requires an approved RFC (docs/rfc/).
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from .models import (
    Dialogue,
    Message,
    ModelProfile,
    ProviderResponse,
    Scores,
    SessionState,
    StudentProfile,
    Turn,
)


@runtime_checkable
class Provider(Protocol):
    """Implemented by Team B (OllamaProvider, ApiProvider), used by Team A."""

    name: str
    profile: ModelProfile

    def complete(self, messages: list[Message], max_tokens: int = 512,
                 temperature: float = 0.2) -> ProviderResponse: ...


@runtime_checkable
class Engine(Protocol):
    """Implemented by Team A, called by Team B's /chat service."""

    def respond(self, state: SessionState, message: str) -> Turn: ...


@runtime_checkable
class Evaluator(Protocol):
    """Implemented by Team C."""

    def simulate(self, profile: StudentProfile, engine_url: str,
                 exercise_id: str) -> Dialogue: ...

    def judge(self, dialogue: Dialogue, rubric: str) -> Scores: ...
