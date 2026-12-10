"""Refresh SmartShield v2 evaluation with stack-safe analyzer, save all processed CSVs/JSON,
and generate publication-quality figures for docs/external-benchmarks/v2_improved/.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from run_v2_evaluation import (
    PROC,
    RAW,
    ROOT,
    V2,
    VIZ,
    compute_and_save_all_metrics,
    load_manifest,
    run_latency_eval,
    run_ml_generalization_check,
    run_parallel_eval,
    run_remediation_eval,
)


def load_csv_typed(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("compile_ok", "analysis_ok"):
            if k in r:
                r[k] = r[k] == "True"
        for k in ("total_ms", "compile_ms", "core_ms"):
            if k in r and r[k] != "":
                r[k] = float(r[k])
        for k in ("findings_total", "functions_total", "functions_completed", "functions_partial", "functions_unsupported"):
            if k in r and r[k] != "":
                r[k] = int(r[k])
    return rows


def generate_extra_charts(summary: dict[str, Any], perf_rows: list[dict[str, Any]], rem_rows: list[dict[str, Any]]) -> None:
    plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9})

    # 1. Coverage chart (renamed consistently as fig_coverage)
    comp = summary["compiler_compatibility"]
    func = summary["function_coverage"]
    datasets = ["smartbugs_curated", "solidifi", "smartbugs_wild"]
    labels = ["SmartBugs Curated\n(N = 143)", "SolidiFI\n(N = 350)", "SmartBugs Wild\n(N = 300)"]
    va_comp = [100.0 * next(r["compile_ok"] / r["total"] for r in comp if r["dataset"] == d and r["tool"] == "SmartShield_v2") for d in datasets]
    va_ana = [100.0 * next(r["analysis_ok"] / r["total"] for r in comp if r["dataset"] == d and r["tool"] == "SmartShield_v2") for d in datasets]
    fn_pct = [next(r["functions_completed_pct"] for r in func if r["dataset"] == d) for d in datasets]
    va_full = [100.0 * next(r["full_completed"] / r["total"] for r in comp if r["dataset"] == d and r["tool"] == "SmartShield_v2") for d in datasets]

    x = np.arange(3)
    w = 0.2
    fig, ax = plt.subplots(figsize=(6.8, 2.8))
    b1 = ax.bar(x - 1.5 * w, va_comp, w, label="Compile OK (%)", color="#1f77b4")
    b2 = ax.bar(x - 0.5 * w, va_ana, w, label="Analyzer OK (%)", color="#17becf")
    b3 = ax.bar(x + 0.5 * w, fn_pct, w, label="Completed Functions (%)", color="#2ca02c")
    b4 = ax.bar(x + 1.5 * w, va_full, w, label="Full Contract Completed (%)", color="#ff7f0e")
    for bars in (b1, b2, b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{h:.1f}%", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)
    ax.set_ylabel("Percentage (%)")
    ax.set_title("Multi-Version Coverage & Function-Level Completion Across 793 External Contracts")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 134)
    ax.legend(ncol=2, fontsize=7.8, loc="upper right")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(VIZ / "fig_coverage.pdf")
    fig.savefig(VIZ / "fig_coverage.png", dpi=300)
    plt.close(fig)

    # 2. Detection comparison chart (Curated + SolidiFI)
    det = summary["per_rule_detection"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True)
    cur_rules = ["REN-001", "UEC-001", "TMP-001", "ACC-001"]
    ss_c = [next(r["f1"] for r in det if r["dataset"] == "smartbugs_curated" and r["cohort"] == "all_analyzed" and r["tool"] == "SmartShield_v2" and r["rule"] == rl) for rl in cur_rules]
    sl_c = [next(r["f1"] for r in det if r["dataset"] == "smartbugs_curated" and r["cohort"] == "all_analyzed" and r["tool"] == "Slither_0.11.6" and r["rule"] == rl) for rl in cur_rules]
    x1 = np.arange(len(cur_rules))
    w1 = 0.36
    bc1 = ax1.bar(x1 - w1 / 2, ss_c, w1, label="SmartShield", color="#1f5a8a")
    bc2 = ax1.bar(x1 + w1 / 2, sl_c, w1, label="Slither 0.11.6", color="#e67e22")
    for b in list(bc1) + list(bc2):
        ax1.annotate(f"{b.get_height():.2f}", xy=(b.get_x() + b.get_width() / 2, b.get_height()), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom", fontsize=7.2)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(cur_rules)
    ax1.set_ylim(0, 1.15)
    ax1.set_ylabel("F1 Score")
    ax1.set_title("(a) SmartBugs Curated (n = 137)")
    ax1.legend(fontsize=7.8, loc="upper right")
    ax1.grid(axis="y", linestyle="--", alpha=0.3)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    sol_specs = [
        ("solidifi_Re-entrancy", "REN-001", "Re-ent."),
        ("solidifi_Timestamp-Dependency", "TMP-001", "Time"),
        ("solidifi_tx.origin", "TXO-001", "tx.origin"),
        ("solidifi_Unhandled-Exceptions", "UEC-001", "Unhand."),
        ("solidifi_Unchecked-Send", "UEC-001", "Send"),
    ]
    ss_s = [next(r["f1"] for r in det if r["dataset"] == ds and r["cohort"] == "all_analyzed" and r["tool"] == "SmartShield_v2" and r["rule"] == rl) for ds, rl, _ in sol_specs]
    sl_s = [next(r["f1"] for r in det if r["dataset"] == ds and r["cohort"] == "all_analyzed" and r["tool"] == "Slither_0.11.6" and r["rule"] == rl) for ds, rl, _ in sol_specs]
    x2 = np.arange(len(sol_specs))
    bs1 = ax2.bar(x2 - w1 / 2, ss_s, w1, color="#1f5a8a")
    bs2 = ax2.bar(x2 + w1 / 2, sl_s, w1, color="#e67e22")
    for b in list(bs1) + list(bs2):
        ax2.annotate(f"{b.get_height():.2f}", xy=(b.get_x() + b.get_width() / 2, b.get_height()), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom", fontsize=7.2)
    ax2.set_xticks(x2)
    ax2.set_xticklabels([lbl for _, _, lbl in sol_specs])
    ax2.set_title("(b) SolidiFI vs. Negative Controls (n = 126)")
    ax2.grid(axis="y", linestyle="--", alpha=0.3)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(VIZ / "fig_detection_comparison.pdf")
    fig.savefig(VIZ / "fig_detection_comparison.png", dpi=300)
    plt.close(fig)

    # 3. Latency chart (compile vs core + LOC scaling)
    perf = summary["performance"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.8, 2.4))
    cohorts = ["internal_28_native_solc", "external_curated_native_solc"]
    c_labels = ["Internal 0.8.20\n(28, 140 runs)", "Curated Multi-Ver\n(24, 120 runs)"]
    comp_m = [perf[c]["compile_ms"]["mean"] for c in cohorts]
    core_m = [perf[c]["core_ms"]["mean"] for c in cohorts]
    p95_m = [perf[c]["e2e_ms"]["p95"] for c in cohorts]
    e2e_m = [perf[c]["e2e_ms"]["mean"] for c in cohorts]
    xp = np.arange(2)
    ax1.bar(xp, comp_m, 0.45, label="Native solc compile", color="#c0392b")
    ax1.bar(xp, core_m, 0.45, bottom=comp_m, label="C++20 core engine", color="#2980b9")
    ax1.errorbar(xp, e2e_m, yerr=[np.zeros(2), np.array(p95_m) - np.array(e2e_m)], fmt="none", ecolor="black", capsize=4, label="E2E P95 Upper")
    for idx_i, (cm, km, em) in enumerate(zip(comp_m, core_m, e2e_m)):
        ax1.annotate(f"E2E: {em:.1f} ms\n(Core: {km:.1f} ms)", xy=(idx_i, p95_m[idx_i]), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.2)
    ax1.set_xticks(xp)
    ax1.set_xticklabels(c_labels)
    ax1.set_ylim(0, max(p95_m) * 1.45)
    ax1.set_ylabel("Latency (ms)")
    ax1.set_title("(a) Native Multi-Version Latency")
    ax1.legend(fontsize=7, loc="upper left")
    ax1.grid(axis="y", linestyle="--", alpha=0.3)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Aggregate core latency by contract_id
    by_cid: dict[str, dict[str, Any]] = {}
    for r in perf_rows:
        cid = r["contract_id"]
        by_cid.setdefault(cid, {"loc": int(r["loc"]), "cohort": r["cohort"], "vals": []})["vals"].append(float(r["core_ms"]))
    int_pts = [(v["loc"], float(np.mean(v["vals"]))) for v in by_cid.values() if v["cohort"] == "internal_28_native_solc"]
    ext_pts = [(v["loc"], float(np.mean(v["vals"]))) for v in by_cid.values() if v["cohort"] == "external_curated_native_solc"]
    if int_pts:
        ax2.scatter([p[0] for p in int_pts], [p[1] for p in int_pts], s=18, alpha=0.85, color="#1f5a8a", label="Internal 0.8.20")
    if ext_pts:
        ax2.scatter([p[0] for p in ext_pts], [p[1] for p in ext_pts], s=20, marker="^", alpha=0.85, color="#2ca02c", label="Curated Native")
    ax2.set_xlabel("Contract Size (LOC)")
    ax2.set_ylabel("Mean Core Latency (ms)")
    ax2.set_title("(b) C++20 Core Scaling by LOC")
    ax2.legend(fontsize=7.2, loc="upper left")
    ax2.grid(True, linestyle="--", alpha=0.3)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(VIZ / "fig_latency.pdf")
    fig.savefig(VIZ / "fig_latency.png", dpi=300)
    plt.close(fig)

    # 4. Remediation funnel chart
    rem = summary["remediation_summary"]
    stages = ["Patch\nGenerated", "Recompiled", "SmartShield\nCleared", "Slither Cleared\n(of Pre>0)"]
    int_gen = sum(1 for r in rem_rows if r["dataset"] == "internal_ml_corpus" and r["patch_generated"])
    cur_gen = sum(1 for r in rem_rows if r["dataset"] == "smartbugs_curated" and r["patch_generated"])
    int_pre_den = sum(1 for r in rem_rows if r["dataset"] == "internal_ml_corpus" and r["slither_pre_hits"] > 0)
    cur_pre_den = sum(1 for r in rem_rows if r["dataset"] == "smartbugs_curated" and r["slither_pre_hits"] > 0)
    int_pre_sl = sum(1 for r in rem_rows if r["dataset"] == "internal_ml_corpus" and r["slither_pre_hits"] > 0 and r["slither_verified_cleared"])
    cur_pre_sl = sum(1 for r in rem_rows if r["dataset"] == "smartbugs_curated" and r["slither_pre_hits"] > 0 and r["slither_verified_cleared"])
    int_vals = [100.0 * int_gen / rem["internal_total"], 100.0 * rem["internal_recompiled"] / rem["internal_total"], 100.0 * rem["internal_ss_cleared"] / rem["internal_total"], 100.0 * int_pre_sl / int_pre_den]
    cur_vals = [100.0 * cur_gen / rem["curated_total"], 100.0 * rem["curated_recompiled"] / rem["curated_total"], 100.0 * rem["curated_ss_cleared"] / rem["curated_total"], 100.0 * cur_pre_sl / cur_pre_den]
    xr = np.arange(4)
    fig, ax = plt.subplots(figsize=(6.4, 2.7))
    r1 = ax.bar(xr - 0.18, int_vals, 0.35, label=f"Internal Corpus (N={rem['internal_total']}, Pre>0={int_pre_den})", color="#1f5a8a")
    r2 = ax.bar(xr + 0.18, cur_vals, 0.35, label=f"SmartBugs Curated (N={rem['curated_total']}, Pre>0={cur_pre_den})", color="#27ae60")
    for b, num, den in zip(r1, [int_gen, rem["internal_recompiled"], rem["internal_ss_cleared"], int_pre_sl], [rem["internal_total"]] * 3 + [int_pre_den]):
        ax.annotate(f"{b.get_height():.0f}%\n({num}/{den})", xy=(b.get_x() + b.get_width() / 2, b.get_height()), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom", fontsize=7.2)
    for b, num, den in zip(r2, [cur_gen, rem["curated_recompiled"], rem["curated_ss_cleared"], cur_pre_sl], [rem["curated_total"]] * 3 + [cur_pre_den]):
        ax.annotate(f"{b.get_height():.0f}%\n({num}/{den})", xy=(b.get_x() + b.get_width() / 2, b.get_height()), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom", fontsize=7.2)
    ax.set_xticks(xr)
    ax.set_xticklabels(stages)
    ax.set_ylim(0, 134)
    ax.set_ylabel("Share of Cases (%)")
    ax.set_title("Automated Remediation Funnel & Independent Slither Verification")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(VIZ / "fig_remediation.pdf")
    fig.savefig(VIZ / "fig_remediation.png", dpi=300)
    plt.close(fig)

    # Save CSV confusion_matrices and benchmark_summary_v2.csv
    with (PROC / "confusion_matrices.csv").open("w", newline="", encoding="utf-8") as f:
        fields = ["dataset", "cohort", "tool", "rule", "n_eligible", "tp", "fp", "tn", "fn", "precision", "recall", "f1", "fpr"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in det:
            w.writerow({k: r[k] for k in fields})

    with (V2 / "benchmark_summary_v2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(comp[0].keys()))
        w.writeheader()
        w.writerows(comp)


def main() -> None:
    ss_all = {}
    for ds in ("smartbugs_curated", "solidifi", "smartbugs_wild"):
        ss_all[ds] = run_parallel_eval(ds, "smartshield", workers=4)
    sl_all = {
        "smartbugs_curated": load_csv_typed(RAW / "baselines" / "slither_curated.csv")
        if (RAW / "baselines" / "slither_curated.csv").exists()
        else load_csv_typed(RAW / "baselines" / "slither_smartbugs_curated.csv"),
        "solidifi": load_csv_typed(RAW / "baselines" / "slither_solidifi.csv"),
    }
    print("Refreshing latency evaluation...")
    perf_rows, perf_summary = run_latency_eval()
    print("Refreshing remediation evaluation...")
    rem_rows = run_remediation_eval(ss_all["smartbugs_curated"])
    print("Refreshing ML generalization check...")
    ml_rows = run_ml_generalization_check()
    compute_and_save_all_metrics(ss_all, sl_all, perf_summary, perf_rows, rem_rows, ml_rows)
    summary = json.loads((V2 / "benchmark_summary_v2.json").read_text(encoding="utf-8"))
    generate_extra_charts(summary, perf_rows, rem_rows)
    print("ALL V2 REFRESH ARTIFACTS & CHARTS COMPLETE")


if __name__ == "__main__":
    main()
