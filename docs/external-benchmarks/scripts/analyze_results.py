"""Aggregate external benchmark results, compute metrics with 95% Wilson CIs, and generate charts."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs" / "external-benchmarks"
RAW = BASE / "04_raw_results"
PROC = BASE / "05_processed_results"
VIZ = BASE / "07_visualisations"
PROC.mkdir(parents=True, exist_ok=True)


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def load_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def compute_binary(tp: int, fp: int, tn: int, fn: int) -> dict[str, Any]:
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0
    acc = (tp + tn) / (tp + fp + tn + fn) if (tp + fp + tn + fn) > 0 else 0.0
    rec_ci = wilson_ci(tp, tp + fn)
    prec_ci = wilson_ci(tp, tp + fp)
    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "precision_ci95": prec_ci,
        "recall": round(rec, 4),
        "recall_ci95": rec_ci,
        "specificity": round(spec, 4),
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
        "fnr": round(fnr, 4),
    }


def slither_maps_to_rule(slither_checks: set[str], rule: str) -> bool:
    mapping = {
        "REN-001": {"reentrancy-eth", "reentrancy-no-eth", "reentrancy-benign", "reentrancy-events", "reentrancy-unlimited-gas"},
        "TXO-001": {"tx-origin"},
        "ACC-001": {"unprotected-upgrade", "suicidal", "arbitrary-send-eth"},
        "UEC-001": {"unchecked-lowlevel", "unchecked-send", "low-level-calls"},
        "TMP-001": {"timestamp", "weak-prng"},
    }
    return bool(slither_checks & mapping.get(rule, set()))


def eval_curated(ss_rows: list[dict[str, str]], sl_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    manifest = {r["contract_id"]: r for r in load_csv(BASE / "02_datasets" / "smartbugs_curated_manifest.csv")}
    ss_map = {r["contract_id"]: r for r in ss_rows}
    sl_map = {r["contract_id"]: r for r in sl_rows}

    cat_to_rule = {
        "reentrancy": "REN-001",
        "unchecked_low_level_calls": "UEC-001",
        "time_manipulation": "TMP-001",
        "access_control": "ACC-001",
    }

    out = []
    for cat, rule in cat_to_rule.items():
        for cohort_name, filter_fn in [
            ("all_analyzed", lambda r: r["analysis_ok"] == "True"),
            ("completed_only", lambda r: r["status"] == "completed"),
        ]:
            tp = fp = tn = fn = 0
            sl_tp = sl_fp = sl_tn = sl_fn = 0
            n_elig = 0
            for cid, m in manifest.items():
                r_ss = ss_map.get(cid)
                r_sl = sl_map.get(cid)
                if not r_ss or not filter_fn(r_ss):
                    continue
                if not r_sl or r_sl["analysis_ok"] != "True":
                    continue
                n_elig += 1
                cats = set(m["categories"].split(";"))
                gt = 1 if cat in cats else 0
                ss_pred = 1 if rule in set(r_ss["findings_rules"].split(";")) else 0
                sl_checks = set(r_sl["findings_rules"].split(";")) if r_sl["findings_rules"] else set()
                sl_pred = 1 if slither_maps_to_rule(sl_checks, rule) else 0

                if gt == 1 and ss_pred == 1: tp += 1
                elif gt == 0 and ss_pred == 1: fp += 1
                elif gt == 0 and ss_pred == 0: tn += 1
                elif gt == 1 and ss_pred == 0: fn += 1

                if gt == 1 and sl_pred == 1: sl_tp += 1
                elif gt == 0 and sl_pred == 1: sl_fp += 1
                elif gt == 0 and sl_pred == 0: sl_tn += 1
                elif gt == 1 and sl_pred == 0: sl_fn += 1

            m_ss = compute_binary(tp, fp, tn, fn)
            m_sl = compute_binary(sl_tp, sl_fp, sl_tn, sl_fn)
            out.append({"dataset": "smartbugs_curated", "cohort": cohort_name, "tool": "SmartShield", "rule": rule, "n_eligible": n_elig, **m_ss})
            out.append({"dataset": "smartbugs_curated", "cohort": cohort_name, "tool": "Slither", "rule": rule, "n_eligible": n_elig, **m_sl})
    return out


def eval_solidifi(ss_rows: list[dict[str, str]], sl_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    manifest = {r["contract_id"]: r for r in load_csv(BASE / "02_datasets" / "solidifi_manifest.csv")}
    ss_map = {r["contract_id"]: r for r in ss_rows}
    sl_map = {r["contract_id"]: r for r in sl_rows}

    cat_to_rule = {
        "Re-entrancy": "REN-001",
        "tx.origin": "TXO-001",
        "Timestamp-Dependency": "TMP-001",
        "Unhandled-Exceptions": "UEC-001",
        "Unchecked-Send": "UEC-001",
    }

    out = []
    for cat, rule in cat_to_rule.items():
        # Ground truth: contracts in `cat` are positive for `rule`, contracts in `Overflow-Underflow` or `TOD` are negative
        for cohort_name, filter_fn in [
            ("all_analyzed", lambda r: r["analysis_ok"] == "True"),
            ("completed_only", lambda r: r["status"] == "completed"),
        ]:
            tp = fp = tn = fn = 0
            sl_tp = sl_fp = sl_tn = sl_fn = 0
            n_elig = 0
            for cid, m in manifest.items():
                m_cat = m["category"]
                if m_cat != cat and m_cat not in ("Overflow-Underflow", "TOD"):
                    continue
                r_ss = ss_map.get(cid)
                r_sl = sl_map.get(cid)
                if not r_ss or not filter_fn(r_ss):
                    continue
                if not r_sl or r_sl["analysis_ok"] != "True":
                    continue
                n_elig += 1
                gt = 1 if m_cat == cat else 0
                ss_pred = 1 if rule in set(r_ss["findings_rules"].split(";")) else 0
                sl_checks = set(r_sl["findings_rules"].split(";")) if r_sl["findings_rules"] else set()
                sl_pred = 1 if slither_maps_to_rule(sl_checks, rule) else 0

                if gt == 1 and ss_pred == 1: tp += 1
                elif gt == 0 and ss_pred == 1: fp += 1
                elif gt == 0 and ss_pred == 0: tn += 1
                elif gt == 1 and ss_pred == 0: fn += 1

                if gt == 1 and sl_pred == 1: sl_tp += 1
                elif gt == 0 and sl_pred == 1: sl_fp += 1
                elif gt == 0 and sl_pred == 0: sl_tn += 1
                elif gt == 1 and sl_pred == 0: sl_fn += 1

            m_ss = compute_binary(tp, fp, tn, fn)
            m_sl = compute_binary(sl_tp, sl_fp, sl_tn, sl_fn)
            out.append({"dataset": f"solidifi_{cat}", "cohort": cohort_name, "tool": "SmartShield", "rule": rule, "n_eligible": n_elig, **m_ss})
            out.append({"dataset": f"solidifi_{cat}", "cohort": cohort_name, "tool": "Slither", "rule": rule, "n_eligible": n_elig, **m_sl})
    return out


def make_charts(comp_rows: list[dict[str, Any]], rule_rows: list[dict[str, Any]]) -> None:
    # 1. Compiler & Analysis Coverage chart
    (VIZ / "dataset_coverage").mkdir(parents=True, exist_ok=True)
    datasets = ["smartbugs_curated", "solidifi", "smartbugs_wild"]
    labels = ["SmartBugs Curated\n(N=143)", "SolidiFI\n(N=350)", "SmartBugs Wild\n(N=300)"]

    pinned_comp = []
    va_comp = []
    va_full = []
    for ds in datasets:
        p = next((r for r in comp_rows if r["dataset"] == ds and r["config"] == "pinned_0820"), None)
        v = next((r for r in comp_rows if r["dataset"] == ds and r["config"] == "version_aware"), None)
        pinned_comp.append(100.0 * p["compile_ok"] / p["total"] if p else 0.0)
        va_comp.append(100.0 * v["compile_ok"] / v["total"] if v else 0.0)
        va_full.append(100.0 * v["full_completed"] / v["total"] if v else 0.0)

    x = np.arange(len(datasets))
    w = 0.25
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(x - w, pinned_comp, w, label="Pinned solc 0.8.20 (Compile OK)", color="#d9534f")
    ax.bar(x, va_comp, w, label="Version-Aware solc (Compile OK)", color="#5bc0de")
    ax.bar(x + w, va_full, w, label="Version-Aware (Full Completed)", color="#5cb85c")
    ax.set_ylabel("Percentage of Contracts (%)")
    ax.set_title("Compilation Coverage vs. Full Analysis Completion Across External Datasets")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 105)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(VIZ / "dataset_coverage" / "compiler_and_completion_coverage.png", dpi=180)
    plt.close(fig)

    # 2. Per-rule F1 comparison on SmartBugs Curated (all_analyzed)
    (VIZ / "per_rule_comparisons").mkdir(parents=True, exist_ok=True)
    cur_all = [r for r in rule_rows if r["dataset"] == "smartbugs_curated" and r["cohort"] == "all_analyzed"]
    rules = ["REN-001", "UEC-001", "ACC-001", "TMP-001"]
    ss_f1 = [next((r["f1"] for r in cur_all if r["tool"] == "SmartShield" and r["rule"] == rl), 0.0) for rl in rules]
    sl_f1 = [next((r["f1"] for r in cur_all if r["tool"] == "Slither" and r["rule"] == rl), 0.0) for rl in rules]

    x2 = np.arange(len(rules))
    w2 = 0.35
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.bar(x2 - w2 / 2, ss_f1, w2, label="SmartShield (Version-Aware)", color="#2c7bb6")
    ax.bar(x2 + w2 / 2, sl_f1, w2, label="Slither 0.11.6", color="#fdae61")
    ax.set_ylabel("F1 Score")
    ax.set_title("Per-Rule F1 Comparison on SmartBugs Curated (All Analyzed Contracts)")
    ax.set_xticks(x2)
    ax.set_xticklabels(rules)
    ax.set_ylim(0, 1.05)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(VIZ / "per_rule_comparisons" / "smartbugs_curated_f1.png", dpi=180)
    plt.close(fig)

    # 3. Latency Breakdown chart (solc-js vs native solc vs C++ core)
    perf_path = PROC / "performance_summary.json"
    if perf_path.exists():
        (VIZ / "performance").mkdir(parents=True, exist_ok=True)
        perf = json.loads(perf_path.read_text(encoding="utf-8"))
        cohorts = ["internal_0820_solcjs", "external_native_solc"]
        c_labels = ["Pinned solc-js 0.8.20\n(28 internal, 140 trials)", "Version-Aware Native solc\n(23 curated, 115 trials)"]
        comp_means = [perf[c]["compile_ms"]["mean"] for c in cohorts]
        core_means = [perf[c]["core_ms"]["mean"] for c in cohorts]

        fig, ax = plt.subplots(figsize=(7.5, 4.2))
        x3 = np.arange(len(cohorts))
        ax.bar(x3, comp_means, 0.45, label="solc Compilation (ms)", color="#d9534f")
        ax.bar(x3, core_means, 0.45, bottom=comp_means, label="SmartShield C++20 Core (ms)", color="#2c7bb6")
        ax.set_ylabel("Mean Latency (ms)")
        ax.set_title("End-to-End Latency Breakdown: solc-js vs. Native solc")
        ax.set_xticks(x3)
        ax.set_xticklabels(c_labels)
        ax.legend()
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        fig.tight_layout()
        fig.savefig(VIZ / "performance" / "latency_breakdown.png", dpi=180)
        plt.close(fig)


def main() -> None:
    runs = [
        ("smartbugs_curated", "pinned_0820", RAW / "smartbugs_curated" / "pinned_0820.csv"),
        ("smartbugs_curated", "version_aware", RAW / "smartbugs_curated" / "version_aware.csv"),
        ("smartbugs_curated", "slither", RAW / "baselines" / "slither_curated.csv"),
        ("solidifi", "pinned_0820", RAW / "solidifi" / "pinned_0820.csv"),
        ("solidifi", "version_aware", RAW / "solidifi" / "version_aware.csv"),
        ("solidifi", "slither", RAW / "baselines" / "slither_solidifi.csv"),
        ("smartbugs_wild", "pinned_0820", RAW / "smartbugs_wild" / "pinned_0820.csv"),
        ("smartbugs_wild", "version_aware", RAW / "smartbugs_wild" / "version_aware.csv"),
    ]

    comp_rows = []
    for ds, cfg, p in runs:
        rows = load_csv(p)
        if not rows:
            continue
        comp_rows.append({
            "dataset": ds,
            "config": cfg,
            "total": len(rows),
            "compile_ok": sum(1 for r in rows if r["compile_ok"] == "True"),
            "analysis_ok": sum(1 for r in rows if r["analysis_ok"] == "True"),
            "full_completed": sum(1 for r in rows if r["status"] == "completed"),
            "partial": sum(1 for r in rows if r["status"] == "partial"),
            "compile_failed": sum(1 for r in rows if r["status"] == "compile_failed"),
            "analyzer_failed": sum(1 for r in rows if r["status"] == "analyzer_failed"),
        })

    comp_csv = BASE / "02_datasets" / "compiler_compatibility.csv"
    with comp_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
        w.writeheader()
        w.writerows(comp_rows)

    sb_ss = load_csv(RAW / "smartbugs_curated" / "version_aware.csv")
    sb_sl = load_csv(RAW / "baselines" / "slither_curated.csv")
    sf_ss = load_csv(RAW / "solidifi" / "version_aware.csv")
    sf_sl = load_csv(RAW / "baselines" / "slither_solidifi.csv")

    rule_rows = eval_curated(sb_ss, sb_sl) + eval_solidifi(sf_ss, sf_sl)
    rule_csv = PROC / "per_rule_results.csv"
    with rule_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rule_rows[0].keys()))
        w.writeheader()
        w.writerows(rule_rows)

    summary = {"compatibility": comp_rows, "per_rule": rule_rows}
    (BASE / "benchmark_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    make_charts(comp_rows, rule_rows)

    print("=== COMPATIBILITY SUMMARY ===")
    for r in comp_rows:
        print(r)
    print("\n=== PER-RULE METRICS (all_analyzed) ===")
    for r in rule_rows:
        if r["cohort"] == "all_analyzed":
            print(f"{r['dataset']:28s} | {r['tool']:11s} | {r['rule']:7s} | n={r['n_eligible']:3d} | TP={r['tp']:2d} FP={r['fp']:2d} TN={r['tn']:3d} FN={r['fn']:2d} | P={r['precision']:.3f} R={r['recall']:.3f} F1={r['f1']:.3f}")


if __name__ == "__main__":
    main()
