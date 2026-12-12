from pathlib import Path

from contracts import TestReport
from engine.sandbox import run_tests
from engine.sandbox.parser import parse_junit
from engine.sandbox.workspace import STUDENT_FILE, TEST_FILE, cleanup, create_workspace

GOOD_CODE = "def add(a, b):\n    return a + b\n"
TESTS_ADD = "def test_add():\n    assert add(2, 3) == 5\n"

MOVING_AVG = (
    "def moving_average(x, w):\n"
    "    n = len(x) - w\n"  # off-by-one: should be len(x) - w + 1
    "    return [sum(x[i:i + w]) / w for i in range(n)]\n"
)
TESTS_AVG = "def test_avg():\n    assert moving_average([1, 2, 3, 4], 2) == [1.5, 2.5, 3.5]\n"


# ---------- workspace (A1.1) ----------

def test_workspace_writes_files_and_adds_import():
    workdir = create_workspace(GOOD_CODE, TESTS_ADD)
    try:
        assert (workdir / STUDENT_FILE).read_text(encoding="utf-8") == GOOD_CODE
        assert "from student_code import" in (workdir / TEST_FILE).read_text(encoding="utf-8")
    finally:
        cleanup(workdir)
    assert not workdir.exists()


def test_workspace_keeps_existing_import():
    tests = "from student_code import add\n" + TESTS_ADD
    workdir = create_workspace(GOOD_CODE, tests)
    try:
        assert (workdir / TEST_FILE).read_text(encoding="utf-8") == tests
    finally:
        cleanup(workdir)


# ---------- parser (A1.4) ----------

def test_parser_missing_file_gives_zeros(tmp_path: Path):
    assert parse_junit(tmp_path / "absent.xml") == (0, 0, 0, [])


# ---------- run_tests end to end ----------

def test_passing_code():
    report = run_tests(GOOD_CODE, TESTS_ADD)
    assert isinstance(report, TestReport)
    assert report.passed == 1 and report.failed == 0
    assert report.all_passed


def test_logic_error_is_a_failure_with_assertion():
    report = run_tests(MOVING_AVG, TESTS_AVG)
    assert report.failed == 1 and not report.all_passed
    assert report.failures[0].test_name == "test_avg"
    assert report.failures[0].exception_type == "AssertionError"


def test_runtime_error_gives_type_and_line():
    code = "def first(xs):\n    return xs[10]\n"
    tests = "def test_first():\n    assert first([1, 2]) == 1\n"
    report = run_tests(code, tests)
    assert report.failed == 1
    assert report.failures[0].exception_type == "IndexError"
    assert report.failures[0].line == 2


def test_syntax_error_is_reported_not_raised():
    code = "def add(a, b)\n    return a + b\n"  # missing colon
    report = run_tests(code, TESTS_ADD)
    assert not report.all_passed
    assert report.errors >= 1
    assert report.failures[0].exception_type == "SyntaxError"
    assert report.failures[0].line == 1


def test_infinite_loop_times_out():
    code = "def add(a, b):\n    while True:\n        pass\n"
    report = run_tests(code, TESTS_ADD, timeout_s=3)
    assert report.timed_out and not report.all_passed
    assert report.failures[-1].exception_type == "TimeoutError"
    assert report.duration_s < 10


def test_secrets_are_not_visible(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "secret")
    code = "import os\nKEY = os.environ.get('MISTRAL_API_KEY')\n"
    tests = "def test_no_key():\n    assert KEY is None\n"
    assert run_tests(code, tests).all_passed


def test_report_is_valid_json():
    report = run_tests(MOVING_AVG, TESTS_AVG)
    assert TestReport.model_validate_json(report.model_dump_json()) == report
