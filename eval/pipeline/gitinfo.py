"""Commit that a report is attached to (traceability, checked in CI)."""
from __future__ import annotations

import os
import subprocess

from .config import ROOT


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          check=True, timeout=20).stdout.strip()


def current_commit() -> tuple[str, bool]:
    """Return (full sha, dirty). `EVAL_COMMIT` overrides the sha (CI, tests).

    The tree is 'dirty' when tracked or untracked files differ from HEAD, except
    the generated reports themselves (writing a report must not dirty the tree).
    """
    override = os.environ.get("EVAL_COMMIT", "").strip()
    try:
        sha = override or _git("rev-parse", "HEAD")
        status = _git("status", "--porcelain", "--", ".", ":(exclude)eval/reports")
        return sha, bool(status)
    except (OSError, subprocess.SubprocessError):
        return override or "unknown", True
