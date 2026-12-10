"""Generate publication-quality vector PDF and 300-DPI PNG figures from verified experimental data.

Writes independent copies into:
- research_paper/six_page/figures/
- research_paper/full_length/figures/
"""

from __future__ import annotations

import csv
import json
import shutil
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.5,
    "axes.titlesize": 9.5,
    "axes.labelsize": 8.5,
    "xtick.labelsize": 7.8,
    "ytick.labelsize": 7.8,
    "legend.fontsize": 7.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "docs" / "external-benchmarks"
OUT_DIRS = [
    ROOT / "research_paper" / "six_page" / "figures",
    ROOT / "research_paper" / "full_length" / "figures",
]
for d in OUT_DIRS:
    d.mkdir(parents=True, exist_ok=True)


def save_both(fig: plt.Figure, stem: str) -> None:
    for d in OUT_DIRS:
        fig.savefig(d / f"{stem}.pdf", bbox_inches="tight")
        fig.savefig(d / f"{stem}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_architecture_fig() -> None:
    fig, ax = plt.subplots(figsize=(8.4, 3.1))
    ax.set_xlim(0, 10.8)
    ax.set_ylim(0, 3.7)
    ax.axis("off")

    def box(x, y, w, h, title, sub, fc="#eef4fa", ec="#2b5c8f"):
        rect = mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.1",
            facecolor=fc, edgecolor=ec, linewidth=1.1
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h * 0.67, title, ha="center", va="center", fontweight="bold", fontsize=7.5, color="#111111")
        ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=6.4, color="#333333")

    def arrow(x1, y1, x2, y2, lbl="", lx=None, ly=None, rot=0):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color="#333333", lw=1.0))
        if lbl:
            ax.text(lx if lx is not None else (x1 + x2) / 2,
                    ly if ly is not None else (y1 + y2) / 2 + 0.12,
                    lbl, ha="center", va="center", fontsize=6.4, color="#444444", rotation=rot)

    # Main deterministic pipeline
    box(0.15, 2.2, 1.75, 1.15, "Solidity Input", "solc 0.8.20 (pinned)\nor version-aware AST", fc="#f7f7f7", ec="#555555")
    box(2.25, 2.2, 1.85, 1.15, "C++20 IR Builder", "ir.cpp: Typed AST\nScopes & Storage Keys", fc="#e8f1fa", ec="#1f5a96")
    box(4.45, 2.2, 1.95, 1.15, "CFG & Fail-Closed", "cfg.cpp + run_function()\nInheritance/Loop Gates", fc="#e8f1fa", ec="#1f5a96")
    box(6.75, 2.2, 1.90, 1.15, "5 Rule Visitors", "REN, TXO, ACC,\nUEC, TMP (DFS<=4096)", fc="#e8f1fa", ec="#1f5a96")
    box(9.00, 2.2, 1.65, 1.15, "JSON Report", "completed / partial\nFindings + Reasons", fc="#eaf6ee", ec="#2b7a4b")

    arrow(1.96, 2.77, 2.19, 2.77)
    arrow(4.16, 2.77, 4.39, 2.77)
    arrow(6.46, 2.77, 6.69, 2.77)
    arrow(8.71, 2.77, 8.94, 2.77)

    # Bottom branches: Remediation + Shadow ML
    box(0.90, 0.25, 3.65, 1.10, "Shadow ML (Disabled by Default)", "ml_adapter.py: LogReg (8 AST feats/rule)\nAdvisory only (SMARTSHIELD_ENABLE_ML)", fc="#fff7e6", ec="#b37400")
    box(5.55, 0.25, 4.45, 1.10, "Line-Based Remediation & Re-Verification", "remediation.py: Regex/line patches\nRecompile + SmartShield Rescan", fc="#f9ecec", ec="#9e2a2b")

    arrow(1.02, 2.14, 1.85, 1.42, "AST JSON", lx=1.08, ly=1.78)
    arrow(9.82, 2.14, 8.95, 1.42, "Findings", lx=9.75, ly=1.78)
    arrow(6.85, 1.42, 5.55, 2.14, "Re-verify loop", lx=6.55, ly=1.82, rot=-23)

    save_both(fig, "fig_architecture")


