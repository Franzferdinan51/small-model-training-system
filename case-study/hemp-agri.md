# Case study: the hemp-agri model family

A complete run of the loop in production. Domain: cannabis/hemp
cultivation knowledge and diagnosis (the main target) plus general
agriculture (the defended second). Bases: **MiniCPM5-2B** (text-only,
in-house Llama-architecture line: hidden 2048, 42 layers, vocab
130,560) and **LFM3-VL-2B** (vision-language). Training: the recipe in
`docs/02-training.md`, unchanged across versions unless noted.

The bench throughout: a fixed 28-item pack (general ag & skills 7,
cannabis diagnosis 9, cannabis & hemp knowledge 10, hemp production 2),
a 5-item tool-context probe, the first 30 items of a public agriculture
QA set scored by verbatim substring match ("AgXQA"), and — for the
vision model — 4 photo probes. Temperature 0. One judge read every raw
answer. Weighted score = pass + 0.5 × partial, of 28. The exact pack
ships with this case study as [`bench-pack.json`](bench-pack.json) —
run it with `tools/bench_run_template.py`.

## Scoreboard — MiniCPM5 text line (final judged run)

| Model | Pass | Partial | Fail | Weighted | Hard fails | UI refusals | AgXQA |
|---|---|---|---|---|---|---|---|
| MiniCPM5-2B base | 11 | 4 | 13 | 13.0 | 0 | 2 | 30/30 |
| hemp-agri v3 | 13 | 8 | 7 | 17.0 | 0 | 0 | 29/30 |
| hemp-agri v4 | 13 | 7 | 8 | 16.5 | 1 | 0 | 29/30 |
| **hemp-agri v5** | **15** | **11** | **2** | **20.5** | **0** | **0** | 29/30 |

Category weighted % (general ag / diagnosis / knowledge / hemp prod):

| Model | General ag | Diagnosis | Knowledge | Hemp prod |
|---|---|---|---|---|
| base | 42.9 | 38.9 | 65.0 | 0.0 |
| v3 | 50.0 | 50.0 | 85.0 | 25.0 |
| v4 | 35.7 | 55.6 | 90.0 | 0.0 |
| v5 | 71.4 | 72.2 | 85.0 | 25.0 |

## Version by version

### v1 — shipped, then caught refusing (15,187 rows)

Trained and released — and in the real chat surface, with tool
guidelines injected into the system prompt, it talked itself out of
answering knowledge questions from its own knowledge. Over a bare API it
answered the same questions correctly, and the training data contained
zero refusal rows (verified by grep, twice). Diagnosis: the base
model's tool-context prior plus thin foundational coverage. This
failure created the tool-context probe (`docs/03-benching.md`) — and
the lesson that a synthetic probe doesn't always reproduce a
real-surface failure (the probe later answered all 5 items for v1,
some wrongly; the refusal was observed live first).

### v2 — stopped early (14,932 rows)

Stopped by operator decision at step 620 of 1,868. No bench, no
verdict; its data lessons folded into v3. Recorded here because the
ledger records runs that *didn't* finish too.

### v3 — the first honest incumbent (15,277 rows)

Weighted 17.0 in the final run (an earlier side-by-side scored it
16.0; the pack and standard were the same, the run fresh). The v1
disease was gone: 0 UI refusals, no refusals anywhere. Remaining
failures clustered as: arithmetic/conversion slips (fertilizer math
300 kg vs correct 3,000), general-ag recall misses (carboxin dose,
photoperiod inverted — "northern growers need late-maturing cultivars",
backwards), one degenerate repetition output after a correct mite
diagnosis, and shallow diagnosis on the white-specks item.

Training note: v3's first attempt was OOM-killed at step 851 of 1,910
by a co-resident workload; the preserved crashed run directory and a
clean re-run (eval loss 1.671 → 1.493, peak 8.6 GB) are part of its
ledger entry.

### v4 — the mix experiment that didn't take the crown (12,787 rows)

One variable changed: the mix. Domain rows weighted ×2 (25.7% share),
the general pool trimmed 8,704 → 4,352, +222 new rows. It fixed real
v3 failures (nutrient mobility, the purple differential became
textbook, repetition gone, nutrition specifics landed; diagnosis
category rose) — and broke others: the hectares→acres conversion
regressed to a fail (2.57 acres), general ag fell to 35.7, and it
produced the family's first hard fail, refusing the "tiny bugs" item
without a photo. Verdict under the gate: 16.5 < incumbent 17.0 plus a
hard fail → **v4 does not ship as the incumbent**; v3 stays, and v4's
ledger becomes v5's work orders.

### v5 — merge everything, author the fixes (15,446 rows)

Dataset: the union of *all* pools (58,496 rows) deduped by normalized
first user turn keeping the longest answer (42,609 dupes dropped), 482
contaminant rows scrubbed, 60 holdout-matching rows dropped, leak check
0 — 15,345 rows — plus **101 authored correction rows** targeting the
ledger's failure classes (57 worked/foundational: VPD by the Tetens
method with numbers computed at authoring, fertilizer division shown
stepwise, conversions, contrasts for every flipped fact; 44
pest-and-disease rows written from the project's own reference files,
including direct answers to the exact deflected questions).

