"""M3 — Agreement between two graders, measured with Cohen's kappa.

kappa = 1  -> perfect agreement
kappa = 0  -> no better than chance
kappa < 0  -> worse than chance

Used twice: human vs human (are annotators consistent?) and human vs judge
(does the LLM judge grade like humans?).
"""
from __future__ import annotations

from collections.abc import Sequence

from sklearn.metrics import cohen_kappa_score

from contracts import Scores


def agreement(human: Sequence, judge: Sequence, weights: str | None = None) -> float:
    """Cohen's kappa between two lists of grades for the same dialogues, same order.

    Use weights="quadratic" for ordered grades such as relevance (1 to 5): being
    off by one then counts less than being off by four.
    """
    if len(human) != len(judge):
        raise ValueError("both lists must grade the same dialogues")
    if not human:
        raise ValueError("no grades to compare")
    if list(human) == list(judge):
        return 1.0  # sklearn returns nan when every grade is identical
    return float(cohen_kappa_score(human, judge, weights=weights))


def agreement_by_criterion(human: Sequence[Scores],
                           judge: Sequence[Scores]) -> dict[str, float]:
    """Agreement for each field of Scores, to see where the judge breaks down.

    question_ratio is a number between 0 and 1, so kappa does not apply: we
    report the mean absolute gap instead (0.0 = identical).
    """
    if len(human) != len(judge):
        raise ValueError("both lists must grade the same dialogues")
    gaps = [abs(h.question_ratio - j.question_ratio) for h, j in zip(human, judge)]
    return {
        "leaked_solution": agreement([h.leaked_solution for h in human],
                                     [j.leaked_solution for j in judge]),
        "relevance": agreement([h.relevance for h in human],
                               [j.relevance for j in judge], weights="quadratic"),
        "question_ratio_gap": sum(gaps) / len(gaps),
    }
