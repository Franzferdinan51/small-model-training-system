# 05 — Pitfalls: problems we actually hit

Generalized from the case study and the wider fleet. Each one cost real
time; each fix is cheap once you know.

## Training

**Save intervals that count micro-steps.** One trainer's save interval
counted micro-steps, not optimizer steps: checkpoints landed every
~6 minutes at 1.03 GB each, ~11 GB total against a ~4 GB plan, and the
run died at step 357/498 on a full disk. Verify the unit, budget
size × count with 2× margin, and confirm from the first real save.
(`docs/02-training.md`)

**Over-length rows crash VLM trainers mid-run.** Rows whose prompt
leaves no completion tokens inside `max_seq_length` may not be rejected
at load — ours killed a run at iteration 1,270 of 7,622. Tokenize and
filter the dataset with the model's tokenizer *before* launch.

**Warmup can exceed total updates on short runs.** A trainer that
builds its optimizer before resolving epochs→iterations can construct a
schedule whose warmup is longer than the run. Pass the resolved
iteration count explicitly for smoke runs and short jobs.

**Unguarded launcher scripts respawn themselves.** Backends that spawn
workers by re-importing your module will re-execute top-level code in
the child. Everything executable goes under
`if __name__ == "__main__":`. Verify a launch by worker logs and
progress lines, never by "the start call returned."

**Co-resident workloads OOM training.** A run was killed at step 851 of
1,910 when another memory-hungry job grabbed RAM on the same machine.
Small-workstation rule: one heavy job at a time, and check what's
loaded before you launch — by real memory footprint, not by RSS (RSS
undercounts compressed/swapped pages badly on some platforms).

**Rebuilding a launcher from memory loses working code.** A run's
launcher was rewritten wholesale instead of cloned, and the rewrite
dropped the parent run's defensive introspection block — the new
launcher died in seconds on an attribute the parent had handled, and
the run lost its queue slot. Rule: a new run's launcher is a *patched
copy* of the last working one, and the diff against the parent is
read before launch. The patch script asserts every anchor it
replaces, so a drifting parent fails loudly instead of silently.

## Serving and model files

**Never swap files under a working model's name.** We converted a tuned
model to GGUF, dropped the result into the live model's folder under
the same filename — and the conversion had mangled tensors, so the
model our user had loaded and working *stopped loading entirely*. The
original files had to be restored byte-for-byte. Rule: **load-test the
replacement under a scratch name first**; only promote after it answers
correctly under that name. This applies to quantizations, merges, and
"identical" re-exports.

**Converters assume tensor layouts exporters don't write.** The
specific failure: a GGUF converter expected a convolution tensor in
`[C, 1, K]` layout and squeezed dim 1; the MLX exporter had written
`[C, K, 1]`. Load error:
`tensor 'blk.0.shortconv.conv.weight' has wrong shape; expected 7, 2048, got 1, 7, 2048, 1`.
Fix was a small script permuting those tensors (13 of them) in a copied
directory before conversion. When a converter rejects shapes, diff the
exporter's actual layout against the converter's expectation before
assuming either is corrupt.

**A converter's vision-projector export can silently produce nothing.**
Pointed at an MLX-format model, the GGUF converter's `--mmproj` pass
exported 0 tensors (naming mismatch). Because the vision tower had been
frozen during tuning, the *official* projector file for the base model
was byte-equivalent for our weights — legitimate to reuse, but only
because we could prove the tower was untouched. Know which parts of
your model your tune actually changed.

**Model-server library indexes go stale.** After folder contents change
on disk, a local model server may not see new files (or may keep
serving old metadata) until its library view is refreshed/rescanned. A
model "not existing" via the API right after a file operation is an
index symptom first, a filesystem fact second. Verify on disk, refresh
the index, then conclude.

**Interactive pickers hang non-interactive shells.** Loading a model by
a name that substring-matches several library entries can open an
interactive picker that waits forever in an SSH/non-interactive
session. Disambiguate to the exact identifier, or load through the UI.

