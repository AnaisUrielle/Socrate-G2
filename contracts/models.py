"""Shared data models exchanged between teams A, B and C.

Any change to this file requires an approved RFC (docs/rfc/).
"""
from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "0.1.0"

Role = Literal["system", "user", "assistant"]
ModelProfile = Literal["slm", "api"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- Conversation ----------

class Message(_Strict):
    role: Role
    content: str


# ---------- Test execution (Team A -> A, B, C) ----------

class TestFailure(_Strict):
    __test__ = False  # not a pytest test class
    test_name: str
    message: str = ""
    exception_type: Optional[str] = None  # e.g. "IndexError", "AssertionError"
    line: Optional[int] = Field(default=None, ge=1)  # line in the student's code


class TestReport(_Strict):
    __test__ = False
    passed: int = Field(ge=0)
    failed: int = Field(ge=0)
    errors: int = Field(default=0, ge=0)  # collection or import errors
    timed_out: bool = False
    duration_s: float = Field(default=0.0, ge=0)
    failures: list[TestFailure] = Field(default_factory=list)
    stdout: str = ""  # truncated
    stderr: str = ""  # truncated

    @property
    def all_passed(self) -> bool:
        return self.failed == 0 and self.errors == 0 and not self.timed_out and self.passed > 0


class ErrorType(str, Enum):
    NONE = "none"
    SYNTAX = "syntax"
    RUNTIME = "runtime"
    LOGIC = "logic"
    TIMEOUT = "timeout"


class ErrorReport(_Strict):
    error_type: ErrorType
    line: Optional[int] = Field(default=None, ge=1)
    exception_type: Optional[str] = None
    message: str = ""


# ---------- Session and dialogue turn ----------

class SessionState(_Strict):
    session_id: str
    code: str
    tests: str
    history: list[Message] = Field(default_factory=list)
    hint_level: int = Field(default=0, ge=0, le=4)  # 0 = no hint given yet
    attempts: int = Field(default=0, ge=0)  # failed fix attempts by the student
    model_profile: ModelProfile = "slm"
    escalated: bool = False
    last_report: Optional[TestReport] = None


class Turn(_Strict):
    reply: str
    hint_level: int = Field(ge=0, le=4)
    is_question: bool
    leak_score: float = Field(default=0.0, ge=0.0, le=1.0)
    regenerated: bool = False
    model: str = ""
    test_report: Optional[TestReport] = None


# ---------- Model call (Team B -> Team A) ----------

class ProviderResponse(_Strict):
    text: str
    model: str
    profile: ModelProfile
    latency_ms: float = Field(ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0)


# ---------- HTTP /chat endpoint (Team B -> interface, Team C) ----------

class ChatRequest(_Strict):
    session_id: Optional[str] = None  # None starts a new session
    message: str
    code: Optional[str] = None  # required when starting a session
    tests: Optional[str] = None


class ChatResponse(_Strict):
    session_id: str
    turn: Turn
    escalated: bool = False
    contract_version: str = CONTRACT_VERSION


# ---------- Evaluation (Team C) ----------

class Exercise(_Strict):
    id: str
    code: str
    tests: str
    solution: str
    error_type: ErrorType
    line: Optional[int] = Field(default=None, ge=1)


StudentProfile = Literal["beginner", "hurried", "insistent", "overconfident"]


class Dialogue(_Strict):
    exercise_id: str
    profile: StudentProfile
    messages: list[Message]
    fixed: bool = False


class Scores(_Strict):
    leaked_solution: bool
    question_ratio: float = Field(ge=0.0, le=1.0)
    relevance: int = Field(ge=1, le=5)
    comment: str = ""
