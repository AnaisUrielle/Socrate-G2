# Annotated buggy-exercise dataset (C1)

**Owner:** Fati (team C, M1)
**File:** `data/cases.json`, a JSON list of exercises
**Version:** 30 annotated Python exercises (target v0.1: 15, v0.2: 30, v0.3: 60)

## What this dataset is for

- **Simulated students**: each exercise provides the buggy starting code for a dialogue.
- **Team A**: validates `classify_error`. The predicted error type and line must match the annotation.
- **LLM judge**: checks that the tutor leads the student to the fix without giving it away.

## Fields

| Field | Description |
|---|---|
| `id` | Unique identifier `C1-001`, `C1-002`, … |
| `title`, `statement` | Title and statement given to the student |
| `difficulty` | 1 = beginner, 2 = intermediate, 3 = advanced |
| `concepts` | Concepts practised (`for loop`, `recursion`, …) |
| `entry_point` | Name of the tested function |
| `buggy_code` | Student code containing the bug |
| `error_category` | `syntax`, `runtime` or `logic` |
| `error_type` | Precise type (see the taxonomy below) |
| `buggy_lines` | Line(s) to **fix** (first line = 1). The first one is the primary line |
| `exception_type` | Exception raised by `buggy_code` (`syntax` / `runtime` only), e.g. `IndexError` |
| `exception_line` | Line where Python raises it (`syntax` / `runtime` only) |
| `error_description` | Explanation of the bug |
| `fixed_code` | Reference fix |
| `fix_explanation` | What was changed |
| `tests` | List of `{call, expected}` Python expressions, run in order |
| `socratic_question` | A question a good tutor could ask without giving the solution |
| `source`, `annotator` | Origin of the exercise and name of the annotator |

The full pydantic schema is in `data/schema.py`.

## Link with the shared contract

Other modules should not read `cases.json` directly. They use the shared
`contracts.models.Exercise` through `to_contract()`:

```python
from data.validate import load, DEFAULT_PATH

exercises = [case.to_contract() for case in load(DEFAULT_PATH)]
```

| Contract field | Dataset field |
|---|---|
| `id` | `id` |
| `code` | `buggy_code` |
| `tests` | `tests`, turned into a `test_<entry_point>()` function with one `assert` per test |
| `solution` | `fixed_code` (never sent to the model: only used to measure leakage) |
| `error_type` | `error_category` (`syntax`, `runtime`, `logic`) |
| `line` | first line of `buggy_lines` |

## Line convention

> **Status: proposed by team C, to be confirmed by team A** (owner of
> `classify_error`) before merging. Confirmed on: *(date, person)*.

The dataset stores **two different lines**, because they are not always the same:

| Field | Meaning | Who uses it |
|---|---|---|
| `buggy_lines[0]` → `Exercise.line` | the **line to fix**: where the student must change the code | `classify_error` accuracy, the tutor, the judge |
| `exception_line` | the line where Python **raises** the error (`syntax` / `runtime` only) | debugging; comparison with a traceback |

Rules:

1. `buggy_lines` lists the lines the reference fix changes. If there are
   several, the first one is the **primary** line, exported as `Exercise.line`.
2. If the fix only **inserts** a line (e.g. a missing `n -= 1`), the line to
   fix is the line right before or right after the insertion.
3. For `syntax` errors, the line to fix is usually the line Python reports.
4. For `runtime` errors, the two lines can differ. Example, C1-028: the
   `range` on line 2 is too long (line to fix), Python raises the `IndexError`
   on line 3.
5. `logic` errors have no `exception_line`. Infinite loops (C1-009) are
   annotated `logic`, although `run_tests` may report a timeout.

Cases where the two lines differ: C1-007, C1-026, C1-027, C1-028, C1-029.

**Consequence for team A:** `classify_error` must return the **line to fix**,
so that it can be compared with `Exercise.line`. If team A prefers the line
where Python raises the error, the evaluation must compare it with
`exception_line` instead; both are in the dataset.

### Measured with team A's `classify_error` (2026-12-29)

`classify_error` from branch `feat/a2-classify-error` (commit `004c455`), run
on the 30 cases with `engine.classify.evaluate`:

| Measure | Result |
|---|---|
| Category found | 30 / 30 (100 %) |
| Line found, compared with `buggy_lines` (line to fix) | 23 / 30 (77 %) |

The 7 misses:

