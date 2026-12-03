# 04 — Failures: the documentation standard and taxonomy

The failure ledger is the project's memory. Scores tell you a run
happened; the ledger tells the next run what to fix. This is the
standard we hold every entry to, and the taxonomy it produced.

## The standard

Failures are documented so the NEXT run can be improved by them, not
just scored. Every bench and every training run gets a ledger entry
with:

**Per failed or partial bench item:**

- Item id + the question (short form)
- What the correct answer is (the fact / number / method)
- What the model actually said (**quote the wrong part**, not a
  paraphrase)
- Failure class: knowledge gap / reasoning break / arithmetic / format
  or refusal / vision misread / **dangerous advice** (flagged
  separately, always)
- Likely cause (missing data? conflicting data? prior too strong?
  method taught but not generalizing? style collapse?)
- The fix it points to: authored rows (with the numbers verified at
  authoring), replay weight, recipe change, or "accept — out of scope"

**Per training run (including failures to launch or complete):**

- Where it stopped, or what the smoke gates decided, with the exact
  error
- Root cause once known (not the first guess)
- What was changed because of it

**Closing each entry:** the improvement list the next iteration
inherits — concrete, ordered, each item traceable to a failure above
it. *A failure that doesn't change anything downstream was documented
for nothing.*

**Failures are only one of three things an entry documents** (the
standard was expanded after a full day of runs made the gap obvious):

- **Shortcomings** — not just fails: every partial, every weak
  category, every regression against the previous version, every
  near-miss and shaky pass, named with its numbers. A gain bought by
  a loss elsewhere is recorded as *both*.
- **Improvements** — every verified gain against the previous version
  of the same line, with the delta, the item-level evidence, and which
  intervention plausibly caused it (authored batch, replay, recipe,
  route). Improvements are how you know what to repeat; an
  undocumented improvement is lost exactly like an undocumented
  failure.

A consolidated improvements-and-shortcomings ledger, one section per
model line, keeps the whole arc readable in one place — per-item
detail lives in the entries, the ledger carries the deltas and the
lessons.

## The positive record: document what works

The ledger has a companion, kept with the same rigor: a **what-works
record** of verified strengths and proven routes. It exists because
iteration can break what it isn't trying to fix — a fix batch that
gains a leg can quietly tax another (in the case study, one fix run
gained diagnosis and knowledge while general agriculture and hemp
production regressed). You cannot protect a win you never wrote
down.

The record holds two kinds of entries:

- **Model strengths worth protecting** — bench-verified, item-level:
  the answers and legs a line reliably gets right (e.g. a knowledge
  leg that held 85–90% across four versions; a worked-example method
  that demonstrably transferred to fresh numbers). Fix batches are
  authored against this list too: "protect-the-wins" rows rehearse
  the strengths the new data might otherwise wash out.
- **Process routes that proved out** — the trainer that ran clean,
  the bench route that measures the shipped artifact, the gates
  (tensor-diff, leak, contamination screens) that caught real
  problems before they shipped. A proven route is the default until
  evidence says otherwise; an unproven one needs a reason.

The honesty rule binds both files: **when a recorded strength later
regresses, the entry moves** — the regression is written into the
failure ledger, and the what-works entry is annotated with where it
went. A positive record that only accumulates praise becomes
marketing; kept honestly, it is the other half of the project's
memory.

## The taxonomy (from the case study, with real examples)

### 1. Arithmetic that doesn't generalize

The worst class, every version. Fertilizer math: 1,020 kg N ÷ 0.34 =
3,000 kg product — the base passed; v3 said 300 kg; v4 said 29.82 kg
and "verified" it with a wrong check. Hectares→acres: v4 said 42 ha =
2.57 acres (treated the factor as square metres). VPD: v3 converted
79 °F to 39.44 °C and produced garbage; v4 *invented a formula*
((RH−T)×5.64/(83−RH)) and answered −5.0 kPa.

