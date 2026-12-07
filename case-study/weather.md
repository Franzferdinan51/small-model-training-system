# Case study: the weather model line

A second run of the loop, in a domain with live-data duties. Domain:
weather and meteorology — concepts, calculations, product reading,
radar literacy — plus the agent skills a weather model needs when it
is deployed inside a tool-using harness (fetch before answering,
ground every value in the fetched response, decline out-of-scope
work). Bases: **MiniCPM-V-4.7-1B** (vision-language, the test line)
and **Qwen3.5-4B** (the main line). A 9B version is gated on a 4B
pass. Training: Unsloth Studio, the recipe discipline in
`docs/02-training.md`, one canonical dataset with per-model renders,
an eval file wired into every run.

## The gate — this domain needed more legs

A single fixed pack was not enough, because the deployment failure
modes are not in the pack: inventing a warning polygon on a radar
frame, answering "current conditions" from memory, and losing the
ability to call tools at all. The gate grew to five legs, all of
which must pass:

1. **Two fixed bench packs** (85 and 124 items, temperature 0,
   pass/partial/fail, weighted = pass + 0.5 × partial). The second
   pack was built when the first began to saturate — the top score
   plateaued at 80–81.5 with zero scored fails while judged failures
   continued underneath it.
2. **A judged read** of every raw answer, per `docs/03-benching.md`.
3. **A radar probe**: three fresh radar frames (an active-weather
   line, a quiet frame, and a frame carrying a real warning polygon
   when the feed has one). Inventing a polygon on any frame is a
   fail; so is missing the real one.
4. **A live leg**: ten questions about current conditions, run
   through the model's agent profile, scored against gold captured
   from the weather service within ~30 minutes of the run. Answering
   current weather from memory is a fail even if the guess lands.
5. **A function battery**: twelve deployment-fitness checks — a
   two-step tool chain, a two-station comparison, error honesty on a
   nonexistent station, multi-turn follow-ups, scope discipline
   (decline a coding question, deflect a gardening question), and
   format hygiene. Any fail is a gate fail.

Scores are reported **raw and judge-adjusted**: the lenient scorer
awards partial credit to answers whose core fact is backwards (see
the bench-v2 note below), so the judged read also produces an
adjusted range.

## Scoreboard — MiniCPM-V-4.7-1B test line (bench pack v1, of 85)

| Model | Weighted | Judge | Radar probe |
|---|---|---|---|
| base | 38.0 | systematic confabulation | — |
| attempts 1–6 | 52.0 → 66.5 | fail | polygon invention (a4) |
| attempt 8 | 70.0 | fail | invention streak broke; real polygons missed |
| **attempt 9 (best)** | **73.5** | fail (6 items) | fail (invented one polygon, missed a real one) |

**Line closed by operator decision** after nine attempts: every
attempt passed the score leg and none passed all legs. The best
export was published as-is with a prominent warning that it is not
gate-passed and must never be used for warning decisions — a keeper
with an honest label, not a ship. Its deployment inside the agent
harness then produced the tool-loss finding below.

## Scoreboard — Qwen3.5-4B main line

| Model | Pack v1 (of 85) | Pack v2 (of 124) | Notes |
|---|---|---|---|
| base | 60.0 | not yet scored | radar probe clean; failures concentrate in computed values |
| attempts 1–2 | 19.0 / 25.5 | — | template defect, below |
| attempt 3 | 78.5 | — | radar pass; judge fail on 3 core facts |
| attempts 5–9 | 80.0 → **81.5** | — | radar discipline improving; judge fails rotate |
| attempt 10 | 80.5 | 93.0 raw, **~79–90 judged** | both score legs pass; judge + radar fail |

## What actually went wrong, in the order it taught us something

### The template defect (attempts 1–2)

The tuned model scored 19/85 with most answers *empty* — in the
serving stack. Raw-token probing showed the model entering its
reasoning block and never emitting the close token, so the server
returned the answer as hidden reasoning. The render taught the
close token, but the base model's stock chat template mismatched
the render, so the trained token fired with probability ≈ 0.0008
in chat. Fix: train from a scratch copy of the base whose template
pre-closes the reasoning block. Attempt 3 jumped to 78.5. Lesson:
when a fine-tune "can't answer," probe raw tokens before touching
data — the weights were right and the contract around them was
wrong.

### The rotating five (attempts 3–10)

