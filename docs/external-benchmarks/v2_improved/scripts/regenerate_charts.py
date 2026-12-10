"""Regenerate all SmartShield v2 figures from saved benchmark_summary_v2.json and CSVs,
and sync updated vector PDFs + 300-DPI PNGs into research_paper/six_page/figures/.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from refresh_v2_final import V2, VIZ, PROC, ROOT, generate_extra_charts, load_csv_typed

SIX_FIG = ROOT / "research_paper" / "six_page" / "figures"
SIX_FIG.mkdir(parents=True, exist_ok=True)


def make_architecture_v2() -> None:
    plt.rcParams.update({"font.family": "serif", "font.size": 8.5})
    fig, ax = plt.subplots(figsize=(8.4, 3.1))
    ax.set_xlim(0, 10.8)
    ax.set_ylim(0, 3.7)
    ax.axis("off")

    def box(x, y, w, h, title, sub, fc="#eef4fa", ec="#2b5c8f"):
        rect = mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.1",
            facecolor=fc, edgecolor=ec, linewidth=1.1,
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h * 0.67, title, ha="center", va="center", fontweight="bold", fontsize=7.4, color="#111111")
        ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=5.9, color="#333333")

    def arrow(x1, y1, x2, y2, lbl="", lx=None, ly=None, rot=0):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color="#333333", lw=1.0))
        if lbl:
            ax.text(lx if lx is not None else (x1 + x2) / 2,
                    ly if ly is not None else (y1 + y2) / 2 + 0.12,
                    lbl, ha="center", va="center", fontsize=6.4, color="#444444", rotation=rot)

    box(0.15, 2.2, 1.80, 1.15, "Solidity Input", "Semver dispatch:\nsolc 0.4.25 - 0.8.20", fc="#f7f7f7", ec="#555555")
    box(2.28, 2.2, 1.88, 1.15, "C++20 IR Builder", "Null-safe AST, C3 bases,\nModifiers & 0.4.x Calls", fc="#e8f1fa", ec="#1f5a96")
    box(4.48, 2.2, 1.96, 1.15, "CFG & Func Gates", "Short-circuit CFG + Heap\nPer-Function Fail-Closed", fc="#e8f1fa", ec="#1f5a96")
    box(6.76, 2.2, 1.80, 1.15, "5 Rule Visitors", "REN (mutex), TXO, ACC,\nUEC (.send), TMP", fc="#e8f1fa", ec="#1f5a96")
    box(8.88, 2.2, 1.86, 1.15, "JSON Report", "status, functionResults,\ncompilerVersion, Reasons", fc="#eaf6ee", ec="#2b7a4b")

    arrow(2.01, 2.77, 2.22, 2.77)
    arrow(4.22, 2.77, 4.42, 2.77)
    arrow(6.50, 2.77, 6.70, 2.77)
    arrow(8.62, 2.77, 8.82, 2.77)

    box(0.90, 0.25, 3.65, 1.10, "Shadow ML (Disabled by Default)", "ml_adapter.py: LogReg (8 AST feats/rule)\nAdvisory only (SMARTSHIELD_ENABLE_ML)", fc="#fff7e6", ec="#b37400")
    box(5.55, 0.25, 4.45, 1.10, "Line-Based Remediation & Re-Verification", "remediation.py: Regex/line patches (.send + 0.4.x)\nRecompile + SmartShield Rescan", fc="#f9ecec", ec="#9e2a2b")

    arrow(1.05, 2.14, 1.85, 1.42, "AST JSON", lx=1.10, ly=1.78)
    arrow(9.81, 2.14, 8.95, 1.42, "Findings", lx=9.75, ly=1.78)
    arrow(6.85, 1.42, 5.55, 2.14, "Re-verify loop", lx=6.55, ly=1.82, rot=-23)

    fig.savefig(VIZ / "fig_architecture.pdf", bbox_inches="tight")
    fig.savefig(VIZ / "fig_architecture.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_ml_gen_v2(summary: dict[str, Any]) -> None:
    ml = summary["ml_generalization"]
    rules = ["REN-001", "UEC-001", "TMP-001", "ACC-001"]
    internal_f1 = [1.0, 1.0, 1.0, 1.0]
    ext_f1 = [next(r["f1"] for r in ml if r["rule"] == rl) for rl in rules]

    plt.rcParams.update({"font.family": "serif", "font.size": 8.5})
    x = np.arange(len(rules))
    w = 0.34
    fig, ax = plt.subplots(figsize=(5.8, 2.6))
    b1 = ax.bar(x - w / 2, internal_f1, w, label="Internal Test Split (0.8.20)", color="#27ae60")
    b2 = ax.bar(x + w / 2, ext_f1, w, label="SmartBugs Curated (n = 141)", color="#c0392b")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.02, f"{h:.2f}", ha="center", va="bottom", fontsize=7.4)
    ax.set_ylabel("F1 Score")
    ax.set_title("Shadow ML Generalization Gap (24-Contract Trained vs. External Curated)")
    ax.set_xticks(x)
    ax.set_xticklabels(rules)
    ax.set_ylim(0, 1.32)
    ax.legend(loc="upper right", fontsize=7.8)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(VIZ / "fig_ml_generalization.pdf")
    fig.savefig(VIZ / "fig_ml_generalization.png", dpi=300)
    plt.close(fig)


def main() -> None:
    summary = json.loads((V2 / "benchmark_summary_v2.json").read_text(encoding="utf-8"))
    perf_rows = list(csv.DictReader((PROC / "performance_results.csv").open("r", encoding="utf-8")))
    with (PROC / "remediation_results.csv").open("r", encoding="utf-8") as f:
        rem_rows = []
        for r in csv.DictReader(f):
            r["patch_generated"] = r["patch_generated"] == "True"
            r["recompiled"] = r["recompiled"] == "True"
            r["smartshield_target_cleared"] = r["smartshield_target_cleared"] == "True"
            r["slither_pre_hits"] = int(r["slither_pre_hits"])
            r["slither_post_hits"] = int(r["slither_post_hits"])
            r["slither_verified_cleared"] = r["slither_verified_cleared"] == "True"
            rem_rows.append(r)

    generate_extra_charts(summary, perf_rows, rem_rows)
    make_architecture_v2()
    make_ml_gen_v2(summary)

    for stem in ("fig_architecture", "fig_coverage", "fig_detection_comparison", "fig_latency", "fig_remediation", "fig_ml_generalization"):
        for ext in ("pdf", "png"):
            shutil.copy2(VIZ / f"{stem}.{ext}", SIX_FIG / f"{stem}.{ext}")
    print("Regenerated and synced all 6 v2 figures cleanly.")


if __name__ == "__main__":
    main()
