# T6b — Benchmark of the Q4 and Q8 quantisations

- **Author**: Larissa CONSEIGA (Team B)
- **Date**: 2026-12-09
- **Task**: T6b — measure both quantisations of the local SLM and recommend one
- **Raw data**: [`gateway/bench/results/t6b-quantisation-qwen3b.csv`](../../gateway/bench/results/t6b-quantisation-qwen3b.csv)
- **Harness**: `gateway/bench/` (T6a)

---

## Recommendation

**Adopt `qwen2.5-coder:3b-instruct-q4_K_M` as the default local SLM.**

Against Q8 it is **20 % faster** at the median, delivers **20 % more
throughput**, and uses **1.3 GB less VRAM**. On an 8 GB card that saving leaves
**5.8 GB free** instead of 4.5 — enough room for a longer context, or for a
second model loaded alongside it.

This recommendation is about **performance, not answer quality** — see
[What was not measured](#what-was-not-measured).

---

## Results

Model: **qwen2.5-coder:3b-instruct**, both quantisations.
60 measured calls per quantisation, **zero failures**. Both run **fully on the
GPU** (100 % offload).

| | p50 latency | p95 latency | min | max | throughput | VRAM | server RSS |
|---|---|---|---|---|---|---|---|
| **q4_K_M** | **530 ms** | **844 ms** | 255 ms | 934 ms | **39.3 tok/s** | **2165 MiB** | 755 MiB |
| **q8_0** | 634 ms | 924 ms | 317 ms | 1005 ms | 31.4 tok/s | 3457 MiB | 811 MiB |

What Q8 costs:

| metric | difference |
|---|---|
| p50 latency | **+19.7 %** (+104 ms) |
| p95 latency | +9.4 % (+80 ms) |
| throughput | **−20.1 %** |
| VRAM | **+59.7 %** (+1292 MiB) |
| server RSS | +7.4 % |

VRAM left free of the card's 7987 MiB: **5822 MiB with Q4**, 4530 MiB with Q8.

### The measurements are reproducible

Three independent campaigns were run per quantisation (180 calls each, on
7 and 9 December):

| quantisation | p50 across the three campaigns | p95 across the three |
|---|---|---|
| q4_K_M | 536 / 529 / 530 ms | 770 / 803 / 844 ms |
| q8_0 | 610 / 632 / 634 ms | 921 / 884 / 924 ms |

The median moves by **less than 2 %** from one campaign to the next. The gap
between the two quantisations (≈ 100 ms) is ten times that noise, so the
conclusion does not hinge on any single campaign.

### Per-prompt breakdown — do not over-read it

| case | q4 p50 | q8 p50 | difference |
|---|---|---|---|
| index-error | 429 ms | 757 ms | +76.3 % |
| recursion | 331 ms | 513 ms | +54.9 % |
| off-by-one | 557 ms | 732 ms | +31.4 % |
| division-zero | 505 ms | 632 ms | +25.2 % |
| comparaison-flottants | 666 ms | 731 ms | +9.7 % |
| mutable-default | 606 ms | 445 ms | **−26.6 %** |

**This table is noisy and must not be used as a ranking.** With 10 measurements
per case the individual medians are not stable: in the 7 December campaign Q4
led on all six cases, whereas here `mutable-default` goes to Q8. Only the
aggregate over the 60 calls is trustworthy.

---

## Method

### Protocol

- **Prompt set**: `gateway/bench/prompts.py`, version **1.0**, frozen. Six cases
  that mimic real tutor usage — a student describes a bug and shows their code
  (`division-zero`, `off-by-one`, `mutable-default`, `index-error`, `recursion`,
  `comparaison-flottants`).
- **Per case**: 2 warm-up calls, **excluded from the results**, then 10 measured
  calls. That is 60 measured calls per quantisation.
- **Why warm-ups are excluded**: the first call loads the model into VRAM. It
  costs seconds, against a few hundred milliseconds afterwards. Including it
  would swamp every other measurement.
- **Parameters**: `max_tokens=256`, `temperature=0.2`, 4096-token context.
- **Percentiles**: nearest rank, no interpolation.
- **Isolation**: one model loaded at a time. The previous model is unloaded
  (`ollama stop`) and GPU usage checked down to ~5 MiB before each campaign.

### Environment

| | |
|---|---|
| GPU | Quadro P4000, 8192 MiB, compute capability 6.1 |
| NVIDIA driver | 580.196.07 |
| CPU / RAM | Intel Xeon E3-1505M v6 @ 3.00 GHz / 29 GiB |
| kernel | Linux 7.0.0-44-generic |
| Ollama | 0.40.19 |
| Python | 3.14.4 |

Note: compute capability 6.1 is not among the architectures compiled into
Ollama's `cuda_v13` libraries, so it falls back to `cuda_v12` automatically.
Both models are still placed fully on the GPU.

### Reproducing

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
ollama serve &

# unload any residual model before measuring
ollama stop qwen2.5-coder:3b-instruct-q8_0
nvidia-smi --query-gpu=memory.used --format=csv,noheader   # must read ~5 MiB

PYTHONPATH=$PWD .venv/bin/python -m gateway.bench \
  --model qwen2.5-coder:3b-instruct-q4_K_M --quantization q4_K_M \
  --out gateway/bench/results/t6b-quantisation-qwen3b.csv
```

The CSV is the **source of truth**; the on-screen output is only a summary. Each
row is one call, tagged with `run_id` and `prompt_set_version`, so that
measurements taken with different prompts can never be confused with each other.

---

## What was not measured

### Teaching quality

**No evaluation of the answers was carried out.** Team A has not yet put the
guardrails in place, nor Team C its evaluator. That work comes next.

Two answers were simply read, on the `division-zero` case, and both honour the
Socratic instruction without giving the solution away:

> **q4_K_M** — "Comment peux-tu vérifier si la liste est vide avant de calculer la moyenne ?"
>
> **q8_0** — "Quelle est la condition qui pourrait provoquer la division par zéro dans ta fonction ?"

That is an indication, not a measurement. **If the quality evaluation shows that
Q4 misbehaves — by handing over the solution, for instance — this choice must be
revisited**: Q8 costs little in absolute terms (+104 ms at the median, still
comfortably under a second).

### Cost

The `cost_usd` column is **0 on every row, and correctly so**: a model running
locally is not billed per token. The column exists for the `ApiProvider` (T5b),
which goes through the same harness unmodified and for which a cost comparison
will mean something.

---

## Known limitations

### The VRAM probe measures the whole GPU, not one model

`nvidia-smi` reports **total** card usage. While a single model is loaded the two
coincide; otherwise they do not.

This produced a wrong measurement during this work: an early Q8 campaign read
**5615 MiB** because Q4 was still resident (`OLLAMA_KEEP_ALIVE` defaults to
5 minutes). The correct figure, with the model isolated, is **3457 MiB**. Hence
the mandatory unload step in the protocol.

### Outputs are short, and that is intended

Answers run 10 to 37 tokens (mean 21.2). This is not truncation: the system
prompt explicitly asks for "une seule question courte" — a single short question.

What that means for reading the numbers: **throughput in tokens/s is a secondary
indicator here.** On answers this brief, end-to-end latency is dominated by input
processing (97 to 151 tokens) and fixed request overhead, not by generation.
Latency is what the user feels.

### Scope of the figures

These numbers hold for **this machine, this GPU, prompt set v1.0, and sequential
requests with no concurrency**. They predict neither behaviour under parallel
load, nor behaviour on another GPU, nor the effect of a longer context.

---

## Follow-up

| action | owner |
|---|---|
| Declare `qwen2.5-coder:3b-instruct-q4_K_M` as the default SLM in `models.yaml` | Team B (T4) |
| Add `OLLAMA_HOST` to `.env.example` | Team B (T11) |
| Evaluate Socratic answer quality once guardrails are in place | Teams A and C |
| Measure the `ApiProvider` with the same harness, to compare latency **and** cost | Team B (T5b) |
| Add `.venv/` to the repository `.gitignore` | Team B |
