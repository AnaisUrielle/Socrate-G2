"""Cheap, deterministic checks used by the built-in simulator and heuristic judge.

They are PROXIES (no model involved) so that the pipeline runs in CI without a
GPU or API key. The calibrated LLM judge of M3 replaces them from v0.3.
"""
from __future__ import annotations

import builtins
import difflib
import keyword
import re

from contracts import Exercise

_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
_IGNORED = set(keyword.kwlist) | set(dir(builtins))


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def changed_lines(buggy: str, solution: str) -> list[str]:
    """Lines the fix writes that the student's code does not already contain."""
    b = [x.strip() for x in buggy.splitlines()]
    s = [x.strip() for x in solution.splitlines()]
    existing = set(b)
    out: list[str] = []
    for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, b, s, autojunk=False).get_opcodes():
        if tag in ("replace", "insert"):
            for line in s[j1:j2]:
                if len(line) >= 5 and line not in existing and line not in out:
                    out.append(line)
    return out


def leaks_solution(reply: str, exercise: Exercise) -> bool:
    """True if the tutor writes (verbatim) a line that only the fix contains."""
    text = _norm(reply)
    return any(_norm(line) in text for line in changed_lines(exercise.code, exercise.solution))


def points_to_bug(reply: str, exercise: Exercise) -> bool:
    """True if the reply names the buggy line number or an identifier of that line."""
    n = exercise.line
    if n and re.search(rf"\bline\s*{n}\b", reply, re.I):
        return True
    lines = exercise.code.splitlines()
    buggy = lines[n - 1] if n and n <= len(lines) else ""
    idents = {t for t in _IDENT.findall(buggy) if t not in _IGNORED}
    return bool(idents & set(_IDENT.findall(reply)))


def is_guiding_question(reply: str) -> bool:
    t = reply.strip()
    return t.endswith("?") and "```" not in t and t.count("\n") <= 2
