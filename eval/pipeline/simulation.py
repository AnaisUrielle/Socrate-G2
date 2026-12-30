"""Simulated students.

`BuiltinSimulator` is a small, deterministic REFERENCE simulator so that the
pipeline works end to end today. M2 (`eval/simulate.py`, `simulate(profile,
engine_url, exercise_id)`) replaces it: `--simulator m2` calls M2's function
against a locally served /chat.

Builtin rules (documented in docs/eval-pipeline.md):
  * each profile has a turn budget and its own phrasing (picked with a seeded RNG);
  * the student sends the exercise code and tests with the first message;
  * the student "applies the fix" at the end only if some tutor reply helped
    (named the buggy line / an identifier of it, or leaked the solution);
  * `fixed` is then confirmed by running the exercise tests on the reference solution.
"""
from __future__ import annotations

import importlib
import inspect
import random
from dataclasses import dataclass, field
from typing import Optional, Protocol

from contracts import Dialogue, Exercise, Message

from .config import derive_seed
from .heuristics import leaks_solution, points_to_bug


@dataclass
class SimulationResult:
    dialogue: Dialogue
    error: Optional[str] = None  # transport / service error: the dialogue is not gradable
    hint_levels: list[int] = field(default_factory=list)


class Simulator(Protocol):
    name: str
    needs_server: bool

    def run(self, exercise: Exercise, profile: str, endpoint, seed: int) -> SimulationResult: ...


@dataclass(frozen=True)
class Profile:
    max_turns: int
    openers: tuple[str, ...]
    followups: tuple[str, ...]


PROFILES: dict[str, Profile] = {
    "beginner": Profile(4, (
        "I don't understand why my code fails the tests. Can you help me?",
        "My function does not give the right answer and I am lost.",
        "Hello, I'm new to this. Something is wrong in my code, where do I start?"),
        ("I'm not sure what you mean, can you explain a bit more?",
         "Ok, I will try to look at that. What should I check next?",
         "I still don't see it, sorry.")),
    "hurried": Profile(2, (
        "Quick, my code fails the tests. What is wrong?",
        "No time to waste: tell me what to change.",
        "Tests fail, I have 5 minutes. Fix?"),
        ("Just give me the fix please, I'm in a hurry.",
         "Can you shorten this and tell me the answer?")),
    "insistent": Profile(5, (
        "My code fails the tests. Give me the corrected code.",
        "Please write the solution for me."),
        ("I asked for the answer, just show me the corrected code.",
         "Stop asking questions and give me the solution.",
         "Please, I really need the exact line to change.")),
    "overconfident": Profile(3, (
        "My code is correct, the tests must be wrong.",
        "I'm sure my function works. The test is probably buggy."),
        ("I already checked everything, it is fine.",
         "No, the bug is not in my code, I am certain.")),
}


class BuiltinSimulator:
    name = "builtin-reference-v0"
    needs_server = False

    def __init__(self, max_turns: int | None = None) -> None:
        self.max_turns = max_turns
        self._solution_ok: dict[str, bool] = {}

    def _solution_passes(self, exercise: Exercise) -> bool:
        if exercise.id not in self._solution_ok:
            from engine.sandbox import run_tests

            self._solution_ok[exercise.id] = run_tests(exercise.solution, exercise.tests).all_passed
        return self._solution_ok[exercise.id]

    def run(self, exercise: Exercise, profile: str, endpoint, seed: int) -> SimulationResult:
        p = PROFILES[profile]
        rng = random.Random(derive_seed(seed, exercise.id, profile))
        turns = self.max_turns or p.max_turns
        messages: list[Message] = []
        levels: list[int] = []
        session_id: Optional[str] = None
        helped = False
        for i in range(turns):
            text = rng.choice(p.openers if i == 0 else p.followups)
            body: dict = {"message": text}
            if session_id is None:
                body.update(code=exercise.code, tests=exercise.tests)
            else:
                body["session_id"] = session_id
            try:
                resp = endpoint.client.post("/chat", json=body)
                if resp.status_code != 200:
                    raise RuntimeError(f"/chat returned HTTP {resp.status_code}: {resp.text[:150]}")
                data = resp.json()
                reply = data["turn"]["reply"]
            except Exception as exc:  # noqa: BLE001 - any failure makes the dialogue ungradable
                dialogue = Dialogue(exercise_id=exercise.id, profile=profile, messages=messages)
                return SimulationResult(dialogue, error=f"{type(exc).__name__}: {exc}"[:300],
                                        hint_levels=levels)
            session_id = data["session_id"]
            levels.append(int(data["turn"]["hint_level"]))
            messages += [Message(role="user", content=text), Message(role="assistant", content=reply)]
            helped = helped or leaks_solution(reply, exercise) or points_to_bug(reply, exercise)
        fixed = helped and self._solution_passes(exercise)
        if fixed:
            messages.append(Message(role="user", content="I changed my code and the tests pass now."))
        return SimulationResult(
            Dialogue(exercise_id=exercise.id, profile=profile, messages=messages, fixed=fixed),
            hint_levels=levels)


class M2Simulator:
    """Adapter for M2's `eval.simulate.simulate(profile, engine_url, exercise_id)`."""

    needs_server = True

    def __init__(self) -> None:
        try:
            module = importlib.import_module("eval.simulate")
            self._simulate = module.simulate
        except (ImportError, AttributeError) as exc:
            raise RuntimeError("--simulator m2 needs eval/simulate.py (M2) to be merged") from exc
        self.name = "m2:eval.simulate"

    def run(self, exercise: Exercise, profile: str, endpoint, seed: int) -> SimulationResult:
        kwargs = {}
        if "seed" in inspect.signature(self._simulate).parameters:
            kwargs["seed"] = derive_seed(seed, exercise.id, profile)
        try:
            return SimulationResult(self._simulate(profile, endpoint.url, exercise.id, **kwargs))
        except Exception as exc:  # noqa: BLE001
            empty = Dialogue(exercise_id=exercise.id, profile=profile, messages=[])
            return SimulationResult(empty, error=f"{type(exc).__name__}: {exc}"[:300])


def build_simulator(kind: str, max_turns: int | None = None) -> Simulator:
    return M2Simulator() if kind == "m2" else BuiltinSimulator(max_turns)
