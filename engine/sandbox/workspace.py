"""A1.1 Temporary workspace holding the student's code and the tests."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

STUDENT_FILE = "student_code.py"
TEST_FILE = "test_student.py"
_AUTO_IMPORT = "from student_code import *  # added by SOCRATE sandbox\n"


def create_workspace(code: str, tests: str) -> Path:
    """Write the student's code and tests into a fresh temporary folder.

    If the tests do not import the student's module, an import is added
    so that tests can call the student's functions directly.
    """
    workdir = Path(tempfile.mkdtemp(prefix="socrate_"))
    if "student_code" not in tests:
        tests = _AUTO_IMPORT + tests
    (workdir / STUDENT_FILE).write_text(code, encoding="utf-8")
    (workdir / TEST_FILE).write_text(tests, encoding="utf-8")
    return workdir


def cleanup(workdir: Path) -> None:
    """Delete the workspace. Never raises."""
    shutil.rmtree(workdir, ignore_errors=True)
