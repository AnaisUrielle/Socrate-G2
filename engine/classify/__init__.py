"""A2 Error classification: classify_error(code, tests) -> ErrorReport.

Tells *what kind* of mistake the student made and *where*, so that A3
can choose the right Socratic question.

- syntax  : the code does not parse (ast.parse raises SyntaxError)
- runtime : an exception other than AssertionError is raised
- logic   : tests fail with AssertionError only
- timeout : the code does not finish (infinite loop)
- none    : all tests pass

The objective signal comes from A1 (run_tests). The AST is used to
locate the error when execution gives no line (logic errors, timeouts,
misnamed functions). `diagnose` also returns the AST "suspects" for A3.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from typing import Optional

from contracts import ErrorReport, ErrorType, TestFailure, TestReport
from engine.sandbox import DEFAULT_TIMEOUT_S, run_tests

from .detectors import (
    Suspect,
    dedupe,
    fallback_line,
    functions,
    logic_suspects,
    loop_suspects,
    recursion_suspects,
    wrong_name_suspect,
)

__all__ = ["classify_error", "diagnose", "Diagnosis", "Suspect"]

_NOT_RUNTIME = {None, "AssertionError", "TimeoutError"}


@dataclass
class Diagnosis:
    """ErrorReport (shared contract) plus extra details used inside team A."""
    report: ErrorReport
    function: Optional[str] = None   # function containing the faulty line
    line_text: Optional[str] = None
    failing_tests: list[str] = field(default_factory=list)
    suspects: list[Suspect] = field(default_factory=list)
    # "high": line from the parser/traceback, "medium": from an AST suspect,
    # "low": only the tested function is known
    confidence: str = "high"


def classify_error(code: str, tests: str, report: Optional[TestReport] = None,
                   timeout_s: float = DEFAULT_TIMEOUT_S) -> ErrorReport:
    """Classify the student's error. Pass `report` to reuse an A1 result."""
    return diagnose(code, tests, report, timeout_s).report


def diagnose(code: str, tests: str, report: Optional[TestReport] = None,
             timeout_s: float = DEFAULT_TIMEOUT_S) -> Diagnosis:
    # 1. Syntax: parse ourselves, it is cheaper and more precise than running.
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return _syntax(code, exc)

    if report is None:
        report = run_tests(code, tests, timeout_s)

    if report.timed_out:
        return _timeout(code, tree)

    failures = [f for f in report.failures if f.test_name != "<timeout>"]
    crashes = [f for f in failures if f.exception_type not in _NOT_RUNTIME]
    asserts = [f for f in failures if f.exception_type == "AssertionError"]
    unknown = [f for f in failures if f.exception_type is None]

    # A memory blow-up inside a loop that never ends is an infinite loop.
    if any(f.exception_type == "MemoryError" for f in crashes) and loop_suspects(tree):
        return _timeout(code, tree)
    # Some tests give a wrong value: the code runs, the logic is wrong
    # (a crash on another input, e.g. an empty list, is a consequence).
    if asserts:
        return _logic(code, tree, tests, [f.test_name for f in asserts])
    if crashes:
        return _runtime(code, tree, tests, crashes[0], failures)
    if unknown:  # pytest crashed without a known exception type
        return _runtime(code, tree, tests, unknown[0], failures)
    return Diagnosis(ErrorReport(error_type=ErrorType.NONE))


# ---------- one function per error type ----------

def _syntax(code: str, exc: SyntaxError) -> Diagnosis:
    line = exc.lineno
    lines = code.splitlines()
    # Python sometimes points past the real mistake (e.g. unclosed bracket
    # at the end of the file): go back to the last non-empty line.
    if line is not None and (line > len(lines) or not lines[line - 1].strip()):
        line = next((i for i in range(min(line, len(lines)), 0, -1) if lines[i - 1].strip()), None)
    tree = _safe_parse_prefix(code)
    return Diagnosis(
        ErrorReport(error_type=ErrorType.SYNTAX, line=_valid(line),
                    exception_type=type(exc).__name__, message=exc.msg or ""),
        function=_enclosing_function(tree, line) if tree else None,
        line_text=_line_text(code, line),
    )


def _runtime(code, tree, tests, failure: TestFailure, failures) -> Diagnosis:
    line = failure.line
    suspects: list[Suspect] = []
    exc = failure.exception_type

    if exc == "NameError":
        found = wrong_name_suspect(tree, tests, _undefined_name(failure.message))
        if found:
            suspects.append(found)
    if exc == "RecursionError":
        suspects += recursion_suspects(tree)
    if line is None and suspects:
        line = suspects[0].line

    return Diagnosis(
        ErrorReport(error_type=ErrorType.RUNTIME, line=_valid(line),
                    exception_type=exc, message=_first_line(failure.message)),
        function=_enclosing_function(tree, line),
        line_text=_line_text(code, line),
        failing_tests=_real_tests(failures),
        suspects=suspects,
        confidence="high" if failure.line else ("medium" if suspects else "low"),
    )


