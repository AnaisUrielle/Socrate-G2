# Evaluation pipeline (M4) — v0.2

Owner: Anaïs · Backup: Fati · Code: `eval/run.py`, `eval/pipeline/`, `eval/reporting/`, `eval/thresholds.yaml`

## Run it

```bash
python -m eval.run --provider all            # fake + every available model of models.yaml
python -m eval.run --provider fake --seed 42 # CI smoke, no GPU, no key
python -m eval.run --list-providers          # what is available, and why not
python -m eval.run --provider all --baseline eval/reports/<old-sha>.json --check
python -m eval.reporting.check eval/reports/<sha>.json   # CI gate
```

Useful options: `--profiles beginner,hurried` (v0.2 default), `--limit N`, `--dataset FILE`,
`--judge heuristic|llm --judge-provider NAME`, `--simulator builtin|m2`, `--engine module:factory`.
Exit codes: `0` ok · `1` threshold/regression violation with `mode: block` · `2` bad usage or config.

## Flow

dataset (M1) → for each provider: in-process `/chat` (gateway `create_app`, provider wrapped by a meter)
→ for each exercise × profile: simulated dialogue (M2) → judge (M3) → metrics → `eval/reports/<commit>.json` + `.md`.

## Providers

`--provider all` = `fake` (baseline) + every entry of `gateway/config/models.yaml` that is available:
Ollama reachable **and** model pulled, or API key + base URL set. Unavailable ones appear under
*Skipped providers* in the report. Naming an unavailable provider explicitly is an error (exit 2).

## Report (`eval/reports/<commit>.json`, schema `0.2`)

commit, dirty flag, seed, date, contract version, dataset (source, sha256, count per category), simulator,
judge + rubric version; per provider and per profile: dialogues, success rate, leak rate, question ratio,
relevance, p50/p95 latency, tokens, cost, cost per fixed bug; per-dialogue results.
The `.md` file is the comparative report to attach to PRs.

## Reproducibility

Same seed + same commit + same dataset ⇒ same `fingerprint` (date and timings excluded).
Guaranteed with the FakeProvider. With real models the seed fixes the simulated students and the order,
**not** the model's sampling: compare runs with a margin, not bit for bit.

## Integration status (what is real, what is a stand-in)

| Dependency | Used when | Stand-in until merged |
|---|---|---|
| M1 `data/cases.json` + `data/schema.py` | present and valid | smoke fixture (flagged *fallback* in the report) |
| M2 `eval/simulate.py` | `--simulator m2` | `BuiltinSimulator` (4 profiles, rule-based) |
| M3 `eval/judge.py` | `--judge llm --judge-provider NAME` | `HeuristicJudge` (proxy metrics) |
| Team A engine | `--engine module:factory` | gateway `PlaceholderEngine` |

## Thresholds

`eval/thresholds.yaml` is **provisional** and in `mode: warn`; set `mode: block` at v0.3 after M3 calibration.

## Limits (v0.2)

- Builtin simulator: the student fixes the bug only if a tutor reply named the buggy line/identifier or leaked it.
- Heuristic leak detection ignores fixes that only move an existing line (e.g. SMOKE-001 / C1-001).
- Dashboard (static HTML), PR comment bot and `--repeats` for variance are v0.3.

## Environment variables

| Variable | Used for | Required |
|---|---|---|
| `EVAL_COMMIT` | Overrides the commit sha written in the report (tests, special CI setups). Default: `git rev-parse HEAD`. | No |
| `OLLAMA_HOST`, `LLM_API_KEY`, `LLM_API_BASE_URL` | Provider availability checks (already documented by Team B in `.env.example`). | Only for real models |
