# Individual Work Log – Team C

**Name:** Anaïs Urielle Combary  
**Role:** Team C Product Owner – Evaluation & Quality  
**Main responsibility:** M4 – Evaluation Pipeline & Reporting  
**Project:** SOCRATE – AI-Based Programming Tutoring Platform

## 1. Git and Collaboration Environment Setup

### Entry 1 – Repository Discovery and Initial Audit
**Date:** 2026-11-30 *

- Explored the SOCRATE-G2 GitHub repository to understand its structure and current development status.
- Identified the main directories, branches, existing documentation and team contributions.
- Reviewed the separation of responsibilities between Teams A, B and C.
- Identified the files and components relevant to Team C's work.

### Entry 2 – Local Git Environment Setup
**Date:** 2026-11-30 *

- Worked on setting up and synchronizing the local repository with the remote GitHub repository.
- Reviewed branch management and the process of switching between branches.
- Identified issues related to local changes and branch switching.
- Investigated a `.gitignore` file naming issue and the related Git configuration warnings.

### Entry 3 – Collaboration Workflow and Branch Protection
**Date:** 2026-12-05 *

- Reviewed the repository's collaboration workflow.
- Worked on defining branch naming conventions and Pull Request practices.
- Reviewed the proposed protection rules for the `main` branch.
- Considered approval requirements, conversation resolution and review management.
- Examined merge strategies and repository collaboration settings.

### Entry 4 – Team Ownership and CODEOWNERS Configuration
**Date:** 2026-12-06

- Reviewed the CODEOWNERS configurations proposed by Teams A and B.
- Prepared the Team C CODEOWNERS structure to assign code ownership and review responsibilities.
- Identified relevant directories and files for Team C.
- Reviewed potential path mismatches and overly broad ownership rules.
- Worked towards consistent code review responsibilities across the three teams.

### Entry 5 – Team C Documentation and Organization
**Date:** 2026-12-06

- Reviewed the existing Team C documentation.
- Worked on aligning `docs/team-C.md` with the documentation structure used by Team A.
- Organized Team C responsibilities into four modules:
  - M1 – Dataset & Benchmark
  - M2 – Simulators & User Testing
  - M3 – LLM Judge & Metrics
  - M4 – Evaluation Pipeline & Reporting
- Clarified module ownership, backup responsibilities, deliverables and dependencies.
- Started structuring the individual work log in the `docs/members` directory.

## 2. C5.1 – Evaluation Pipeline & Reporting

### Entry 6 – Initial Analysis and Task Preparation
**Date:** 2026-12-07 *(estimated)*

- Reviewed the objectives and expected deliverables of C5.1.
- Identified dependencies with M1 (Dataset & Benchmark), M2 (Simulators) and M3 (LLM Judge & Metrics).
- Identified the expected inputs from Teams A and B, particularly diagnostic outputs, hint progression and API integration.
- Started defining the scope of the evaluation pipeline and reporting components.

### Entry 7 – Audit of Existing Contracts
**Date:** 2026-12-08 *(estimated)*

- Reviewed the existing contracts and interfaces relevant to the evaluation process.
- Identified the information required from the dataset, simulators and judge.
- Examined the consistency of expected inputs and outputs.
- Identified missing or unclear information that could affect pipeline integration.

### Entry 8 – Definition of Evaluation Metrics
**Date:** 2026-12-09 *(estimated)*

- Worked on identifying the metrics required to assess the tutoring system.
- Considered evaluation dimensions such as:
  - Correctness of error diagnosis.
  - Quality and relevance of hints.
  - Compliance with the Socratic tutoring policy.
  - Solution leakage.
  - Consistency of evaluation results.
- Considered how the metrics could support comparisons between models and providers.

### Entry 9 – Calculation and Aggregation Rules
**Date:** 2026-12-10 *(estimated)*

- Started defining how evaluation results should be calculated and aggregated.
- Considered score aggregation across exercises, student profiles and evaluation dimensions.
- Reviewed the need for consistent treatment of missing or invalid evaluation results.
- Considered the requirements for reproducible comparisons between providers.