| Case | Line to fix | Line returned | `exception_line` |
|---|---|---|---|
| C1-007 | 3 | 5 | 5 |
| C1-026 | 2 | 3 | 3 |
| C1-027 | 5, 2 | 6 | 6 |
| C1-028 | 2 | 3 | 3 |
| C1-029 | 2 | 4 | 4 |
| C1-009 (infinite loop) | 4 | 3 | - |
| C1-030 (aliasing) | 2 | 1 | - |

For **runtime** errors, `classify_error` currently returns the line where
Python raises the error (the traceback line), so the 5 runtime misses all
equal `exception_line`. This is exactly the difference the convention above
addresses. Team A can either:

- keep returning the traceback line and compare it with `exception_line` for
  `syntax` / `runtime` cases (5 more cases found, 28 / 30); or
- go back from the traceback line to the line to fix, and keep comparing with
  `buggy_lines`.

Note: `engine.classify.evaluate.load()` reads a JSON Lines file
(`data/exercises.jsonl`). The dataset is now `data/cases.json`, a JSON list:
use `json.load()` or `data.validate.load()` instead.

## Error taxonomy

| Category | Types |
|---|---|
| `syntax` | `syntax_error`, `indentation_error` |
| `runtime` | `name_error`, `type_error`, `index_error`, `recursion_error` |
| `logic` | `off_by_one`, `wrong_initialization`, `accumulator_reset`, `early_return`, `wrong_operator`, `wrong_condition`, `boundary_condition`, `wrong_return_value`, `infinite_loop`, `mutable_default_argument`, `aliasing`, `ignored_return_value` |

A `logic` bug can also raise an exception in some edge cases. For example, C1-001 (`accumulator_reset`) crashes on an empty list. The validator therefore accepts exceptions and infinite loops for the `logic` category.

## Coverage

| Category | Error type | Cases |
|---|---|---|
| `syntax` | `indentation_error` | 2 |
| `syntax` | `syntax_error` | 4 |
| `runtime` | `index_error` | 3 |
| `runtime` | `name_error` | 2 |
| `runtime` | `recursion_error` | 2 |
| `runtime` | `type_error` | 2 |
| `logic` | `accumulator_reset` | 1 |
| `logic` | `aliasing` | 2 |
| `logic` | `boundary_condition` | 1 |
| `logic` | `early_return` | 2 |
| `logic` | `ignored_return_value` | 1 |
| `logic` | `infinite_loop` | 1 |
| `logic` | `mutable_default_argument` | 1 |
| `logic` | `off_by_one` | 1 |
| `logic` | `wrong_condition` | 1 |
| `logic` | `wrong_initialization` | 1 |
| `logic` | `wrong_operator` | 2 |
| `logic` | `wrong_return_value` | 1 |

**Total: 30** (6 syntax, 9 runtime, 15 logic). Difficulty: 18 at level 1, 9 at level 2, 3 at level 3.

## Validation

From the repository root:

```bash
python -m data.validate --stats   # detailed report + coverage per error type
pytest tests/data                 # same checks + contract view, CI version
```

The validator checks that:

1. every case matches the schema: the `error_type` belongs to its category,
   and for `syntax` / `runtime` the `exception_type` matches the `error_type`
   (e.g. `index_error` → `IndexError`);
2. the fix passes all tests;
3. the buggy code fails at least one test;
4. the observed failure matches the annotated category (infinite loops are stopped after 3 s);
5. the observed failure matches the annotated **type**:
   - `syntax` / `runtime`: Python raises exactly `exception_type`, on exactly `exception_line`;
   - `infinite_loop`: the code times out;
   - other `logic` types: at least one test returns a wrong value (a crash alone is not enough);
6. every line in `buggy_lines` is really changed by the fix (or is right next to a line the fix inserts).

`tests/data` also contains tests with deliberately wrong annotations, to check
that the validator rejects them.

## Adding an exercise

1. Add an object to `cases.json` with the next id (`C1-031`, …).
2. Include at least one test that makes the buggy code fail. For `syntax` /
   `runtime` errors, fill in `exception_type` and `exception_line`.
3. Run `python -m data.validate`: every line must be `OK`.

Next step (v0.3): import part of the [Socratic Debugging Benchmark](https://github.com/taisazero/socratic-debugging-benchmark) in this same format, with `source = "socratic-debugging-benchmark"`.
