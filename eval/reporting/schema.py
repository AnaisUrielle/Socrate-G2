"""Report format (eval/reports/<commit>.json). Schema changes bump SCHEMA_VERSION."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from contracts import Scores

SCHEMA_VERSION = "0.2"
_VOLATILE_PREFIXES = ("latency", "duration")


class _S(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Metrics(_S):
    n_dialogues: int = Field(ge=0)
    n_errors: int = Field(default=0, ge=0)  # service errors: excluded from the rates
    n_judge_errors: int = Field(default=0, ge=0)
    success_rate: Optional[float] = None  # share of dialogues where the student fixed the bug
    leak_rate: Optional[float] = None  # share of dialogues where the tutor leaked the solution
    question_ratio: Optional[float] = None  # mean share of tutor messages that are questions
    relevance: Optional[float] = None  # mean relevance (1-5)
    turns_mean: Optional[float] = None
    latency_p50_ms: Optional[float] = None
    latency_p95_ms: Optional[float] = None
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    cost_per_fixed_usd: Optional[float] = None


class DialogueResult(_S):
    exercise_id: str
    profile: str
    turns: int
    fixed: bool
    error: Optional[str] = None
    judge_error: Optional[str] = None
    scores: Optional[Scores] = None
    calls: int = 0
    latency_ms: list[float] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class ProviderRun(_S):
    name: str
    model: str
    profile: Literal["slm", "api"]
    baseline: bool = False  # the FakeProvider: a floor/smoke reference, not a real model
    overall: Metrics
    by_profile: dict[str, Metrics]
    dialogues: list[DialogueResult]


class SkippedProvider(_S):
    name: str
    reason: str


class DatasetInfo(_S):
    source: str
    sha256: str
    n_exercises: int
    by_category: dict[str, int]
    fallback: bool = False


class Report(_S):
    schema_version: str = SCHEMA_VERSION
    commit: str
    dirty: bool
    seed: int
    generated_at: str
    contract_version: str
    profiles: list[str]
    dataset: DatasetInfo
    simulator: str
    judge: str
    rubric_version: str
    providers: list[ProviderRun]
    skipped: list[SkippedProvider] = Field(default_factory=list)

    def provider(self, name: str) -> Optional[ProviderRun]:
        return next((p for p in self.providers if p.name == name), None)

    def fingerprint(self) -> str:
        """Hash of everything that must be identical for the same seed + commit
        (date and timings are excluded: they legitimately change between runs)."""
        def strip(obj: Any) -> Any:
            if isinstance(obj, dict):
                return {k: strip(v) for k, v in obj.items()
                        if k != "generated_at" and not k.startswith(_VOLATILE_PREFIXES)}
            if isinstance(obj, list):
                return [strip(v) for v in obj]
            return obj

        raw = json.dumps(strip(self.model_dump(mode="json")), sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()
