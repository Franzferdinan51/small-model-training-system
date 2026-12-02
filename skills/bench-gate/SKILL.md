---
name: bench-gate
description: Judge a trained candidate on a fixed bench pack against its base, its parent, and the incumbent actually in service — including a tool-context probe and a judged read of every raw answer — before any promotion verdict. Use when a training run completes and something must decide whether it ships.
---

# The Bench Gate

## Pin the model and prove its identity

- Pin the exact model for every bench session with the explicit model
  identifier, and never rely on a server default or a model a
  long-lived session retained from an earlier switch.
- Record the model id the harness actually served, and match it against
  the arm that was supposed to be tested.
- Treat a comparison as invalid and rerun it when any arm was served by
  a different model than intended, whatever the scores say.

## Separate harness faults from model faults

- Check the harness before scoring the candidate: confirm the serving
  stack, its configured tools, and its endpoints actually connect in
  the same setup the candidate will face.
- Run a known-good control model — normally the incumbent — through the
  identical setup first. When the control fails the same way, the fault
  is the harness's: fix the harness and do not score or blame the
  candidate for those failures.
- When every tool or server fails at once, look for configuration
  split-brain (registrations living in a different config location than
  the one the harness reads) before blaming any model.

## Run the bench

- One fixed pack, temperature 0, identical prompts and settings for
  every arm: base, lineage parent, incumbent, candidate. State the
  precision/quantization beside every score.
- Include the tool-context probe: a subset of items re-asked with a
  representative tool-guideline system prompt, refusals counted
  separately. A model that answers bare-API questions but refuses in
  the real chat surface fails the gate's purpose even if the pack score
  is clean.
- Save every raw answer before judging. Present raw output first and
  unmodified when reporting; put any repaired rendering in a separate,
  clearly named copy.
- Read every answer yourself. Count hard fails (flat single-cause
  calls on differential items, refusals, dangerous advice) separately
  from the weighted score — they veto independently.

## Compare and verdict

- The bar is the **incumbent in service**, then the parent, then the
  base. Beating the base alone does not prove the candidate improves
  on what users actually have.
- A candidate ships only with: zero hard fails, zero tool-context
  refusals, a higher weighted score than the incumbent, and no
  unexplained category collapse. An external-set regression gets read
  item by item before it counts — verbatim scorers produce artifact
  misses.
- Record the verdict with its evidence (model ids served, per-item
  verdicts, probe counts, the incumbent comparison) in the failure
  ledger, so a later session can check the verdict without rerunning
  it.
- Turn every failing item into a held-out regression case and a
  candidate training row for the next version (see the failure-ledger
  and diagnostic-domain-training skills).

## Alternatives for better results

- Shrink the live-surface check to a few representative items in the
  real chat harness when time is short, rather than skipping the real
  surface entirely — a synthetic probe alone has missed real refusals.
- Reuse a recorded failing transcript as the first probe item for the
  next candidate, so the exact failure that burned a verdict becomes
  the standing test.
