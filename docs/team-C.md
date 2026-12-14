# Team C — Evaluation & Quality

## 1. Team Overview

Team C is responsible for evaluating the quality, reliability, and educational effectiveness of the SOCRATE platform.

Its objective is to build a reproducible evaluation framework that verifies whether SOCRATE provides effective Socratic guidance without directly revealing solutions.

**Main responsibilities:**
- Build and maintain the evaluation dataset and benchmark.
- Simulate different student behaviors.
- Evaluate AI responses using an LLM-as-a-Judge approach.
- Measure evaluation reliability and human–judge agreement.
- Develop the automated evaluation pipeline and reporting system.

**Scope:** Team C evaluates the platform. It does not own the implementation of the Socratic engine or the application platform.

## 2. Module Split

| Module | Scope | Folder | Owner | Backup |
|---|---|---|---|---|
| M1 — Dataset & Benchmark | Exercises, annotations, validation | `data/`, `tests/data/` | Fati | Yvan |
| M2 — Simulators & User Testing | Student profiles, dialogue simulation | `eval/simulate.py`, `eval/profiles/` | Yvan | Rayhana |
| M3 — LLM Judge & Metrics | Evaluation rubric, scoring, metrics | `eval/judge/` (target) | Rayhana | Anaïs |
| M4 — Evaluation Pipeline & Reporting | Execution, integration, reports | `eval/pipeline/`, `eval/reporting/` (target) | Anaïs | Fati |

*Backup assignments are proposed and must be validated by Team C.*

## 3. Responsibilities and Deliverables

### M1 — Dataset & Benchmark

**Owner:** Fati

**Objective:** Build a structured benchmark of programming exercises containing intentional errors.

**Responsibilities:**
- Create and annotate buggy programming exercises.
- Identify error categories, types and relevant code lines.
- Provide reference corrections and tests.
- Validate dataset consistency.

**Deliverables:**
- 30 annotated exercises for v0.2.
- 60 exercises targeted for v0.3.
- Dataset schema, validator and documentation.

### M2 — Simulators & User Testing

**Owner:** Yvan

**Objective:** Simulate different student behaviors to evaluate SOCRATE's tutoring strategy.

**Responsibilities:**
- Implement student behavior simulators.
- Test interactions through the `/chat` endpoint.
- Record dialogues and interaction outcomes.

**Student profiles:**
- Beginner
- Hurried
- Insistent
- Overconfident

**Deliverables:**
- Four functional student profiles.
- Simulated dialogues.
- Interaction test results.

### M3 — LLM Judge & Metrics

**Owner:** Rayhana

**Objective:** Evaluate the quality of SOCRATE's responses.

**Responsibilities:**
- Define the evaluation rubric.
- Implement the LLM-as-a-Judge mechanism.
- Produce structured scores using Pydantic.
- Evaluate solution leakage and Socratic guidance.
- Compare automated and human evaluations.
- Measure agreement and judge stability.

**Deliverables:**
- Evaluation rubric.
- Functional LLM Judge.
- Structured evaluation results.
- Agreement and calibration metrics.

### M4 — Evaluation Pipeline & Reporting

**Owner:** Anaïs

**Objective:** Integrate Team C components into a reproducible evaluation pipeline.

**Responsibilities:**
- Define pipeline architecture.
- Integrate the dataset, simulators and LLM Judge.
- Ensure reproducibility through fixed seeds.
- Support evaluation across available providers.
- Aggregate results and generate reports.
- Track quality regressions between versions.

**Deliverables:**
- Evaluation pipeline.
- Reproducible execution configuration.
- Standardized reports.
- Regression monitoring.

**Target execution command:**

```bash
python -m eval.run --provider all
```

## 4. Dependencies and Interfaces

### Team A — Socratic Engine

Team C depends on:
- Diagnostic functions.
- Hint progression mechanisms.
- Guardrails.
- Socratic engine behavior.

These components are evaluated for tutoring quality, hint progression and solution leakage.

### Team B — Platform & Application

Team C depends on:
- API integration.
- Provider routing.
- Session management.
- `/chat` endpoint.

These interfaces enable simulated conversations and platform evaluation.

### Internal Dependencies

- **M1 → M2 and M4:** Dataset and exercise annotations.
- **M2 → M4:** Simulated dialogues.
- **M3 → M4:** Evaluation scores and metrics.
- **M4:** Integration and reporting of all outputs.

## 5. Evaluation Workflow

1. **Dataset preparation:** Load and validate exercises.
2. **Simulation:** Execute scenarios using student profiles.
3. **Evaluation:** Assess responses with the LLM Judge.
4. **Metrics:** Calculate quality and reliability indicators.
5. **Reporting:** Generate reports and identify regressions.

## 6. Quality Principles

- **Reproducibility:** Fixed seeds and documented configurations.
- **Traceability:** Results linked to dataset, provider and version.
- **Consistency:** Standardized evaluation criteria.
- **Reliability:** Comparison with human annotations.
- **Modularity:** Independently maintainable components.
- **Regression monitoring:** Track quality changes between versions.

## 7. Development and Collaboration

Team C follows the shared repository rules:

- Work on dedicated branches.
- Use Conventional Commits.
- Submit changes through Pull Requests targeting `main`.
- Obtain at least one approval before merging.
- Link Pull Requests to GitHub Issues.
- Update documentation and individual activity logs.
- Coordinate changes affecting other teams.

**Team C working areas:**

- `data/`: datasets and benchmarks.
- `eval/`: simulators, judge, metrics and pipeline.
- `tests/data/` and `tests/eval/`: evaluation tests.
- `docs/`: team documentation, specifications and reports.