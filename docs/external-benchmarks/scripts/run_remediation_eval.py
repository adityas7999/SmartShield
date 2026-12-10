"""Evaluate SmartShield automated remediation with independent Slither verification."""

from __future__ import annotations

import csv
import difflib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = Path(__file__).resolve().parent
for p in (str(ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from backend.app.remediation import generate_patch
from run_benchmark import (
    compile_pinned_0820,
    compile_version_aware,
    run_slither,
    run_smartshield_core,
    select_solc_version,
)

RAW_REM_DIR = ROOT / "docs" / "external-benchmarks" / "04_raw_results" / "remediation"
OUT_CSV = ROOT / "docs" / "external-benchmarks" / "05_processed_results" / "remediation_results.csv"


def slither_checks_for_rule(slither_out: dict | None, rule_id: str) -> list[str]:
    if not slither_out:
        return []
    mapping = {
        "REN-001": {"reentrancy-eth", "reentrancy-no-eth", "reentrancy-benign", "reentrancy-events", "reentrancy-unlimited-gas"},
        "TXO-001": {"tx-origin"},
        "ACC-001": {"unprotected-upgrade", "suicidal", "arbitrary-send-eth"},
        "UEC-001": {"unchecked-lowlevel", "unchecked-send", "low-level-calls"},
        "TMP-001": {"timestamp", "weak-prng"},
    }
    targets = mapping.get(rule_id, set())
    found = []
    for d in slither_out.get("results", {}).get("detectors", []):
        if d.get("check") in targets:
            found.append(d.get("check"))
    return found


def evaluate_contract(dataset: str, contract_id: str, sol_path: Path, version_aware: bool) -> list[dict[str, object]]:
    source = sol_path.read_text(encoding="utf-8", errors="replace")
    pragma_line = next((l for l in source.splitlines() if "pragma solidity" in l), "")
    solc_ver = select_solc_version(pragma_line) if version_aware else "0.8.20"

    if version_aware:
        c_ok, c_out, c_msg, _ = compile_version_aware(source, sol_path.name, solc_ver)
    else:
        c_ok, c_out, c_msg, _ = compile_pinned_0820(source, sol_path.name)
    if not c_ok or not c_out:
        return []

    a_ok, a_out, _, _ = run_smartshield_core(c_out, source, sol_path.name)
    if not a_ok or not a_out:
        return []

    findings = a_out.get("findings", [])
    if not findings:
        return []

    # Run Slither before patch
    s_ok_pre, s_out_pre, _, _ = run_slither(sol_path, solc_ver)

    rows = []
    # Test remediation per finding (first occurrence per rule to keep clean)
    seen_rules = set()
    for f in findings:
        rule_id = f["ruleId"]
        if rule_id in seen_rules:
            continue
        seen_rules.add(rule_id)

        patched_src, explanation = generate_patch(source, f)
        patch_changed = patched_src.strip() != source.strip()

        case_dir = RAW_REM_DIR / f"{dataset}_{contract_id}_{rule_id}"
        case_dir.mkdir(parents=True, exist_ok=True)
        (case_dir / "original.sol").write_text(source, encoding="utf-8")
        (case_dir / "patched.sol").write_text(patched_src, encoding="utf-8")
        diff_txt = "".join(difflib.unified_diff(
            source.splitlines(keepends=True),
            patched_src.splitlines(keepends=True),
            fromfile="original.sol",
            tofile="patched.sol",
        ))
        (case_dir / "patch.diff").write_text(diff_txt, encoding="utf-8")

        if not patch_changed:
            rows.append({
                "dataset": dataset,
                "contract_id": contract_id,
                "rule_id": rule_id,
                "solc_version": solc_ver,
                "patch_generated": False,
                "recompiled": False,
                "smartshield_target_cleared": False,
                "smartshield_new_findings": 0,
                "slither_pre_hits": len(slither_checks_for_rule(s_out_pre, rule_id)) if s_ok_pre else -1,
                "slither_post_hits": -1,
                "slither_verified_cleared": False,
                "notes": explanation,
            })
            continue

        # Recompile patched
        if version_aware:
            pc_ok, pc_out, pc_msg, _ = compile_version_aware(patched_src, sol_path.name, solc_ver)
        else:
            pc_ok, pc_out, pc_msg, _ = compile_pinned_0820(patched_src, sol_path.name)

        if not pc_ok or not pc_out:
            rows.append({
                "dataset": dataset,
                "contract_id": contract_id,
                "rule_id": rule_id,
                "solc_version": solc_ver,
                "patch_generated": True,
                "recompiled": False,
                "smartshield_target_cleared": False,
                "smartshield_new_findings": 0,
                "slither_pre_hits": len(slither_checks_for_rule(s_out_pre, rule_id)) if s_ok_pre else -1,
                "slither_post_hits": -1,
                "slither_verified_cleared": False,
                "notes": f"recompile_failed: {pc_msg[:150]}",
            })
            continue

        # Re-analyze with SmartShield
        pa_ok, pa_out, _, _ = run_smartshield_core(pc_out, patched_src, sol_path.name)
        pre_count = sum(1 for x in findings if x["ruleId"] == rule_id)
        post_findings = pa_out.get("findings", []) if (pa_ok and pa_out) else []
        post_count = sum(1 for x in post_findings if x["ruleId"] == rule_id)
        new_other = sum(1 for x in post_findings if x["ruleId"] != rule_id) - sum(1 for x in findings if x["ruleId"] != rule_id)

        # Independent Slither check on patched file
        with tempfile.NamedTemporaryFile(suffix=".sol", delete=False, mode="w", encoding="utf-8") as tf:
            tf.write(patched_src)
            tmp_path = Path(tf.name)
        try:
            s_ok_post, s_out_post, _, _ = run_slither(tmp_path, solc_ver)
        finally:
            tmp_path.unlink(missing_ok=True)

        pre_hits = len(slither_checks_for_rule(s_out_pre, rule_id)) if s_ok_pre else -1
        post_hits = len(slither_checks_for_rule(s_out_post, rule_id)) if s_ok_post else -1
        slither_cleared = (s_ok_pre and s_ok_post and post_hits == 0)

        rows.append({
            "dataset": dataset,
            "contract_id": contract_id,
            "rule_id": rule_id,
            "solc_version": solc_ver,
            "patch_generated": True,
            "recompiled": True,
            "smartshield_target_cleared": post_count == 0,
            "smartshield_new_findings": max(0, new_other),
            "slither_pre_hits": pre_hits,
            "slither_post_hits": post_hits,
            "slither_verified_cleared": slither_cleared,
            "notes": f"pre={pre_count},post={post_count}",
        })
    return rows


def main() -> None:
    all_rows = []
    # 1. Internal 14 vulnerable contracts
    internal_dir = ROOT / "ml" / "corpus" / "sources"
    for p in sorted(internal_dir.glob("*_vuln.sol")) + sorted(internal_dir.glob("*_high.sol")):
        all_rows.extend(evaluate_contract("internal_ml_corpus", p.stem, p, version_aware=False))

    # 2. SmartBugs Curated contracts that had SmartShield findings in version_aware
    curated_csv = ROOT / "docs" / "external-benchmarks" / "04_raw_results" / "smartbugs_curated" / "version_aware.csv"
    if curated_csv.exists():
        with curated_csv.open("r", encoding="utf-8") as f:
            cur_rows = [r for r in csv.DictReader(f) if int(r.get("findings_total", 0)) > 0]
        manifest_path = ROOT / "docs" / "external-benchmarks" / "02_datasets" / "smartbugs_curated_manifest.csv"
        with manifest_path.open("r", encoding="utf-8") as f:
            path_map = {r["contract_id"]: r["source_path"] for r in csv.DictReader(f)}
        for r in cur_rows[:25]:
            cid = r["contract_id"]
            sp = ROOT / ".cache" / "datasets" / "smartbugs-curated" / path_map[cid]
            all_rows.extend(evaluate_contract("smartbugs_curated", cid, sp, version_aware=True))

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    if all_rows:
        with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
            w.writeheader()
            w.writerows(all_rows)
    print(f"Remediation evaluation complete: {len(all_rows)} cases -> {OUT_CSV}")


if __name__ == "__main__":
    main()