def _logic(code, tree, tests, failing: list[str]) -> Diagnosis:
    defined = functions(tree)
    tested = [defined[n] for n in _called_by_tests(tests, failing) if n in defined]
    scope = _with_callees(tested, defined) or [tree]
    values, expects_float = _test_values(tests, failing)
    suspects = dedupe(s for node in scope for s in logic_suspects(node, values, expects_float))

    if suspects:
        line, confidence = suspects[0].line, "medium"
    elif tested:
        line, confidence = fallback_line(tested[0]), "low"
    else:
        line, confidence = None, "low"

    return Diagnosis(
        ErrorReport(error_type=ErrorType.LOGIC, line=_valid(line),
                    exception_type="AssertionError",
                    message=f"{len(failing)} test(s) fail without exception: {', '.join(failing)}"),
        function=_enclosing_function(tree, line) or (tested[0].name if tested else None),
        line_text=_line_text(code, line),
        failing_tests=failing,
        suspects=suspects,
        confidence=confidence,
    )


def _timeout(code, tree) -> Diagnosis:
    suspects = loop_suspects(tree) + recursion_suspects(tree)
    line = suspects[0].line if suspects else None
    return Diagnosis(
        ErrorReport(error_type=ErrorType.TIMEOUT, line=_valid(line),
                    exception_type="TimeoutError",
                    message="the code did not finish in time (infinite loop?)"),
        function=_enclosing_function(tree, line),
        line_text=_line_text(code, line),
        suspects=suspects,
        confidence="medium" if suspects else "low",
    )


# ---------- helpers ----------

def _valid(line: Optional[int]) -> Optional[int]:
    return line if line and line >= 1 else None


def _line_text(code: str, line: Optional[int]) -> Optional[str]:
    lines = code.splitlines()
    return lines[line - 1].strip() if line and 1 <= line <= len(lines) else None


def _first_line(message: str) -> str:
    return (message or "").strip().splitlines()[0] if (message or "").strip() else ""


def _enclosing_function(tree, line) -> Optional[str]:
    if tree is None or line is None:
        return None
    inside = [f for f in functions(tree).values() if f.lineno <= line <= (f.end_lineno or f.lineno)]
    return max(inside, key=lambda f: f.lineno).name if inside else None


def _safe_parse_prefix(code: str):
    """Best effort AST of code that does not parse (to name the function)."""
    lines = code.splitlines()
    for cut in range(len(lines), 0, -1):
        try:
            return ast.parse("\n".join(lines[:cut]))
        except SyntaxError:
            continue
    return None


def _undefined_name(message: str) -> Optional[str]:
    found = re.search(r"name '(\w+)' is not defined", message or "")
    return found.group(1) if found else None


def _real_tests(failures: list[TestFailure]) -> list[str]:
    return [f.test_name for f in failures if not f.test_name.startswith("<")]


def _called_by_tests(tests: str, failing: list[str]) -> list[str]:
    try:
        tree = ast.parse(tests)
    except SyntaxError:
        return []
    roots = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in failing] or [tree]
    names: list[str] = []
    for root in roots:
        for n in ast.walk(root):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id not in names:
                names.append(n.func.id)
    return names


def _test_values(tests: str, failing: list[str]) -> tuple[frozenset, bool]:
    """Numbers passed to calls in the failing tests, and whether a float is expected."""
    try:
        tree = ast.parse(tests)
    except SyntaxError:
        return frozenset(), False
    roots = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in failing] or [tree]
    values = set()
    for root in roots:
        for call in ast.walk(root):
            if isinstance(call, ast.Call):
                for arg in call.args:
                    for c in ast.walk(arg):
                        if isinstance(c, ast.Constant) and isinstance(c.value, (int, float)) \
                                and not isinstance(c.value, bool):
                            values.add(c.value)
    expects_float = any(isinstance(c, ast.Constant) and isinstance(c.value, float) for c in ast.walk(tree))
    return frozenset(values), expects_float


def _with_callees(funcs, defined) -> list[ast.AST]:
    """Add the student's functions called by the tested functions."""
    seen = {f.name: f for f in funcs}
    stack = list(funcs)
    while stack:
        for n in ast.walk(stack.pop()):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                g = defined.get(n.func.id)
                if g is not None and g.name not in seen:
                    seen[g.name] = g
                    stack.append(g)
    return list(seen.values())
