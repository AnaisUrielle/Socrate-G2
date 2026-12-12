"""A1.2 and A1.3 Run pytest in a separate process with limits."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .workspace import TEST_FILE

JUNIT_FILE = "report.xml"
MAX_OUTPUT_CHARS = 4000
MEMORY_LIMIT_BYTES = 512 * 1024 * 1024
# Only these variables reach the student's process: no API keys, no secrets.
_KEPT_ENV = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE", "LANG")


@dataclass
class RunResult:
    returncode: Optional[int]
    stdout: str
    stderr: str
    timed_out: bool
    duration_s: float
    junit_path: Path


def _clean_env() -> dict[str, str]:
    env = {k: os.environ[k] for k in _KEPT_ENV if k in os.environ}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _limit_memory() -> None:  # POSIX only, called in the child process
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))


def _truncate(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[:MAX_OUTPUT_CHARS] + "\n...[truncated]"


def _to_str(data) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data


def run_pytest(workdir: Path, timeout_s: float = 5.0) -> RunResult:
    """Run the tests of `workdir` in an isolated Python process."""
    junit_path = workdir / JUNIT_FILE
    cmd = [
        sys.executable, "-I", "-m", "pytest", TEST_FILE,
        "-q", "-p", "no:cacheprovider",
        "--rootdir", str(workdir),
        f"--junitxml={junit_path}",
    ]
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=workdir,
            env=_clean_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            preexec_fn=_limit_memory if os.name == "posix" else None,
        )
        return RunResult(
            returncode=proc.returncode,
            stdout=_truncate(proc.stdout),
            stderr=_truncate(proc.stderr),
            timed_out=False,
            duration_s=time.perf_counter() - start,
            junit_path=junit_path,
        )
    except subprocess.TimeoutExpired as exc:
        return RunResult(
            returncode=None,
            stdout=_truncate(_to_str(exc.stdout)),
            stderr=_truncate(_to_str(exc.stderr)),
            timed_out=True,
            duration_s=time.perf_counter() - start,
            junit_path=junit_path,
        )
