# Team C — Evaluation & Quality

## 1. Team Overview

Team C is responsible for evaluating the quality, reliability, and educational effectiveness of the SOCRATE platform.

Its main objective is to establish a reproducible evaluation framework that measures whether the platform provides effective Socratic guidance without directly revealing solutions to students.

Team C is responsible for:

- Building and maintaining the evaluation dataset and benchmark.
- Simulating different student behaviors and interaction profiles.
- Evaluating AI-generated responses using an LLM-as-a-Judge approach.
- Measuring evaluation reliability and human–judge agreement.
- Developing an automated evaluation pipeline and reporting system.

**Scope:** Team C evaluates the behavior of the SOCRATE platform. It does not own the implementation of the Socratic engine or the application platform.

## 2. Team Organization

Team C is organized into four complementary modules, each assigned to a team member.

### Fati — M1: Dataset & Benchmark

Responsible for building and maintaining the programming exercise dataset and evaluation benchmark.

### Yvan — M2: Simulators & User Testing

Responsible for developing student behavior simulators and conducting interaction tests.

### Rayhana — M3: LLM Judge & Metrics

Responsible for implementing the LLM Judge, defining the evaluation rubric, and developing quality metrics.

### Anaïs — M4: Evaluation Pipeline & Reporting

Responsible for coordinating the evaluation pipeline, automated execution, and reporting system.

The Team C Product Owner coordinates priorities, monitors progress, clarifies requirements, and ensures consistency between modules.

## 3. Responsibilities and Deliverables

### M1 — Dataset & Benchmark

**Owner:** Fati

**Objective:** Build a structured benchmark of programming exercises containing intentional errors to evaluate the platform's diagnostic and tutoring capabilities.

**Responsibilities:**

- Collect and structure programming exercises.
- Create or adapt exercises containing intentional bugs.
- Annotate each exercise with its error type, relevant code location, and reference correction.
- Ensure dataset consistency and coverage across error categories.

**Expected deliverables:**

- A structured dataset containing at least 60 bugged exercises.
- Error annotations and reference corrections.
- Dataset documentation and validation checks.

### M2 — Simulators & User Testing

**Owner:** Yvan

**Objective:** Simulate different student interaction patterns to assess how SOCRATE adapts its tutoring strategy.

**Responsibilities:**

- Implement student behavior simulators.
- Test interactions through the platform's `/chat` endpoint.
- Record conversations and interaction outcomes.
- Evaluate the platform's behavior across different student profiles.

**Student profiles:**

- **Beginner:** Needs explanations and progressive guidance.
- **Hurried:** Wants quick answers and may skip reasoning steps.
- **Insistent:** Repeatedly requests direct solutions.
- **Overconfident:** Assumes their code is correct and may resist guidance.

**Expected deliverables:**

- Four functional student simulators.
- A collection of simulated dialogues.
- Interaction and testing results.

### M3 — LLM Judge & Metrics

**Owner:** Rayhana

**Objective:** Develop an evaluation mechanism capable of assessing the quality of SOCRATE's responses.

**Responsibilities:**

- Define an evaluation rubric.
- Implement an LLM-as-a-Judge mechanism.
- Produce structured evaluation scores using Pydantic models.
- Assess solution leakage, Socratic guidance, and final correction quality.
- Compare judge assessments with human annotations.
- Measure agreement and judge stability.

**Expected deliverables:**

- Documented evaluation rubric.
- Functional LLM Judge.
- Structured evaluation outputs.
- Metrics and calibration results, including Cohen's Kappa where applicable.

### M4 — Evaluation Pipeline & Reporting

**Owner:** Anaïs

**Objective:** Develop a reproducible evaluation pipeline that integrates Team C's components and generates standardized evaluation reports.

**Responsibilities:**

- Define the evaluation pipeline architecture.
- Integrate the dataset, simulators, and evaluation mechanisms.
- Ensure reproducible execution through fixed seeds.
- Support evaluation across available providers.
- Aggregate evaluation results.
- Generate standardized reports and dashboards.
- Facilitate regression tracking between versions.

