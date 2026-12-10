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
| `buggy_lines` | Line number(s) of the bug (first line = 1) |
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

`line` is the line to **fix**, which can differ from the line where Python
raises the exception (C1-007, C1-026, C1-028). Infinite loops (C1-009) are
annotated `logic`, although `run_tests` may report a timeout.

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

1. every line matches the schema;
2. the fix passes all tests;
3. the buggy code fails at least one test;
4. the observed failure matches the annotated category (infinite loops are stopped after 3 s).

## Adding an exercise

1. Add an object to `cases.json` with the next id (`C1-031`, …).
2. Include at least one test that makes the buggy code fail.
3. Run `python -m data.validate`: every line must be `OK`.

Next step (v0.3): import part of the [Socratic Debugging Benchmark](https://github.com/taisazero/socratic-debugging-benchmark) in this same format, with `source = "socratic-debugging-benchmark"`.
