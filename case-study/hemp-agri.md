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
vision model — photo probes (an original 4-photo set, later found
contaminated and replaced by a verified-clean 5-photo set; the story
is in the vision-line section). Temperature 0. One judge read every raw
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

First response: the vision model got **its own dataset** (17,496 text
rows = v5 core + 2,000 general-ag replay rows against the forgetting +
50 new authored rows: 12 computed VPD examples, worked math,
differential diagnosis, trap reversals, seeding rates in 4 phrasings;
plus 110 vision rows including verified-healthy photos labelled
healthy) for a re-run on the standard Unsloth route.

### The premise correction

Before that re-run finished, the comparison that would have justified
it landed — and killed the premise. An Unsloth run on the **regular**
dataset scored **16.0** against the MLX tune's 14.5 on the *same data*.
The problem had never been the data; it was the training route. The
model-specific dataset line was closed the same day (its vision rows
were already banned by the no-vision-rows rule below), and every
subsequent run uses the one shared dataset, with fixes landing in the
same place for every model. The detour still bought two things: the
replay lever (duplicated general-ag rows as anti-forgetting weight)
and a permanent suspicion of "the data is wrong" as a first diagnosis.

### Unsloth run 1 — the balanced one (16.0)

| Model | Pass | Partial | Fail | Weighted | Hard fails | AgXQA |
|---|---|---|---|---|---|---|
| LFM base | 9 | 13 | 6 | 15.5 | 1 | 30/30 |
| LFM tune (MLX route) | 11 | 7 | 10 | 14.5 | 2 | 23/30 raw |
| **LFM tune (Unsloth, regular data)** | **11** | **10** | **7** | **16.0** | 2 | 22/30 raw |

Categories: general ag 57.1 · diagnosis 50.0 · knowledge 65.0 · hemp
production **50.0** — no category under 50, the best hemp-production
score of the field, and the correct VPD calculation its MLX-trained
sibling missed (1.66 kPa vs true ≈ 1.7). Shortcomings, on the record:
two hard-fail diagnosis traps (the interveinal-chlorosis differential;
pest ID given without reading the signs), and seeding rates with the
taught magnitudes but corrupted units ("25–35 kg per acre").

### Fix run (v3) — authored rows against run 1's ledger (17.0)

Run 1's recipe + 56 authored fix rows (text only). Result: 13/8/7,
weighted **17.0**; diagnosis 50.0 → **66.7**, knowledge 65 → **75**,
one hard fail retired (the chlorosis trap became a partial with the
right call). The vision result deserves its own paragraph: mid-bench,
hash-checking revealed **3 of the 4 original photo probes were inside
a training set** — the old vision scores had been flattering everyone.
A fresh 5-photo set (verified absent from every training file) became
the standard, and on it the fix run scored **3.5/5 against run 1's
1.5 and the base's 0.5** — text-side differential training moving
photo interpretation, measured on photos no run had seen.

Shortcomings: general ag regressed 57.1 → 42.9 and hemp production
50 → 25 (a small fix batch taxes what it doesn't target — the same
trade as MiniCPM v4, from the other side); the fertilizer item failed
for the fourth consecutive model; the pest-signs trap did not move.

### The third contender: a 1B vision model (15.0)

A 1B vision-language model from the MiniCPM family, tuned on the same
data by the same recipe: weighted **15.0** (11/8/9), knowledge its best
leg at 75, hemp production 0, fresh photos 1.0/5 with a
single-nutrient hammer (3 of 5 photos called nitrogen). Its real
contribution to the system was accidental: its GGUF export stacked
**three independent converter faults** (renamed tensors, a
config-declared layer with no weights, a constant shift in the norm
weights) that produced the tensor-diff rule now in
`docs/05-pitfalls.md` — and a clean demonstration that a "broken
model" can be a good tune wearing a broken export (the raw merged
weights answered correctly throughout).

### Current iteration — the think-block fix and the dataset rebuild

