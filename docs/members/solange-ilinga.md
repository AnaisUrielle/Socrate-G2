# Log - Solange ILINGA (Team B, model platform and application)

## Role and scope
- Product owner of Team B: backlog and priorities, split of tasks, sprint follow-up, link with the other teams. This role comes on top of my coding workload.
- Module I own, for the whole project: module 3 (HTTP service, contract tests, documentation).
- Tasks I implement for the merged v0.1 + v0.2 milestones (deadline 12/12): T1 `/chat` FastAPI endpoint with the `FakeProvider`, T2 SQLite storage and latency and cost log (`session_cost`), T3 contract tests and OpenAPI description.
- Tasks for the next milestones (v0.3, v1.0) will be added here with their date once they are assigned.

## 02/12/2026
- Cloned the Socrate-G2 repository and read its content: folder structure in place, files empty, contracts missing.
- Team decision: merge v0.1 and v0.2, deadline 12/12.

## 02/12/2026
- Team B meeting: 4 modules, one owner per module, tasks split by person so that everyone has code to deliver at each milestone.
- PR #6: Team B block of the CODEOWNERS file.

## 04/12/2026
- Wrote the code for T1, T2 and T3: `gateway/main.py`, `store.py`, `cost.py`, `logging_provider.py`, `placeholder_engine.py`, `export_openapi.py` and 38 tests.
- Decision: use a placeholder engine (`PlaceholderEngine`) until Team A's engine is delivered, plugged in through `create_app(engine_factory=...)`.
- Decision: log every model call with a `LoggingProvider` that wraps the provider, so that Team A's engine does not have to do it.
- Decision: use a `DB_PATH` environment variable for the SQLite path, aligned with Vinoria's `docker-compose.yml`.
- Dead end: 26 tests failed on my machine because of an incompatibility between FastAPI 0.165 and opentelemetry-api 1.46 (`get_logger() takes 1 positional argument`). Workaround in `create_app`: disable the logs part of the built-in telemetry.
- PR #11 opened (base `feat/api-provider`, waiting for PR #4 to be merged).
- Mistake: committed the CODEOWNERS file on the wrong branch, fixed with `git reset` and a forced push on my own branch.

## 05/12/2026
- Reviewed Vinoria's PR #7 (Docker and GHCR publishing): conflict on `requirements.txt`, missing `httpx`, `DB_PATH` in the Dockerfile, opentelemetry pin.

## 07/12/2026
- PR #15 (`docs/team-B.md`) and PR #16 (this log) are open and waiting for a reviewer; Vinoria approves them.

## 09/12/2026
- Reviewed Lagrâce's PR #4 (ApiProvider): approved, with three non-blocking remarks (names of the API key variables, a dedicated error for 401 and 403, a lock on the quota counters).
- Commented on PR #5 (quick start) and on Vinoria's PR #29, which still carried the commits of PR #7.
- Larissa's PR #19 (provider base layer) is merged in `main`.

## 10/12/2026
- Reviewed Vinoria's PR #7 and approved it once the five points were fixed. PR #7 and PR #29 are merged.
- Reviewed Larissa's PR #17 (benchmark): 82 tests pass.
- Found that the CODEOWNERS paths no longer matched the files (`models.yaml` moved to `gateway/config/`, benchmark in `gateway/bench/` and `docs/bench/`); fixed the module 1 lines in PR #6.
- Sent Vinoria the request and response format of `/chat`, with an example, for T10.

## 11/12/2026
- Merged PR #15, PR #16 and PR #6 (CODEOWNERS is now active on `main`).
- Re-approved PR #4 after Lagrâce fixed Larissa's points (62 tests pass).
- Reviewed Team A's PR #33 and Team C's PR #21: both conflict with `main` on CODEOWNERS; asked them to keep the Team B block.

## 12/12/2026
- PR #4, #5 and #31 merged in `main`. Rebased PR #11 on the new `main`, because PR #4 had been squashed (`git rebase --onto origin/main 3a40e13`), then pushed my own branch with `--force-with-lease`.
- Understood why my approvals on PR #17 were dismissed: the branch was not up to date with `main` ("the merge-base changed after approval"). After Larissa merged `main` into her branch, my approval held.
- Added the web interface service to the gateway: it serves `app/` at `/` (variable `APP_DIR`), so that the page and `/chat` share the same address; added `DB_PATH` to `.env.example`; 4 new tests, 124 tests pass.
- Lagrâce approved PR #11; I merged it at 10:24. T1, T2 and T3 are delivered.
- Reviewed Vinoria's PR #40 (interface for T9 and T10): the gateway serves it, `/` and `/health` answer, 174 tests pass. PR #40 is merged at 20:49.
- All tasks of the merged v0.1 + v0.2 milestone are in `main`; the image is published on every merge.
- Dead end of the day: CODEOWNERS conflicts in Team A's PR #33 and Team C's PR #21 (wrong username `@Anaisrielle`, which makes GitHub ignore the lines). Still to follow.

