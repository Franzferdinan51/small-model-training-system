---
name: failure-ledger
description: Document every bench and training failure in actionable detail in a permanent ledger, so each failure becomes a named fix target for the next iteration. Use after any bench run, training run, crash, or smoke-gate decision in a model-improvement loop.
---

# The Failure Ledger

The ledger is the project's memory. Scores say a run happened; the
ledger tells the next run what to fix. A failure that doesn't change
anything downstream was documented for nothing.

## Per failed or partial bench item, record

- Item id and the question, in short form.
- The correct answer: the fact, number, or method.
- What the model actually said — **quote the wrong part verbatim**, do
  not paraphrase it into something more reasonable than it was.
- Failure class, one of: knowledge gap / reasoning break / arithmetic /
  format or refusal / vision misread / **dangerous advice** (flagged
  separately, always, even when it overlaps another class).
- Likely cause: missing data, conflicting data, a prior stronger than
  the correction, a method taught but not generalizing, style collapse,
  harness/surface effect. Mark it as a hypothesis until proven.
- The fix it points to: authored rows (numbers verified at authoring),
  replay weight, a recipe change, or an explicit "accept — out of
  scope" with the reason.

## Per training run, record — including runs that never finished

- Where it stopped, or what the smoke gates decided, with the exact
  error text.
- The root cause **once known**. Record the first guess as a guess; do
  not let it harden into the entry's conclusion.
- What was changed because of it (a filter added, a unit verified, a
  route abandoned) — or explicitly that nothing was, and why.

## Close every entry with the inheritance list

End each run's entry with the concrete, ordered improvement list the
next iteration inherits. Each item must be traceable to a failure above
it. If you cannot trace it, it is a preference, not a work order — keep
it out of the list.

## Standing rules

- One ledger file per project, append-only in spirit: correct entries
  by adding a dated note, never by silently rewriting history. A later
  run's numbers supersede an earlier run's in the scoreboard, and the
  entry says so.
- Keep the scoreboard in the ledger: every model's pass/partial/fail,
  weighted score, hard fails, surface-probe refusals, and external-set
  result, per run, so trends are visible without opening raw files.
- Watch the *shape* of the ledger across versions: entries should get
  shorter and more specific. A ledger whose failures stay broad
  ("arithmetic is weak") across three versions is a ledger nobody is
  converting into rows.
- Dangerous advice gets a fix row written before the next run starts,
  not after it.
- Record the runs you stopped early and the candidates you rejected,
  with reasons. The next operator (human or agent) will otherwise
  re-run them.