The iteration that followed produced the case study's most valuable
failure so far, and it wasn't in the data at all. The fix-run model,
loaded in a real chat surface with thinking enabled, wrote its whole
answer **inside the reasoning block and stopped** — the response
channel came back empty. With thinking off it answered fine.

Root cause, found by reading all three models' chat templates: the
LFM template's generation prompt **opens** a think block by default,
and the training pairs had been hand-built (prompt up to the
generation point, completion = the raw answer) — so every answer was
trained *inside* the open block. The other two models escaped for
template reasons of their own: one auto-renders a closed empty think
block before the answer, the other pre-closes it in the generation
prompt. Same dataset family, three outcomes, decided entirely by
template defaults nobody had read. The fix: completions for direct
answers now render `</think>` + answer, and a new batch of 300
authored reasoning rows (every number computed at authoring) trains
genuine brief traces that close and then answer. The bench itself
gained a think-on spot check, because the standard bench runs
thinking-off and was structurally blind to the failure.

The same evening rebuilt the data supply around the lesson the
premise correction taught — one canonical dataset, renders derived
from it:

- **Coverage audits as a routine**: question-side counts found the
  thin spots (light/DLI at 35 rows, CO₂ at 19, water quality at
  4) and two authored gap batches (~640 rows, numbers computed,
  answers re-audited) filled them — including the topics a hemp
  grower can least afford to get wrong (compliance sampling, total
  THC) that the set had nearly ignored.
