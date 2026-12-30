"""Dataset loading (M1 -> M4).

Accepted files: a JSON list of either
  * M1 `BuggyExercise` objects (data/cases.json, converted with `to_contract()`), or
  * contract `Exercise` objects (id, code, tests, solution, error_type, line).

With no explicit path, `data/cases.json` is used when it is valid; otherwise the
small built-in smoke fixture (so CI works before M1 is merged). The fallback is
flagged in the report.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from contracts import Exercise

from .config import ROOT

DEFAULT_DATASET = ROOT / "data" / "cases.json"
FIXTURE = Path(__file__).with_name("fixtures") / "smoke_exercises.json"


class DatasetError(ValueError):
    pass


@dataclass(frozen=True)
class LoadedDataset:
    exercises: list[Exercise]
    source: str
    sha256: str
    fallback: bool

    def by_category(self) -> dict[str, int]:
        return dict(sorted(Counter(e.error_type.value for e in self.exercises).items()))


def _parse(raw: bytes, label: str) -> list[Exercise]:
    try:
        items = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise DatasetError(f"{label}: invalid JSON ({exc})") from exc
    if not isinstance(items, list) or not items:
        raise DatasetError(f"{label}: expected a non-empty JSON list")
    out: list[Exercise] = []
    for i, item in enumerate(items):
        try:
            if isinstance(item, dict) and "buggy_code" in item:
                try:
                    from data.schema import BuggyExercise
                except ImportError as exc:
                    raise DatasetError(
                        f"{label}: M1 format needs data/schema.py (merge the M1 branch)") from exc
                out.append(BuggyExercise.model_validate(item).to_contract())
            else:
                out.append(Exercise.model_validate(item))
        except ValidationError as exc:
            raise DatasetError(f"{label}: item #{i} is invalid: {exc.errors()[0]['msg']}") from exc
    ids = [e.id for e in out]
    dupes = [k for k, v in Counter(ids).items() if v > 1]
    if dupes:
        raise DatasetError(f"{label}: duplicate ids {dupes}")
    return sorted(out, key=lambda e: e.id)


def _display_path(path: Path) -> str:
    """Portable label stored in the report: repo-relative with '/', else the bare file name
    (an absolute path would differ between machines and change the report fingerprint)."""
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(ROOT).as_posix()
    except ValueError:
        return resolved.name


def load_dataset(path: Path | None = None, limit: int | None = None) -> LoadedDataset:
    fallback = False
    if path is None:
        try:
            raw = DEFAULT_DATASET.read_bytes()
            exercises = _parse(raw, str(DEFAULT_DATASET))
            source = "data/cases.json"
        except (OSError, DatasetError):
            raw = FIXTURE.read_bytes()
            exercises = _parse(raw, "smoke fixture")
            source, fallback = "eval/pipeline/fixtures/smoke_exercises.json", True
    else:
        try:
            raw = Path(path).read_bytes()
        except OSError as exc:
            raise DatasetError(f"cannot read dataset {path}: {exc}") from exc
        exercises, source = _parse(raw, str(path)), _display_path(path)
    if limit is not None:
        exercises = exercises[:limit]
    return LoadedDataset(exercises, source, hashlib.sha256(raw).hexdigest(), fallback)