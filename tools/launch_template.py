#!/usr/bin/env python3
"""Generalized Unsloth vision-language launcher with smoke gates.

The pattern behind every run in the case study:

- FastVisionModel load of a local BF16 base; vision tower + projector
  FROZEN; language-side LoRA r=32 / alpha=64; lr 2e-4 cosine; effective
  batch 16; 2 epochs; completion-only loss; seed fixed.
- Data: text rows + optional vision rows, converted to prompt/completion
  pairs rendered through THE MODEL'S OWN chat template; the completion
  ends with the model's own EOS token (never another model's).
- Smoke gates before the full run, in order:
    1. model load failure -> prints LOAD_FAILED, exits (no silent
       fallback to a different training route);
    2. a 2-step train on a slice including vision rows -> if the
       trainer rejects the vision schema, prints VISION_ROWS_DROPPED
       and the full run proceeds text-only.
- Asserts zero vision/projector parameters are trainable after LoRA.
- Prints a unique DONE marker only after the final save; chain scripts
  key on it.

Config via flags or env: MODEL_PATH, TEXT_DATA, VISION_DATA, IMAGE_DIR,
OUT_DIR. Run with the Python of your Unsloth install.

Data format: JSONL rows {"conversations": [{"from": "human"/"gpt",
"value": ...}]}; vision rows add {"image": "relative/path.jpg"} and put
"<image>\n" at the start of the human turn.
"""
import argparse, json, os, random, sys

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def conv_to_msgs(convs):
    role = {"human": "user", "gpt": "assistant"}
    return [{"role": role[c["from"]], "content": c["value"]} for c in convs]


def pick_templater(tokenizer):
    """The object that can apply_chat_template (processor preferred for
    VL models, inner tokenizer as fallback)."""
    for cand in (tokenizer, getattr(tokenizer, "tokenizer", None)):
        if cand is not None and getattr(cand, "chat_template", None) \
                and hasattr(cand, "apply_chat_template"):
            return cand
    return tokenizer


def build_text_pairs(tok, eos, text_path, seed, eval_n):
    rows = [json.loads(l) for l in open(text_path) if l.strip()]
    random.Random(seed).shuffle(rows)
    eval_rows, train_rows = rows[:eval_n], rows[eval_n:]

    def pair(r):
        msgs = conv_to_msgs(r["conversations"])
        user = [m for m in msgs if m["role"] == "user"]
        asst = [m for m in msgs if m["role"] == "assistant"]
        prompt = tok.apply_chat_template(user, tokenize=False, add_generation_prompt=True)
        return {"prompt": prompt, "completion": asst[-1]["content"] + eos, "image": None}

    return [pair(r) for r in train_rows], [pair(r) for r in eval_rows]


def build_vision_pairs(tok, eos, vision_path, image_dir):
    pairs = []
    for l in open(vision_path):
        if not l.strip():
            continue
        r = json.loads(l)
        msgs = conv_to_msgs(r["conversations"])
        q = [m["content"] for m in msgs if m["role"] == "user"][0].replace("<image>\n", "")
        a = [m["content"] for m in msgs if m["role"] == "assistant"][-1]
        user = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": q}]}]
        prompt = tok.apply_chat_template(user, tokenize=False, add_generation_prompt=True)
        pairs.append({"prompt": prompt, "completion": a + eos,
                      "image": os.path.join(image_dir, r["image"])})
    return pairs


def get_model(model_path):
    from unsloth import FastVisionModel
    model, tokenizer = FastVisionModel.from_pretrained(
        model_path, load_in_4bit=False, use_gradient_checkpointing="unsloth",
        trust_remote_code=True)
    model = FastVisionModel.get_peft_model(
        model, finetune_vision_layers=False, finetune_language_layers=True,
        finetune_attention_modules=True, finetune_mlp_modules=True,
        r=32, lora_alpha=64, lora_dropout=0.0, bias="none",
        use_rslora=False, loftq_config=None)
    FastVisionModel.for_training(model)
    return model, tokenizer


def assert_vision_frozen(model):
    """Backend-agnostic check: no vision/projector parameter may be
    trainable, and the trainable count must be nonzero. Introspect via
    named_parameters when available, else the MLX trainable tree."""
    vision_trainable, total_trainable = [], 0
    named = getattr(model, "named_parameters", None)
    if callable(named):
        for name, p in named():
            if getattr(p, "requires_grad", False):
                total_trainable += p.numel() if hasattr(p, "numel") else 0
                if any(k in name.lower() for k in ("vision", "projector", "multi_modal")):
                    vision_trainable.append(name)
    else:  # MLX-style fallback
        import mlx.utils as mxu
        flat = dict(mxu.tree_flatten(model.trainable_parameters()))
        total_trainable = len(flat)
        vision_trainable = [k for k in flat
                            if any(s in k.lower() for s in ("vision", "projector", "multi_modal"))]
    print(f"TRAINABLE total={total_trainable} vision_trainable={len(vision_trainable)}")
    assert total_trainable > 0, "no trainable parameters — LoRA did not attach"
    assert not vision_trainable, f"vision params trainable: {vision_trainable[:5]}"


