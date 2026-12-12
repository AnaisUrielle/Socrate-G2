# Journal - Johanne DIESSONGO (Team A, Socratic engine)

## 25/11/2026
- Lecture des consignes du projet (overview, fiche équipe A, kanban).
- Message à l'équipe A pour que chacun choisisse sa tâche et remplisse team-A.md.
- Clonage du dépôt Socrate-G2 en local.
- Constat : le dépôt ne contient pas encore les contrats, le FakeProvider ni la CI. Question posée à la classe pour récupérer le code de départ.

## Usage de l'IA
- 25/11/2026 : Claude utilisé pour comprendre le périmètre de l'équipe A et les étapes de mise en route (Git, structure du dépôt).

## 2026-12-02 · Shared contracts (RFC 001)
- **Done:** wrote `contracts/` v0.1.0 (data models, Provider / Engine / Evaluator interfaces, FakeProvider), 9 contract tests and RFC 001. Merged in PR #3.

- **Decision:** all models reject unknown fields (`extra="forbid"`) so that format drift between teams fails immediately instead of breaking later.

was empty; `__pycache__` files were committed, then removed with `--amend` and a `.gitignore`; `pydantic` was missing locally and had to be added to `requirements.txt`.

- **AI use:** used Claude to draft the models, the FakeProvider and the RFC. I checked the fields against the needs of teams B and C and ran the tests locally (9 passed).

## 2026-12-06 · A1 run_tests

- **Done:** `run_tests(code, tests) -> TestReport` in `engine/sandbox/`, split into workspace, runner and parser, with 10 tests. Merged on main.

- **Decisions:** the student's code runs in a separate pytest process with a 5 s timeout and a clean environment (no API keys); the memory limit only applies on Linux, because the `resource` module does not exist on Windows; results are read from pytest's JUnit XML report.

- **AI use:** used Claude to write the code and the tests. I ran them on Windows (10 passed), tested my own examples by hand and read each file to be able to explain it.

## 2026-12-06 · Team meeting
- Reviewed what was done and agreed to finish all remaining v0.2 tasks by 12 December, following the task dependencies (A1 > A2 > A3 > A5).

## 2026-12-09 · Review of A2 and module split

- **Review:** checked A2 against the contract and A1 (conform); flagged that the PR was about 800 lines (limit 400) and that `evaluate.py` expects a dataset file that does not match `data/cases.json`.

- **Decision:** filled `CODEOWNERS` with an owner and a backup for each module, because a single owner cannot approve their own PR.

- **AI use:** used Claude to review A2 and draft `CODEOWNERS`. I chose the backups and checked the GitHub usernames.

