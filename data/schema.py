"""Schema of the SOCRATE buggy-exercise dataset (team C, task C1).

`data/cases.json` is a JSON list of objects that must match the `BuggyExercise`
model below. `to_contract()` converts a case to the shared `contracts.Exercise`
used by teams A, B and C (simulators, judge, eval.run, classify_error).
"""
from __future__ import annotations

from enum import Enum
from typing import List, Literal

from contracts.models import ErrorType as ContractErrorType
from contracts.models import Exercise
from pydantic import BaseModel, Field, field_validator, model_validator


class ErrorCategory(str, Enum):
    """Broad family of the error."""

    SYNTAX = "syntax"    # the code does not compile (SyntaxError, IndentationError)
    RUNTIME = "runtime"  # the code crashes at runtime (exception)
    LOGIC = "logic"      # the code runs but gives a wrong result


class ErrorType(str, Enum):
    """Precise error type (team C taxonomy)."""

    SYNTAX_ERROR = "syntax_error"                    # missing ':', '=' instead of '==', ...
    INDENTATION_ERROR = "indentation_error"          # badly indented block
    NAME_ERROR = "name_error"                        # undefined variable / typo
    TYPE_ERROR = "type_error"                        # operation between incompatible types
    INDEX_ERROR = "index_error"                      # access outside a sequence's bounds
    RECURSION_ERROR = "recursion_error"              # missing base case
    INFINITE_LOOP = "infinite_loop"                  # loop condition never becomes false
    OFF_BY_ONE = "off_by_one"                        # range() bounds shifted by 1
    WRONG_INITIALIZATION = "wrong_initialization"    # wrong initial value
    ACCUMULATOR_RESET = "accumulator_reset"          # accumulator reset inside the loop
    EARLY_RETURN = "early_return"                    # return too early (inside the loop)
    WRONG_OPERATOR = "wrong_operator"                # and/or, +/-, // instead of /, ...
    WRONG_CONDITION = "wrong_condition"              # condition testing the wrong thing
    BOUNDARY_CONDITION = "boundary_condition"        # > instead of >= (edge case)
    WRONG_RETURN_VALUE = "wrong_return_value"        # returns the wrong variable
    MUTABLE_DEFAULT_ARGUMENT = "mutable_default_argument"  # def f(x=[])
    ALIASING = "aliasing"                            # modifying a shared list
    IGNORED_RETURN_VALUE = "ignored_return_value"    # method result not stored


class TestCase(BaseModel):
    """A unit test: a Python expression to evaluate and the expected result.

    `call` is evaluated in the same namespace as the code, in list order
    (tests of one exercise share state, which makes it possible to detect
    e.g. a mutable default argument).
    """

    call: str = Field(..., description="Python expression, e.g. \"list_sum([1, 2, 3])\"")
    expected: str = Field(..., description="Expected Python literal, e.g. \"6\"")


class BuggyExercise(BaseModel):
    id: str = Field(..., pattern=r"^C1-\d{3}$", description="Unique identifier, e.g. C1-001")
    title: str
    statement: str = Field(..., description="Statement given to the student")
    language: Literal["python"] = "python"
    difficulty: int = Field(..., ge=1, le=3, description="1 = beginner, 3 = advanced")
    concepts: List[str] = Field(..., min_length=1)
    entry_point: str = Field(..., description="Name of the tested function")

    buggy_code: str = Field(..., description="Student code containing the bug")
    error_category: ErrorCategory
    error_type: ErrorType
    buggy_lines: List[int] = Field(..., min_length=1, description="Lines involved (1 = first line)")
    error_description: str = Field(..., description="Explanation of the bug for annotators / the judge")

    fixed_code: str = Field(..., description="Reference fix")
    fix_explanation: str
    tests: List[TestCase] = Field(..., min_length=2)

    socratic_question: str = Field(..., description="Question a good tutor could ask without giving the solution")
    source: str = "original"
    annotator: str

    @field_validator("buggy_code", "fixed_code")
    @classmethod
    def _not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("code cannot be empty")
        return v

    @model_validator(mode="after")
    def _check_consistency(self) -> "BuggyExercise":
        n = len(self.buggy_code.splitlines())
        for line in self.buggy_lines:
            if not 1 <= line <= n:
                raise ValueError(f"buggy_lines contains {line} but the code only has {n} lines")
        if self.buggy_code.strip() == self.fixed_code.strip():
            raise ValueError("buggy_code and fixed_code are identical")
        if f"def {self.entry_point}" not in self.fixed_code:
            raise ValueError(f"entry_point '{self.entry_point}' not found in fixed_code")
        return self

    def contract_tests(self) -> str:
        """Tests as Python source: one test_<entry_point>() with the asserts in order."""
        lines = [f"def test_{self.entry_point}():"]
        lines += [f"    assert ({t.call}) == ({t.expected})" for t in self.tests]
        return "\n".join(lines) + "\n"

    def to_contract(self) -> Exercise:
        """Shared contract view of this case (contracts.models.Exercise).

        `line` is the first annotated line: the line to fix, which can differ
        from the line where Python raises the exception (e.g. C1-028).
        """
        return Exercise(
            id=self.id,
            code=self.buggy_code,
            tests=self.contract_tests(),
            solution=self.fixed_code,
            error_type=ContractErrorType(self.error_category.value),
            line=self.buggy_lines[0],
        )