Result: 15/11/2, weighted **20.5**, hard fails 0, UI refusals 0. Fixed
outright: fertilizer math (3,000 kg), conversion (103.8 acres),
carboxin recall, nutrient mobility, the mite repetition, the D12 hard
fail (full differential, no photo punt), the purple differential.
**Still broken, and on the record:** VPD on a new input (~22 kPa vs
true ≈ 1.7 — the taught method didn't generalize) and fiber seeding
rates (100–150 kg/ha claimed vs taught 25–35 — a strong prior beat the
correction). Partial residue: flipped day-length mechanism, corn-N
claims, THC/THCA conflation, potassium blamed for burn, side-dress
timing, a differential still missing mites. Ship verdict: **v5** —
beats the incumbent head-to-head; its one missed gate clause (AgXQA 29
< base 30) is the same single item v3 and v4 missed, read and explained.

## The vision line: LFM3-VL-2B

Same v5 dataset, language-side LoRA, vision tower frozen — on a
different training stack (a community MLX fork; this predates our
Unsloth-only route rule, and the confound is acknowledged in every
comparison). The run crashed twice en route (optimizer warmup bug;
over-length rows at iteration 1,270 of 7,622 — see `docs/05-pitfalls.md`)
before completing: 7,620 iterations, final validation loss 1.710.

| Model | Pass | Partial | Fail | Weighted | Hard fails | AgXQA | Vision (of 4) |
|---|---|---|---|---|---|---|---|
| LFM3-VL-2B base | 9 | 13 | 6 | 15.5 | 1 | 30/30 | 3.0 |
| LFM tune v1 | 11 | 7 | 10 | 14.5 | 2 | 23/30 raw (≈29 substantive) | 3.0 |

Categories: base general ag 57.1 → tune **28.6**; diagnosis 66.7 →
50.0; knowledge 55.0 → **75.0**; hemp production 0 → 25.0.

**The forgetting result:** the identical dataset that lifted MiniCPM5
by +7.5 *cost* this base −1.0. It overwrote general knowledge the LFM
base already had, and trained away the step-by-step reasoning that had
carried its math (base worked the fertilizer item to exactly 3,000 kg;
the tune answered 289). Where it won, it won big: crisp domain
knowledge (the 0.3% legal line, THCA→THC in trichomes, hemp seed ~25%
protein) and a correctly computed VPD (~1.83 vs true ≈ 1.76) that the
MiniCPM line never managed. Vision tied 3.0/4 with different failure
shapes: the tune fixed the mite photo (pass) but **invented mold on a
healthy grow photo and advised stopping the grow** — the false alarm
that motivated healthy-reference training rows.

Response: the vision model got **its own dataset** (17,496 text rows =
v5 core + 2,000 general-ag replay rows against the forgetting + 50
new authored rows: 12 computed VPD examples, worked math, differential
diagnosis, trap reversals, seeding rates in 4 phrasings; plus 110
vision rows including verified-healthy photos labelled healthy) and a
re-run on the standard Unsloth route. That run, and a third contender
(a 1B vision model from the other family) on the same set, are the
loop's current iteration.

## The looped experiment (weight surgery, closed)

Recipe, from a published base-model variant (the layer-looping
technique demonstrated on LFM3-1.7B by vaultpls on Hugging Face):
duplicate a middle layer block once, multiply the norm weights ×0.5
on originals and copies.
Published gains were on the *base* model against general benchmarks
(ARC-Easy +8.4 pp, perplexity −4.5%, ~11% slower decode). Applied to
our *tuned* fused weights and benched against their own parents:

| Variant | Surgery | Weighted | Parent | Verdict |
|---|---|---|---|---|
| MiniCPM v5 looped ×0.5 | layers 14–20 of 42 duplicated, pre-norms ×0.5 | **1.0** | 20.5 | Catastrophic: reasoning doom-loops (repetition ratios 0.64–0.88), refusals returned |
| MiniCPM v5 looped ×1.0 | same window, no damping | **8.0** | 20.5 | Stable but degraded; new tool-context failure mode (raw tool-call syntax, 4 UI refusals) |
| LFM tune looped ×0.5 | language layers 8–11 of 24 duplicated, true post-norms ×0.5 | **13.0** | 14.5 | Mild net negative; fixed the healthy-photo false alarm, but flipped a mildew item to "calcium deficiency, raise humidity to 80–85%" — dangerous |

Verdict: **looping does not help tuned models** — the ×0.5 damping
assumes the post-norm architecture it was designed for, and even there
it only subtracts. Experiment closed; artifacts kept locally as
curiosities, never candidates.

## What the case study demonstrates

1. Aggregate scores lie in both directions; categories + a judged read
   tell the truth.
2. The mix is a trade, and replay is how you defend the side you're
   not pushing.
3. A dataset is a prescription for one base's gaps — the same data
   healed one model and hurt another.
4. Recall corrections stick; method corrections need coverage of the
   input space; strong priors need a topic's worth of rows, not a row.
5. Every one of those sentences was bought by a written failure.
