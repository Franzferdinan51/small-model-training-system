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
complete worked case studies (a hemp-agriculture model family, five text
versions, one vision-language tune, and a weight-surgery experiment; and
a weather model line with a five-leg deployment gate) with
real scoreboards, real errors, and real fixes.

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
| `case-study/weather.md` | The second worked example: a live-data domain, a five-leg gate, tool loss, a dead eval, and a contamination catch |
| `skills/` | Three agent skills: diagnostic-domain training, the failure ledger, the bench gate |
| `tools/` | Runnable templates: dataset builder, training launcher, bench runner, charts, run chaining |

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

## License

MIT — see `LICENSE`.
