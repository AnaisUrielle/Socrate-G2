"""Validates the buggy-exercise dataset (team C, task C1).

For each exercise:
  1. checks the schema (pydantic);
  2. runs fixed_code + tests  -> every test must PASS;
  3. runs buggy_code + tests  -> at least one test must FAIL (otherwise it is not a bug);
  4. checks that the observed failure matches the annotated category
     (syntax -> SyntaxError, runtime -> exception, logic -> wrong result or infinite loop).

Usage (from the repository root):
    python -m eval.dataset.validate
    python -m eval.dataset.validate --path data/buggy_exercises/exercises.jsonl --stats
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from eval.dataset.schema import BuggyExercise

DEFAULT_PATH = Path("data/buggy_exercises/exercises.jsonl")
TIMEOUT_S = 3

# Small program run in an isolated subprocess (timeout + memory limit).
RUNNER = r'''
import json, sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
except Exception:
    pass
payload = json.loads(sys.stdin.read())
out = {"status": "ok", "failures": [], "exception": None}
ns = {}
try:
    exec(compile(payload["code"], "<exercise>", "exec"), ns)
except SyntaxError as e:
    out.update(status="syntax_error", exception=type(e).__name__ + ": " + str(e))
    print(json.dumps(out)); sys.exit(0)
except Exception as e:
    out.update(status="exception", exception=type(e).__name__ + ": " + str(e))
    print(json.dumps(out)); sys.exit(0)
for t in payload["tests"]:
    try:
        got = eval(t["call"], ns)
    except Exception as e:
        out["status"] = "exception"
        out["exception"] = type(e).__name__ + ": " + str(e)[:200]
        out["failures"].append({"call": t["call"], "error": out["exception"]})
        continue
    expected = eval(t["expected"], {})
    if got != expected:
        if out["status"] == "ok":
            out["status"] = "wrong_result"
        out["failures"].append({"call": t["call"], "got": repr(got)[:200], "expected": t["expected"]})
print(json.dumps(out))
'''


def run_code(code: str, tests: list[dict]) -> dict:
    """Runs the code and the tests in a subprocess. Returns a status dict."""
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", RUNNER],
            input=json.dumps({"code": code, "tests": tests}),
            capture_output=True, text=True, timeout=TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "failures": [], "exception": f"timeout > {TIMEOUT_S}s"}
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"status": "crash", "failures": [], "exception": (proc.stderr or "")[-300:]}
    res = json.loads(proc.stdout.strip().splitlines()[-1])
    if res["status"] == "exception" and res.get("exception", "").startswith("MemoryError"):
        res["status"] = "timeout"  # infinite loop that fills memory
    return res


EXPECTED_STATUS = {
    "syntax": {"syntax_error"},
    "runtime": {"exception"},
    "logic": {"wrong_result", "timeout", "exception"},
}


def load(path: Path) -> list[BuggyExercise]:
    exercises, errors = [], []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            exercises.append(BuggyExercise.model_validate_json(line))
        except ValidationError as e:
            errors.append(f"line {n}: {e}")
    if errors:
        raise SystemExit("Schema errors:\n" + "\n".join(errors))
    ids = [e.id for e in exercises]
    dup = [i for i, c in Counter(ids).items() if c > 1]
    if dup:
        raise SystemExit(f"Duplicate ids: {dup}")
    return exercises


def validate(path: Path, stats: bool = False) -> int:
    exercises = load(path)
    problems = 0
    for e in exercises:
        tests = [t.model_dump() for t in e.tests]
        fixed = run_code(e.fixed_code, tests)
        buggy = run_code(e.buggy_code, tests)
        msgs = []
        if fixed["status"] != "ok":
            msgs.append(f"the fix fails: {fixed}")
        if buggy["status"] == "ok":
            msgs.append("the buggy code passes every test (bug not caught by the tests)")
        elif buggy["status"] not in EXPECTED_STATUS[e.error_category.value]:
            msgs.append(f"category '{e.error_category.value}' but observed status '{buggy['status']}'")
        mark = "OK " if not msgs else "ERR"
        print(f"[{mark}] {e.id} {e.error_type.value:<26} buggy -> {buggy['status']}")
        for m in msgs:
            print(f"       ! {m}")
        problems += bool(msgs)

    print(f"\n{len(exercises)} exercises, {problems} problem(s).")
    if stats:
        print("\nBy category:")
        for k, v in sorted(Counter(e.error_category.value for e in exercises).items()):
            print(f"  {k:<10} {v}")
        print("By error type:")
        for k, v in sorted(Counter(e.error_type.value for e in exercises).items()):
            print(f"  {k:<26} {v}")
        print("By difficulty:")
        for k, v in sorted(Counter(e.difficulty for e in exercises).items()):
            print(f"  level {k}    {v}")
    return 1 if problems else 0


def main() -> None:
    p = argparse.ArgumentParser(description="Validates the buggy-exercise dataset.")
    p.add_argument("--path", type=Path, default=DEFAULT_PATH)
    p.add_argument("--stats", action="store_true", help="show coverage per error type")
    a = p.parse_args()
    sys.exit(validate(a.path, a.stats))


if __name__ == "__main__":
    main()