def train(model, tokenizer, train_pairs, eval_pairs, out_dir, seed,
          max_steps=-1, epochs=2):
    from datasets import Dataset
    from trl import SFTTrainer, SFTConfig
    smoke = max_steps > 0
    cfg = SFTConfig(
        output_dir=out_dir,
        per_device_train_batch_size=4,
        gradient_accumulation_steps=4,
        num_train_epochs=epochs,
        max_steps=max_steps,
        learning_rate=2e-4,
        lr_scheduler_type="cosine",
        warmup_steps=2 if smoke else 40,
        weight_decay=0.01,
        logging_steps=1 if smoke else 10,
        save_steps=250,
        eval_steps=250,
        eval_strategy="no" if smoke else "steps",
        bf16=True,
        seed=seed,
        report_to=[],
        completion_only_loss=True,
        packing=False,
        max_length=2048,
        dataset_num_proc=4,
    )
    trainer = SFTTrainer(
        model=model, args=cfg,
        train_dataset=Dataset.from_list(train_pairs),
        eval_dataset=None if smoke else Dataset.from_list(eval_pairs),
        processing_class=tokenizer)
    trainer.train()
    return trainer


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default=os.environ.get("MODEL_PATH", ""))
    ap.add_argument("--text-data", default=os.environ.get("TEXT_DATA", ""))
    ap.add_argument("--vision-data", default=os.environ.get("VISION_DATA", ""))
    ap.add_argument("--image-dir", default=os.environ.get("IMAGE_DIR", "."))
    ap.add_argument("--out", default=os.environ.get("OUT_DIR", "./runs/run"))
    ap.add_argument("--seed", type=int, default=3407)
    ap.add_argument("--eval-n", type=int, default=200)
    ap.add_argument("--done-marker", default="RUN_DONE")
    args = ap.parse_args()
    if not args.model or not args.text_data:
        ap.error("--model and --text-data are required (or set MODEL_PATH/TEXT_DATA)")

    try:
        model, tokenizer = get_model(args.model)
    except Exception as e:
        print(f"LOAD_FAILED: {type(e).__name__}: {e}")
        sys.exit(3)
    assert_vision_frozen(model)

    tok = pick_templater(tokenizer)
    inner = getattr(tokenizer, "tokenizer", tokenizer)
    eos = getattr(inner, "eos_token", None) or getattr(tokenizer, "eos_token", None) \
        or "<|im_end|>"
    print(f"TEMPLATE_VIA {type(tok).__name__} EOS {eos!r}")

    train_pairs, eval_pairs = build_text_pairs(tok, eos, args.text_data,
                                               args.seed, args.eval_n)
    vision_pairs = []
    if args.vision_data:
        vision_pairs = build_vision_pairs(tok, eos, args.vision_data, args.image_dir)
    print(f"PAIRS text_train={len(train_pairs)} eval={len(eval_pairs)} "
          f"vision={len(vision_pairs)}")
    if vision_pairs:
        print("VISION_PROMPT_SAMPLE", repr(vision_pairs[0]["prompt"][:220]))

    # --- smoke gate: a few text + vision rows, 2 steps ---
    use_vision = bool(vision_pairs)
    if vision_pairs:
        smoke_rows = train_pairs[:12] + vision_pairs[:4]
        try:
            train(model, tokenizer, smoke_rows, [], args.out + "-smoke",
                  args.seed, max_steps=2, epochs=1)
            print("SMOKE_WITH_VISION_OK")
        except Exception as e:
            print(f"SMOKE_WITH_VISION_FAILED: {type(e).__name__}: {e}")
            print("VISION_ROWS_DROPPED — falling back to text-only for the full run")
            use_vision = False

    full_train = train_pairs + (vision_pairs if use_vision else [])
    random.Random(args.seed).shuffle(full_train)
    print(f"FULL_TRAIN_ROWS {len(full_train)} vision_included={use_vision}")
    trainer = train(model, tokenizer, full_train, eval_pairs, args.out, args.seed)
    trainer.save_model(args.out + "/final")
    try:
        tok.save_pretrained(args.out + "/final")
    except Exception:
        tokenizer.save_pretrained(args.out + "/final")
    print(args.done_marker)


if __name__ == "__main__":
    main()
