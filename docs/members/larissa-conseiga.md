# Log - Larissa CONSEIGA (Team B, platform & providers)

My tasks (due 2026-12-12):

- **T5a** — base `OllamaProvider` and first local SLM
- **T6a** — benchmark script (p50/p95 latency, memory, CSV output)
- **T6b** — benchmark both quantisations (Q4/Q8) and write the synthesis

For each task I record: the state of the repository before, what I did, the
state after, and what it changes for everyone else.

---

## 2026-12-03 — Getting started

**Before** — `main` holds nothing but empty folders: no code, only the GitHub
templates are filled in. The starting code — the contracts shared between the
teams — sits on a branch that has not been merged yet.

**Done** — Explored the repository and read the contracts to understand what my
provider has to honour. Checked that my machine can run a model locally.
Prepared my plan across the three tasks.

**After** — I know what I have to produce, and in what order. Nothing is coded
yet.

**Impact** — I cannot start T5a until the contracts are merged into `main`: that
is a prerequisite for the whole team, not just for me.

---

## T5a — `OllamaProvider` and first local SLM

*2026-12-03 to 2026-12-04*

**Before** — No provider in the repository. The contracts, which define what a
provider must return, were still on an unmerged branch. Ollama was not installed
on my machine.

**Done** — Wrote a shared foundation for providers (`BaseProvider`) that carries
latency measurement, token counting, cost calculation and error handling. Each
provider now implements only the raw call to the model. Wrote `OllamaProvider` on
top of it, plus six shared exceptions. Installed Ollama locally, without
administrator rights, then verified the whole thing against a real model
(`qwen2.5-coder:0.5b`) running on my NVIDIA card.

**After** — 52 tests pass. The provider returns a latency that is genuinely
measured, token counts genuinely read from the server's response, and zero cost
for a local model. Branch `feat/gateway-provider-base` pushed.

**Impact** — Lagrâce built her `ApiProvider` straight onto this foundation: she
had a single method to write. Solange has one error type to catch in `/chat`,
whichever provider is behind it. And because latency and cost are computed in the
same place for everyone, the figures for a local model and for an API are
comparable.

---

## T6a — Benchmark script

*2026-12-06*

**Before** — The foundation existed, but nothing could measure a provider. No
figures with which to compare two models.

**Done** — Wrote a harness that takes any provider and produces a raw CSV, one
row per call: latency, tokens, throughput, cost, memory. Six frozen, versioned
prompts that mimic a student describing a bug. Warm-up calls are excluded from
the results, because the first call loads the model into memory and costs
2.7 seconds against 81 ms afterwards: including it would make the median wrong.

Two important corrections found while testing:

- memory must be measured on the model server, not on the script;
- and across the **whole process tree**, because Ollama does not load the model
  itself but hands it to a child process. Measuring only the parent gave
  47 MiB instead of 644.

**After** — 91 tests pass. The harness runs on GPU and against a fake provider
alike, so it needs neither hardware nor an API key. Commit ready on branch
`feat/gateway-bench`.

**Impact** — Lagrâce will be able to measure her `ApiProvider` with the same
tool, rewriting nothing, because the harness is written against the interface and
not against Ollama. And T6b only has to exploit the CSV it produces.

---

## T6b — Q4/Q8 benchmark and synthesis

*2026-12-07 to 2026-12-09*

**Before** — The harness existed but had only ever run against a 0.5B model, as a
self-check. No figures on a model actually usable by the tutor, and therefore no
basis on which to choose a quantisation. Neither quantisation was downloaded.

**Done** — Chose `qwen2.5-coder:3b-instruct`, a model that can code and whose Q8
fits on my 8 GB card, then downloaded both quantisations. Ran three campaigns per
quantisation — 6 prompts × 10 measured calls, warm-ups excluded — and wrote the
synthesis in `docs/bench/t6b-quantisation.md`.

Two problems had to be solved before the figures could be trusted:

- the VRAM column stayed empty because `nvidia-smi` was failing on a driver
  version mismatch; a reboot realigned it;
- and my first Q8 reading was wrong — 5615 MiB instead of 3457 — because Q4 was
  still resident in VRAM. `nvidia-smi` reports the whole card, not one model, so
  the protocol now requires unloading every other model first.

**After** — Q4 is 20 % faster at the median, gives 20 % more throughput and uses
1.3 GB less VRAM, leaving 5.8 GB free instead of 4.5. The medians move by under
2 % across the three campaigns, so the result does not depend on one run.
**Recommendation: `qwen2.5-coder:3b-instruct-q4_K_M`.** The synthesis also states
what the figures do *not* show: answer quality was not evaluated, and cost is
zero because a local model is not billed per token.

**Impact** — Team B has a default SLM to declare in `models.yaml`, and the
reasoning behind it is written down rather than being a matter of taste. The
VRAM freed by Q4 is what leaves room for a longer context or a second model.
Teams A and C can evaluate answer quality on a model that has been chosen and
measured, and when Lagrâce's `ApiProvider` goes through the same harness, local
and API figures will be comparable on latency and on cost.
