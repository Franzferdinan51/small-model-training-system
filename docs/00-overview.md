# 00 — Overview: philosophy and the loop

## The problem this system solves

Fine-tuning a small model is easy. Fine-tuning it *monotonically better*
is not. In our case study (a 2B model tuned for hemp agriculture over five
versions), the naive path produced exactly the failures this system exists
to prevent:

- v1 shipped and then **refused to answer questions** in the real chat
  surface, though it answered the same questions fine over a bare API.
- v4 scored about the same as v3 in aggregate while quietly getting
  *worse* at general agriculture (category score 50.0 → 35.7) and picking
  up a hard failure v3 didn't have.
- A vision-language tune trained on a dataset that had lifted its sibling
  model by +7.5 points **lost** a point against its own base — the data
  overwrote knowledge the base already had.

None of these are visible in a training loss curve. All of them are
visible in a fixed bench pack, read carefully, with the failures written
down. That is the whole system.

## The loop

1. **Build data** (`docs/01-data.md`) — merge every pool you have, dedupe
   hard, scrub contaminants, exclude the eval holdout and *verify* the
   exclusion, design the mix deliberately.
2. **Train** (`docs/02-training.md`) — one recipe, changed one variable
   at a time; smoke gates before full runs; runs chained sequentially on
   a single workstation.
3. **Bench** (`docs/03-benching.md`) — the same fixed pack, temperature 0,
   every candidate and its base and the incumbent, plus a tool-context
   probe and an external set.
4. **Judge** — a competent reader reads *every raw answer* and assigns
   pass / partial / fail against a written expectation per item. No
   automated score substitutes for this read.
5. **Document failures** (`docs/04-failures.md`) — every failed or partial
   item gets a ledger entry: the correct answer, what the model actually
   said (quoted), the failure class, the likely cause, and the fix it
   points to.
6. **Author corrections** — the failure list becomes the next dataset's
   authored rows: worked examples, trap reversals, differential-first
   diagnosis rows, replay slices against forgetting.

Then repeat. The ledger compounds; the models are disposable.

## Version discipline

- **A version earns its number by beating its parent on the gate.**
  "Different" is not a version. In the case study, v4 did *not* take the
  crown from v3 (16.5 vs 17.0 weighted, plus a hard fail v3 lacked), so
  v3 stayed the incumbent while v4's data lessons fed v5. v5 earned its
  number at 20.5 vs 17.0 with zero hard fails.
- **The incumbent is the bar, not the base.** Beating the base model
  proves the tune does something; beating the model actually in service
  proves it does something *useful*.
- **Frozen incumbents stay frozen.** Once a version is the known-good
  fallback, its artifacts are never overwritten, re-exported, or
  "cleaned up." Disk is cheaper than a lost fallback.
- **One variable per iteration where you can.** v4 changed the mix
  (domain weighting up, general pool trimmed) and its regression was
  attributable precisely because the recipe didn't change with it.

## The teacher-ceiling rule

> A small student cannot out-know its teacher. Whatever writes your
> correction rows sets the ceiling for what the student learns.

Consequences we run by:

- Bulk paraphrase and volume rows can come from a mid-size local teacher
  model, screened. **Hard corrections — the rows fixing judged failures —
  are authored by the strongest available teacher** (in our runs, the
  operator-agent running the loop, working from source documents).
- **Every number in a correction row is computed at authoring time, not
  recalled.** Our VPD (vapour-pressure deficit) rows run the Tetens
  formula in the build script itself; the fertilizer rows do the division
  in code and include a check line. A recalled number in a training row
  is a future bench failure with extra steps.
- Facts are grounded in a curated knowledge base, not in the teacher's
  general memory. The 44 pest-and-disease correction rows in the case
  study were written from the project's own pest/disease reference files,
  read cover to cover first.

## What the system is not

- Not a hyperparameter search. The recipe barely moves; the *data* is
  the lever.
- Not an eval framework. The bench is deliberately small (28 items) and
  deep (human-judged) rather than large and shallow.
- Not a guarantee. It is a discipline for making each run's outcome —
  good or bad — convert into the next run's improvement instead of into
  folklore.
