# What works — the case study's positive record

Companion to the failure ledger (standard: `docs/04-failures.md`).
Everything here was verified on a bench or in production use; when
an entry regresses it moves to the ledger, annotated in both places.

## Model strengths worth protecting

- **The text line's knowledge floor**: 85–90% weighted knowledge
  across four consecutive versions — tuning changed many things and
  never broke it. Rehearsed deliberately in every later mix.
- **Authored correction rows stick**: 101 hand-written rows fixed
  seven named failures outright in one version (fertilizer math,
  unit conversion, a pesticide dose, a pest identification), and the
  fixes held at the next bench.
- **Worked examples teach method, recall rows teach facts**: a VPD
  calculation produced correctly on fresh numbers after Tetens
  worked examples entered the data.
- **Small targeted fix batches move the targeted leg**: 56 rows
  took one model's diagnosis leg from 50.0 to 66.7 weighted and its
  knowledge leg from 65 to 75 in a single run.
- **Text-only training transfers to photos**: the best fresh-photo
  score in the family (3.5/5) came from a model whose vision tower
  was never trained — the knowledge was the bottleneck, not the
  eyes. (The standing rule: fix photo answers with text data.)
- **A 1B model can carry real knowledge**: the smallest contender's
  knowledge leg scored 75% — its failures were production facts and
  photo interpretation, not comprehension.
- **Template-shaped training behaves on the surface**: models whose
  pairs respected the chat template's think-block shape answered
  correctly with thinking on; the one line that bypassed its
  template is the one that broke.

## Process routes that proved out

- **One trainer, end-to-end**: a single training stack ran three
  model families clean (load gate → adapters → merge) after an
  alternative route failed repeatedly. Route stability is a feature.
- **Bench the shipped artifact**: benchmarks run against the exact
  quantized file that ships, hash-verified — scores describe what
  the user actually loads.
- **Tensor-diff gate for new architectures**: the first conversion
  of a new architecture gets a tensor-level diff against the
  official build before any bench (born from a triple converter
  fault; see `docs/05-pitfalls.md`).
- **The leak gate**: question-diffing imports against the held-out
  evaluation set caught real collisions (6 in one mining import)
  before they could contaminate training.
- **Contamination screening**: topic screens rejected hundreds of
  off-domain rows from a predecessor project's packs before import.
- **Fresh evaluation photos only**: hash-verified absent from every
  training set. The earlier set flattered every model — 3 of its 4
  photos were in a training set.
- **The loop itself**: bench → read every failure → author rows
  against named failures → retrain → re-bench → document all three
  (failures, shortcomings, improvements). Every gain in the case
  study came through it; none came from scale.
