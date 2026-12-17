"""Unit tests for A2 - classify_error (engine/classify)."""
from pathlib import Path

import pytest

from contracts import ErrorReport, ErrorType, TestFailure, TestReport
from engine.classify import classify_error, diagnose

TESTS_SUM = """
def test_three_items():
    assert list_sum([3, 4, 5]) == 12

def test_empty():
    assert list_sum([]) == 0
"""

GOOD_SUM = """
def list_sum(numbers):
    total = 0
    for x in numbers:
        total += x
    return total
"""


def patterns(code, tests, **kw):
    return [s.pattern for s in diagnose(code, tests, **kw).suspects]


def test_correct_code_is_none():
    report = classify_error(GOOD_SUM, TESTS_SUM)
    assert isinstance(report, ErrorReport)
    assert report.error_type == ErrorType.NONE


# ---------- syntax ----------

def test_missing_colon():
    report = classify_error("def list_sum(numbers)\n    return 0\n", TESTS_SUM)
    assert report.error_type == ErrorType.SYNTAX
    assert report.line == 1
    assert report.exception_type == "SyntaxError"


def test_bad_indentation():
    report = classify_error("def list_sum(numbers):\nreturn 0\n", TESTS_SUM)
    assert report.error_type == ErrorType.SYNTAX
    assert report.exception_type == "IndentationError"
    assert report.line == 2


def test_unclosed_bracket_points_to_real_line():
    report = classify_error("def list_sum(numbers):\n    return sum(numbers\n", TESTS_SUM)
    assert report.error_type == ErrorType.SYNTAX
    assert report.line == 2


# ---------- runtime ----------

def test_index_error():
    code = "def first(items):\n    return items[10]\n"
    tests = "def test_first():\n    assert first([1, 2]) == 1\n"
    d = diagnose(code, tests)
    assert d.report.error_type == ErrorType.RUNTIME
    assert d.report.exception_type == "IndexError"
    assert d.report.line == 2
    assert d.function == "first"
    assert d.failing_tests == ["test_first"]


def test_error_at_import_time():
    report = classify_error("x = 1 / 0\n", TESTS_SUM)
    assert report.error_type == ErrorType.RUNTIME
    assert report.exception_type == "ZeroDivisionError"
    assert report.line == 1


def test_misnamed_function():
    code = "def lst_sum(numbers):\n    return sum(numbers)\n"
    d = diagnose(code, TESTS_SUM)
    assert d.report.error_type == ErrorType.RUNTIME
    assert d.report.exception_type == "NameError"
    assert d.report.line == 1
    assert "wrong_function_name" in [s.pattern for s in d.suspects]


def test_recursion_without_base_case():
    code = "def power(x, n):\n    return x * power(x, n - 1)\n"
    tests = "def test_power():\n    assert power(2, 3) == 8\n"
    d = diagnose(code, tests)
    assert d.report.error_type == ErrorType.RUNTIME
    assert d.report.exception_type == "RecursionError"


# ---------- logic ----------

def test_range_starts_at_1():
    code = """
def list_sum(numbers):
    total = 0
    for i in range(1, len(numbers)):
        total += numbers[i]
    return total
"""
    d = diagnose(code, TESTS_SUM)
    assert d.report.error_type == ErrorType.LOGIC
    assert d.report.line == 4
    assert d.failing_tests == ["test_three_items"]
    assert d.confidence == "medium"
    assert "range_starts_at_1" in [s.pattern for s in d.suspects]


def test_accumulator_reset_wins_over_crash_on_empty_list():
    code = """
def list_sum(numbers):
    for x in numbers:
        total = 0
        total += x
    return total
"""
    d = diagnose(code, TESTS_SUM)
    assert d.report.error_type == ErrorType.LOGIC  # the crash on [] is a consequence
    assert d.report.line == 4


def test_return_in_loop():
    code = """
def list_sum(numbers):
    total = 0
    for x in numbers:
        total += x
        return total
    return 0
"""
    assert classify_error(code, TESTS_SUM).line == 6


def test_print_instead_of_return():
    code = "def list_sum(numbers):\n    print(sum(numbers))\n"
    assert "print_instead_of_return" in patterns(code, TESTS_SUM)


def test_or_instead_of_and():
    code = "def in_range(x, low, high):\n    return x >= low or x <= high\n"
    tests = "def test_out():\n    assert in_range(15, 1, 10) is False\n"
    d = diagnose(code, tests)
    assert d.report.error_type == ErrorType.LOGIC
    assert "or_instead_of_and" in [s.pattern for s in d.suspects]


def test_boundary_uses_failing_test_values():
    code = "def grade(g):\n    if g > 10:\n        return 'Pass'\n    return 'Fail'\n"
    tests = "def test_ten():\n    assert grade(10) == 'Pass'\n"
    d = diagnose(code, tests)
    assert d.report.line == 2
    assert "boundary_condition" in [s.pattern for s in d.suspects]


def test_ignored_return_value():
    code = "def shout(word):\n    word.upper()\n    return word + '!'\n"
    tests = "def test_shout():\n    assert shout('hi') == 'HI!'\n"
    assert classify_error(code, tests).line == 2


def test_unknown_logic_error_points_inside_tested_function():
    code = "\ndef list_sum(numbers):\n    return len(numbers)\n"
    d = diagnose(code, TESTS_SUM)
    assert d.report.error_type == ErrorType.LOGIC
    assert d.function == "list_sum"
    assert d.report.line == 3
    assert d.confidence == "low"


# ---------- timeout ----------

def test_infinite_loop():
    code = "def count(n):\n    i = 0\n    while i < n:\n        print(i)\n    return i\n"
    tests = "def test_count():\n    assert count(3) == 3\n"
    d = diagnose(code, tests, timeout_s=2)
    assert d.report.error_type == ErrorType.TIMEOUT
    assert d.report.line == 3
    assert "loop_var_not_updated" in [s.pattern for s in d.suspects]


# ---------- contract and A1 integration ----------

def test_reuses_an_a1_report_without_running():
    report = TestReport(passed=0, failed=1, failures=[
        TestFailure(test_name="test_x", exception_type="KeyError", line=1, message="KeyError: 'a'")])
    result = classify_error("d = {}\nprint(d)\n", "", report=report)
    assert result.error_type == ErrorType.RUNTIME
    assert result.exception_type == "KeyError"


def test_report_is_valid_contract_json():
    report = classify_error("def list_sum(numbers):\n    return len(numbers)\n", TESTS_SUM)
    assert ErrorReport.model_validate_json(report.model_dump_json()) == report


# ---------- validation on the C1 dataset (skipped until it is merged) ----------

DATASET = Path(__file__).resolve().parents[2] / "data" / "exercises.jsonl"


@pytest.mark.skipif(not DATASET.exists(), reason="C1 dataset not merged yet")
def test_c1_dataset_accuracy():
    from engine.classify.evaluate import evaluate, load
    result = evaluate(load(DATASET))
    assert result["type_accuracy"] >= 0.9
    assert result["line_accuracy"] >= 0.7