def make_coverage_fig() -> None:
    rows = list(csv.DictReader((EXT / "02_datasets" / "compiler_compatibility.csv").open()))
    datasets = ["smartbugs_curated", "solidifi", "smartbugs_wild"]
    labels = ["SmartBugs Curated\n(N = 143)", "SolidiFI\n(N = 350)", "SmartBugs Wild Sample\n(N = 300)"]

    def get_pct(ds, cfg, col):
        r = next(x for x in rows if x["dataset"] == ds and x["config"] == cfg)
        return 100.0 * int(r[col]) / int(r["total"])

    p0820 = [get_pct(d, "pinned_0820", "compile_ok") for d in datasets]
    va_comp = [get_pct(d, "version_aware", "compile_ok") for d in datasets]
    va_ana = [get_pct(d, "version_aware", "analysis_ok") for d in datasets]
    va_full = [get_pct(d, "version_aware", "full_completed") for d in datasets]

    x = np.arange(len(datasets))
    w = 0.19
    fig, ax = plt.subplots(figsize=(7.0, 3.1))
    b1 = ax.bar(x - 1.5 * w, p0820, w, label="Pinned solc 0.8.20 (Compile OK)", color="#c0392b")
    b2 = ax.bar(x - 0.5 * w, va_comp, w, label="Version-Aware (Compile OK)", color="#2980b9")
    b3 = ax.bar(x + 0.5 * w, va_ana, w, label="Version-Aware (Analysis OK)", color="#16a085")
    b4 = ax.bar(x + 1.5 * w, va_full, w, label="Version-Aware (Full Completed)", color="#27ae60")

    for bars in (b1, b2, b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.1f}%", ha="center", va="bottom", fontsize=6.5)

    ax.set_ylabel("Percentage of Contracts (%)")
    ax.set_title("Compiler Compatibility vs. Fail-Closed Full Completion Across External Benchmarks")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 134)
    ax.legend(ncol=2, loc="upper center", frameon=True)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    save_both(fig, "fig_coverage")


def make_detection_fig() -> None:
    rows = list(csv.DictReader((EXT / "05_processed_results" / "per_rule_results.csv").open()))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.0), sharey=True)

    # Panel A: SmartBugs Curated (all_analyzed, n=123)
    cur_rules = ["REN-001", "UEC-001", "TMP-001", "ACC-001"]
    ss_cur = [float(next(r["f1"] for r in rows if r["dataset"] == "smartbugs_curated" and r["cohort"] == "all_analyzed" and r["tool"] == "SmartShield" and r["rule"] == rl)) for rl in cur_rules]
    sl_cur = [float(next(r["f1"] for r in rows if r["dataset"] == "smartbugs_curated" and r["cohort"] == "all_analyzed" and r["tool"] == "Slither" and r["rule"] == rl)) for rl in cur_rules]

    x1 = np.arange(len(cur_rules))
    w = 0.34
    b1 = ax1.bar(x1 - w / 2, ss_cur, w, label="SmartShield", color="#1f5a96")
    b2 = ax1.bar(x1 + w / 2, sl_cur, w, label="Slither 0.11.6", color="#e67e22")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.02, f"{h:.2f}", ha="center", va="bottom", fontsize=6.6)
    ax1.set_title("(a) SmartBugs Curated (n = 123)")
    ax1.set_ylabel("F1 Score")
    ax1.set_xticks(x1)
    ax1.set_xticklabels(cur_rules)
    ax1.set_ylim(0, 1.12)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(loc="upper right")

    # Panel B: SolidiFI (all_analyzed)
    sf_cats = [
        ("solidifi_Re-entrancy", "REN-001", "Re-ent.\n(n=130)"),
        ("solidifi_Timestamp-Dependency", "TMP-001", "Time\n(n=137)"),
        ("solidifi_tx.origin", "TXO-001", "tx.orig\n(n=130)"),
        ("solidifi_Unhandled-Exceptions", "UEC-001", "Unhand.\n(n=130)"),
        ("solidifi_Unchecked-Send", "UEC-001", "Send\n(n=137)"),
    ]
    ss_sf = [float(next(r["f1"] for r in rows if r["dataset"] == ds and r["cohort"] == "all_analyzed" and r["tool"] == "SmartShield" and r["rule"] == rl)) for ds, rl, _ in sf_cats]
    sl_sf = [float(next(r["f1"] for r in rows if r["dataset"] == ds and r["cohort"] == "all_analyzed" and r["tool"] == "Slither" and r["rule"] == rl)) for ds, rl, _ in sf_cats]

    x2 = np.arange(len(sf_cats))
    b3 = ax2.bar(x2 - w / 2, ss_sf, w, label="SmartShield", color="#1f5a96")
    b4 = ax2.bar(x2 + w / 2, sl_sf, w, label="Slither 0.11.6", color="#e67e22")
    for bars in (b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.02, f"{h:.2f}", ha="center", va="bottom", fontsize=6.4)
    ax2.set_title("(b) SolidiFI vs. Negative Controls")
    ax2.set_xticks(x2)
    ax2.set_xticklabels([lbl for _, _, lbl in sf_cats])
    ax2.grid(axis="y", linestyle="--", alpha=0.35)

    fig.tight_layout()
    save_both(fig, "fig_detection_comparison")


