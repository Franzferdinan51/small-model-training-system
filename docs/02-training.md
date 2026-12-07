# 02 — Training: recipe and launcher discipline

## The route

We train in **Unsloth** (its Studio trainer on an Apple Silicon
workstation; on that platform VLMs load through an MLX backend under
Unsloth's own trainer). One route, used every run, so outcomes are
comparable. Switching training stacks mid-project confounds every
comparison downstream of it — we know because an early vision tune ran on
a different stack (a community MLX fork) and its result can never be
cleanly separated from the stack difference.

## The recipe (all case-study runs)

| Knob | Value |
|---|---|
| Method | LoRA on the language model |
| Rank / alpha / dropout | r=32, alpha=64, dropout 0 |
| Targets | attention q/k/v/o + MLP gate/up/down |
| Precision | BF16 (no 4-bit load) |
| LR / schedule | 2e-4, cosine, warmup 40 steps |
| Weight decay | 0.01 |
| Batch | 4 × accumulation 4 = effective 16 |
| Epochs | 2 |
| Seed | 3407 (fixed across the project) |
| Loss | **completion-only** (prompt tokens masked) |
| Max length | 2048 |
| Save / eval | every 250 steps |

For vision-language tunes: **the vision tower and projector stay
frozen**; only the language side trains (`finetune_vision_layers=False`).
Vision ability "falls in line" — the frozen tower already knows how to
see; the language side learns the domain. Our LFM tune trained 32.94M of
1,918M parameters (1.72%) this way and its photo reads survived intact.

We go one step further: **no vision rows in the training data at all.**
Photo-answer failures turned out to be language/reasoning failures —
the frozen tower delivered the same features before and after tuning;
what changed was the language model's interpretation of them. Text-side
differential training (mobility rules, signs-then-call diagnosis)
measurably improved photo reads on a held-out photo set without a
single image in the training file. Eyes come with the model; knowledge
is what training adds.

## Data format: prompt/completion through the model's own template

- Convert each row to a prompt/completion pair: render the user turns
  through **the model's own chat template** with
  `add_generation_prompt=True`; the completion is the answer plus the
  model's own end-of-turn token. Never hardcode another model's template
  or EOS — the V-model launcher in `tools/` reads the EOS from the
  tokenizer it loaded.
- Vision rows carry an `image` path beside the pair, and the prompt is
  rendered with an image content part so the template emits its vision
  tokens.
- Hold out ~200 rows as eval with the same seeded shuffle every run.

## Launcher discipline

`tools/launch_template.py` generalizes our production launchers. The
non-negotiables baked into it:

1. **`if __name__ == "__main__":` guard, always.** Training backends
   spawn worker processes that re-import the launcher module; unguarded
   top-level code re-runs in the child and the run dies (or worse, sits
   as a zombie "running" row with no worker).
2. **Smoke gates before full runs.** The launcher first trains 2 steps
   on a small slice (ours: 12 text + 4 vision rows). Gates, in order:
   - *Model load* — if the loader doesn't know a brand-new architecture,
     fail loudly with a distinct marker and stop. No silent fallback to
     a different training route.
   - *Vision schema* — if the trainer rejects the vision-row format,
     log `VISION_ROWS_DROPPED` and run text-only rather than dying. The
     comparison the run exists for survives; the dropped rows become a
     documented failure (`docs/04-failures.md`), not a footnote.
3. **Assert what trained.** After applying LoRA, verify the trainable
   parameter count and that **zero vision/projector parameters are
   trainable**. Introspect backend-agnostically — object shapes differ
   across backends, and a check that assumes one backend's API will
   crash on the other's (ours did).
4. **A DONE marker ends the log.** The launcher prints a unique
   completion token (e.g. `RUN_DONE`) only after the final save. Chain
   scripts and humans both key on it; "process exited" is not "run
   succeeded."
5. **stdout is block-buffered under nohup.** Step lines flush in chunks;
   judge progress by **checkpoints on disk**, never by the log tail.

## Checkpoint disk budgeting — do the arithmetic first

- **Verify which unit the save interval counts in.** Trainers differ:
  one stack we used counted *micro-steps*, not optimizer steps — a
  planned ~4 GB of checkpoints became ~11 GB (1.03 GB every ~6 minutes)
  and the run died at optimizer step 357 of 498 when the disk hit 100%.
- Budget: `checkpoint size × expected save count`, with **≥2× margin**
  against free disk, confirmed from the *first* save's actual size and
  spacing early in the run — not from the plan.
- Delete optimizer/scheduler state from finished runs you keep; keep
  adapters and the final export. (Our post-project cleanup freed ~38 GB
  this way while keeping every shippable artifact.)

## Mid-run eval checks — watch the curve while it can still change the ending

- Wire a disjoint eval (see `03-benching.md`) and read its series
  **during** the run, not after: every monitoring pass (~10 minutes)
  reads the newest checkpoint's trainer state and tracks
  first / minimum / current eval loss.
- Flag the U-turn mechanically: eval up **≥0.08 above its minimum
  across 2 consecutive eval points** means the run has stopped
  generalizing. Surface it to the owner immediately — minimum step
  and value, current value, steps remaining — with the stop/keep
  choice. Don't wait for the run to finish to mention it.
- An early stop loses nothing when checkpoints save every ~50 steps
  and are never deleted: the gate benches the checkpoints bracketing
  the eval minimum, not the final one. A stopped run's mid
  checkpoints are the product; the tail was only memorization
  pressure.
- Case evidence (weather line, 2026-12-07): one run's eval bottomed
  at step 150 of 630 (0.959) and climbed to 1.165 by step 450 while
  train loss sat flat and low — the owner caught it by eye at step
  ~468 and stopped it at 513. The check exists so the system catches
  the turn at ~step 250 instead of the owner catching it at 468.
- The cosine tail is not a rescue: in every run on record, the
  late-LR-decay recovery never beat the mid-run minimum. Never let
  a run finish "to see if it comes back" — it doesn't.

## Long rows will crash a VLM trainer mid-run — filter up front

One MLX vision run died at iteration 1,270 of 7,622 with
`ValueError: VLM row has no completion tokens within max_seq_length=2048`:
5 rows in a 15,246-row set had 4,600–5,900-token prompts, leaving no room
for the completion. Fix: tokenize the dataset with the model's own
tokenizer before launch and drop (and count) rows whose prompt +
completion can't fit. Five rows cost us a run each time we skipped this.

Relatedly, that fork's optimizer was built with a default iteration
count before the epochs→iterations resolution, so warmup (40) exceeded
the first run's total updates (25) and it crashed in ~30 seconds. If you
must pass epochs, also pass the resolved iteration count explicitly.

## Chained runs on one machine

One workstation trains one run at a time. We chain sequentially instead
of supervising: a small shell script waits for the previous run's PID to
exit, checks its log for the DONE marker, and only then launches the
next run (`tools/chain_runs.sh`). If the marker is missing it aborts the
chain loudly — a crashed run never gets a successor launched on top of
its mess, and a human decides. The chain *only waits*; it never kills,
restarts, or otherwise touches the running job.

## Reference points from the case study

- Text tune (2B, 15,446 rows): 1,932 steps, eval loss 1.674 → 1.551,
  peak memory 8.6 GB.
- Vision tune (2B VL, 15,241 rows, different stack): 7,620 iterations,
  final validation loss 1.710, peak 18.2 GB — and it crashed twice before
  completing (above), which is part of why the route rule exists.
- A run that collides with other memory-hungry work dies ugly (one of
  ours was OOM-killed at step 851 of 1,910 by a co-resident workload).
  Before a long run, free the machine; during it, run nothing else heavy.
