#!/usr/bin/env python3
"""Comparison charts from a judged results JSON.

Input format (one entry per model, in display order):

{
  "pack_size": 28,
  "categories": ["General ag & skills", "Diagnosis", "Knowledge", "Production"],
  "models": [
    {"name": "base", "pass": 11, "partial": 4, "fail": 13, "weighted": 13.0,
     "category_pct": {"General ag & skills": 42.9, "Diagnosis": 38.9,
                      "Knowledge": 65.0, "Production": 0.0},
     "hard_fails": 0, "ui_refusals": 2,
     "external": {"hits": 30, "n": 30, "label": "AgXQA"},
     "vision": {"pass": 2, "partial": 2, "fail": 0, "of": 4}   // or null
    }
  ]
}

Writes four PNGs to --out-dir:
  chart1-overall.png     stacked pass/partial/fail with weighted scores
  chart2-categories.png  per-category weighted % grouped bars
  chart3-external.png    external-set accuracy (if any model has it)
  chart4-reliability.png hard fails + UI refusals, and vision where present

Requires matplotlib + numpy.
"""
import argparse, json, os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PALETTE = ["#8a8f98", "#2563eb", "#16a34a", "#7c3aed", "#6b7280",
           "#db2777", "#d97706", "#0891b2"]
FAIL_RED = "#d64545"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11,
    "axes.edgecolor": "#cccccc", "axes.linewidth": 0.8,
    "axes.titlesize": 14, "axes.titleweight": "bold",
    "figure.facecolor": "white", "axes.facecolor": "white",
})


