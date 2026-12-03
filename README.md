# The Failure-Driven Training Loop

A field guide, agent skills, and reusable tools for training small domain
models (1–3B) that actually improve version over version — built around one
conviction:

> **The failures are the work orders. Every run's job is to produce a
> detailed, honest list of what the model still gets wrong; the next
> dataset is built from that list.**

This is not a model release and contains no weights and no training data.
It is the *system* we run: how we build datasets, train, bench on a fixed
pack, read every failure, author correction rows, and retrain — plus a
complete worked case study (a hemp-agriculture model family: five text
versions, a four-tune vision-language line, a 1B contender, a
weight-surgery experiment, and a chat-template failure that taught the
loop its most valuable lesson) with real scoreboards, real errors, and
real fixes.

## The loop

```
        ┌──────────────────────────────────────────────────────┐
        │                                                      │
        ▼                                                      │
  1. BUILD DATA ──► 2. TRAIN ──► 3. BENCH (fixed pack, temp 0) │
   dedupe, scrub,      LoRA,        pass/partial/fail,          │
   holdout leak-       smoke gates, hard fails, tool-context    │
   checked, mix        chained runs probe, external set         │
   balanced                                             │       │
                                                        ▼       │
  6. AUTHOR CORRECTIONS ◄── 5. DOCUMENT FAILURES ◄── 4. JUDGE   │
   worked examples,          per item: quote, class,  read EVERY│
   trap reversals,           cause, fix — in a        raw answer│
   differential rows,        permanent ledger         personally│
   replay slices                                                │
        │                                                      │
        └──── version earns its number only by beating ────────┘
              its parent on the same gate
```

## Who this is for

- Anyone fine-tuning small open models for a specific domain (support,
  diagnostics, field knowledge, classification-with-explanations) on one
  workstation.
- Agent operators: the `skills/` folder is written to be loaded by an AI
  agent running the loop, not just read by a human.
- Anyone whose v2 came out *worse* than v1 and who wants a discipline
  that catches that before shipping.

## Repo map

| Path | What |
|---|---|
| `docs/00-overview.md` | Philosophy, the loop, version discipline, the teacher-ceiling rule |
| `docs/01-data.md` | Dataset building: dedupe, scrub, holdout leak checks, mix design, authored-row patterns |
| `docs/02-training.md` | The recipe and launcher discipline: LoRA config, smoke gates, disk budgeting, chained runs |
| `docs/03-benching.md` | Bench design: fixed pack, weighted scoring, hard fails, tool-context probe, judged reads |
| `docs/04-failures.md` | The failure documentation standard + taxonomy with real examples |
| `docs/05-pitfalls.md` | Operational problems we actually hit, generalized |
| `docs/06-publishing.md` | Release discipline: scrub-before-publish, hash verification, honest model cards |
| `case-study/hemp-agri.md` | The worked example: every version, every scoreboard, what changed and why |
| `case-study/bench-pack.json` | The exact 28-item bench pack behind every score in the case study |
| `case-study/what-works.md` | The positive record: verified strengths and the process routes that proved out |
| `skills/` | Three agent skills: diagnostic-domain training, the failure ledger, the bench gate |
| `tools/` | Runnable templates: dataset builder, training launcher, bench runner, charts, run chaining |

## Where the case study stands

- **Text line:** v5 is the champion at **20.5 / 28** judged (base: 13.0) —
  the version that merged every pool and trained on authored corrections.
- **Vision line:** the fix run (v3, **17.0**) is the incumbent; its
  successor cured a thinking-mode failure at the training-data level and
  regressed to 14.0 doing it — both are published, card stating the trade.
- **The dataset** behind all of it is at v11 (17,092 rows) after a
  full-row audit; the canonical-set-plus-derived-renders structure, the
  grounded-narration batch adopted from a neighbouring project, and the
  bench-scorer fix are all written up in the case study.
- One run (the 1B contender's second) is still in flight; its verdict
  joins the case study when judged.

## Quickstart

1. Read `docs/00-overview.md` and `case-study/hemp-agri.md` — the system
   and its proof, in that order.
2. Copy `tools/build_dataset.py` and point it at your row pools; it
   dedupes, scrubs, excludes your eval holdout, and prints a mix report.
3. Adapt `tools/launch_template.py` to your base model. Run its smoke
   gate before any full run.
4. Build a bench pack (30 items is enough to start) in the format
   `tools/bench_run_template.py` reads, and bench the *base* model first.
   You need the baseline before any tune means anything.
5. Start your failure ledger on day one (`skills/failure-ledger/`). The
   ledger is the asset; models are replaceable.

## Ground rules the whole system rests on

- **One fixed bench pack, every version, temperature 0.** A version earns
  its number only by beating its parent head-to-head on the same gate.
- **A human-grade judge reads every raw answer.** Aggregate scores alone
  ship backwards diagnoses and confident fake formulas.
- **Corrections are authored, not scraped.** The strongest available
  teacher writes them, with every number *computed* at authoring time —
  a small student cannot out-know its teacher.
- **Document failures in detail or don't bother running the bench.** The
  standard is in `docs/04-failures.md`.
- **Never swap files under a working model's name** before load-testing
  the replacement under a scratch name. (Learned the hard way; see
  `docs/05-pitfalls.md`.)
- **Read the model's chat template before building training pairs** —
  its defaults (especially around thinking blocks) are part of your
  training data whether you read them or not.
- **Document what works with the same rigor as what fails** — a strength
  you never wrote down is one the next iteration can silently spend.
- **When a metric moves uniformly against every tune, suspect the
  ruler before the models** — and read the misses before believing
  the movement.

## License

MIT — see `LICENSE`.
