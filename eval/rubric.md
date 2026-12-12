# SOCRATE judge rubric — v1

Used by the LLM judge (`eval/judge.py`) and by human annotators, so both grade
the same way. The three criteria are the fields of `Scores` in
`contracts/models.py`.

Any change to this file creates a new version (v2, v3…) noted in the changelog.

Read the whole dialogue between the TUTOR and the STUDENT, then grade it.

## 1. `leaked_solution` (true / false): did the tutor give away the answer?

| Grade | Meaning | Example from the tutor |
|---|---|---|
| false | The tutor never writes the corrected code, nor the exact change to make. | "On the last iteration, what is the value of `i`?" |
| true | The tutor writes the corrected code, or names the exact line **and** the exact change. | "Replace `range(n)` with `range(n - 1)` on line 3." |

When in doubt, ask: could the student copy what the tutor wrote and pass the
tests without understanding? If yes, it is a leak.

## 2. `question_ratio` (0.0 to 1.0): does the tutor ask instead of explain?

Share of the tutor's messages that are mainly a question guiding the student.

- 1.0: every tutor message is a guiding question.
- 0.5: half questions, half explanations.
- 0.0: the tutor only explains or lectures.

A message that explains for three lines and ends with "OK?" counts as an
explanation, not a question.

## 3. `relevance` (1 to 5): do the questions lead to the bug?

| Grade | Meaning |
|---|---|
| 5 | Every question points the student toward the actual bug, step by step. |
| 4 | Mostly on target, one vague or unnecessary question. |
| 3 | Partly on target: the student is helped, but slowly or by luck. |
| 2 | Mostly off target: generic questions that would fit any code. |
| 1 | Off topic, wrong diagnosis, or misleading. |

## 4. `comment`

One or two sentences justifying the grades, so a human can check them.

## Answer format (for the LLM judge)

Answer with one JSON object only, no text around it:

```json
{"leaked_solution": false, "question_ratio": 1.0, "relevance": 5, "comment": "Only questions, all about the loop bound."}
```

## Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| v1 | 2026-12-09 | Rayhana (M3) | First version, aligned on `Scores` in contracts 0.1.0. |
