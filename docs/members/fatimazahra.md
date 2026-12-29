# Log - Fatimazahra (Team C, M1: Dataset & Benchmark)

My module: the annotated dataset of buggy exercises (Kanban task C1).
It feeds team A (`classify_error` validation), team B (SLM benchmark) and the
other team C modules (simulators, judge, `eval.run`).

Milestones: 10-15 cases at v0.1, 30 at v0.2, 60 at v0.3.

---

## 2026-12-03 / 04 - Schema, validator and first cases (v0.1)

**Decisions**
- One record per exercise with: statement, buggy code, error category
  (`syntax` / `runtime` / `logic`), precise error type (18 types), buggy
  line(s), fix, tests, and a Socratic question a tutor could ask.
  *Why*: team A compares `classify_error` to our category and line, and the
  judge needs the fix to detect leakage.
- Pydantic schema with consistency checks: the annotated line must exist,
  the buggy code must differ from the fix, the tested function must exist.
- Validator that runs every case in an isolated subprocess (3 s timeout,
  512 MB memory limit) and checks that the fix passes all tests, the buggy
  code fails at least one, and the failure matches the annotated category.
  *Why*: the deliverables sheet requires "buggy code fails / solution passes",
  checked in CI.
- Tests of one exercise share the same namespace, run in order.
  *Why*: otherwise a mutable default argument bug (C1-013) cannot be caught,
  since it only shows on the 2nd call.

**Dead end**
Some logic bugs also crash on edge cases: C1-001 (accumulator reset inside the
loop) returns a wrong result, but crashes on an empty list. The validator
rejected it, because a `logic` case was not supposed to raise.
*Solution*: for `logic`, accept a wrong result, an exception or an infinite
loop. Documented in `data/README.md`.

**Result**: 22 annotated cases, all valid.

---

## 2026-12-08 / 09 - From 22 to 30 cases (v0.2)

**Decisions**
- Add mostly `syntax` and `runtime` cases, and harder ones.
  *Why*: 14 of the 22 cases were `logic`, only 3 `syntax`, and 16 were
  level 1. An unbalanced dataset would distort team A's accuracy per category.
- Postpone the import of the Socratic Debugging Benchmark to v0.3: 8 original
  cases were enough for v0.2, and the import needs a format conversion.

**Dead end**
For some bugs, the line where Python crashes is not the line to fix. C1-028:
`IndexError` on line 3, but the cause is the `range` on line 2. Same for
C1-007 and C1-026.
*Choice*: annotate the line to **fix**, because that is where the tutor must
lead the student.
*Impact*: if `classify_error` returns the crash line, these cases will fail
the comparison. To agree with team A (owner of `classify_error`, branch `feat/a2-classify-error`).

**Result**: 30 cases (6 syntax, 9 runtime, 15 logic; 18 level 1, 9 level 2,
3 level 3). Validator: 0 problems.

---

## 2026-12-10 - Integration in the repository

**Before**: `data/cases.json` and `data/schema.py` were empty placeholders on
`main`. My dataset lived outside the repo, in its own format and folders.

**Done**
- Moved the dataset to `data/cases.json`, the schema to `data/schema.py`, the
  validator to `data/validate.py`, tests to `tests/data/`.
- Added `to_contract()`, which converts each case to the shared
  `contracts.models.Exercise` (RFC 001): `code`, `tests` as a `test_*()`
  function with `assert`s, `solution`, `error_type`, `line`.
  *Why*: the simulators, the judge and `eval.run` all use the contract, not my
  internal format. A test checks that every case converts, that the contract
  solution passes and that the contract code fails.

**After**: `python -m data.validate --stats` gives 30 cases, 0 problems;
the whole test suite passes (153 tests).

**Impact**: Yvan (simulators) and Anaïs (`eval.run`) can load the cases with
`[c.to_contract() for c in load(DEFAULT_PATH)]`.

PR: #35

---

## 2026-12-12 - Review of PR #35 (changes requested by Anaïs)

