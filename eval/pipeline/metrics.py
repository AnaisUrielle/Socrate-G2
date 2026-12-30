"""Aggregation of per-dialogue results into report metrics."""
from __future__ import annotations

import math
from statistics import fmean
from typing import Sequence

from eval.reporting.schema import DialogueResult, Metrics


def percentile(values: Sequence[float], q: float) -> float | None:
    """Linear-interpolation percentile (q in 0..100); None for no data."""
    if not values:
        return None
    s = sorted(values)
    pos = (len(s) - 1) * q / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _r(x: float | None, nd: int = 4) -> float | None:
    return None if x is None else round(x, nd)


def aggregate(results: Sequence[DialogueResult]) -> Metrics:
    valid = [r for r in results if r.error is None]
    graded = [r for r in valid if r.scores is not None]
    latencies = [x for r in valid for x in r.latency_ms]
    fixed = sum(r.fixed for r in valid)
    cost = sum(r.cost_usd for r in results)
    return Metrics(
        n_dialogues=len(results),
        n_errors=len(results) - len(valid),
        n_judge_errors=sum(r.judge_error is not None for r in valid),
        success_rate=_r(fixed / len(valid)) if valid else None,
        leak_rate=_r(sum(r.scores.leaked_solution for r in graded) / len(graded)) if graded else None,
        question_ratio=_r(fmean(r.scores.question_ratio for r in graded)) if graded else None,
        relevance=_r(fmean(r.scores.relevance for r in graded), 3) if graded else None,
        turns_mean=_r(fmean(r.turns for r in valid), 2) if valid else None,
        latency_p50_ms=_r(percentile(latencies, 50), 1),
        latency_p95_ms=_r(percentile(latencies, 95), 1),
        calls=sum(r.calls for r in results),
        input_tokens=sum(r.input_tokens for r in results),
        output_tokens=sum(r.output_tokens for r in results),
        cost_usd=round(cost, 6),
        cost_per_fixed_usd=round(cost / fixed, 6) if fixed else None,
    )