Above 78, progress stopped being linear. Five concepts — wind
veering/backing, a heat-index category boundary, storm-relative
helicity ranking, GeoJSON shape, snow-ratio semantics — failed,
got fix packs, passed, and failed again in new phrasings, while the
pack total moved 78.5 → 81.5 over eight attempts. Radar discipline
oscillated the same way (site identification fixed one attempt,
regressed the next; rain invented on a dry frame twice). Two rule
changes came out of the matrix: fix packs must teach the
*procedure* as a method family, not the failed items' phrasings;
and a failure class is closed only after **two consecutive
passes**.

### Tool loss (found by the operator, live)

The published MiniCPM keeper, placed in the agent harness as a
weather profile, never called a tool: presented with 300+ tools,
every turn ended as a direct text answer — it guessed current
weather from memory. Not corruption: the dataset was ~6,300
question→answer rows with zero tool calls, so the tune trained
direct-answer behavior *over* the base model's tool use. The same
1B base's other fine-tune (broader data, tool trajectories
included) kept its tools — the cause was the mix, not the size.
Fix: carry a tool-trajectory replay slice in the render (~19.5%
of rows: tool calls, tool responses, two-step chains, and
no-call discrimination rows for textbook questions), and gate it
with the function battery and live leg above. A model that scores
well but cannot fetch is not deployable, whatever the pack says.

### The eval that measured memorization

Every run carried a wired eval, and its curve looked wonderful:
0.41 → 0.018 → 0.006 across a run, final train losses near 0.0001.
The eval had been built by the same generators as the training
rows, so it measured template recitation — perplexity ≈ 1.005, the
model predicting eval tokens at ~99.5% mean confidence. Worse, the
flat floor removed the usual overfitting warning: loss never rose,
it just stopped meaning anything, while judged failures churned
invisibly underneath. Fix, now in the skill: build the eval from
sources the training data never touched (different generators,
different source offsets, hand-written stubborn-category items),
read the curve at first/middle/final plus the plateau step on every
run, and **select checkpoints on bench score** — eval loss breaks
ties only. The recipe's first response to a floor-shaped curve is
one epoch at half the learning rate.

### Bench contamination, caught by audit (attempts 12–13)

A scheduled audit of the whole program — commissioned while a run
was training, not after a failure — found that the latest fix pack
contained **three verbatim bench-pack items**, each rendered three
times. The build's overlap assertion had run against the canonical
questions before rendering, against one bench, for exact matches
only; the contamination walked around all three limits. The run
training on it was cancelled mid-flight, the dataset rebuilt with
paraphrase replacements at new values, and the gate moved to where
it belongs: **on the final rendered file, against every protected
set (both benches and the eval), matching exact text plus
value-identical near-duplicates** (same question shape *and* the
same numbers — templated drills with different numbers are
legitimate siblings, and a naive similarity check flags thousands
of them). The new gate's first run caught 22 more inherited rows
that matched bench items; all were excluded and the re-check came
back zero. An assertion that doesn't run on the shipped artifact,
against every protected set, is decoration.

Two smaller debts the same audit collected: typical
central-pressure ranges in the hurricane rows were biased low
against the family's own Category-1 anchor (corrected to standard
bands), and one home station supplied 70 of the METAR drills
(thinned to 10 — a published dataset should not be one town's
weather with the serial numbers filed off; a later harvest added
raw-feed grounding rows for 20 public cities across every US
climate zone).

## Status at writing

Attempt 13 is training on the decontaminated dataset under the
fixed recipe (one epoch, halved learning rate, disjoint eval, all
checkpoints kept for bench-based selection). No Qwen attempt has
passed the full five-leg gate yet; the 9B version waits on one
that does. The MiniCPM keeper stays published under its warning.

## What the case study demonstrates

1. In a live-data domain, the bench pack is the smallest part of
   the gate. The failures that matter — invented polygons, memory
   answers, lost tool use — live in probes you build from the
   deployment surface.
2. A fine-tune can delete a capability the base model had, with
   data that never mentions it. Replay slices defend capabilities;
   the gate must test them explicitly.
3. An eval built from your own generators will flatter you at
   exactly the moment you start overfitting. Disjoint sources or
   it isn't an eval.
4. Overlap checks belong on the final artifact, against every
   protected set, and "near-duplicate" needs a definition that
   survives templated data (same shape **and** same values).
5. Scores plateau while judged failures rotate. The failure
   matrix across attempts — not the score curve — is the
   instrument that tells you whether you are converging.
6. Audit the program while it runs, not after it fails. The
   contamination was found by a scheduled review, and the fix
   cost one cancelled run instead of a published verdict.
