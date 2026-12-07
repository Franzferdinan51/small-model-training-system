---
name: diagnostic-domain-training
description: Build and gate a small model for a sourced diagnostic domain using contrastive cases, grounded numbers, and a judged read before any promotion. Use when training or evaluating a model whose core job is telling lookalike problems apart (deficiencies, faults, diseases, error states) from symptoms or photos.
---

# Diagnostic Domain Model Training

## Audit coverage before building rows

- List every diagnostic topic the candidate must handle and count the
  distinct phrasings and cases already available for each one before
  training.
- Treat a topic with only one phrasing or one example as uncovered, and
  fill it or declare it out of scope instead of letting the model
  improvise on it.
- Hold out a fresh evaluation set before curation begins and never train
  on it, so a later score measures unseen cases rather than memorized
  rows.
- Record the coverage counts in the run plan beside the dataset size,
  because total row count alone hides thin topics.

## Scrub and dedupe before training

- Scan every candidate row for content from another domain before
  training and remove rows that teach a different task, such as
  unrelated log rows or operations rows in a diagnostic dataset.
- Remove rows that carry secrets or sensitive shapes, such as IP
  addresses and password-shaped fields, and count the removed rows by
  class in the run plan.
- Dedupe the merged set before training and record the row count before
  and after dedupe, because dedupe can undo an intended domain weighting.
- Re-check the domain share after dedupe and restore the intended
  weighting before training, rather than assuming the merged weighting
  survived.
- Ban near-duplicates of held-out rows from training, not only exact
  copies, and count the banned twins in the run plan.
- Publish only the scrubbed and deduped set and keep the scrub counts
  beside the final row count, so a later session can tell what was
  removed and why.

## Build contrastive diagnostic rows

- Pair each diagnosis with the closest lookalike diagnosis and write the
  discriminating evidence into both rows, so the model learns what
  separates them instead of a single label per symptom.
- Build problem ladders from confirmed first-party photos where they
  exist, ordered from healthy through early to advanced signs, and keep
  unconfirmed photos out of the ladder.
- Include verified-healthy references labelled healthy, with "change
  nothing" as the correct action — a model trained only on problems
  learns to invent them.
- Give each topic several phrasings of the same question, including the
  short form a user would actually ask during a live check.
- Keep a general replay slice in the mix and state its share in the run
  plan, so domain gains do not cost general ability.

## Ground every number and photo

- Allow a numeric value into a training row only when the source
  document states that value, and record the source beside the row
  during curation. Where a number must be derived (a formula, a unit
  conversion), compute it in the build script at authoring time — never
  write a recalled number into a row.
- Write an explicit refusal or unknown row for quantities the source
  does not cover, so the model learns to stop instead of inventing a
  number.
- Treat any claim that a vision tower trained as unproven until a small
  smoke run proves it; on one trainer route we observed, vision LoRA
  crashed and the run that shipped was language-only with the vision
  tower frozen.
- Count image-bearing rows separately from text rows in the manifest,
  and check photo identification per problem type rather than as one
  aggregate score.

## Gate on a judged read, not scores alone

- Score the candidate and its base on the identical fresh held-out set
  at matched precision, and report both scores before any verdict.
- Read a sample of candidate answers yourself after scoring and check
  each diagnostic lead against the source, because a candidate can gain
  on held-out scoring while still leading with a backwards diagnosis.
- Fail the candidate when the judged read finds a backwards diagnostic
  lead, an invented number, or a photo-identification collapse on any
  single problem type, whatever the aggregate score says.
- Keep a failed candidate unpromoted, archive its adapter rather than
  deleting it, and distill each judged failure into a contrastive
  training row and a held-out case for the next version (see the
  failure-ledger skill).

## Build a disjoint eval and read its curve, not its floor

- Build the held out eval from sources the training data never touched, not only from rows withheld after generation, because an eval built by the same generators as the training rows measures recitation of the template rather than generalization.

- Check that no eval item shares its generator, source document, or template family with a training row, and rebuild the eval when that check fails, because held out rows from the same generator still let the model score near perfect without learning.

- Read the eval loss curve at the start, near the middle, and at the end of every run from the trainer file, and record the first, middle, and final values plus the step where the curve stops falling.

- Treat an eval loss that falls below about 0.2 and then stays flat as a dead instrument, not as a good score, because a model predicting its eval answers at about 99.5 percent average confidence per token has memorized the eval shape and later steps add only memorization pressure.

- Stop adding epochs or cut the run short when the eval curve has been flat for roughly a quarter of the planned steps, and take the earlier checkpoint instead of letting the run finish out of politeness.

- Pick the checkpoint by the bench score and the judged read, never by the lowest eval loss, and use eval loss only to break a tie between checkpoints that bench alike.

- Keep one epoch and a lower learning rate as the first fix when a run shows this flat floor shape, and recheck the new eval every 50 steps so the plateau point is visible in the next run.

## Alternatives for better results

- Shrink the topic list to the topics with real source coverage and
  ship a narrower honest candidate, rather than training thin coverage
  and hoping the gate catches it.
- Spend a prep session gathering confirmed first-party photos for the
  weakest problem type before adding more text rows, when photo
  identification is the failing slice.
