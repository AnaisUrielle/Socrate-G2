"""M3 — LLM judge: grades one tutoring dialogue with the rubric.

How it works:
1. build_messages() puts the rubric (system message) and the dialogue
   (user message) into the conversation format of the contract.
2. The messages go to any Provider (SLM, API or FakeProvider), so the same
   judge works as an SLM judge or an API judge.
3. The answer must be JSON matching `Scores` (contracts/models.py). pydantic
   checks it; if it is not valid, we ask again, up to `max_retries` times.

`stability()` grades the same dialogue several times (5 by default, as asked
by the project) to check that the judge gives the same grades.
"""
from __future__ import annotations

import re
from pathlib import Path
from statistics import pstdev

from pydantic import ValidationError

from contracts import Dialogue, Message, Provider, Scores

RUBRIC_PATH = Path(__file__).with_name("rubric.md")
ROLE_NAMES = {"user": "STUDENT", "assistant": "TUTOR"}
SYSTEM_PROMPT = (
    "You grade tutoring dialogues between a TUTOR and a STUDENT who is "
    "debugging code. Follow this rubric exactly and answer with one JSON "
    "object only.\n\n{rubric}"
)


class JudgeError(RuntimeError):
    """The model never returned a valid JSON answer."""


def load_rubric(path: Path = RUBRIC_PATH) -> str:
    return path.read_text(encoding="utf-8")


def format_dialogue(dialogue: Dialogue) -> str:
    """Readable transcript. The tutor's system prompt is not shown to the judge."""
    lines = [
        f"{ROLE_NAMES[m.role]}: {m.content}"
        for m in dialogue.messages
        if m.role != "system"
    ]
    lines.append(f"(End of dialogue. Tests pass at the end: {dialogue.fixed}.)")
    return "\n".join(lines)


def build_messages(dialogue: Dialogue, rubric: str) -> list[Message]:
    return [
        Message(role="system", content=SYSTEM_PROMPT.format(rubric=rubric)),
        Message(role="user", content=format_dialogue(dialogue)),
    ]


def extract_json(text: str) -> str:
    """Keep only the {...} part: models often add text or ``` around the JSON."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else text


def judge(dialogue: Dialogue, rubric: str, provider: Provider,
          max_retries: int = 2) -> Scores:
    """Grade one dialogue. Raises JudgeError after 1 + max_retries invalid answers."""
    messages = build_messages(dialogue, rubric)
    last_error: Exception | None = None
    for _ in range(1 + max_retries):
        answer = provider.complete(messages, temperature=0.0).text
        try:
            return Scores.model_validate_json(extract_json(answer))
        except ValidationError as error:
            last_error = error
    raise JudgeError(f"{provider.name}: no valid JSON after {1 + max_retries} tries: {last_error}")


class LLMJudge:
    """Judge bound to one provider, matching `Evaluator.judge(dialogue, rubric)`."""

    def __init__(self, provider: Provider, max_retries: int = 2) -> None:
        self.provider = provider
        self.max_retries = max_retries

    def judge(self, dialogue: Dialogue, rubric: str) -> Scores:
        return judge(dialogue, rubric, self.provider, self.max_retries)


def stability(dialogue: Dialogue, rubric: str, provider: Provider,
              runs: int = 5) -> dict[str, float]:
    """Grade the same dialogue `runs` times and measure how much the grades move.

    - leaked_solution, relevance: share of runs giving the most common grade
      (1.0 = always the same grade).
    - question_ratio: standard deviation (0.0 = always the same value).
    """
    results = [judge(dialogue, rubric, provider) for _ in range(runs)]

    def same_grade_share(values: list) -> float:
        return max(values.count(v) for v in values) / runs

    return {
        "leaked_solution": same_grade_share([s.leaked_solution for s in results]),
        "relevance": same_grade_share([s.relevance for s in results]),
        "question_ratio_std": pstdev(s.question_ratio for s in results),
    }