def make_latency_fig() -> None:
    perf = json.loads((EXT / "05_processed_results" / "performance_summary.json").read_text())
    perf_rows = list(csv.DictReader((EXT / "05_processed_results" / "performance_results.csv").open()))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 2.9))

    cohorts = ["internal_0820_solcjs", "external_native_solc"]
    c_labels = ["solc-js 0.8.20\n(28 internal, 140 runs)", "Native solc.exe\n(23 curated, 115 runs)"]
    comp = [perf[c]["compile_ms"]["mean"] for c in cohorts]
    core = [perf[c]["core_ms"]["mean"] for c in cohorts]
    p95 = [perf[c]["e2e_ms"]["p95"] for c in cohorts]
    e2e = [perf[c]["e2e_ms"]["mean"] for c in cohorts]

    x = np.arange(2)
    ax1.bar(x, comp, 0.42, label="solc Compilation", color="#c0392b")
    ax1.bar(x, core, 0.42, bottom=comp, label="C++20 Core Engine", color="#1f5a96")
    ax1.errorbar(x, e2e, yerr=[[0, 0], [p95[i] - e2e[i] for i in range(2)]], fmt="none", ecolor="#111111", capsize=4, label="E2E P95 Upper")
    for i in range(2):
        ax1.text(x[i], p95[i] + 35, f"Mean: {e2e[i]:.1f} ms\n(Core: {core[i]:.1f} ms)", ha="center", va="bottom", fontsize=6.6)
    ax1.set_title("(a) Compilation vs. Core Latency")
    ax1.set_ylabel("Latency (ms)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(c_labels)
    ax1.set_ylim(0, 1680)
    ax1.legend(loc="upper right", fontsize=6.8)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)

    # Panel B: Core latency vs LOC scatter (per-contract trial mean)
    for cohort, lbl, clr, mrk in [
        ("internal_0820_solcjs", "Internal 0.8.20 (n=28)", "#1f5a96", "o"),
        ("external_native_solc", "Curated Native (n=23)", "#27ae60", "^"),
    ]:
        sub = [r for r in perf_rows if r["cohort"] == cohort]
        by_cid = {}
        for r in sub:
            by_cid.setdefault(r["contract_id"], []).append((int(r["loc"]), float(r["core_ms"])))
        locs = [vals[0][0] for vals in by_cid.values()]
        means = [statistics.mean(v[1] for v in vals) for vals in by_cid.values()]
        ax2.scatter(locs, means, label=lbl, color=clr, marker=mrk, s=26, alpha=0.85)

    ax2.set_title("(b) C++20 Core Latency vs. Contract Size")
    ax2.set_xlabel("Contract Size (LOC)")
    ax2.set_ylabel("Mean Core Latency (ms)")
    ax2.legend(loc="upper left", fontsize=6.8)
    ax2.grid(True, linestyle="--", alpha=0.35)

    fig.tight_layout()
    save_both(fig, "fig_latency")