### Entry 10 – Reporting Structure and Test Scenarios
**Date:** 2026-12-11

- Worked on defining the expected structure of evaluation reports.
- Identified the information required to compare providers and track evaluation results.
- Considered test scenarios for pipeline execution and result validation.
- Reviewed the expected execution command: `python -m eval.run --provider all`.
- Identified remaining integration requirements before the pipeline can be considered reproducible and complete.

## 3. Current Status

**Completed or initiated:**
- Repository discovery and collaboration workflow review.
- Team C documentation and ownership organization.
- Initial analysis of C5.1 requirements.
- Identification of key dependencies and evaluation dimensions.

**Remaining work:**
- Finalize the evaluation input/output contracts.
- Implement the evaluation runner and aggregation logic.
- Integrate M1, M2 and M3 outputs.
- Implement provider comparison.
- Add automated tests and regression checks.
- Generate reproducible evaluation reports.

## 4. AI Usage

AI tools were used as support for:
- Understanding the existing repository structure and documentation.
- Reviewing GitHub collaboration practices and CODEOWNERS configuration.
- Structuring Team C documentation.
- Clarifying evaluation pipeline requirements and identifying potential integration issues.

All proposed changes and technical decisions remain subject to repository verification and team review.


## 3. C5.1 – Evaluation Pipeline & Reporting: v0.2 Implementation

### Entry 11 – Audit of the Repository State for v0.2
**Date:** 2026-12-15

- Read the Team C scoping documents, the kanban and the M4 task description (`eval.run`, fixed seed, reports, thresholds, CI).
- Audited what actually exists in the repository, branch by branch:
  - `main`: `eval/` only contains `doc.py`; `data/schema.py` and `data/cases.json` are empty files.
  - M1 (dataset, 30 annotated cases and validator) is on `feat/c1-dataset-30-cases`, not merged yet.
  - M3 (LLM judge, rubric v1, agreement metrics) is on `feature/llm-judge`, not merged yet.
  - M2 (student simulators) does not exist on any branch.
  - Team B provides `/chat`, `FakeProvider`, `OllamaProvider`, `ApiProvider` and `models.yaml`; Team A's engine is not wired yet (placeholder engine).
- Decided to build M4 so that it works today and plugs into M1, M2 and M3 when they are merged, using clearly labelled stand-ins until then.

### Entry 12 – Design and Implementation of the Pipeline
**Date:** 2026-12-15

- Designed the M4 structure:
  - `eval/run.py`: command line (`--provider all|fake|names`, `--seed`, `--profiles`, `--check`, `--baseline`, `--list-providers`).
  - `eval/pipeline/`: configuration, dataset loading, provider registry with availability checks and metering (latency, tokens, cost), simulation, judging, metrics, runner.
  - `eval/reporting/`: report schema with a reproducibility fingerprint, JSON/Markdown writer, thresholds and regression checks, commit verification.
- Implemented provider selection: `--provider all` runs `fake` plus every model of `models.yaml` that is available; unavailable ones are listed as skipped, with the reason, in the report.
- Implemented reproducibility: fixed seed, derived per-dialogue seeds, and a report fingerprint that excludes dates and timings.
- Added stand-ins documented in `docs/eval-pipeline.md`: a reference student simulator (until M2), a heuristic judge (until M3 is calibrated) and a smoke dataset fallback (until M1 is merged). Adapters for M2's `simulate()` and M3's `judge()` are in place.
- Integration check on a local merge of the M1 branch: the pipeline loaded the 30 cases and ran end to end with `FakeProvider`; two runs with the same seed gave the same fingerprint.

### Entry 13 – Tests, CI Workflow and Documentation
**Date:** 2026-12-15 *(estimated)*

