"""A1.4 Read pytest's JUnit XML report."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional

from contracts import TestFailure

from .workspace import STUDENT_FILE

_LINE_RE = re.compile(re.escape(STUDENT_FILE) + r'(?::|", line )(\d+)')
_EXC_RE = re.compile(r"\b(\w+(?:Error|Exception|Exit|Interrupt))\b")


def _student_line(text: str) -> Optional[int]:
    """Last line of the student's file mentioned in the traceback."""
    matches = _LINE_RE.findall(text)
    return int(matches[-1]) if matches else None


def _exception_type(message: str, text: str) -> Optional[str]:
    for line in reversed(text.splitlines()):
        if line.startswith("E "):
            found = _EXC_RE.search(line)
            if found:
                return found.group(1)
    found = _EXC_RE.search(message) or _EXC_RE.search(text)
    if found:
        return found.group(1)
    if message.startswith("assert"):
        return "AssertionError"
    return None


def parse_junit(xml_path: Path) -> tuple[int, int, int, list[TestFailure]]:
    """Return (passed, failed, errors, failures). Missing file gives zeros."""
    if not xml_path.exists():
        return 0, 0, 0, []
    try:
        root = ET.parse(xml_path).getroot()
    except ET.ParseError:
        return 0, 0, 0, []

    passed = failed = errors = 0
    failures: list[TestFailure] = []
    for case in root.iter("testcase"):
        problem = case.find("failure")
        kind = "failure"
        if problem is None:
            problem = case.find("error")
            kind = "error"
        if problem is None:
            if case.find("skipped") is None:
                passed += 1
            continue

        if kind == "failure":
            failed += 1
        else:
            errors += 1
        message = problem.get("message", "") or ""
        text = problem.text or ""
        failures.append(
            TestFailure(
                test_name=case.get("name", "<unknown>"),
                message=message[:500],
                exception_type=_exception_type(message, text),
                line=_student_line(text),
            )
        )
    return passed, failed, errors, failures