def make_remediation_fig() -> None:
    rows = list(csv.DictReader((EXT / "05_processed_results" / "remediation_results.csv").open()))
    cohorts = [("internal_ml_corpus", "Internal Corpus\n(N = 21 cases)"), ("smartbugs_curated", "SmartBugs Curated\n(N = 31 cases)")]
    metrics = [
        ("Patch Generated", lambda sub: sum(r["patch_generated"] == "True" for r in sub)),
        ("Recompiled", lambda sub: sum(r["recompiled"] == "True" for r in sub)),
        ("SmartShield Cleared", lambda sub: sum(r["smartshield_target_cleared"] == "True" for r in sub)),
        ("Slither Pre>0 & Cleared", lambda sub: sum(int(r["slither_pre_hits"]) > 0 and r["slither_verified_cleared"] == "True" for r in sub)),
    ]

    x = np.arange(len(metrics))
    w = 0.34
    fig, ax = plt.subplots(figsize=(6.8, 2.8))
    colors = ["#1f5a96", "#27ae60"]
    for i, (ds, lbl) in enumerate(cohorts):
        sub = [r for r in rows if r["dataset"] == ds]
        vals = [100.0 * fn(sub) / len(sub) for _, fn in metrics]
        counts = [fn(sub) for _, fn in metrics]
        bars = ax.bar(x + (i - 0.5) * w, vals, w, label=lbl, color=colors[i])
        for bar, cnt in zip(bars, counts):
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.0f}%\n({cnt}/{len(sub)})", ha="center", va="bottom", fontsize=6.4)

    ax.set_ylabel("Share of Evaluated Cases (%)")
    ax.set_title("Automated Remediation Funnel & Independent Slither Verification")
    ax.set_xticks(x)
    ax.set_xticklabels([m[0] for m in metrics])
    ax.set_ylim(0, 118)
    ax.legend(loc="upper right")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    fig.tight_layout()
    save_both(fig, "fig_remediation")


def make_ml_generalization_fig() -> None:
    rows = list(csv.DictReader((EXT / "05_processed_results" / "ablation_ml_generalization.csv").open()))
    br = json.loads((ROOT / "ml" / "results" / "benchmark_results.json").read_text())
    rules = ["REN-001", "UEC-001", "TMP-001", "ACC-001"]
    int_f1 = [br["evaluations"]["fullCorpus"]["rules"][rl]["mlModel"]["f1"] for rl in rules]
    ext_f1 = [float(next(r["f1"] for r in rows if r["rule"] == rl)) for rl in rules]

    x = np.arange(len(rules))
    w = 0.34
    fig, ax = plt.subplots(figsize=(6.2, 2.7))
    b1 = ax.bar(x - w / 2, int_f1, w, label="Internal Corpus (N=28, 0.8.20)", color="#27ae60")
    b2 = ax.bar(x + w / 2, ext_f1, w, label="SmartBugs Curated (N=141, 0.4.x/0.5.x)", color="#c0392b")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.02, f"{h:.2f}", ha="center", va="bottom", fontsize=6.8)
    ax.set_ylabel("F1 Score")
    ax.set_title("ML Classifier Generalization Gap: Internal vs. External Contracts")
    ax.set_xticks(x)
    ax.set_xticklabels(rules)
    ax.set_ylim(0, 1.32)
    ax.legend(ncol=2, loc="upper center", frameon=True)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    fig.tight_layout()
    save_both(fig, "fig_ml_generalization")


if __name__ == "__main__":
    make_architecture_fig()
    make_coverage_fig()
    make_detection_fig()
    make_latency_fig()
    make_remediation_fig()
    make_ml_generalization_fig()
    print("Generated all figures in research_paper/{six_page,full_length}/figures/")
