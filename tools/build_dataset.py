#!/usr/bin/env python3
"""Generalized dataset builder for the failure-driven training loop.

Merges any number of JSONL row pools ({"conversations": [{"from":
"human"/"gpt", "value": ...}]} or {"messages": [{"role": ..., "content":
...}]}), then:

  1. scrubs contaminant rows (denylist substrings + credential-shaped
     regexes, checked on the raw line before parsing),
  2. drops rows whose normalized first user turn matches the eval
     holdout (near-duplicates leak too, not just byte-identical rows),
  3. dedupes by normalized first user turn, keeping the LONGEST answer
     (ties: earlier-listed pool wins),
  4. writes the merged set + a JSON build report (counts per stage,
     kept-by-source, domain share), and asserts the leak count is 0.

Usage:
  python build_dataset.py --pools a.jsonl b.jsonl c.jsonl \
      --holdout eval-holdout.jsonl --out train.jsonl \
      --report build-report.json \
      --domain-keywords cannabis,hemp,thc,cbd \
      --scrub-extra my-denylist.txt

Replace the example denylist entries in DEFAULT_DENYLIST with your own
project's private/infrastructure terms before building anything you
might publish — the scrub doubles as the pre-publish gate.
"""
import argparse, collections, hashlib, json, random, re, sys

# Example entries — replace with your own infrastructure/private terms.
DEFAULT_DENYLIST = [
    "192.168.", "10.0.", "172.16.",  # private network prefixes
    "example-operator-name",          # <- your operator/people names here
    "example-internal-hostname",      # <- your internal hostnames here
]
CREDENTIAL_PATTERNS = [
    re.compile(r"\bpassword\b", re.I),
    re.compile(r"\bapi[_-]?key\b", re.I),
    re.compile(r"\bsecret\b", re.I),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]


def norm(s):
    """Dedupe/leak key: lowercase, keep [a-z0-9 ], collapse whitespace."""
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def turns(row):
    """Return (first_user_turn, last_assistant_turn) from either row shape."""
    conv = row.get("conversations") or row.get("messages") or []
    human, gpt = "", ""
    for t in conv:
        role = t.get("from") or t.get("role")
        val = t.get("value") or t.get("content") or ""
        if role in ("human", "user") and not human:
            human = val if isinstance(val, str) else ""
        if role in ("gpt", "assistant"):
            gpt = val if isinstance(val, str) else gpt
    return human, gpt


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pools", nargs="+", required=True,
                    help="input JSONL pools, in priority order (first wins ties)")
    ap.add_argument("--holdout", required=True, help="eval holdout JSONL to exclude")
    ap.add_argument("--out", required=True, help="output JSONL")
    ap.add_argument("--report", default=None, help="build report JSON path")
    ap.add_argument("--domain-keywords", default="",
                    help="comma-separated keywords for the domain-share report")
    ap.add_argument("--scrub-extra", default=None,
                    help="file with extra denylist substrings, one per line")
    ap.add_argument("--seed", type=int, default=3407)
    args = ap.parse_args()

    denylist = list(DEFAULT_DENYLIST)
    if args.scrub_extra:
        denylist += [l.strip().lower() for l in open(args.scrub_extra) if l.strip()]

    def is_bad(raw_line):
        low = raw_line.lower()
        return any(p in low for p in denylist) or any(rx.search(raw_line) for rx in CREDENTIAL_PATTERNS)

    holdout_keys = set()
    for line in open(args.holdout):
        line = line.strip()
        if not line:
            continue
        try:
            h, _ = turns(json.loads(line))
        except Exception:
            continue
        if h:
            holdout_keys.add(hashlib.md5(norm(h).encode()).hexdigest())

    stats = collections.Counter()
    kept_by_source = collections.Counter()
    best = {}  # key -> (answer_len, -priority, row, source_name)

    for prio, path in enumerate(args.pools):
        name = path.rsplit("/", 1)[-1]
        try:
            lines = open(path).readlines()
        except FileNotFoundError:
            print(f"MISSING {path}", file=sys.stderr)
            continue
        stats[f"in_{name}"] = len(lines)
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if is_bad(line):
                stats["scrubbed"] += 1
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                stats["unparseable"] += 1
                continue
            human, gpt = turns(row)
            if not human or not gpt:
                stats["no_qa"] += 1
                continue
            key = hashlib.md5(norm(human).encode()).hexdigest()
            if key in holdout_keys:
                stats["holdout_dropped"] += 1
                continue
            cand = (len(gpt), -prio, row, name)
            if key not in best:
                best[key] = cand
            else:
                stats["dupes"] += 1
                if cand[:2] > best[key][:2]:
                    best[key] = cand

    rows = []
    for _, (_, _, row, name) in best.items():
        rows.append(row)
        kept_by_source[name] += 1
    random.Random(args.seed).shuffle(rows)

    with open(args.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Leak check as a separate assertion over the written output.
    leaks = 0
    for line in open(args.out):
        h, _ = turns(json.loads(line))
        if h and hashlib.md5(norm(h).encode()).hexdigest() in holdout_keys:
            leaks += 1

    report = {
        "total_in": sum(v for k, v in stats.items() if k.startswith("in_")),
        "dupes_dropped": stats["dupes"],
        "scrubbed_dropped": stats["scrubbed"],
        "holdout_dropped": stats["holdout_dropped"],
        "no_qa_dropped": stats["no_qa"],
        "unparseable": stats["unparseable"],
        "final_rows": len(rows),
        "holdout_leaks_verified": leaks,
        "kept_by_source": dict(kept_by_source),
        "per_source_in": {k[3:]: v for k, v in stats.items() if k.startswith("in_")},
    }
    if args.domain_keywords:
        kws = [k.strip().lower() for k in args.domain_keywords.split(",") if k.strip()]
        rx = re.compile("|".join(re.escape(k) for k in kws), re.I)
        n_dom = sum(1 for r in rows if rx.search(json.dumps(r, ensure_ascii=False)))
        report["domain_rows"] = n_dom
        report["domain_pct"] = round(100 * n_dom / len(rows), 1) if rows else 0.0

    print(json.dumps(report, indent=1))
    if args.report:
        json.dump(report, open(args.report, "w"), indent=1)
    if leaks:
        print(f"FATAL: {leaks} holdout leaks in output", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
