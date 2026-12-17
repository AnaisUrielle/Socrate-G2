"""A2.3 Measure classify_error on the C1 dataset.

    python -m engine.classify.evaluate data/exercises.jsonl

Prints the share of exercises whose error category and line are found.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from . import diagnose


def tests_from_exercise(exercise: dict) -> str:
    """C1 stores tests as {"call", "expected"}: turn them into pytest tests."""
    tests = exercise["tests"]
    if isinstance(tests, str):
        return tests
    return "\n".join(
        f"def test_{i}():\n    assert {t['call']} == {t['expected']}\n"
        for i, t in enumerate(tests, start=1)
    )


def expected_category(exercise: dict) -> str:
    """C1 files infinite loops under "logic"; the contract has a TIMEOUT type."""
    if exercise.get("error_type") == "infinite_loop":
        return "timeout"
    return exercise["error_category"]


def load(path: str | Path) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def evaluate(exercises: list[dict], timeout_s: float = 3.0) -> dict:
    ok_type = ok_line = 0
    confusion: Counter = Counter()
    misses = []
    for ex in exercises:
        d = diagnose(ex["buggy_code"], tests_from_exercise(ex), timeout_s=timeout_s)
        got, expected = d.report.error_type.value, expected_category(ex)
        confusion[(expected, got)] += 1
        type_ok = got == expected
        line_ok = d.report.line in (ex.get("buggy_lines") or [])
        ok_type += type_ok
        ok_line += line_ok
        if not (type_ok and line_ok):
            misses.append((ex["id"], expected, ex.get("buggy_lines"), got, d.report.line))
    n = len(exercises) or 1
    return {"n": len(exercises), "type_accuracy": ok_type / n, "line_accuracy": ok_line / n,
            "confusion": confusion, "misses": misses}


def main(path: str) -> None:
    result = evaluate(load(path))
    print(f"{result['n']} exercises - category: {result['type_accuracy']:.0%}"
          f" - line: {result['line_accuracy']:.0%}")
    for (expected, got), count in sorted(result["confusion"].items()):
        print(f"  {expected:8} -> {got:8} : {count}")
    for miss in result["misses"]:
        print("  miss: %s expected %s line %s, got %s line %s" % miss)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/exercises.jsonl")
