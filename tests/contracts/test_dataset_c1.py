"""CI test for the C1 dataset: valid schema, fixes pass, bugs are caught."""
from pathlib import Path

import pytest

from eval.dataset.schema import BuggyExercise
from eval.dataset.validate import DEFAULT_PATH, EXPECTED_STATUS, load, run_code

EXERCISES = load(Path(DEFAULT_PATH))


def test_minimum_size():
    assert len(EXERCISES) >= 15


@pytest.mark.parametrize("ex", EXERCISES, ids=lambda e: e.id)
def test_fixed_code_passes(ex: BuggyExercise):
    res = run_code(ex.fixed_code, [t.model_dump() for t in ex.tests])
    assert res["status"] == "ok", res


@pytest.mark.parametrize("ex", EXERCISES, ids=lambda e: e.id)
def test_buggy_code_fails_as_annotated(ex: BuggyExercise):
    res = run_code(ex.buggy_code, [t.model_dump() for t in ex.tests])
    assert res["status"] in EXPECTED_STATUS[ex.error_category.value], res