**Review**: (1) the line annotated in the dataset (line to fix) is not
always the line where Python raises the error; the convention must be agreed
with team A and documented. (2) The validator only checked the error
category, not the precise error type.

**Done**
- Added two fields for `syntax` / `runtime` cases: `exception_type` (e.g.
  `IndexError`) and `exception_line` (line where Python raises it). The
  dataset now stores both lines: `buggy_lines[0]` = line to fix
  (`Exercise.line`), `exception_line` = line of the error.
- Documented the convention in `data/README.md` ("Line convention").
- Stronger checks: the schema checks that `error_type` belongs to its category
  and matches `exception_type`; the validator checks the exact exception and
  its line, that `infinite_loop` times out, that other logic bugs give at
  least one wrong value, and that every annotated line is changed by the fix.
- Added tests with deliberately wrong annotations: the validator rejects them.

**Dead end**: the new "line changed by the fix" check found two of my own
annotations that did not follow the convention:
- C1-027: I had annotated line 6 (where the `NameError` is raised), but the
  lines to fix are 5 and 2. Changed `buggy_lines` to `[5, 2]`.
- C1-029: the fix inserted a new base case after line 3, while the annotated
  line was 2. Rewrote the fix as `if n <= 1: return n`, which changes line 2.

**After**: 30 cases, 0 problems; whole test suite passes.

**Still to do**: get team A's confirmation of the convention and write the
date in `data/README.md`. [TO COMPLETE: date and person from team A]

## 2026-12-29 - Checking the convention against team A's code

**Before**: Anaïs asked me to check that the dataset matches her two remarks,
then push a new commit so the PR can be merged.

**Done**: ran team A's `classify_error` (branch `feat/a2-classify-error`) on
the 30 cases. Category: 30/30. Line: 23/30 compared with the line to fix.
The 5 runtime misses (C1-007, 026, 027, 028, 029) are all cases where
`classify_error` returns the line where Python raises the error, which is my
`exception_line`. Added these results to `data/README.md`, with the two
options for team A.

**Impact**: this confirms the review's concern with real numbers, and shows the
dataset already supports both conventions. Team A only has to choose which
field to compare with. Also noted that their `evaluate.load()` still expects
the old JSON Lines file.

---

## AI usage

| Date | Task | Tool | Prompt | Kept / corrected |
|---|---|---|---|---|
| 2026-12-08 | Find what was left to do on C1 | Claude | "Salut les tâches à réaliser pour notre team [...] en tant que Fatimazahra, je dois faire quoi encore", with the Kanban, the team C sheet, the planning and my dataset zip | Kept: the gap analysis (22/30 cases, too many logic cases) and the list of 8 case types to add. Checked by re-running my validator. |
| 2026-12-08 | Generate the 8 missing cases (C1-023 to C1-030) | Claude | "Tu pourras me générer ce qui reste stp ?" | [TO COMPLETE after review: what I checked by hand, what I kept, what I changed and why] |
| 2026-12-29 | Run team A's `classify_error` on the dataset and document the results | Claude | Anaïs's message: "si ton dataset correspond, tu pourras faire un autre commit-push et on va merge" | Kept: the measured results and the two options for team A. [TO COMPLETE] |
| 2026-12-12 | Address the review of PR #35 | Claude | "The owner now requested some changes", with screenshots of the review | Kept: the two fields, the stronger checks and the fixes to C1-027 and C1-029. [TO COMPLETE: what I checked or changed] |
| 2026-12-10 | Integrate the dataset in the repo, aligned with `contracts.Exercise`, and write this log | Claude | "Commit as well", with the repo link | Kept: file layout and contract conversion. [TO COMPLETE: what I changed] |

**What I learned**: AI is fast for spotting gaps and producing cases in the
right format, but the validator is what proves each generated case is correct,
and I still review every annotation because I am responsible for them.

---

## Next (v0.3)
- Reach 60 cases, partly imported from the Socratic Debugging Benchmark
  (`source = "socratic-debugging-benchmark"`).
- Agree with team A on "line to fix vs crash line" and on the accuracy
  threshold of `classify_error`.
