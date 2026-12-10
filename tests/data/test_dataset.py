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
