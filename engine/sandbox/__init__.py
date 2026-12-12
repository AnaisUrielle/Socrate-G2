"""A1 Sandboxed test execution: run_tests(code, tests) -> TestReport."""
from __future__ import annotations

from contracts import TestFailure, TestReport

from .parser import parse_junit
from .runner import run_pytest
from .workspace import cleanup, create_workspace

DEFAULT_TIMEOUT_S = 5.0

__all__ = ["run_tests", "DEFAULT_TIMEOUT_S"]


def run_tests(code: str, tests: str, timeout_s: float = DEFAULT_TIMEOUT_S) -> TestReport:
    """Run the tests against the student's code in an isolated process.

    Never raises because of the student's code: syntax errors, crashes and
    infinite loops are all reported inside the TestReport.
    """
    workdir = create_workspace(code, tests)
    try:
        result = run_pytest(workdir, timeout_s)
        passed, failed, errors, failures = parse_junit(result.junit_path)

        if result.timed_out:
            failures.append(
                TestFailure(
                    test_name="<timeout>",
                    message=f"Execution exceeded {timeout_s} s (infinite loop?)",
                    exception_type="TimeoutError",
                )
            )
        elif passed + failed + errors == 0 and result.returncode not in (0, 5):
            # pytest crashed before writing any result
            errors = 1
            failures.append(
                TestFailure(
                    test_name="<no result>",
                    message=(result.stderr or result.stdout)[-500:],
                )
            )

        return TestReport(
            passed=passed,
            failed=failed,
            errors=errors,
            timed_out=result.timed_out,
            duration_s=round(result.duration_s, 3),
            failures=failures,
            stdout=result.stdout,
            stderr=result.stderr,
        )
    finally:
        cleanup(workdir)