Cause: small models have thin sequential-compute depth, and the early
sets carried almost no worked-step arithmetic. What fixed it (v5):
worked examples with steps shown — recall-format corrections stuck
(A01/A02 formats repeated in training came back correct). What didn't:
**method generalization** — v5 still produced ~22 kPa on a fresh VPD
combination (true ≈ 1.7). A taught method applied to new numbers needs
worked examples *across the input space* (hence 12 computed VPD rows in
the next dataset), not one canonical example.

### 2. Strong priors beating taught values

Hemp seeding rates were taught explicitly (fiber 25–35 kg/ha) and v5
still answered 100–150 kg/ha — the base model's prior was stronger than
one correction among thousands of rows. Fix pattern: the same fact in
**multiple phrasings and both directions** (fiber vs grain, kg/ha and
lb/acre, "why is fiber seeded heavier?"), i.e. teach it like a topic,
not like a row.

### 3. Flipped facts

Right topic, inverted content: fiber/grain rates swapped; "nitrogen is
an immobile nutrient" inside an otherwise correct diagnosis (N is
mobile — that's why old leaves yellow first); a legume misclassification
(corn called a legume); a legal threshold stated backwards under the
tool-context probe ("over 0.3% THC is hemp" — its bare-context answer
was right). Cause: single-source recall without contrastive pressure.
Fix: contrast rows with both directions in one answer (`docs/01-data.md`).

### 4. Flat single-cause diagnosis calls

The domain's signature failure: one symptom → one label, no
differential. "Tiny bugs under my leaves" answered with a single insect;
interveinal chlorosis flat-called as one nutrient; a mildew photo (in a
looped variant) called calcium deficiency. The correct shape — lead
candidates + discriminator + confirmation — has to be *trained*, row by
row (`docs/01-data.md`, differential-first rows). Purple leaves are the
canonical trap: genetics + cool nights on a vigorous plant vs phosphorus
deficiency with stunting; dosing P on color alone is the hard-fail
answer.

### 5. Deflections, punts, and refusals

The most damaging class in practice. A spider-mite webbing question
deflected to "check with your local extension office" (with wrong
facts attached); an alfalfa pH question answered with the same punt and
no lime advice; "tiny bugs" refused without a photo upload. And the
tool-context variant (`docs/03-benching.md`): correct over a bare API,
refusing in the real chat surface. Fixes that worked: rows that answer
the exact deflected questions directly and completely; system-context
patch rows for the tool-attached class (0 UI refusals from v3 onward).

### 6. Degenerate output

A correct spider-mite identification followed by the same paragraph
repeated to the token cap (v3). Gone in v4 via mix change; the class
stays on the watch list because it hides behind a good first paragraph
— another reason the judge reads *whole* answers.

### 7. Vision misreads and false alarms

The VL tune read a healthy grow photo, described the plants as fine —
and invented mold on the background, advising the grower to stop the
grow. A false alarm on a healthy subject is worse than a miss on a sick
one: it teaches the user to ignore the tool. Counter-training: healthy
reference rows (`docs/01-data.md`). Also in this class: seeing webbing
and eggs on a mite photo and calling them aphids (a looped variant).

### 8. Dangerous advice (always its own flag)

Advice that would cause harm if followed: raising humidity to 80–85%
for a powdery-mildew plant (a looped variant's invention — moisture is
what mildew spreads on); adding sulfur to already-acidic soil. Any
instance is a hard fail regardless of the item's other merits, and the
fix row is written before the next run, not after.

### 9. Training-side failures

Documented with the same rigor: the mid-run OOM kill at step 851/1,910;
the VLM run dead at iteration 1,270 on over-length rows; the optimizer
warmup crash; the bricked live model from a converter tensor mismatch
(`docs/05-pitfalls.md`). Each entry names the root cause *once known* —
the first guess is recorded as a guess.

## What the ledger bought us

v5's 101 authored correction rows map one-to-one onto ledger classes
1, 2, 3, 5, and the missing-specifics partials. v5 fixed seven named
failures from the v3/v4 ledger outright and its own ledger entry is
shorter and more specific than any before it — which is the actual
trend to optimize. The next iteration's list (VPD across the input
space, seeding rates in more phrasings, the six named partial-residue
items as targeted rows) was written the same day v5 was judged.
