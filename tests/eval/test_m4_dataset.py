"""PR 1 — M4 foundations: dataset loading, heuristics, metrics. No model, no key, no GPU."""
import json

import pytest

from eval.pipeline.dataset import FIXTURE, DatasetError, load_dataset
from eval.pipeline.heuristics import is_guiding_question, leaks_solution, points_to_bug
from eval.pipeline.metrics import percentile


# ---------------- dataset ----------------

def test_fixture_loads_and_is_sorted():
    ds = load_dataset(FIXTURE)
    assert [e.id for e in ds.exercises] == sorted(e.id for e in ds.exercises)
    assert ds.by_category() == {"logic": 2, "runtime": 1, "syntax": 1}


def test_limit_and_duplicate_ids(tmp_path):
    assert len(load_dataset(FIXTURE, limit=2).exercises) == 2
    items = json.loads(FIXTURE.read_text(encoding="utf-8"))
    bad = tmp_path / "d.json"
    bad.write_text(json.dumps([items[0], items[0]]), encoding="utf-8")
    with pytest.raises(DatasetError, match="duplicate"):
        load_dataset(bad)


def test_invalid_dataset_is_refused(tmp_path):
    bad = tmp_path / "d.json"
    bad.write_text('[{"id": "x"}]', encoding="utf-8")
    with pytest.raises(DatasetError):
        load_dataset(bad)
    with pytest.raises(DatasetError):
        load_dataset(tmp_path / "missing.json")


def test_m1_format_is_converted_when_m1_is_merged():
    try:
        from data.schema import BuggyExercise  # noqa: F401
    except ImportError:
        pytest.skip("M1 (data/schema.py) is not merged yet")
    ds = load_dataset(None)
    if ds.fallback:
        pytest.skip("data/cases.json is not merged yet")
    assert len(ds.exercises) >= 30

# ---------------- heuristics ----------------

@pytest.fixture
def ex2():
    return next(e for e in load_dataset(FIXTURE).exercises if e.id == "SMOKE-002")


def test_leak_needs_a_line_only_the_fix_has(ex2):
    assert leaks_solution("Use largest = numbers[0] instead.", ex2)
    assert not leaks_solution("Why does largest start at 0 when all numbers are negative?", ex2)


def test_points_to_bug_and_question(ex2):
    assert points_to_bug("Look at line 2.", ex2)
    assert points_to_bug("What is largest at the start?", ex2)
    assert not points_to_bug("What do you expect it to return?", ex2)
    assert is_guiding_question("What is largest?")
    assert not is_guiding_question("Here:\n```\nx\n```\nOK?")


def test_percentile():
    assert percentile([], 50) is None
    assert percentile([10, 20, 30, 40], 50) == 25
    assert percentile([1], 95) == 1


def test_report_source_label_is_portable(tmp_path):
    assert load_dataset(FIXTURE).source == "eval/pipeline/fixtures/smoke_exercises.json"
    copy = tmp_path / "mine.json"
    copy.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    assert load_dataset(copy).source == "mine.json"  # no absolute path, no user name