def style(ax, ymax=None):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    if ymax:
        ax.set_ylim(0, ymax)
    ax.tick_params(length=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    data = json.load(open(args.results))
    models = data["models"]
    names = [m["name"] for m in models]
    colors = [PALETTE[i % len(PALETTE)] for i in range(len(models))]
    pack_n = data.get("pack_size", max(m["pass"] + m["partial"] + m["fail"] for m in models))
    n = len(models)
    x = np.arange(n)

    # ---- Chart 1: overall ----
    passes = np.array([m["pass"] for m in models], dtype=float)
    partials = np.array([m["partial"] for m in models], dtype=float)
    fails = np.array([m["fail"] for m in models], dtype=float)
    fig, ax = plt.subplots(figsize=(max(7.2, 1.6 * n), 4.8))
    ax.bar(x, passes, 0.56, color=colors, label="Pass")
    ax.bar(x, partials, 0.56, bottom=passes, color=colors, alpha=0.38, label="Partial")
    ax.bar(x, fails, 0.56, bottom=passes + partials, color=FAIL_RED, alpha=0.75, label="Fail")
    for i, m in enumerate(models):
        ax.text(i, passes[i] / 2, str(m["pass"]), ha="center", va="center",
                color="white", fontweight="bold")
        if partials[i]:
            ax.text(i, passes[i] + partials[i] / 2, str(m["partial"]), ha="center",
                    va="center", color="#333333", fontweight="bold")
        ax.text(i, passes[i] + partials[i] + fails[i] / 2, str(m["fail"]), ha="center",
                va="center", color="white", fontweight="bold")
        ax.text(i, pack_n + pack_n * 0.05, f"w {m['weighted']}", ha="center",
                fontweight="bold", color="#333333", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=9.5)
    ax.set_ylabel(f"Bench items (of {pack_n})")
    ax.set_title("Overall Results (weighted score above bar)", pad=30)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3)
    style(ax, pack_n * 1.12)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out_dir, "chart1-overall.png"), dpi=200)
    plt.close(fig)

    # ---- Chart 2: categories ----
    cats = data.get("categories") or list(models[0].get("category_pct", {}).keys())
    if cats:
        fig, ax = plt.subplots(figsize=(max(8.4, 1.1 * n + 4), 5.0))
        cx = np.arange(len(cats))
        w = min(0.13, 0.8 / n)
        for j, m in enumerate(models):
            vals = [m.get("category_pct", {}).get(c, 0.0) for c in cats]
            bars = ax.bar(cx + (j - (n - 1) / 2) * w, vals, w, color=colors[j], label=m["name"])
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v + 2, f"{v:.0f}", ha="center",
                        fontsize=7.5, color="#333333")
        ax.set_xticks(cx)
        ax.set_xticklabels(cats)
        ax.set_ylabel("Weighted score (% of max)")
        ax.set_title("Weighted Score by Category (one shared mapping)")
        ax.legend(frameon=False, loc="upper left", fontsize=9, ncol=2)
        style(ax, 118)
        fig.tight_layout()
        fig.savefig(os.path.join(args.out_dir, "chart2-categories.png"), dpi=200)
        plt.close(fig)

    # ---- Chart 3: external set ----
    ext = [m.get("external") for m in models]
    if any(ext):
        label = next((e["label"] for e in ext if e), "External set")
        vals, labs = [], []
        for e in ext:
            if e:
                vals.append(100.0 * e["hits"] / e["n"])
                labs.append(f"{e['hits']}/{e['n']}")
            else:
                vals.append(0.0)
                labs.append("—")
        fig, ax = plt.subplots(figsize=(max(7.2, 1.6 * n), 4.8))
        bars = ax.bar(x, vals, 0.56, color=colors)
        for b, lab in zip(bars, labs):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.2, lab,
                    ha="center", fontweight="bold", color="#333333")
        ax.set_xticks(x)
        ax.set_xticklabels(names, fontsize=9.5)
        ax.set_ylabel("Accuracy (%)")
        ax.set_title(f"{label} — external QA set (verbatim-scored; read the misses)")
        style(ax, 114)
        fig.tight_layout()
        fig.savefig(os.path.join(args.out_dir, "chart3-external.png"), dpi=200)
        plt.close(fig)

    # ---- Chart 4: reliability + vision ----
    has_vision = any(m.get("vision") for m in models)
    fig, axes = plt.subplots(1, 2 if has_vision else 1,
                             figsize=(10.4 if has_vision else 6.4, 4.8))
    ax1 = axes[0] if has_vision else axes
    w = 0.34
    hard = [m.get("hard_fails", 0) for m in models]
    ui = [m.get("ui_refusals", 0) for m in models]
    b1 = ax1.bar(x - w / 2, hard, w, color=FAIL_RED, label="Hard fails")
    b2 = ax1.bar(x + w / 2, ui, w, color="#f59e0b", label="UI refusals")
    for bars in (b1, b2):
        for b in bars:
            ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.07,
                     str(int(b.get_height())), ha="center", fontweight="bold",
                     color="#333333")
    ax1.set_xticks(x)
    ax1.set_xticklabels(names, fontsize=9)
    ax1.set_ylabel("Count (lower is better)")
    ax1.set_title("Reliability")
    ax1.legend(frameon=False, loc="upper right", fontsize=9)
    style(ax1, max(hard + ui + [1]) * 1.35)
    if has_vision:
        ax2 = axes[1]
        vis = [(i, m) for i, m in enumerate(models) if m.get("vision")]
        vx = np.arange(len(vis))
        vp = np.array([m["vision"]["pass"] for _, m in vis], dtype=float)
        vpart = np.array([m["vision"]["partial"] for _, m in vis], dtype=float)
        vfail = np.array([m["vision"]["fail"] for _, m in vis], dtype=float)
        vcolors = [colors[i] for i, _ in vis]
        ax2.bar(vx, vp, 0.46, color=vcolors, label="Pass")
        ax2.bar(vx, vpart, 0.46, bottom=vp, color=vcolors, alpha=0.38, label="Partial")
        ax2.bar(vx, vfail, 0.46, bottom=vp + vpart, color=FAIL_RED, alpha=0.75, label="Fail")
        ax2.set_xticks(vx)
        ax2.set_xticklabels([m["name"] for _, m in vis])
        of = vis[0][1]["vision"].get("of", int(vp[0] + vpart[0] + vfail[0]))
        ax2.set_ylabel(f"Photo tests (of {of})")
        ax2.set_title("Vision (text-only models excluded)")
        ax2.legend(frameon=False, loc="upper right", fontsize=9)
        style(ax2, of * 1.15)
    fig.suptitle("Reliability & Vision" if has_vision else "Reliability",
                 fontweight="bold", fontsize=14)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out_dir, "chart4-reliability.png"), dpi=200)
    plt.close(fig)

    print(f"charts written to {args.out_dir}")


if __name__ == "__main__":
    main()
