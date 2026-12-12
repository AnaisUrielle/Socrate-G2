"""CI tests for the C1 dataset: valid schema, fixes pass, bugs are caught,
and every case converts to the shared contracts.Exercise."""
import json
import subprocess
import sys

import pytest

from contracts.models import Exercise
from data.schema import BuggyExercise
from data.validate import DEFAULT_PATH, EXPECTED_STATUS, TIMEOUT_S, load, run_code

EXERCISES = load(DEFAULT_PATH)


def test_minimum_size():
    assert len(EXERCISES) >= 30


@pytest.mark.parametrize("ex", EXERCISES, ids=lambda e: e.id)
def test_fixed_code_passes(ex: BuggyExercise):
    res = run_code(ex.fixed_code, [t.model_dump() for t in ex.tests])
    assert res["status"] == "ok", res


@pytest.mark.parametrize("ex", EXERCISES, ids=lambda e: e.id)
def test_buggy_code_fails_as_annotated(ex: BuggyExercise):
    res = run_code(ex.buggy_code, [t.model_dump() for t in ex.tests])
    assert res["status"] in EXPECTED_STATUS[ex.error_category.value], res


_CONTRACT_RUNNER = """
import json, sys
p = json.loads(sys.stdin.read())
ns = {}
try:
    exec(p["code"], ns)
    exec(p["tests"], ns)
    for name, f in list(ns.items()):
        if name.startswith("test_") and callable(f):
            f()
    print("passed")
except BaseException as e:
    print(type(e).__name__)
"""


def _run_contract(code: str, tests: str) -> str:
    try:
        out = subprocess.run([sys.executable, "-I", "-c", _CONTRACT_RUNNER],
                             input=json.dumps({"code": code, "tests": tests}),
                             capture_output=True, text=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return "timeout"
    return out.stdout.strip().splitlines()[-1] if out.stdout.strip() else "crash"


@pytest.mark.parametrize("ex", EXERCISES, ids=lambda e: e.id)
def test_contract_view(ex: BuggyExercise):
    c = ex.to_contract()
    assert isinstance(c, Exercise)
    assert c.error_type.value == ex.error_category.value
    assert _run_contract(c.solution, c.tests) == "passed"
    assert _run_contract(c.code, c.tests) != "passed"


# ---------- The validator must reject wrong annotations ----------

from pydantic import ValidationError  # noqa: E402

from data.validate import type_problems  # noqa: E402

_BASE = dict(
    id="C1-999", title="t", statement="s", difficulty=1, concepts=["c"],
    entry_point="f", error_description="d", fix_explanation="e",
    socratic_question="q", annotator="test",
)


def _problems(**kw) -> list[str]:
    ex = BuggyExercise(**{**_BASE, **kw})
    buggy = run_code(ex.buggy_code, [t.model_dump() for t in ex.tests])
    return type_problems(ex, buggy)


_NAME_BUG = dict(
    buggy_code="def f(x):\n    y = x + 1\n    return z\n",
    fixed_code="def f(x):\n    y = x + 1\n    return y\n",
    tests=[{"call": "f(1)", "expected": "2"}, {"call": "f(2)", "expected": "3"}],
    error_category="runtime", buggy_lines=[3],
)


def test_correct_annotation_has_no_problem():
    assert _problems(**_NAME_BUG, error_type="name_error",
                     exception_type="NameError", exception_line=3) == []


def test_wrong_exception_type_is_rejected():
    # annotated type_error, but Python raises a NameError
    assert _problems(**_NAME_BUG, error_type="type_error",
                     exception_type="TypeError", exception_line=3)


def test_wrong_exception_line_is_rejected():
    assert _problems(**_NAME_BUG, error_type="name_error",
                     exception_type="NameError", exception_line=2)


def test_line_not_changed_by_fix_is_rejected():
    bug = {**_NAME_BUG, "buggy_lines": [2]}
    assert _problems(**bug, error_type="name_error",
                     exception_type="NameError", exception_line=3)


def test_logic_bug_that_only_crashes_is_rejected():
    assert _problems(
        buggy_code="def f(x):\n    return x[0]\n",
        fixed_code="def f(x):\n    return x[0] if x else 0\n",
        tests=[{"call": "f([5])", "expected": "5"}, {"call": "f([])", "expected": "0"}],
        error_category="logic", error_type="boundary_condition", buggy_lines=[2],
    )


def test_error_type_outside_its_category_is_rejected():
    with pytest.raises(ValidationError):
        BuggyExercise(**{**_BASE, **_NAME_BUG, "error_category": "logic", "error_type": "name_error"})


def test_runtime_case_needs_exception_annotation():
    with pytest.raises(ValidationError):
        BuggyExercise(**{**_BASE, **_NAME_BUG, "error_type": "name_error"})
