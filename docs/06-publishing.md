# 06 — Publishing: release discipline

Publishing is part of the system, because a public artifact with a
wrong file or a leaked row in it undoes a month of careful benching.

## Scrub before anything goes public

Run the dataset scrub (`docs/01-data.md`) as a *publish gate*, not just
a build step — and run it on the exact files you are about to upload.
Our pre-publish scrub of the public pools caught real leaks:

- ~101 rows in one version's pool and ~196 in another's carrying
  **cyber-security log content: IP addresses and password-shaped
  fields** (not our data — contamination from merged public pools, but
  it would have shipped under our name).
- A few operations rows **naming the operator** personally.

Also verify the *absence* of the operator's real identifiers (name,
email, phone, address) explicitly — search for them; don't reason that
they "shouldn't be there." Publish only the scrubbed set, and keep the
scrub counts beside the final row count in the dataset card.

## Newest-weight-only model repos

Our model repo holds **only the newest weight**. When v5 shipped, the
v4 file was deleted from the repo and the card rewritten; older versions
live on local storage. Rationale: a visitor should never be able to
download a superseded model by mistake, and the repo itself becomes the
answer to "which one do I use?" Dataset repos follow the same rule —
only the newest training file plus the eval holdout.

**Per-model dataset lines stay separate.** A variant dataset built for
a specific model (e.g. the vision model's set, with its replay slice
and vision rows) is never merged back into the main dataset line. The
main line receives main-line updates only; variants are their own
artifacts with their own reports.

## Hash-verify every upload

- After uploading a weight, compare the host's recorded hash (for
  LFS-backed hosts, the SHA-256) against the local file's hash. Our v5
  upload verified byte-identical (same SHA-256, same 2,679,707,040
  bytes) before we called it published.
- "The upload completed" is not verification. Read the remote listing
  back: file names, sizes, and the absence of files you meant to
  delete.

## Honest model cards

The card is a bench report, not an advertisement. Ours includes:

- The bench table: candidate vs base vs prior versions on the fixed
  pack (pass/partial/fail, weighted), hard fails, tool-context
  refusals, external-set score.
- **Known failures, named.** The v5 card states plainly that its VPD
  calculation is wrong on new inputs and its fiber seeding rates are
  wrong — the two judged fails. A user who hits them should find them
  documented, not discover them.
- What the model is *for* and what it is not (e.g. text-only; a
  vision-capable sibling exists and is a different artifact).

## Release checklist

1. Ship verdict recorded in the failure ledger (`docs/04-failures.md`).
2. Artifact load-tested under its release name in the target server.
3. Scrub run on the exact upload files; identifier search clean.
4. Upload; hash + listing read back and matched.
5. Superseded files removed from the repo; card rewritten with the new
   bench table and known failures.
6. Local artifacts of the previous incumbent untouched (frozen).