- Wrote the M4 test suite (dataset loading, heuristics, metrics, provider selection, reproducibility, leak detection with a scripted tutor, service errors, M2 adapter over a real local HTTP server, report files, thresholds, regression detection, CLI exit codes). No model, API key or GPU is needed.
- Added the CI workflow `.github/workflows/eval.yml` (tests, smoke evaluation with `FakeProvider`, report/commit check, report published in the job summary), the M4 CODEOWNERS lines, `eval/thresholds.yaml` (provisional values, `mode: warn`) and `docs/eval-pipeline.md`.

### Entry 14 – Splitting the Work into Four Stacked Pull Requests
**Date:** 2026-12-29

- Split the work into four PRs, each with its own test file, to keep reviews manageable:
  1. `feat/m4-foundations`: dataset loading, heuristics, metrics, report schema.
  2. `feat/m4-pipeline`: providers, simulator, judge adapters, runner.
  3. `feat/m4-reports-cli`: report writer, thresholds, regression checks, `eval.run`.
  4. `ci/m4-eval-workflow`: CI workflow, CODEOWNERS, documentation.
- Checked each PR on a clean clone of `main` with only its own files: tests pass without M1 merged (one test is skipped until the real dataset is available).
- Chose stacked branches, because approvals take time: each branch starts from the previous one and each PR targets the previous branch; they must be merged in order.
- Learned and applied: PR template and Conventional Commits titles, `git add` limited to the PR's folders, handling of LF/CRLF warnings, and how to move a commit made on the wrong branch.

### Entry 15 – Windows Compatibility Fixes
**Date:** 2026-12-29 – 2026-12-30

- Ran the test suite locally on Windows and found problems that did not appear on Linux:
  - missing packages in the virtual environment (`httpx`, `scikit-learn`): solved with `pip install -r requirements.txt`;
  - the temporary SQLite file used by the runner could not be deleted on Windows (`WinError 32`): fixed by releasing the connection before cleanup and ignoring cleanup errors;
  - reports stored the absolute path of the dataset (which contains the user name), making the fingerprint machine-dependent, and a test read the report without UTF-8 encoding: the report now stores a portable path, and files are read as UTF-8.
- Added a test guaranteeing that the dataset label in a report is portable.
- Result: [complete after re-running `python -m pytest tests/eval -q` locally: number passed / skipped].

### Entry 16 – Pull Request Submission
**Date:** [to complete]

- PR 1: [#44] · PR 2: [#45] · PR 3: [#46] · PR 4: [#47] (status: [open / approved / merged]).
- Reviewers requested: [names].
- Feedback received and changes made: [to complete].

## 4. Current Status

**Completed:**
- Repository audit and integration plan with M1, M2, M3 and Teams A/B.
- `python -m eval.run --provider all` working end to end with `FakeProvider`; reproducible runs with a fixed seed.
- Provider selection with availability checks and skipped-provider reporting; cost, token and latency metering.
- Initial comparative report (JSON and Markdown) attached to a commit; provisional thresholds and regression detection; CI smoke workflow; documentation.
- M4 test suite and Windows compatibility fixes.

**Remaining work:**
- Merge the four PRs and confirm the CI workflow passes on GitHub.
- Re-run the pipeline once M1 is merged (30 real cases instead of the 4-case fallback).
- Run `--provider all` with real models (Ollama and/or API) to produce the first real model comparison.
- Replace the stand-ins when available: M2 simulator (`--simulator m2`), M3 calibrated judge (`--judge llm`), Team A engine (`--engine`).
- Agree the final threshold values with M3 and Teams A/B, then switch `mode` from `warn` to `block`.
- Dashboard, PR report format, repeated runs for variance, and the final comparative report including the pilot results.

## 5. AI Usage

AI tools (Claude) were used as support for:
- Auditing the repository structure, branches and Team C documents.
- Generating the first version of the M4 code, tests, CI workflow and documentation, based on the existing contracts and on my specification of the M4 tasks.
- Drafting PR descriptions and explaining Git workflows (stacked branches, wrong-branch recovery).
- Diagnosing the test errors found on Windows and proposing fixes.

I reviewed the generated code, ran the tests locally, and adapted the work to the project. The heuristic judge, the reference simulator and the provisional thresholds are stand-ins and are subject to team review.