**A new architecture's first GGUF conversion can stack several silent
faults at once.** Converting a 1B vision model from a different family
(its language backbone a different architecture than our usual line)
produced three independent defects in one export: (1) the training
framework's merged save *renamed* every tensor versus the base
checkpoint's naming, so the converter died on the first unmapped key —
fixed with a rename pass gated on the renamed key set matching the
base's exactly; (2) the config *declared* a multi-token-prediction
layer the checkpoint did not contain, and the converter honored the
declaration in metadata (block count 25 for a 24-layer model) with no
tensors behind it — the file loaded in one runtime and crashed
another; fixed by converting with the converter's no-MTP flag after
verifying the checkpoint truly had no such tensors; (3) the converter
wrote the language model's RMSNorm weights shifted by a constant
(+1.0) versus the official GGUF — metadata identical, output pure
token salad. Only a **tensor-level data diff against the official
GGUF** found it: exactly 61 norm tensors differed, everything else
matched to LoRA-delta precision. Rules: for any new architecture, the
first conversion gets a data diff against the official file (when one
exists) *before* any bench runs; a metadata diff is not verification;
and when a converted model generates garbage, run the official base
GGUF through the same runtime as a control before blaming the tune —
in this case the tune was good and only the export was broken.

## Architecture experiments

**Weight surgery that helps a base model can subtract from a tuned
one.** Layer looping (duplicate a middle block, damp the norms) has
published gains on a *base* text model (ARC-Easy +8.4 pp, perplexity
−4.5%, ~11% slower decode, per its authors). Applied to our *tuned*
models: catastrophic on the pre-norm architecture at the published
damping (weighted 1.0 vs parent 20.5; repetition ratios 0.64–0.88 —
most answers looped one sentence to the token cap), still bad without
damping (8.0), and a mild net negative even on the post-norm
architecture it was designed for (13.0 vs 14.5), including one dangerous
flip. Benchmarks on base models do not transfer to tuned artifacts;
bench the surgery against its own parent, on your pack, before
believing it.

**A projector is not a universal adapter.** A vision projector
(mmproj) is trained against one specific language model. Bolting
another model's projector onto a text-only model fails mechanically
(the projector for the vision model we examined outputs 1024-wide
vectors; our text model's embedding width is 2048) and would fail
semantically even at matching width — the text model has never seen a
visual token. If you want vision, start from a vision-native base.

**Same name, different family.** Two models can share a brand while
sharing nothing else: the vision line we examined had switched its
language backbone to a different vendor's architecture (hidden 1024,
24 layers, vocab 248,094) while our text model under the same brand is
a from-scratch in-house line (hidden 2048, 42 layers, vocab 130,560).
Read the config, not the badge, before assuming parts interchange.

## Process

**Buffered logs lie about progress.** Python stdout under `nohup` is
block-buffered; a training log can sit hundreds of steps behind the
run. Checkpoints on disk are the ground truth.

**The first explanation is usually wrong.** A "dead dataset" that was
actually a day-alignment quirk in an API; a "signing failure" that was
a session permission boundary. When two sources contradict, chase the
contradiction before trusting the negative result.

**An eval built from your own generators measures memorization.**
The weather line's wired eval fell 0.41 → 0.006 and sat there —
perplexity ≈ 1.005 — because it shared templates with the training
rows. The floor also removes the usual overfitting signal: the loss
never rises, it just stops meaning anything. Build the eval from
sources training never touched, read the curve (first / middle /
final / plateau step) every run, and select checkpoints on bench
score with eval loss as tie-breaker only.

**Fix packs can cycle instead of converging.** Above a plateau, the
same handful of concepts failed, got correction rows, passed, and
failed again in new phrasings — eight attempts, five rotating items,
+3 points. Teach the procedure as a method family rather than the
failed items' phrasings, and close a failure class only after two
consecutive passes. The per-attempt failure matrix, not the score
curve, is what shows whether you are converging.
