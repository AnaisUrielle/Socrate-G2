# RFC 001: Initial contracts

- Status: proposed
- Author: Johanne DIESSONGO (Team A)
- Date: 2026-12-02
- Approvals required: one member of Team A, one of Team B, one of Team C, one teacher

## Context

The repository has no `contracts/` folder. Teams A, B and C need a shared
definition of the data they exchange before implementing their components.

## Proposal

Add `contracts/` (version 0.1.0) with:

- `models.py`: `Message`, `TestReport`, `TestFailure`, `ErrorReport`,
  `ErrorType`, `SessionState`, `Turn`, `ProviderResponse`, `ChatRequest`,
  `ChatResponse`, `Exercise`, `Dialogue`, `Scores`
- `interfaces.py`: `Provider` (Team B), `Engine` (Team A), `Evaluator` (Team C)
- `fake_provider.py`: deterministic `FakeProvider`, no GPU, no API key
- `tests/contracts/test_contracts.py`: contract tests run by CI

All models reject unknown fields (`extra="forbid"`) so that silent format
drift between teams fails fast.

## Who uses what

| Contract | Produced by | Consumed by |
|---|---|---|
| `TestReport` | A (`run_tests`) | A (`classify_error`), B (`should_escalate`), C |
| `Provider` / `ProviderResponse` | B | A |
| `Engine.respond` / `Turn` | A | B (`/chat`) |
| `ChatRequest` / `ChatResponse` | B | interface, C |
| `Exercise`, `Dialogue`, `Scores` | C | A (validation of `classify_error`), C |

## Points for each team to check

- Team B: are `latency_ms`, tokens and `cost_usd` enough for the cost log?
- Team B: is `TestReport.all_passed` plus `SessionState.attempts` enough for
  `should_escalate`?
- Team C: do `Exercise` and `Scores` match the planned dataset and rubric?

## Change process

After approval, any change to `contracts/` requires a new RFC and bumps
`CONTRACT_VERSION`.
