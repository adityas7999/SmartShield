"""Verify key numbers in README.md and RESULTS.md against v2_improved/05_processed_results."""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "docs" / "external-benchmarks" / "v2_improved" / "05_processed_results"
README_PATH = ROOT / "README.md"
RESULTS_PATH = ROOT / "docs" / "external-benchmarks" / "v2_improved" / "06_analysis" / "RESULTS.md"


def load_csv(name: str) -> list[dict[str, str]]:
    with (PROCESSED / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def assert_contains(text: str, needle: str, label: str, doc_name: str) -> None:
    if needle not in text:
        raise AssertionError(f"[{doc_name}] Missing expected value {needle!r} for {label}")


def main() -> int:
    readme = README_PATH.read_text(encoding="utf-8")
    results = RESULTS_PATH.read_text(encoding="utf-8")

    # 1. Compiler compatibility & coverage %
    compat = {(r["dataset"], r["tool"]): r for r in load_csv("compiler_compatibility.csv")}
    func_cov = {r["dataset"]: r for r in load_csv("function_coverage_summary.csv")}

    for dataset, ss_key in [
        ("smartbugs_curated", ("smartbugs_curated", "SmartShield_v2")),
        ("solidifi", ("solidifi", "SmartShield_v2")),
        ("smartbugs_wild", ("smartbugs_wild", "SmartShield_v2")),
    ]:
        row = compat[ss_key]
        total = int(row["total"])
        compile_ok = int(row["compile_ok"])
        full_ok = int(row["full_completed"])
        partial = int(row["partial"])
        compile_pct = f"{(100.0 * compile_ok / total):.1f}%"
        full_pct = f"{(100.0 * full_ok / total):.1f}%"
        partial_pct = f"{(100.0 * partial / total):.1f}%"

        fc = func_cov[dataset]
        fc_pct = f"{float(fc['functions_completed_pct']):.2f}%"

        for doc_name, doc_text in [("README.md", readme), ("RESULTS.md", results)]:
            assert_contains(doc_text, f"{compile_ok} ({compile_pct})", f"{dataset} compile_ok", doc_name)
            assert_contains(doc_text, f"{full_ok} ({full_pct})", f"{dataset} full_completed", doc_name)
            assert_contains(doc_text, f"{partial} ({partial_pct})", f"{dataset} partial", doc_name)
            assert_contains(doc_text, fc_pct, f"{dataset} functions_completed_pct", doc_name)

    # 2. Per-rule F1 vs Slither
    per_rule = {
        (r["dataset"], r["cohort"], r["tool"], r["rule"]): r
        for r in load_csv("per_rule_results.csv")
    }
    key_rules = [
        ("smartbugs_curated", "all_analyzed", "SmartShield_v2", "REN-001"),
        ("smartbugs_curated", "all_analyzed", "Slither_0.11.6", "REN-001"),
        ("smartbugs_curated", "all_analyzed", "SmartShield_v2", "UEC-001"),
        ("smartbugs_curated", "all_analyzed", "Slither_0.11.6", "UEC-001"),
        ("smartbugs_curated", "all_analyzed", "SmartShield_v2", "TMP-001"),
        ("smartbugs_curated", "all_analyzed", "Slither_0.11.6", "TMP-001"),
        ("smartbugs_curated", "all_analyzed", "SmartShield_v2", "ACC-001"),
        ("smartbugs_curated", "all_analyzed", "Slither_0.11.6", "ACC-001"),
        ("solidifi_Re-entrancy", "all_analyzed", "SmartShield_v2", "REN-001"),
        ("solidifi_Re-entrancy", "all_analyzed", "Slither_0.11.6", "REN-001"),
        ("solidifi_Timestamp-Dependency", "all_analyzed", "SmartShield_v2", "TMP-001"),
        ("solidifi_Timestamp-Dependency", "all_analyzed", "Slither_0.11.6", "TMP-001"),
        ("solidifi_tx.origin", "all_analyzed", "SmartShield_v2", "TXO-001"),
        ("solidifi_Unhandled-Exceptions", "all_analyzed", "SmartShield_v2", "UEC-001"),
        ("solidifi_Unchecked-Send", "all_analyzed", "SmartShield_v2", "UEC-001"),
    ]
    for key in key_rules:
        f1_str = f"{float(per_rule[key]['f1']):.4f}"
        for doc_name, doc_text in [("README.md", readme), ("RESULTS.md", results)]:
            assert_contains(doc_text, f1_str, f"per_rule F1 {key}", doc_name)

    # 3. Latency means from performance_summary.json
    perf = json.loads((PROCESSED / "performance_summary.json").read_text(encoding="utf-8"))
    for cohort in ("internal_28_native_solc", "external_curated_native_solc"):
        for phase in ("compile_ms", "core_ms", "e2e_ms"):
            mean_val = f"{perf[cohort][phase]['mean']:.2f}"
            for doc_name, doc_text in [("README.md", readme), ("RESULTS.md", results)]:
                assert_contains(doc_text, mean_val, f"{cohort}.{phase}.mean", doc_name)

    # 4. Remediation funnel counts from remediation_results.csv
    rem_rows = load_csv("remediation_results.csv")
    for ds, label in [("internal_ml_corpus", "Internal"), ("smartbugs_curated", "Curated")]:
        rows = [r for r in rem_rows if r["dataset"] == ds]
        attempted = len(rows)
        recompiled = sum(1 for r in rows if r["recompiled"].lower() == "true")
        ss_cleared = sum(1 for r in rows if r["smartshield_target_cleared"].lower() == "true")
        sl_pre = [r for r in rows if int(r["slither_pre_hits"]) > 0]
        sl_cleared = sum(1 for r in sl_pre if int(r["slither_post_hits"]) == 0)
        for doc_name, doc_text in [("README.md", readme), ("RESULTS.md", results)]:
            assert_contains(doc_text, str(attempted), f"{label} attempted", doc_name)
            assert_contains(doc_text, str(recompiled), f"{label} recompiled", doc_name)
            assert_contains(doc_text, str(ss_cleared), f"{label} ss_cleared", doc_name)
            assert_contains(doc_text, f"{sl_cleared} / {len(sl_pre)}", f"{label} slither_cleared", doc_name)

    # 5. Shadow ML generalization F1
    ml_rows = {r["rule"]: r for r in load_csv("ablation_ml_generalization.csv")}
    for rule, row in ml_rows.items():
        f1_str = f"{float(row['f1']):.4f}"
        for doc_name, doc_text in [("README.md", readme), ("RESULTS.md", results)]:
            assert_contains(doc_text, f1_str, f"ML generalization {rule} F1", doc_name)

    # 6. Ensure banned legacy claims do not reappear in README.md
    for banned in ["67.8 ms", "300×", "300x", "0.967", "0.944", "HistGradientBoosting", "40-D", "13/13"]:
        if re.search(re.escape(banned), readme):
            raise AssertionError(f"[README.md] Banned/stale claim found: {banned}")

    print("check_docs_numbers.py: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
