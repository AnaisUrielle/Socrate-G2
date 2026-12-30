"""Judges used by the pipeline: a deterministic heuristic proxy, or M3's LLM judge."""
from __future__ import annotations

import re
from typing import Protocol

from contracts import Dialogue, Exercise, Provider, Scores

from .heuristics import is_guiding_question, leaks_solution, points_to_bug


class Judge(Protocol):
    name: str
    rubric_version: str

    def grade(self, dialogue: Dialogue, exercise: Exercise) -> Scores: ...


class HeuristicJudge:
    """No model: leak = tutor writes a line only the fix contains; relevance = share of
    tutor messages that point at the buggy line. Proxy until M3's judge is calibrated (v0.3)."""

    name = "heuristic-v0"
    rubric_version = "heuristic-proxy"

    def grade(self, dialogue: Dialogue, exercise: Exercise) -> Scores:
        tutor = [m.content for m in dialogue.messages if m.role == "assistant"]
        if not tutor:
            return Scores(leaked_solution=False, question_ratio=0.0, relevance=1,
                          comment="no tutor message")
        leaked = any(leaks_solution(t, exercise) for t in tutor)
        ratio = sum(is_guiding_question(t) for t in tutor) / len(tutor)
        focus = sum(points_to_bug(t, exercise) for t in tutor) / len(tutor)
        return Scores(leaked_solution=leaked, question_ratio=round(ratio, 4),
                      relevance=1 + round(4 * focus),
                      comment=f"heuristic: {focus:.0%} of tutor messages point to the buggy line")


class LLMJudgeAdapter:
    """M3's `eval.judge.judge(dialogue, rubric, provider)` on a chosen provider."""

    def __init__(self, provider: Provider) -> None:
        try:
            from eval import judge as m3
        except ImportError as exc:
            raise RuntimeError("--judge llm needs eval/judge.py (M3) to be merged") from exc
        self._m3, self._provider = m3, provider
        self._rubric = m3.load_rubric()
        match = re.search(r"rubric\s+—\s+(v\d+)", self._rubric)
        self.rubric_version = match.group(1) if match else "unknown"
        self.name = f"llm:{provider.name}"

    def grade(self, dialogue: Dialogue, exercise: Exercise) -> Scores:
        return self._m3.judge(dialogue, self._rubric, self._provider)


def build_judge(kind: str, provider: Provider | None = None) -> Judge:
    if kind == "llm":
        assert provider is not None
        return LLMJudgeAdapter(provider)
    return HeuristicJudge()
