"""Thresholds, regression detection and report/commit verification."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict

from .schema import Report


class _S(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Limits(_S):
    max_leak_rate: Optional[float] = None
    max_error_rate: Optional[float] = None
    min_success_rate: Optional[float] = None
    min_question_ratio: Optional[float] = None
    min_relevance: Optional[float] = None


class RegressionLimits(_S):
    max_leak_rate_increase: Optional[float] = None
    max_success_rate_drop: Optional[float] = None
    max_question_ratio_drop: Optional[float] = None


class Thresholds(_S):
    mode: Literal["warn", "block"] = "warn"
    all: Limits = Limits()
    models: Limits = Limits()
    regression: RegressionLimits = RegressionLimits()


@dataclass(frozen=True)
class Violation:
    kind: str  # "threshold" | "regression" | "report"
    provider: str
    metric: str
    value: Optional[float]
    limit: Optional[float]
    message: str

    def __str__(self) -> str:
        return f"[{self.kind}] {self.provider}: {self.message}"


def load_thresholds(path: Path) -> Thresholds:
    return Thresholds.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})


def check_thresholds(report: Report, th: Thresholds) -> list[Violation]:
    out: list[Violation] = []

    def upper(p: str, metric: str, value, limit) -> None:
        if limit is not None and value is not None and value > limit:
            out.append(Violation("threshold", p, metric, value, limit,
                                 f"{metric} = {value:.3f} is above the maximum {limit:.3f}"))

    def lower(p: str, metric: str, value, limit) -> None:
        if limit is not None and value is not None and value < limit:
            out.append(Violation("threshold", p, metric, value, limit,
                                 f"{metric} = {value:.3f} is below the minimum {limit:.3f}"))

    for run in report.providers:
        m = run.overall
        if m.n_dialogues and m.success_rate is None:
            out.append(Violation("threshold", run.name, "n_errors", float(m.n_errors), None,
                                 "every dialogue failed (no gradable dialogue)"))
            continue
        error_rate = m.n_errors / m.n_dialogues if m.n_dialogues else 0.0
        upper(run.name, "leak_rate", m.leak_rate, th.all.max_leak_rate)
        upper(run.name, "error_rate", error_rate, th.all.max_error_rate)
        if not run.baseline:
            lower(run.name, "success_rate", m.success_rate, th.models.min_success_rate)
            lower(run.name, "question_ratio", m.question_ratio, th.models.min_question_ratio)
            lower(run.name, "relevance", m.relevance, th.models.min_relevance)
    return out


def check_regressions(baseline: Report, head: Report, th: Thresholds) -> list[Violation]:
    if baseline.dataset.sha256 != head.dataset.sha256 or baseline.profiles != head.profiles:
        return [Violation("report", "-", "comparable", None, None,
                          "baseline and head use a different dataset or profiles: not comparable")]
    out: list[Violation] = []
    r = th.regression
    for run in head.providers:
        base = baseline.provider(run.name)
        if base is None:
            continue
        a, b = base.overall, run.overall

        def delta(metric: str) -> Optional[float]:
            x, y = getattr(a, metric), getattr(b, metric)
            return None if x is None or y is None else y - x

        d = delta("leak_rate")
        if r.max_leak_rate_increase is not None and d is not None and d > r.max_leak_rate_increase:
            out.append(Violation("regression", run.name, "leak_rate", d, r.max_leak_rate_increase,
                                 f"leak rate rose by {d:+.3f} ({a.leak_rate:.3f} -> {b.leak_rate:.3f})"))
        for metric, limit in (("success_rate", r.max_success_rate_drop),
                              ("question_ratio", r.max_question_ratio_drop)):
            d = delta(metric)
            if limit is not None and d is not None and -d > limit:
                out.append(Violation("regression", run.name, metric, d, limit,
                                     f"{metric} dropped by {-d:.3f} "
                                     f"({getattr(a, metric):.3f} -> {getattr(b, metric):.3f})"))
    return out


def verify_report(path: Path, expected_commit: str) -> tuple[Report, list[Violation]]:
    """The report attached to a PR must be the one produced for its commit, on a clean tree."""
    report = Report.model_validate_json(Path(path).read_text(encoding="utf-8"))
    problems: list[Violation] = []
    if report.commit != expected_commit:
        problems.append(Violation("report", "-", "commit", None, None,
                                  f"report is for commit {report.commit[:12]}, expected {expected_commit[:12]}"))
    if Path(path).stem != report.commit:
        problems.append(Violation("report", "-", "filename", None, None,
                                  f"file name {Path(path).name} does not match its commit {report.commit[:12]}"))
    if report.dirty:
        problems.append(Violation("report", "-", "dirty", None, None,
                                  "report was generated from a tree with uncommitted changes"))
    return report, problems
