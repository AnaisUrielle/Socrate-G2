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