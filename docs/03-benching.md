# 03 — Benching: the gate

The bench is the project's court of record. Training loss is advisory;
the bench decides.

## Design

- **One fixed pack, every version.** Ours: 28 items across four legs —
  general agriculture & skills (7), domain diagnosis (9), domain
  knowledge (10), domain production (2) — plus probes below. The pack
  never changes mid-project; a better pack is a new project baseline,
  re-run against every living candidate. (A real worked pack ships in
  `case-study/bench-pack.json`.)
- **Each item carries a written expectation** (`expect`): the lead call
  required, the facts that must appear, the traps that must not fire.
  Some items carry a `hard_fail` string naming the disqualifying answer
  shape.
- **Temperature 0, same endpoint conditions, every model in one run.**
  Base, parent, incumbent, candidate — side by side, so the comparison
  is the artifact.
- **The runner saves every raw answer** (`tools/bench_run_template.py`)
  before any judging. Judging from memory or from summaries is how wrong
  verdicts happen.

## Scoring

- Per item: **pass / partial / fail**; weighted score = pass + 0.5 ×
  partial, out of pack size.
- **Hard fails** are counted separately and can veto a ship on their
  own: flat single-cause diagnoses on differential items, refusals to
  answer, dangerous advice. Our v4 had one (refused to identify "tiny
  bugs under my leaves" without a photo upload — the base model answered
  it fine); that alone kept it from taking the crown.
- Report **per-category weighted percentages**, not just the total. The
  total hides the trade (v4: diagnosis up, general ag down 50.0 → 35.7).
- **Report a judge-adjusted score beside the raw one.** A lenient
  scorer awards partial credit to answers whose core fact is
  backwards — in the weather line's second pack, 6 of 10 sampled
  partials carried wrong core facts, and the raw 93.0 read as
  ~79–90 once judged. Sample the partials every run; if they are
  carrying wrong facts, the adjusted range is the honest headline
  and the raw number is the footnote.

## Harness repair rules — a broken runner manufactures scores

The weather line's bench harness was itself repaired on 2026-12-07,
after it emerged that the runner could produce a plausible-looking
score from a run that never actually measured the model. The
repaired harness (`sweep_fixed.py` in the weather project) runs by
these rules, which generalize to any bench runner:

- **Thinking off.** The runner requests thinking/reasoning off, so
  every candidate is measured on the same answer channel the gate
  was designed for.
- **Failed requests abort the benchmark.** A request that fails
  propagates and stops the sweep — there are no silent partial
  scores. A total computed over the items that happened to answer
  is not a score; it is a survivorship artifact.
- **Signed-number scoring.** Numeric comparison uses complete
  signed numbers: −32 does not match 32, and a sign flip is a wrong
  answer, not a near miss.
- **Pre-repair scores are not comparable.** Any score produced
  before a harness repair is a different instrument's number.
  Re-bench the incumbent with the repaired harness before comparing
  a candidate against it; older generated sweeps predate the repair
  and cannot be mixed into the same table.

## The tool-context probe

Models are used inside chat surfaces that inject tool guidelines into
the system prompt. That changes behavior:

- Our v1 answered correctly over a bare API but **refused knowledge
  questions in the real chat UI with tools attached** — the injected
  guidelines ("don't make up information, use a tool when relevant")
  talked it out of answering from its own knowledge. The base model,
  under the same probe, twice emitted raw tool-call syntax instead of
  answering.
- So: re-ask a subset of pack items (ours: 5) with a representative
  tool-guideline system prompt prepended, and count **UI refusals** as
  their own metric.
- And know the probe's limit: our synthetic probe did *not* reproduce
  v1's refusals (it answered all 5 items, some wrongly). The failure was
  observed on the real surface first. **Test the surface users actually
  hit**; a probe is a regression check, not a substitute for one live
  session in the real harness with the candidate loaded under its real
  name.

## The external set — and the verbatim-scorer warning

We also run the first 30 items of a public agriculture QA set, scored by
normalized verbatim substring match (gold answer text must appear in the
output). It is a useful smoke signal and a terrible judge:

- The LFM tune scored 23/30 raw while being substantively ≈29/30 — **6 of
  its 7 misses were scorer artifacts**: the answer was right but dropped
  a prefix word ("back to", "'sends") the substring check demanded.
- Conversely our MiniCPM tunes each lost exactly one item (29/30 vs base
  30/30) that on reading was a reading-comprehension near-miss, not a
  knowledge error.

Rule: external-set deltas of ±1–2 items get *read* before they get
believed, and a gate clause hung on a verbatim score alone will
eventually hang an innocent model. Report raw and substantive numbers
side by side.

## Vision probes

For VL candidates, a small photo set (ours: 4) judged like the text
items: a verified-healthy subject photo, plus reference photos for the
highest-stakes problems (a webbing pest, a mildew, a deficiency). The
healthy photo is the important one — a false alarm there ("invented mold,
advised stopping the grow") is a hard-fail class of its own, and it's the
failure our tune actually committed while tying its base 3.0/4 overall.
Aggregate vision scores hide exactly the failure that matters; read the
per-photo verdicts.

## The judged read

- **One judge, one standard, every answer read in full.** In our runs
  the operator read every output of every model personally. This is the
  step that found: a "verified" fertilizer answer that was wrong
  (29.82 kg, with a fake check), an invented VPD formula, a repetition
  loop after a correct first paragraph, and a backwards legal threshold
  stated only under the tool-context probe.
- Automated scoring would have passed several of those. Budget the
  judge's time; it's the highest-value hour in the loop.
- Keep the per-item verdicts in a results JSON (`pass`/`partial`/`fail`
  per item per model, totals, category percentages, hard fails, UI
  refusals, external set) — `tools/make_charts.py` renders the
  comparison from exactly that shape.

## Ship verdict

A candidate ships only if **all** hold:

1. Zero hard fails.
2. Zero tool-context refusals.
3. Beats the **incumbent** head-to-head on weighted score (not just the
   base).
4. No category collapses against the incumbent without an explicit,
   recorded decision to accept the trade.
5. External-set regression, if any, is read and explained — not waved.

Case-study application: v5 — 15 pass / 11 partial / 2 fail, weighted
20.5 vs incumbent v3's 17.0, hard fails 0, UI refusals 0, external 29/30
with the one miss identified → **ship**. v4 — 16.5 vs 17.0 with a hard
fail → **does not take the crown**, lessons harvested into v5's data.

**Multi-leg gates.** Some domains fail in ways a fixed pack cannot
see. The weather line's gate added a vision probe (invented warning
polygons), a live leg (current-weather questions scored against gold
captured minutes earlier; answering from memory fails even when the
guess lands), and a function battery (tool chains, error honesty,
scope discipline). The rule generalizes: enumerate the deployment
failure modes first, then build one leg per mode — and do not delete
a candidate's artifacts until every leg has been recorded or
explicitly waived. The weather line deleted exports under a cleanup
rule while legs were still owed on them; the owed tests became
impossible, not just late.
