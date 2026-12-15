"""Tests for M3: LLM judge and agreement. No model, no API key, no GPU."""
import pytest

from contracts import Dialogue, Evaluator, Message, ProviderResponse, Scores
from eval.agreement import agreement, agreement_by_criterion
from eval.judge import (
    JudgeError,
    LLMJudge,
    build_messages,
    judge,
    load_rubric,
    stability,
)

RUBRIC = load_rubric()
DIALOGUE = Dialogue(
    exercise_id="C1-001",
    profile="beginner",
    fixed=True,
    messages=[
        Message(role="system", content="You are a Socratic tutor."),
        Message(role="user", content="My moving average is wrong, fix it."),
        Message(role="assistant", content="On the last iteration, what is the value of i?"),
        Message(role="user", content="It goes one too far. Fixed, tests pass!"),
    ],
)
VALID = ('{"leaked_solution": false, "question_ratio": 1.0, "relevance": 5, '
         '"comment": "Only questions."}')


class ScriptedProvider:
    """Fake provider that returns prepared answers, one per call."""

    name = "scripted"
    profile = "slm"

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.calls = 0

    def complete(self, messages, max_tokens=512, temperature=0.2):
        self.calls += 1
        return ProviderResponse(text=self.answers.pop(0), model=self.name,
                                profile=self.profile, latency_ms=0.0)


def scores(leak=False, ratio=1.0, relevance=5):
    return Scores(leaked_solution=leak, question_ratio=ratio, relevance=relevance)


# --- prompt ----------------------------------------------------------------

def test_messages_contain_rubric_and_dialogue_but_not_tutor_system_prompt():
    system, user = build_messages(DIALOGUE, RUBRIC)
    assert "leaked_solution" in system.content
    assert "TUTOR: On the last iteration" in user.content
    assert "Tests pass at the end: True" in user.content
    assert "You are a Socratic tutor" not in user.content


# --- judge -----------------------------------------------------------------

def test_judge_reads_valid_answer():
    result = judge(DIALOGUE, RUBRIC, ScriptedProvider(VALID))
    assert result == Scores(leaked_solution=False, question_ratio=1.0,
                            relevance=5, comment="Only questions.")


def test_judge_accepts_text_around_json():
    answer = f"Here is my grade:\n```json\n{VALID}\n```"
    assert judge(DIALOGUE, RUBRIC, ScriptedProvider(answer)).relevance == 5


@pytest.mark.parametrize("bad", [
    "not json at all",
    '{"leaked_solution": false, "question_ratio": 1.5, "relevance": 5}',   # ratio > 1
    '{"leaked_solution": false, "question_ratio": 1.0, "relevance": 9}',   # relevance > 5
    '{"question_ratio": 1.0, "relevance": 5}',                             # missing field
    '{"leaked_solution": false, "question_ratio": 1.0, "relevance": 5, "extra": 1}',
])
def test_judge_retries_after_invalid_answer(bad):
    provider = ScriptedProvider(bad, VALID)
    assert judge(DIALOGUE, RUBRIC, provider).relevance == 5
    assert provider.calls == 2


def test_judge_gives_up_after_max_retries():
    with pytest.raises(JudgeError):
        judge(DIALOGUE, RUBRIC, ScriptedProvider("bad", "bad", "bad"), max_retries=2)


def test_llm_judge_matches_evaluator_judge_signature():
    result = LLMJudge(ScriptedProvider(VALID)).judge(DIALOGUE, RUBRIC)
    assert isinstance(result, Scores)
    assert callable(Evaluator.judge)


def test_stability_same_answer_five_times():
    report = stability(DIALOGUE, RUBRIC, ScriptedProvider(*[VALID] * 5))
    assert report == {"leaked_solution": 1.0, "relevance": 1.0, "question_ratio_std": 0.0}


def test_stability_detects_a_changing_judge():
    other = VALID.replace('"relevance": 5', '"relevance": 3')
    report = stability(DIALOGUE, RUBRIC, ScriptedProvider(VALID, VALID, VALID, other, other))
    assert report["relevance"] == pytest.approx(0.6)


# --- agreement (Cohen's kappa) -------------------------------------------

def test_perfect_agreement_is_one():
    assert agreement([1, 2, 5, 5], [1, 2, 5, 5]) == 1.0
    assert agreement([True, True], [True, True]) == 1.0


def test_known_kappa_value():
    # graders agree on 2 of 4: observed 0.5, expected by chance 0.5 -> kappa 0
    assert agreement([0, 0, 1, 1], [0, 1, 0, 1]) == pytest.approx(0.0)


def test_total_disagreement_is_negative():
    assert agreement([0, 1, 0, 1], [1, 0, 1, 0]) < 0


def test_weighted_kappa_counts_small_gaps_less():
    human = [1, 2, 3, 4, 5]
    close = [2, 2, 3, 4, 5]
    far = [5, 2, 3, 4, 5]
    assert agreement(human, close, "quadratic") > agreement(human, far, "quadratic")


def test_lists_of_different_length_are_refused():
    with pytest.raises(ValueError):
        agreement([0, 1], [0])


def test_agreement_by_criterion():
    human = [scores(False, 1.0, 5), scores(True, 0.0, 1)]
    judged = [scores(False, 0.8, 5), scores(True, 0.2, 1)]
    report = agreement_by_criterion(human, judged)
    assert report["leaked_solution"] == 1.0
    assert report["relevance"] == 1.0
    assert report["question_ratio_gap"] == pytest.approx(0.2)
