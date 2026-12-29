"""Validates the buggy-exercise dataset (team C, task C1).

For each exercise:
  1. checks the schema (pydantic), including: error_type belongs to the
     category, and exception_type matches error_type;
  2. runs fixed_code + tests  -> every test must PASS;
  3. runs buggy_code + tests  -> at least one test must FAIL (otherwise it is not a bug);
  4. checks that the observed failure matches the annotated category
     (syntax -> SyntaxError, runtime -> exception, logic -> wrong result or infinite loop);
  5. checks that the observed failure matches the annotated error TYPE:
       - syntax / runtime: same exception class AND same line as
         exception_type / exception_line;
       - infinite_loop: the code must time out;
       - other logic types: at least one test must return a wrong value
         (an exception alone is not enough);
  6. checks that every annotated line to fix is really changed by the fix
     (or is right next to a line the fix inserts).

Usage (from the repository root):
    python -m data.validate
    python -m data.validate --stats
"""
from __future__ import annotations

import argparse
import difflib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from data.schema import BuggyExercise, ErrorCategory, ErrorType

DEFAULT_PATH = Path(__file__).resolve().parent / "cases.json"
TIMEOUT_S = 3

# Small program run in an isolated subprocess (timeout + memory limit).
# It reports the first exception raised (class + line in the student's code).
RUNNER = r'''
import json, sys, traceback
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
except Exception:
    pass
payload = json.loads(sys.stdin.read())
out = {"status": "ok", "failures": [], "exception": None,
       "exception_type": None, "exception_line": None, "wrong_results": 0}


def code_line(exc):
    """Last line of the student's code (<exercise>) in the traceback."""
    line = None
    for frame in traceback.extract_tb(exc.__traceback__):
        if frame.filename == "<exercise>":
            line = frame.lineno
    return line


def record(exc, line):
    if out["exception_type"] is None:
        out["exception_type"] = type(exc).__name__
        out["exception_line"] = line
    out["exception"] = type(exc).__name__ + ": " + str(exc)[:200]


ns = {}
try:
    exec(compile(payload["code"], "<exercise>", "exec"), ns)
except SyntaxError as e:
    record(e, e.lineno)
    out["status"] = "syntax_error"
    print(json.dumps(out)); sys.exit(0)
except Exception as e:
    record(e, code_line(e))
    out["status"] = "exception"
    print(json.dumps(out)); sys.exit(0)
for t in payload["tests"]:
    try:
        got = eval(t["call"], ns)
    except Exception as e:
        record(e, code_line(e))
        out["status"] = "exception"
        out["failures"].append({"call": t["call"], "error": out["exception"]})
        continue
    expected = eval(t["expected"], {})
    if got != expected:
        out["wrong_results"] += 1
        if out["status"] == "ok":
            out["status"] = "wrong_result"
        out["failures"].append({"call": t["call"], "got": repr(got)[:200], "expected": t["expected"]})
print(json.dumps(out))
'''


def run_code(code: str, tests: list[dict]) -> dict:
    """Runs the code and the tests in a subprocess. Returns a status dict."""
    empty = {"failures": [], "exception_type": None, "exception_line": None, "wrong_results": 0}
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", RUNNER],
            input=json.dumps({"code": code, "tests": tests}),
            capture_output=True, text=True, timeout=TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return {**empty, "status": "timeout", "exception": f"timeout > {TIMEOUT_S}s"}
    if proc.returncode != 0 or not proc.stdout.strip():
        return {**empty, "status": "crash", "exception": (proc.stderr or "")[-300:]}
    res = json.loads(proc.stdout.strip().splitlines()[-1])
    if res["status"] == "exception" and res.get("exception_type") == "MemoryError":
        res["status"] = "timeout"  # infinite loop that fills memory
    return res


EXPECTED_STATUS = {
    "syntax": {"syntax_error"},
    "runtime": {"exception"},
    "logic": {"wrong_result", "timeout", "exception"},
}


def lines_touched_by_fix(buggy: str, fixed: str) -> set[int]:
    """Lines of buggy_code changed or deleted by the fix, plus the lines on
    both sides of each insertion (1 = first line)."""
    touched: set[int] = set()
    matcher = difflib.SequenceMatcher(None, buggy.splitlines(), fixed.splitlines())
    for op, i1, i2, _, _ in matcher.get_opcodes():
        if op in ("replace", "delete"):
            touched |= set(range(i1 + 1, i2 + 1))
        elif op == "insert":
            touched |= {i1, i1 + 1}
    return touched


def type_problems(e: BuggyExercise, buggy: dict) -> list[str]:
    """Checks that the observed failure matches the annotated error type and lines."""
    msgs = []
    if e.error_category is ErrorCategory.LOGIC:
        if e.error_type is ErrorType.INFINITE_LOOP:
            if buggy["status"] != "timeout":
                msgs.append(f"infinite_loop but the code does not time out (status '{buggy['status']}')")
        elif buggy["wrong_results"] == 0:
            msgs.append(f"logic error '{e.error_type.value}' but no test returns a wrong value "
                        f"(status '{buggy['status']}')")
    else:
        if buggy["exception_type"] != e.exception_type:
            msgs.append(f"annotated {e.exception_type} but observed {buggy['exception_type']}")
        elif buggy["exception_line"] != e.exception_line:
            msgs.append(f"annotated exception_line {e.exception_line} "
                        f"but Python raises on line {buggy['exception_line']}")
    touched = lines_touched_by_fix(e.buggy_code, e.fixed_code)
    wrong = [n for n in e.buggy_lines if n not in touched]
    if wrong:
        msgs.append(f"buggy_lines {wrong} are not changed by the fix (lines changed: {sorted(touched)})")
    return msgs


def load(path: Path) -> list[BuggyExercise]:
    exercises, errors = [], []
    for n, item in enumerate(json.loads(path.read_text(encoding="utf-8")), 1):
        try:
            exercises.append(BuggyExercise.model_validate(item))
        except ValidationError as e:
            errors.append(f"case #{n} ({item.get('id', '?')}): {e}")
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
        else:
            msgs.extend(type_problems(e, buggy))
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
