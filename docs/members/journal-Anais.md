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