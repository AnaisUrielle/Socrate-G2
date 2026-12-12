# Team B — Model platform and application

Local SLMs · LLM APIs · Router · Web service · Deployment

## How we organize the work

- **Module owner (accountable)**: writes most of the module's code, answers for its quality and can explain it at the defense. Since nobody can approve their own PR, every module has a second reviewer (see "Review ring").
- **Task assignment per milestone**: for each milestone, every member is assigned code and test tasks. Workload is balanced on these tasks (1 point is about one working day, only work delivered in the repository counts). A few small tasks sit outside the owner's module to balance the load (T5b, T11).

## Module owners

| Owner | GitHub | Module | Files / folders | Kanban tasks | Second reviewer |
|---|---|---|---|---|---|
| Larissa | @Laryconseiga | 1. Local SLM providers and quantization benchmark | gateway/providers/ollama.py, gateway/models.yaml, docs/benchmark-slm.md | B1 | Solange |
| Lagrâce | @lagrace-dev | 2. API provider and SLM-first router | gateway/providers/api.py, gateway/router.py, gateway/router_config.yaml | B2, B3 | Vinoria |
| Solange | @Solangeilinga | 3. HTTP service, contract tests, documentation | gateway/main.py, tests for /chat, README quick start, .env.example | B4 | Lagrâce |
| Vinoria | @vinoria-sawadogo | 4. Student interface and continuous delivery | app/, deploy/, docker-compose.yml, .github/workflows/publish.yml | B5 | Larissa |

Product owner of Team B: Solange. Integration lead for the cross-team SLM-first router (with Teams A and C): to be appointed jointly.

## Scope of each member

| Member | Owns | Implements (current plan, v0.1 + v0.2) |
|---|---|---|
| Larissa | Module 1: local SLMs and benchmark | T5a, T6a, T6b (local SLM provider, benchmark script, benchmark runs and synthesis) |
| Lagrâce | Module 2: API provider and router | T4, T5b, T11 (API provider, second local SLM, README and .env.example) |
| Solange | Module 3: HTTP service | T1, T2, T3 (/chat, SQLite and cost log, contract tests) |
| Vinoria | Module 4: student interface and delivery | T8, T9, T10 (Docker and publishing, interface skeleton, interface connected to /chat) |

Assignments are confirmed at each sprint planning; any change is dated in the change log below.

## Review ring

Every PR is approved by a teammate other than its author: Larissa's PRs by Solange, Lagrâce's by Vinoria, Solange's by Lagrâce, Vinoria's by Larissa. This is mirrored in `CODEOWNERS` (owner plus second reviewer on each module).

## Task assignment — v0.1 + v0.2 merged (target: 12 Dec.)

| Task | Module | Pts | Implemented by |
|---|---|---|---|
| T1 /chat FastAPI endpoint with the FakeProvider | 3 | 2 | Solange |
| T2 SQLite sessions, latency and cost log, session_cost | 3 | 2 | Solange |
| T3 Contract tests and OpenAPI description for /chat | 3 | 1 | Solange |
| T4 ApiProvider (errors, quotas, cost) | 2 | 3 | Lagrâce |
| T5b Second local SLM, models.yaml, provider tests | 1 | 2 | Lagrâce |
| T11 README quick start and .env.example (done last, once Docker and variables exist) | 3 | 1 | Lagrâce |
| T5a OllamaProvider base and first local SLM | 1 | 3 | Larissa |
| T6a Benchmark script (p50/p95 latency, memory, CSV output) | 1 | 2 | Larissa |
| T6b Benchmark runs on both models (Q4/Q8) and written synthesis | 1 | 3 | Larissa |
| T8 Dockerfile, compose and GHCR publish workflow | 4 | 3 | Vinoria |
| T9 Interface skeleton | 4 | 2 | Vinoria |
| T10 Interface connected to /chat, dialogue thread | 4 | 3 | Vinoria |

Totals: Larissa = 8, Lagrâce = 6, Solange = 5, Vinoria = 8. The whole benchmark is done by a single member on a single machine, so that latency and memory figures are comparable across models and quantizations. The interface (skeleton and connection to /chat) is kept with one member, and the contract tests are written by the author of /chat. The lighter loads of Lagrâce and Solange are balanced in the next milestones (router, end-to-end test, delivery stabilization).

## Task assignment — next milestones

- v0.3 (18 Dec.): router logic, router tests and configuration, end-to-end test, interface ready for the pilot, stable continuous delivery — to be assigned so that every member has tasks and cumulative totals converge.
- v1.0 (8 Jan.): ECC configuration recommendation and final README, split into parts so that every member contributes.

## Shared duties (rotating)

| Duty | Rule |
|---|---|
| Pull request reviews | At least 6 reasoned reviews per member over the semester; every PR is reviewed by a teammate other than its author, module owners approve changes to their module |
| Sprint demo | Presented by a different member each sprint |
| Retrospective notes (docs/sprints/) | A different member each sprint |
| Incident on main | One member on duty each week |
| Pilot with real students (January) | Whole team |
| Member log and AI use (docs/members/) | Each member, for their own tasks |

## Team scope

- Providers: `OllamaProvider` (at least 2 local SLMs, 2 sizes, Q4/Q8 quantizations) and `ApiProvider` (at least 1 API), both compliant with the `Provider` contract.
- Router: `should_escalate(session) -> bool`, SLM-first, escalation only if the tests still fail after the last hint level and k attempts (value of k and rule versioned).
- HTTP service: contract-compliant `/chat` endpoint, sessions in SQLite, latency and cost log, `session_cost(session_id) -> Cost`.
- Student interface, `docker compose`, and Docker image published to GHCR on every merge to `main`.

## Interfaces

- Provides `Provider` to Team A, and `/chat` to Team C and to the interface.
- Consumes Team A's `Engine` and `TestReport`.
- Provides latency and cost logs to Team C.
- Owns the image publishing pipeline.

## Deliverables per milestone

| Milestone | Deliverable | Status |
|---|---|---|
| v0.1 + v0.2 (target: 12 Dec.) | /chat with the FakeProvider, then real models; 2 SLMs and 1 API connected; quantization benchmark; latency and cost log; minimal interface; first image published | to do |
| v0.3 (18 Dec.) | Router delivered with A and C; interface ready for the pilot; stable continuous delivery | |
| v1.0 (8 Jan.) | Reasoned configuration recommendation for ECC in the README | |

## Metrics tracked

p50 and p95 latency per model and quantization · share of bugs fixed on the SLM alone and escalation rate · cost per fixed bug · incidents on `main` and time to fix.


## Change log

| Date | Change | Reason | Validated by |
|---|---|---|---|
| 02/12/2026 | Initial split of responsibilities and tasks | Kick-off | |