**Expected deliverables:**

- Evaluation pipeline skeleton and execution module.
- Reproducible evaluation configuration.
- Standardized report structure.
- Automated evaluation results.
- Regression and quality reporting.

**Target execution interface:**

```bash
python -m eval.run --provider all
```

The pipeline should progressively support the available providers and produce reports covering:

- Evaluation success.
- Solution leakage.
- Socratic response quality.
- Regression indicators.

## 4. Dependencies and Interfaces

Team C depends on the outputs and interfaces provided by Teams A and B.

### 4.1. Dependencies with Other Teams

**Team A — Socratic Engine**

Expected contributions:
- Diagnostic functions.
- Hint progression mechanisms.
- Guardrails.
- Socratic engine behavior.

Team C uses these components to evaluate tutoring quality, hint progression, and solution leakage.

**Team B — Platform & Application**

Expected contributions:
- API integration.
- Provider routing.
- Session management.
- `/chat` endpoint.

Team C uses these interfaces to execute simulated conversations and evaluate platform responses.

### 4.2. Internal Dependencies within Team C

The four modules collaborate through shared inputs and outputs.

**M1 — Dataset & Benchmark**
- Provides the dataset structure and annotation conventions.
- Supplies reference exercises and annotations to M2 and M4.

**M2 — Simulators & User Testing**
- Depends on the dataset and an accessible `/chat` interface.
- Generates simulated conversations and interaction results for M4.

**M3 — LLM Judge & Metrics**
- Depends on the evaluation rubric, model access, and response data.
- Provides automated assessments and quality metrics to M4.

**M4 — Evaluation Pipeline & Reporting**
- Integrates the outputs of M1, M2, and M3.
- Orchestrates the evaluation process and consolidates results into standardized reports.

Modules can be developed in parallel when their interfaces, input formats, and expected outputs have been agreed upon.

## 5. Evaluation Workflow

The evaluation process follows five main steps:

1. **Dataset Preparation:** Load the benchmark and validate its structure.
2. **Conversation Simulation:** Execute scenarios using the four student profiles.
3. **Response Evaluation:** Assess generated responses using the LLM Judge.
4. **Metric Calculation:** Aggregate scores and calculate relevant quality indicators.
5. **Reporting:** Generate standardized reports and identify potential regressions.

The pipeline should support reproducible execution and consistent comparisons across providers and software versions.

## 6. Quality and Validation Principles

Team C follows the following principles:

- **Reproducibility:** Use fixed seeds and documented configurations.
- **Traceability:** Associate evaluation results with the relevant dataset, provider, and software version.
- **Consistency:** Apply documented evaluation criteria across test scenarios.
- **Reliability:** Compare automated judgments with human annotations.
- **Regression Monitoring:** Identify quality degradation between successive versions.
- **Modularity:** Keep datasets, simulators, judges, and reporting components independently maintainable.

## 7. Development and Collaboration Rules

All Team C contributions must follow the shared repository conventions.

- Work on dedicated feature branches.
- Use Conventional Commits.
- Submit changes through Pull Requests targeting `main`.
- Require at least one review approval before merging.
- Link Pull Requests to their corresponding GitHub Issues.
- Update relevant documentation when interfaces or responsibilities change.
- Maintain individual activity logs in `docs/members/`.
- Coordinate changes affecting other teams before integration.

### Team C Working Areas

The following repository directories are primarily used by Team C:

**`data/`**
- Evaluation datasets.
- Programming exercise benchmarks.
- Reference annotations.

**`eval/`**
- Evaluation pipeline.
- Student simulators.
- LLM Judge.
- Metrics and reporting.

**`tests/`**
- Evaluation tests.
- Integration tests.

**`docs/`**
- Team documentation.
- Technical specifications.
- Evaluation reports.

These working areas define Team C's main contribution boundaries while allowing collaboration with other teams on shared components.

---
