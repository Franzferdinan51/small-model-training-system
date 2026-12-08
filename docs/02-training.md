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

## Fighting early overfitting — the levers, in the order to pull them

The recurring shape on our small-model LoRA runs (weather line,
2026-12-07, three consecutive runs): held-out eval bottoms at
25–50% of the run (~0.96) and rises while train loss keeps falling.
Researched against Unsloth's docs, HF PEFT/TRL, and the merging
literature the same day; this is what survived contact with both.

- **The minimum arrives while LR is still hot.** On a 625-step
  cosine, the eval minimum at ~step 155 still sits at ≈8.5e-5 of a
  1e-4 peak — the memorization phase runs at near-peak learning
  rate. Either cap the run (~300 steps) with the cosine re-anchored
  to the cap so LR decays into the sweet spot, or wire early
  stopping — not both blindly, and never a long schedule "to see if
  it comes back" (see Mid-run eval checks).
- **Early stopping has a mechanical trap:** HF's
  EarlyStoppingCallback can only fire at a save step, so
  `eval_steps` must equal `save_steps` (we use 25/25, patience 3)
  or the stop lands late. Verify after the first stopped run that
  the saved adapter's step matches the eval-minimum step — whether
  the harness also loads the best checkpoint at end is
  vendor-specific and was not confirmable from Unsloth's docs.
- **Rank/alpha is the aggressive corner, not a detail.** Unsloth's
  LoRA guide: r 16 or 32, alpha = r or 2r, alpha/r ≥ 1; "too large
  can cause overfitting." Our r32/alpha64 (scale 2.0) is the most
  aggressive documented corner. Default new runs to **r16/alpha32**
  and treat r32/alpha64 as a deliberate escalation, not a default.
- **Alpha scaling is a free post-hoc experiment** (Unsloth,
  documented): halving alpha is functionally a 50/50 blend of the
  tuned model with the base. Bench the best checkpoint at 0.5× and
  0.75× alpha and as a base blend before spending another run.
- **rsLoRA is a trap at high alpha:** its scaling is alpha/√r, so
  flipping it on at alpha 64 / r 32 raises the effective scale from
  2 to ≈11.3 (~5.7×). If rsLoRA is ever used, alpha drops to ~6–11.
  It is a high-rank stability tool, not a regularizer.
- **The small knobs:** weight_decay 0.01 (Unsloth's recommended
  floor); LoRA dropout 0.05 when overfitting is observed (their
  docs are conflicted — "not that useful" for short runs, but the
  overfitting checklist says raise it; it costs the optimized
  kernel); warmup 5–10% of the *shortened* horizon; effective batch
  16 is already their recommended value. Unsloth's own overfit
  marker: train loss below ~0.2.
- **Checkpoint souping is principled, cheap, and unproven here.**
  Average the full merged weights of one run's best-eval
  checkpoints (greedy: add a checkpoint only if held-out eval
  improves). Averaging raw LoRA A/B factors is NOT the same as
  averaging ΔW — merge to full weights first. Select the soup on
  eval loss, never on a small bench: at 85 items one item ≈ 1.2
  points, so bench-selected soups overfit the bench. No source
  directly tests souping checkpoints that straddle an eval valley;
  treat it as an experiment with an eval gate, not a known win.
- **NEFTune is not adopted:** real gains in TRL text SFT
  (noise alpha ~5), but it is a code-path option, not an Unsloth
  Studio field, and its engagement on VLMs in Unsloth's stack is
  unverified (a zoo PR shows it previously refused to take effect
  on a VLM path). A null result there would prove nothing.
- **Audit before assuming format defects:** a Qwen3.5 forum
  diagnosis blames truncated completions at max_len and mixed
  think-format. Cheap check: tokenize a sample of the actual render
  and count rows over the cap. Our weather render: 1% over 1024 —
  not our problem. Run the audit; don't cargo-cult the fix.
- **Qwen3.5 specifics (Unsloth's model guide):** BF16 LoRA, not
  QLoRA (abnormal quantization error on this family); keep ≥75%
  reasoning-style examples to preserve reasoning; and verify the
  trainer is not silently training tied embeddings/lm_head
  (modules_to_save) — a community Qwen3.5 run called that setting
  "the load-bearing fix." If embeddings train, pin
  embedding_learning_rate far below the main LR.

Sources: unsloth.ai/docs LoRA hyperparameters guide + Qwen3.5
fine-tune guide + vision fine-tuning guide; HF Transformers
callbacks docs (early stopping mechanics); HF TRL SFT trainer
(NEFTune); PEFT adapter-combination docs; Wortsman et al., Model
Soups. Full research report: weather project,
results/research-overfitting-2026-12-07.md.

## Completion masking — verify the masker, don't trust the flag

The recipe's loss is completion-only, but that is a *claim about the
trainer*, not a fact. Unsloth issue #3041 documents completions-only
masking silently broken in some builds — the run trains on prompt
tokens too and overfits before epoch 1, with nothing in the log to
say so.

Rule: **before trusting `train_on_completions` on any config, verify
the masker on sampled cases for that config** — render rows through
the actual installed backend, inspect the labels on sampled cases,
and confirm prompt tokens are masked and completion tokens are not.
Per config, not once per project: a backend update re-opens the
question. Weather line, 2026-12-07: installed-MLX completion masking
passed **183 sampled cases for each config** before the v19/v20 runs
were allowed to rely on it.

## The review partner — Codex collaboration (standing order)

Since 2026-12-07, dataset, builder, and procedure reviews and fix
passes on **all training loops** are routed through Codex (the
operator's ChatGPT Plus CLI) as a standing review/fix partner —
cheapest adequate model, low-to-medium effort — until the Plus month
lapses (~2027-01-07). The division of labour is the point:

- Codex reviews and patches; **the operator-agent verifies its
  output on the real files before anything is used** — hashes,
  counts, and gate re-runs, not a read of the diff summary.
- The joint review this arrangement produced in its first evening is
  the source of the contamination-gate loader rule and the
  single-source fact tables in `docs/01-data.md`, the bench-harness
  repair rules in `docs/03-benching.md`, and the masking check above.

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
