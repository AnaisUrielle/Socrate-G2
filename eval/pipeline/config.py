"""Run configuration shared by the CLI and the runner."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SEED = 42
DEFAULT_PROFILES = ("beginner", "hurried")  # v0.2: two profiles; v0.3 adds the other two
ALL_PROFILES = ("beginner", "hurried", "insistent", "overconfident")
DEFAULT_OUT_DIR = ROOT / "eval" / "reports"
DEFAULT_THRESHOLDS = ROOT / "eval" / "thresholds.yaml"


class ConfigError(ValueError):
    """Invalid command line or configuration (CLI exit code 2)."""


@dataclass(frozen=True)
class RunConfig:
    providers: tuple[str, ...] = ("all",)
    seed: int = DEFAULT_SEED
    profiles: tuple[str, ...] = DEFAULT_PROFILES
    dataset: Path | None = None  # None: data/cases.json, else the built-in smoke fixture
    limit: int | None = None  # first N exercises (sorted by id)
    judge: str = "heuristic"  # "heuristic" | "llm" (M3 judge)
    judge_provider: str | None = None  # provider name used when judge == "llm"
    simulator: str = "builtin"  # "builtin" | "m2" (eval/simulate.py)
    engine: str = "placeholder"  # "placeholder" | "package.module:factory" (Team A)
    models_config: Path | None = None  # None: gateway/config/models.yaml
    max_turns: int | None = None  # overrides the profile's turn budget
    out_dir: Path = field(default=DEFAULT_OUT_DIR)
    save_dialogues: bool = False

    def validate(self) -> None:
        bad = [p for p in self.profiles if p not in ALL_PROFILES]
        if bad or not self.profiles:
            raise ConfigError(f"unknown profile(s) {bad}; choose from {list(ALL_PROFILES)}")
        if self.judge not in ("heuristic", "llm"):
            raise ConfigError("--judge must be 'heuristic' or 'llm'")
        if self.judge == "llm" and not self.judge_provider:
            raise ConfigError("--judge llm requires --judge-provider NAME")
        if self.simulator not in ("builtin", "m2"):
            raise ConfigError("--simulator must be 'builtin' or 'm2'")
        if self.limit is not None and self.limit < 1:
            raise ConfigError("--limit must be >= 1")


def derive_seed(seed: int, *parts: object) -> int:
    """Stable sub-seed: same inputs always give the same integer (unlike hash())."""
    raw = "|".join([str(seed), *map(str, parts)]).encode()
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big")
