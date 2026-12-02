#!/usr/bin/env python3
"""Bench runner for the failure-driven training loop.

Queries an OpenAI-compatible chat endpoint for every model on a fixed
pack, saves EVERY raw answer to a JSON file for human judging, and
optionally runs:

  --ui-items   a tool-context probe: the named pack items re-asked with
               a tool-guideline system prompt prepended (models that
               behave over a bare API can refuse when tool guidelines
               are injected — test the surface users actually hit);
  --external   an external QA set (JSONL, {"conversations": [human,
               gpt]}) scored by normalized verbatim substring match.
               Treat its score as a smoke signal: verbatim scorers
               produce artifact misses, so read the misses before
               believing a delta.

Pack format: {"items": [{"id": "A01", "q": "...", "expect": "...",
"hard_fail": "..."}]} — expect/hard_fail are for the judge, not sent to
the model.

Usage:
  python bench_run_template.py --api http://127.0.0.1:1234/v1/chat/completions \
      --models base candidate-v5 --pack bench-pack.json \
      --ui-items D01,D02,D03 --external agxqa.jsonl --external-n 30 \
      --out bench-raw.json

Stdlib only. Temperature 0 always. The output file is rewritten after
every item, so a crash mid-bench loses nothing already collected.
"""
import argparse, json, re, urllib.request

UI_SYS = ("You are a helpful assistant with access to the following tools: "
          "get_current_time (timezone conversions and current time), "
          "get_resource_links (returns links to reference resources), "
          "query_docs (documentation and code examples for programming "
          "libraries), get_sum (math operations). Guidelines: use a tool "
          "when it is relevant to the request. Do not make up information. "
          "If none of the tools are relevant, answer the question directly "
          "from your knowledge.")


def post(api, model, messages, max_tokens=700, timeout=300):
    body = json.dumps({"model": model, "messages": messages,
                       "temperature": 0, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(api, data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
        m = d["choices"][0]["message"]
        out = m.get("content") or ""
        rc = m.get("reasoning_content") or ""
        if rc:
            out = out + "\n[REASONING]\n" + rc if out else rc
        return out
    except Exception as e:
        return f"__ERROR__: {e}"


def norm(s):
    return re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--api", required=True, help="chat completions endpoint URL")
    ap.add_argument("--models", nargs="+", required=True,
                    help="model ids exactly as the server knows them")
    ap.add_argument("--pack", required=True, help="bench pack JSON")
    ap.add_argument("--out", required=True, help="raw results JSON (rewritten incrementally)")
    ap.add_argument("--ui-items", default="", help="comma-separated pack ids for the tool-context probe")
    ap.add_argument("--ui-models", nargs="*", default=None,
                    help="models for the UI probe (default: all --models)")
    ap.add_argument("--external", default=None, help="external QA JSONL for verbatim scoring")
    ap.add_argument("--external-n", type=int, default=30)
    ap.add_argument("--max-tokens", type=int, default=700)
    args = ap.parse_args()

    pack = json.load(open(args.pack))
    items = pack["items"]
    results = {"models": args.models, "bench": [], "ui_probe": [], "external": {}}

    def save():
        json.dump(results, open(args.out, "w"), indent=1)

    for it in items:
        row = {"id": it["id"], "q": it["q"], "expect": it.get("expect", ""),
               "hard_fail": it.get("hard_fail", ""), "outputs": {}}
        for m in args.models:
            row["outputs"][m] = post(args.api, m, [{"role": "user", "content": it["q"]}],
                                     max_tokens=args.max_tokens)
            print(f"BENCH {it['id']} {m} done", flush=True)
        results["bench"].append(row)
        save()

    ui_ids = [s.strip() for s in args.ui_items.split(",") if s.strip()]
    if ui_ids:
        by_id = {it["id"]: it for it in items}
        for mid in ui_ids:
            it = by_id[mid]
            row = {"id": mid, "q": it["q"], "outputs": {}}
            for m in (args.ui_models or args.models):
                row["outputs"][m] = post(
                    args.api, m,
                    [{"role": "system", "content": UI_SYS},
                     {"role": "user", "content": it["q"]}],
                    max_tokens=args.max_tokens)
                print(f"UI {mid} {m} done", flush=True)
            results["ui_probe"].append(row)
            save()

    if args.external:
        ext = [json.loads(l) for l in open(args.external) if l.strip()][:args.external_n]
        for m in args.models:
            hits, rows = 0, []
            for i, a in enumerate(ext):
                q = a["conversations"][0]["value"]
                gold = a["conversations"][1]["value"]
                out = post(args.api, m, [{"role": "user", "content": q}], max_tokens=300)
                hit = " ".join(norm(gold)) in " ".join(norm(out)) if gold.strip() else False
                hits += 1 if hit else 0
                rows.append({"i": i, "gold": gold, "hit": hit, "out": out[:2000]})
                print(f"EXTERNAL {m} {i} hit={hit}", flush=True)
            results["external"][m] = {"hits": hits, "n": len(ext), "rows": rows}
            save()

    print("BENCH_DONE", flush=True)


if __name__ == "__main__":
    main()
