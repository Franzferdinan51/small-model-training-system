# 01 — Data: building the dataset

The dataset is where versions are won. This is the build method, in the
order `tools/build_dataset.py` performs it.

## 1. Merge every pool, then dedupe hard

Small projects accumulate row pools: earlier dataset versions, distilled
batches, patch rows, mined logs. Merge them all, then dedupe by
**normalized first user turn** (lowercase, strip everything but
`[a-z0-9 ]`, collapse whitespace), keeping the row with the **longest
answer**; break ties toward the newest source.

Case-study numbers (v5 build): 58,496 rows in → **42,609 duplicates
dropped** → 15,345 unique rows before authored corrections. The pools had
been re-merged so many times that nearly three quarters of the union was
the same questions wearing different clothes. Total row count is a vanity
metric; unique-question count is the real one.

**Re-check the domain share after dedupe.** Dedupe can silently undo an
intended weighting (in the v5 build the keyword-classified domain share
of the final set measured 5.5% — the dedupe had kept general rows over
domain rows wherever the general answer was longer). Measure the mix on
the *output*, not the inputs, and restore weighting after dedupe if the
design calls for it.

## 2. Scrub contaminants before anything else

Merged pools carry foreign rows: other domains' data, operations logs,
test fixtures. In our pools the scrub caught **482 rows**, including
cyber-security log rows with IP addresses and password-shaped fields, and
operations rows naming the operator. Rules:

- A denylist of substrings (infrastructure names, private names, network
  prefixes) + a regex for credential-shaped fields (`\bpassword\b` etc.).
- Scrub on the **raw line**, before parsing — a malformed row shouldn't
  get to leak through a parse failure.
- Count what the scrub dropped and print it in the build report. A scrub
  that drops zero rows on a merged pool is a scrub that isn't running.

This same scrub is your pre-publish gate (`docs/06-publishing.md`).

## 3. Holdout exclusion — and verify it

- Keep a held-out eval set (ours: 299 rows) that training never sees.
- Ban holdout rows from training by the same normalized-first-turn key —
  **near-duplicates leak too**: in the v5 build, 60 training rows were
  dropped because their question matched a holdout question even though
  the rows weren't byte-identical. (An earlier audit found 15 holdout
  twins had leaked into a training pool via duplicate prompts.)
- After the build, run the leak check as a separate assertion over the
  output file and print the count. Target: **0**, verified, not assumed.
  The LFM dataset build reports `holdout_leaks: 0` the same way.
- **Run the check on the final rendered file, against every protected
  set** — every bench pack *and* the eval, not just the holdout. The
  weather line's check ran on the canonical questions, before
  rendering, against one pack, exact matches only — and a fix pack
  later carried three verbatim bench items into training, each
  rendered three times (case study: weather). The rendered file is
  the artifact the model actually trains on; check that.
- Define near-duplicate so it survives templated data: same question
  shape **and the same numeric values**. Drills generated from one
  template with different numbers are legitimate siblings — a naive
  similarity threshold flags thousands of them and teaches the
  operator to ignore the gate. Same shape with the same values is
  the same item wearing a different sentence, and it goes out.

## 4. Design the mix, don't inherit it

Lessons paid for in the case study:

- **Domain weighting works and costs.** v4 doubled the domain share
  (cannabis rows weighted ×2 to 25.7% of 12,787) and trimmed the general
  pool (an 8,704-row general-agriculture set halved to 4,352). Result:
  best domain diagnosis of its generation (category 42 → 67 in the
  failure log's run) and the *worst* general-agriculture score. The tunes
  buy domain skill with general skill unless you defend the general side.
- **Anti-forgetting replay.** When a base model already knows a lot, the
  tune's job is partly *not erasing* it. Our vision-model dataset added a
  **2,000-row replay slice**: general rows from the core set, repeated
  once, so the model sees them twice per epoch. (We used replay because
  dedupe had already absorbed every unique question in the family — there
  was no unused reservoir to draw fresh general rows from. Check whether
  you have one before reaching for replay.)
- **Per-model datasets are real.** The same v5 dataset lifted a
  knowledge-poor base by +7.5 weighted points and cost a knowledge-richer
  vision base −1.0, mostly by overwriting its general knowledge and its
  habit of reasoning step-by-step out loud. A dataset is a prescription
  for a specific patient's gaps. Diagnose the base first (bench it!),
  then build.

## 5. Authored rows — the patterns that fix failures

Authored rows are written by the strongest available teacher
(`docs/00-overview.md`, teacher-ceiling rule), grounded in source
documents, with all numbers computed in the build script. The patterns
that worked:

- **Worked calculation examples, many surface forms.** A method taught
  once does not generalize: our model learned a VPD method from
  correction rows and still produced ~22 kPa on a new temperature/RH
  combination (true value ≈ 1.7 kPa). The next dataset carried **12 VPD
  worked examples** across 72–84 °F × 40–70% RH, each showing the Tetens
  steps and a verdict against the target bands; **8 worked fertilizer
  rows** (rate × area ÷ nutrient fraction, with a check line); **6 unit
  conversions**. Use *different numbers from your bench items* — authored
  rows that mirror bench questions are contamination, not teaching.
- **Contrast rows for flipped facts.** Single-source recall inverts
  under pressure (fiber vs grain seeding rates; mobile vs immobile
  nutrients; which side of a legal threshold is which). Write the
  contrast *inside one answer*: "Fiber hemp: 25–35 kg/ha. Grain hemp
  runs much lower, 15–25 kg/ha, because…" Both directions, every time.
- **Trap reversals.** For each known wrong attractor, a row whose
  question walks into the trap and whose answer reverses it explicitly:
  "Does THC turn into THCA when heated? — It's the other way around…"
- **Differential-first diagnosis rows.** Never teach a flat
  symptom→label map for lookalike problems. Each diagnosis row names the
  lead candidates, the **discriminator** (what observation separates
  them), and the confirmation step. Example shape: white specks on leaf
  undersides → spider mites vs thrips vs mildew, separated by loupe
  check / droppings / whether it rubs off. Symptom *position* is a
  first-class discriminator (old leaves vs new growth separates mobile
  from immobile nutrients).
- **Healthy-reference vision rows.** Vision tunes false-alarm: ours
  invented mold on a photograph of healthy plants and advised stopping
  the grow. Counter it with reference photos of *healthy* subjects,
  labelled healthy with "change nothing" as the correct action, in the
  same format and proportion style as the problem rows. Our vision set:
  110 rows — deficiency photos capped at 6 per nutrient (10 nutrients),
  all pest/disease/stress singles, healthy references, plus 4 of our own
  grow-camera photos of verified-healthy plants labelled healthy.
- **Refusal/unknown rows.** For quantities your sources don't cover,
  teach the model to say so rather than invent a number.

## 6. Coverage audit before training

- List every topic the model must handle; count distinct phrasings/cases
  per topic. A topic with one phrasing is uncovered — fill it or declare
  it out of scope.
- Count image rows separately from text rows in the manifest, and plan
  to check photo identification *per problem type*, not as one aggregate.
- Record in the build report: rows in per source, dupes dropped, scrubbed
  dropped, holdout dropped, final rows, domain share, kept-by-source.
  The report is how a later session (or a reader) can tell what the set
  actually is.