- **Mining the predecessor project**: 760 rows recovered from the
  earlier model line's training packs after question-diffing and
  screening — 364 off-topic contamination rows rejected (an
  unrelated domain's incident reports, laced through one pack), and
  the leak gate caught 6 evaluation collisions before merge. What
  was imported was chosen for *form*: pattern-first diagnosis,
  commit-and-defend contrastive reads, and anti-overcall rows that
  teach when not to diagnose.

### LFM v4 — the think fix, judged (14.0)

The think-fix run landed and was judged the same night. The fix
itself works: a think-on spot check on the real chat surface shows
reasoning that closes and an answer in the response channel — the
empty-response disease is cured structurally. The bench, however,
scored **14.0 against the fix run's 17.0** — a regression, recorded
as one. What the run bought: hemp production 25% → 50% (the seeding
-rate item finally exact after being taught as a topic in every unit
frame), AgXQA up a point, zero refusals for the third straight
version. What it cost: knowledge 75% → 55%, diagnosis 66.7% → 50%,
fresh-photo reads 3.5 → 1.0 of 5. Three variables had changed at
once — the think render, 300 new think rows, a 166-row authored
batch — so blame cannot be cleanly assigned; the think rows (only
133 unique pairs among the 300 — template repetition acting as
format weighting) are named suspects, and the next run on this line
ablates them rather than assuming. The persistent items failed
again, for the fourth and fifth straight benches: percent read as a
whole number in the fertilizer division, the VPD formula producing
garbage after a correct temperature conversion, a diagnosis whose
prescription contradicted itself. Their fix is no longer "a batch":
high-repetition drills, each row a unique surface, written into the
dataset's next version. Per the ship rule the model repo stays on
the 17.0 build — the author later directed the 14.0 build be
published alongside it anyway, card stating the trade, because the
pair documents the iteration better than either file alone.

### Grounded narration, adopted from a neighbouring project

The same base as the 1B contender carries a published project
(RegeneratusLabs' AUGURY, credited in the dataset README) built on
the opposite premise: the model never answers from memory — retrieval
identifies, a curated database supplies facts, the model narrates
them cited. Their published evidence is the honest kind: held-out
recall statistically indistinguishable from trained recall (a 1B
learns the register, not the facts), and refusal training that cost
a third of multi-turn coherence, so their safety boundary lives in
code instead of weights. What was adopted: a batch of grounded
-narration rows in that format built from this project's own
knowledge base — facts supplied in the prompt, narration citing
them, and anti-fabrication rows that teach the model to say a value
is not in the supplied facts rather than invent one. The suggested
next bench metric, an invented-number rate, comes from the same
source.

### Main v11 — the full-dataset audit

At the author's direction the entire canonical set (16,903 rows)
was audited and repaired. The skeleton was clean — no malformed
rows, no duplicates, no evaluation leaks, no question stating two
conflicting facts, and the wrong-fact pattern scans sampled as
false positives throughout. What the audit did find: a 34-row
templated family answering manure-timing questions with a pure
regulatory punt (the deflection disease in general-agriculture
clothing — dropped, and replaced with substantive answers);
67 answers carrying a raw reasoning block as their prefix
(repaired by stripping to the actual answer); a handful of
off-domain and first-party-operations rows (dropped). Added in the
same pass: the drill batch the v4 verdict prescribed, and 125 new
unique reasoning traces. 17,092 rows; the audit re-run on the
result is all-zero on every fixed class.

### The ruler was wrong: the AgXQA scorer

The category chart showed the tuned vision models "progressively
getting worse" on the extractive-QA leg (30 → 22). Reading every
miss in the raw bench files showed every one was a correct answer
trimmed by a word or two — the scorer demanded the gold string
verbatim inside the output, base models parrot the passage span,
and tuned models answer in their own words. The same 7–8 items
failed for every tune: a cliff at first contact with the data's
style, not progressive decay. The scorer now also credits
either-direction containment and ≥50% content-word recall — room
for variance, deliberately not a rubber stamp (the catastrophic
looped build still fails under it) — and every model was re-scored
from its saved raw outputs: the tuned vision models sit at
28–29 of 30, level with their bases. The harness records both
scores from now on.

The 1B contender's second run (bar: 20.5; v1 scored 15.0) is
training on the mined dataset as this update is written; its
verdict joins this case study when judged.

### MiniCPM-V-4.7 v2 — the 1B line improves, the bar holds (17.5)

The second run on the 1B vision-language contender trained on the
next canonical render (16,841 rows, reasoning rows in the model's
native think form, export through the three documented conversion
fixes and the tensor-diff gate) and scored **17.5 against the first
version's 15.0** — a real gain, and still 3.0 short of the 20.5 bar
the 2B text model set. What the data bought: the fertilizer-math
item that had failed in every prior version of this line is now
exact, worked and self-checked (1,020 ÷ 0.34 = 3,000 kg); the
nitrogen-deficiency and nutrient-burn lead calls landed; diagnosis
rose 55.6% → 72.2% and knowledge 75% → 80%, the strongest knowledge
leg measured at this scale; the held-out photo set doubled to
2.0/5 and the previous version's call-everything-nitrogen failure
disappeared entirely. What it did not buy: hemp production stayed
at 0% — the seeding-rate item came back *more* wrong (150–200 kg/ha
against a taught 25–35) and the photoperiod answer dissolved into
an invented leaf-timing rule; a trap item still drew a single
definitive diagnosis where the correct move is a differential; two
verbatim recall items failed identically in both versions. A
recurring shape worth naming: on photos, the right call now often
arrives with the mechanism stated backwards (a nutrient called
immobile in one clause and said to be pulled from old leaves in the
next) — the label layer is learning faster than the mechanism layer
underneath it, and the next dataset version treats mobility as a
mechanism to drill, not a fact to state. Per the ship rule the repo
moves to v2: it beat its parent, which is the only promotion
criterion this system has ever used.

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
5. The training route is a variable, not a constant: the same data on
   a different stack produced a different model, and blaming the data
   for a route problem cost a day. Isolate the route before
   redesigning the dataset.
6. Document improvements and shortcomings, not just failures — a gain
   bought by a regression is both, and the next run needs to know
   which interventions to repeat as much as which to fix.
7. Every one of those sentences was bought by a written failure.
8. The chat template is part of the training data whether you read
   it or not — read it before building pairs, especially its
   thinking defaults.
9. Document what works with the same rigor as what fails: a
   strength you never wrote down is a strength the next iteration
   can silently spend.
10. When a metric moves uniformly against every tune, suspect the
   ruler before the models — and read the misses before believing
   the movement.
