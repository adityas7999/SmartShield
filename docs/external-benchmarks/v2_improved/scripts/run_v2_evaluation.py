"""Complete reproducible v2 benchmark evaluation suite for improved SmartShield.

Preserves all original historical data under docs/external-benchmarks/01..08
and writes all updated v2 outputs cleanly under docs/external-benchmarks/v2_improved/.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.compiler import (
    CompilerError,
    compile_solidity,
    discover_compilers,
    gather_local_imports,
    select_compiler,
)
from backend.app.remediation import generate_patch
from ml.features.extractor import extract
from ml.features.schema import RULES as ML_RULES

import joblib
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ANALYZER_EXE = ROOT / "build" / "core" / "smartshield-analyzer.exe"
SLITHER_EXE = ROOT / ".venv" / "Scripts" / "slither.exe"
ORIG_DS = ROOT / "docs" / "external-benchmarks" / "02_datasets"
V2 = ROOT / "docs" / "external-benchmarks" / "v2_improved"
RAW = V2 / "04_raw_results"
PROC = V2 / "05_processed_results"
VIZ = V2 / "07_visualisations"


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / d
    return (round(max(0.0, c - h), 4), round(min(1.0, c + h), 4))


def compute_binary(tp: int, fp: int, tn: int, fn: int) -> dict[str, Any]:
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0
    acc = (tp + tn) / (tp + fp + tn + fn) if (tp + fp + tn + fn) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "precision_ci95": wilson_ci(tp, tp + fp),
        "recall": round(rec, 4),
        "recall_ci95": wilson_ci(tp, tp + fn),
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


def load_manifest(dataset: str) -> list[dict[str, str]]:
    if dataset == "smartbugs_curated":
        manifest = ORIG_DS / "smartbugs_curated_manifest.csv"
        base = ROOT / ".cache" / "datasets" / "smartbugs-curated"
    elif dataset == "solidifi":
        manifest = ORIG_DS / "solidifi_manifest.csv"
        base = ROOT / ".cache" / "datasets" / "SolidiFI-benchmark"
    elif dataset == "smartbugs_wild":
        manifest = ORIG_DS / "smartbugs_wild_sample_manifest.csv"
        base = ROOT / ".cache" / "datasets" / "smartbugs-wild"
    else:
        raise ValueError(dataset)
    with manifest.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["_full_path"] = str(base / r["source_path"])
    return rows


def run_core(compiler_output: dict[str, Any], source: str, file_name: str, timeout_s: int = 30) -> tuple[bool, dict[str, Any] | None, str, float]:
    t0 = time.perf_counter()
    req = {"compilerOutput": compiler_output, "source": source, "fileName": file_name}
    try:
        proc = subprocess.run(
            [str(ANALYZER_EXE)],
            input=json.dumps(req),
            text=True,
            capture_output=True,
            timeout=timeout_s,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0:
            return False, None, f"analyzer_exit_{proc.returncode}: {proc.stderr[:200]}", ms
        res = json.loads(proc.stdout)
        return True, res, "ok", ms
    except subprocess.TimeoutExpired:
        return False, None, "analyzer_timeout", (time.perf_counter() - t0) * 1000.0
    except Exception as exc:
        return False, None, f"analyzer_exception: {exc}", (time.perf_counter() - t0) * 1000.0


def eval_smartshield_one(dataset: str, row: dict[str, str], raw_dir: Path, available_bins: list) -> dict[str, Any]:
    sol_path = Path(row["_full_path"])
    cid = row["contract_id"]
    source = sol_path.read_text(encoding="utf-8", errors="replace")
    pragma = row.get("pragma", "")
    t0 = time.perf_counter()
    try:
        c_out, c_ver = compile_solidity(source, sol_path.name, base_dir=sol_path.parent, timeout_s=30)
        compile_ms = (time.perf_counter() - t0) * 1000.0
    except CompilerError as exc:
        compile_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "dataset": dataset,
            "contract_id": cid,
            "sha256": row["sha256"],
            "pragma": pragma,
            "solc_version": "",
            "compile_ok": False,
            "analysis_ok": False,
            "status": "compile_failed",
            "error_code": exc.code,
            "error_msg": exc.message[:200],
            "compile_ms": round(compile_ms, 2),
            "core_ms": 0.0,
            "total_ms": round(compile_ms, 2),
            "functions_total": 0,
            "functions_completed": 0,
            "functions_partial": 0,
            "functions_unsupported": 0,
            "findings_total": 0,
            "findings_rules": "",
            "unsupported_rules": "",
        }

    a_ok, a_out, a_msg, core_ms = run_core(c_out, source, sol_path.name)
    if not a_ok or a_out is None:
        return {
            "dataset": dataset,
            "contract_id": cid,
            "sha256": row["sha256"],
            "pragma": pragma,
            "solc_version": c_ver,
            "compile_ok": True,
            "analysis_ok": False,
            "status": "analyzer_failed",
            "error_code": "analyzer_error",
            "error_msg": a_msg[:200],
            "compile_ms": round(compile_ms, 2),
            "core_ms": round(core_ms, 2),
            "total_ms": round(compile_ms + core_ms, 2),
            "functions_total": 0,
            "functions_completed": 0,
            "functions_partial": 0,
            "functions_unsupported": 0,
            "findings_total": 0,
            "findings_rules": "",
            "unsupported_rules": "",
        }

    (raw_dir / f"{cid}.json").write_text(json.dumps(a_out), encoding="utf-8")
    fresults = a_out.get("functionResults", [])
    fn_comp = sum(1 for fr in fresults if fr.get("status") == "completed")
    fn_part = sum(1 for fr in fresults if fr.get("status") == "partial")
    fn_unsup = sum(1 for fr in fresults if fr.get("status") == "unsupported")
    rules_found = sorted({f["ruleId"] for f in a_out.get("findings", [])})
    unsup_rules = sorted({r["ruleId"] for r in a_out.get("ruleResults", []) if r.get("status") == "unsupported"})
    return {
        "dataset": dataset,
        "contract_id": cid,
        "sha256": row["sha256"],
        "pragma": pragma,
        "solc_version": c_ver,
        "compile_ok": True,
        "analysis_ok": True,
        "status": a_out.get("status", "unknown"),
        "error_code": "",
        "error_msg": "",
        "compile_ms": round(compile_ms, 2),
        "core_ms": round(core_ms, 2),
        "total_ms": round(compile_ms + core_ms, 2),
        "functions_total": len(fresults),
        "functions_completed": fn_comp,
        "functions_partial": fn_part,
        "functions_unsupported": fn_unsup,
        "findings_total": len(a_out.get("findings", [])),
        "findings_rules": ";".join(rules_found),
        "unsupported_rules": ";".join(unsup_rules),
    }


def eval_slither_one(dataset: str, row: dict[str, str], raw_dir: Path, available_bins: list) -> dict[str, Any]:
    sol_path = Path(row["_full_path"])
    cid = row["contract_id"]
    source = sol_path.read_text(encoding="utf-8", errors="replace")
    pragma = row.get("pragma", "")
    t0 = time.perf_counter()
    try:
        all_sources = gather_local_imports(sol_path.name, source, base_dir=sol_path.parent)
        selected = select_compiler(all_sources, available=available_bins)
        solc_cmd = selected.command[0] if selected.is_native else ""
        c_ver = selected.version_str
    except CompilerError as exc:
        return {
            "dataset": dataset, "contract_id": cid, "sha256": row["sha256"],
            "pragma": pragma, "solc_version": "", "compile_ok": False, "analysis_ok": False,
            "status": "compile_failed", "error_msg": exc.message[:200], "total_ms": 0.0,
            "findings_total": 0, "findings_rules": "",
        }
    if not solc_cmd:
        return {
            "dataset": dataset, "contract_id": cid, "sha256": row["sha256"],
            "pragma": pragma, "solc_version": c_ver, "compile_ok": False, "analysis_ok": False,
            "status": "compile_failed", "error_msg": "no_native_solc_for_slither", "total_ms": 0.0,
            "findings_total": 0, "findings_rules": "",
        }

    try:
        proc = subprocess.run(
            [str(SLITHER_EXE), str(sol_path), "--solc", solc_cmd, "--json", "-"],
            text=True, capture_output=True, timeout=60, encoding="utf-8", errors="replace", check=False,
        )
        ms = (time.perf_counter() - t0) * 1000.0
        if not proc.stdout.strip():
            return {
                "dataset": dataset, "contract_id": cid, "sha256": row["sha256"],
                "pragma": pragma, "solc_version": c_ver, "compile_ok": False, "analysis_ok": False,
                "status": "failed", "error_msg": f"slither_empty_stdout_exit_{proc.returncode}: {proc.stderr[:160]}",
                "total_ms": round(ms, 2), "findings_total": 0, "findings_rules": "",
            }
        out = json.loads(proc.stdout)
        if not out.get("success", False):
            err = out.get("error") or proc.stderr[:160]
            return {
                "dataset": dataset, "contract_id": cid, "sha256": row["sha256"],
                "pragma": pragma, "solc_version": c_ver, "compile_ok": False, "analysis_ok": False,
                "status": "failed", "error_msg": f"slither_failed: {str(err)[:160]}",
                "total_ms": round(ms, 2), "findings_total": 0, "findings_rules": "",
            }
        detectors = [d.get("check", "") for d in out.get("results", {}).get("detectors", [])]
        (raw_dir / f"{cid}.json").write_text(json.dumps(out), encoding="utf-8")
        return {
            "dataset": dataset, "contract_id": cid, "sha256": row["sha256"],
            "pragma": pragma, "solc_version": c_ver, "compile_ok": True, "analysis_ok": True,
            "status": "completed", "error_msg": "", "total_ms": round(ms, 2),
            "findings_total": len(detectors), "findings_rules": ";".join(sorted(set(detectors))),
        }
    except subprocess.TimeoutExpired:
        return {
            "dataset": dataset, "contract_id": cid, "sha256": row["sha256"],
            "pragma": pragma, "solc_version": c_ver, "compile_ok": False, "analysis_ok": False,
            "status": "timeout", "error_msg": "slither_timeout", "total_ms": 60000.0,
            "findings_total": 0, "findings_rules": "",
        }
    except Exception as exc:
        return {
            "dataset": dataset, "contract_id": cid, "sha256": row["sha256"],
            "pragma": pragma, "solc_version": c_ver, "compile_ok": False, "analysis_ok": False,
            "status": "failed", "error_msg": str(exc)[:180], "total_ms": 0.0,
            "findings_total": 0, "findings_rules": "",
        }


def run_parallel_eval(dataset: str, tool: str, workers: int = 4) -> list[dict[str, Any]]:
    targets = load_manifest(dataset)
    if tool == "smartshield":
        raw_dir = RAW / dataset
        csv_path = RAW / f"smartshield_{dataset}.csv"
        fn = eval_smartshield_one
    else:
        raw_dir = RAW / "baselines" / f"slither_{dataset}"
        csv_path = RAW / "baselines" / f"slither_{dataset}.csv"
        fn = eval_slither_one
    raw_dir.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    available = discover_compilers()
    rows_by_idx: dict[int, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        fut_map = {ex.submit(fn, dataset, row, raw_dir, available): i for i, row in enumerate(targets)}
        done = 0
        for fut in as_completed(fut_map):
            idx = fut_map[fut]
            rows_by_idx[idx] = fut.result()
            done += 1
            if done % 50 == 0 or done == len(targets):
                print(f"[{tool} | {dataset}] {done}/{len(targets)}", flush=True)

    ordered = [rows_by_idx[i] for i in range(len(targets))]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(ordered[0].keys()))
        w.writeheader()
        w.writerows(ordered)
    return ordered


def run_latency_eval() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    trials = 5
    rows = []

    def pct(vals: list[float], p: float) -> float:
        if not vals:
            return 0.0
        s = sorted(vals)
        return s[min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))]

    def summarize(vals: list[float]) -> dict[str, float]:
        if not vals:
            return {"mean": 0.0, "median": 0.0, "std": 0.0, "p90": 0.0, "p95": 0.0, "p99": 0.0}
        return {
            "mean": round(statistics.mean(vals), 2),
            "median": round(statistics.median(vals), 2),
            "std": round(statistics.stdev(vals) if len(vals) > 1 else 0.0, 2),
            "p90": round(pct(vals, 90), 2),
            "p95": round(pct(vals, 95), 2),
            "p99": round(pct(vals, 99), 2),
        }

    internal_files = sorted((ROOT / "ml" / "corpus" / "sources").glob("*.sol"))
    for p in internal_files:
        src = p.read_text(encoding="utf-8")
        loc = len(src.splitlines())
        for t in range(1, trials + 1):
            t0 = time.perf_counter()
            c_out, _ = compile_solidity(src, p.name)
            c_ms = (time.perf_counter() - t0) * 1000.0
            a_ok, _, _, a_ms = run_core(c_out, src, p.name)
            if a_ok:
                rows.append({
                    "cohort": "internal_28_native_solc",
                    "contract_id": p.stem,
                    "loc": loc,
                    "trial": t,
                    "compile_ms": round(c_ms, 2),
                    "core_ms": round(a_ms, 2),
                    "e2e_ms": round(c_ms + a_ms, 2),
                })

    sb_items = load_manifest("smartbugs_curated")[:25]
    for item in sb_items:
        p = Path(item["_full_path"])
        src = p.read_text(encoding="utf-8", errors="replace")
        loc = int(item["loc"])
        for t in range(1, trials + 1):
            t0 = time.perf_counter()
            try:
                c_out, _ = compile_solidity(src, p.name, base_dir=p.parent)
                c_ms = (time.perf_counter() - t0) * 1000.0
            except CompilerError:
                continue
            a_ok, _, _, a_ms = run_core(c_out, src, p.name)
            if a_ok:
                rows.append({
                    "cohort": "external_curated_native_solc",
                    "contract_id": item["contract_id"],
                    "loc": loc,
                    "trial": t,
                    "compile_ms": round(c_ms, 2),
                    "core_ms": round(a_ms, 2),
                    "e2e_ms": round(c_ms + a_ms, 2),
                })

    with (PROC / "performance_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = {}
    for cohort in ("internal_28_native_solc", "external_curated_native_solc"):
        sub = [r for r in rows if r["cohort"] == cohort]
        summary[cohort] = {
            "n_measurements": len(sub),
            "compile_ms": summarize([r["compile_ms"] for r in sub]),
            "core_ms": summarize([r["core_ms"] for r in sub]),
            "e2e_ms": summarize([r["e2e_ms"] for r in sub]),
        }
    (PROC / "performance_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return rows, summary


def run_remediation_eval(curated_ss_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    raw_rem = RAW / "remediation"
    raw_rem.mkdir(parents=True, exist_ok=True)
    avail = discover_compilers()

    def slither_hits(sl_out: dict[str, Any] | None, rule_id: str) -> int:
        if not sl_out:
            return -1
        det = {d.get("check", "") for d in sl_out.get("results", {}).get("detectors", [])}
        # count detectors matching rule
        mapping = {
            "REN-001": {"reentrancy-eth", "reentrancy-no-eth", "reentrancy-benign", "reentrancy-events", "reentrancy-unlimited-gas"},
            "TXO-001": {"tx-origin"},
            "ACC-001": {"unprotected-upgrade", "suicidal", "arbitrary-send-eth"},
            "UEC-001": {"unchecked-lowlevel", "unchecked-send", "low-level-calls"},
            "TMP-001": {"timestamp", "weak-prng"},
        }
        return sum(1 for d in sl_out.get("results", {}).get("detectors", []) if d.get("check") in mapping.get(rule_id, set()))

    def eval_one(ds: str, cid: str, sol_path: Path) -> list[dict[str, Any]]:
        src = sol_path.read_text(encoding="utf-8", errors="replace")
        try:
            c_out, c_ver = compile_solidity(src, sol_path.name, base_dir=sol_path.parent)
        except CompilerError:
            return []
        a_ok, a_out, _, _ = run_core(c_out, src, sol_path.name)
        if not a_ok or not a_out or not a_out.get("findings"):
            return []

        all_sources = gather_local_imports(sol_path.name, src, base_dir=sol_path.parent)
        sel = select_compiler(all_sources, avail)
        solc_bin = sel.command[0] if sel.is_native else ""

        def run_sl(p_file: Path) -> tuple[bool, dict | None]:
            if not solc_bin:
                return False, None
            proc = subprocess.run([str(SLITHER_EXE), str(p_file), "--solc", solc_bin, "--json", "-"],
                                  text=True, capture_output=True, timeout=60, encoding="utf-8", errors="replace", check=False)
            if not proc.stdout.strip():
                return False, None
            o = json.loads(proc.stdout)
            return bool(o.get("success")), o

        s_ok_pre, s_out_pre = run_sl(sol_path)
        out = []
        seen = set()
        for f in a_out["findings"]:
            rule_id = f["ruleId"]
            if rule_id in seen:
                continue
            seen.add(rule_id)
            patched, expl = generate_patch(src, f)
            changed = patched.strip() != src.strip()
            cdir = raw_rem / f"{ds}_{cid}_{rule_id}"
            cdir.mkdir(parents=True, exist_ok=True)
            (cdir / "original.sol").write_text(src, encoding="utf-8")
            (cdir / "patched.sol").write_text(patched, encoding="utf-8")
            pre_h = slither_hits(s_out_pre, rule_id) if s_ok_pre else -1
            if not changed:
                out.append({
                    "dataset": ds, "contract_id": cid, "rule_id": rule_id, "solc_version": c_ver,
                    "patch_generated": False, "recompiled": False, "smartshield_target_cleared": False,
                    "slither_pre_hits": pre_h, "slither_post_hits": -1, "slither_verified_cleared": False,
                    "notes": expl,
                })
                continue
            try:
                pc_out, _ = compile_solidity(patched, sol_path.name, base_dir=sol_path.parent)
            except CompilerError as exc:
                out.append({
                    "dataset": ds, "contract_id": cid, "rule_id": rule_id, "solc_version": c_ver,
                    "patch_generated": True, "recompiled": False, "smartshield_target_cleared": False,
                    "slither_pre_hits": pre_h, "slither_post_hits": -1, "slither_verified_cleared": False,
                    "notes": exc.message[:140],
                })
                continue
            pa_ok, pa_out, _, _ = run_core(pc_out, patched, sol_path.name)
            post_cnt = sum(1 for x in (pa_out or {}).get("findings", []) if x["ruleId"] == rule_id)
            with tempfile.NamedTemporaryFile(suffix=".sol", delete=False, mode="w", encoding="utf-8") as tf:
                tf.write(patched)
                tmp = Path(tf.name)
            try:
                s_ok_post, s_out_post = run_sl(tmp)
            finally:
                tmp.unlink(missing_ok=True)
            post_h = slither_hits(s_out_post, rule_id) if s_ok_post else -1
            out.append({
                "dataset": ds, "contract_id": cid, "rule_id": rule_id, "solc_version": c_ver,
                "patch_generated": True, "recompiled": True, "smartshield_target_cleared": (pa_ok and post_cnt == 0),
                "slither_pre_hits": pre_h, "slither_post_hits": post_h,
                "slither_verified_cleared": (s_ok_pre and s_ok_post and post_h == 0),
                "notes": f"post_cnt={post_cnt}",
            })
        return out

    all_rows = []
    internal_dir = ROOT / "ml" / "corpus" / "sources"
    for p in sorted(internal_dir.glob("*_vuln.sol")) + sorted(internal_dir.glob("*_high.sol")):
        all_rows.extend(eval_one("internal_ml_corpus", p.stem, p))

    manifest_map = {r["contract_id"]: Path(r["_full_path"]) for r in load_manifest("smartbugs_curated")}
    flagged = [r for r in curated_ss_rows if r["analysis_ok"] and int(r["findings_total"]) > 0]
    for r in flagged:
        all_rows.extend(eval_one("smartbugs_curated", r["contract_id"], manifest_map[r["contract_id"]]))

    with (PROC / "remediation_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    return all_rows


def run_ml_generalization_check() -> list[dict[str, Any]]:
    models = {r: joblib.load(ROOT / "ml" / "models" / f"{r.lower()}_model.joblib") for r in ML_RULES}
    manifest = load_manifest("smartbugs_curated")
    cat_to_rule = {"reentrancy": "REN-001", "unchecked_low_level_calls": "UEC-001", "time_manipulation": "TMP-001", "access_control": "ACC-001"}
    counts = {r: {"tp": 0, "fp": 0, "tn": 0, "fn": 0} for r in cat_to_rule.values()}
    n_eval = 0
    n_err = 0
    for row in manifest:
        sp = Path(row["_full_path"])
        src = sp.read_text(encoding="utf-8", errors="replace")
        try:
            c_out, _ = compile_solidity(src, sp.name, base_dir=sp.parent)
        except CompilerError:
            continue
        ast = c_out.get("sources", {}).get(sp.name, {}).get("ast", {})
        if not ast:
            continue
        n_eval += 1
        cats = set(row["categories"].split(";"))
        try:
            for cat, rule in cat_to_rule.items():
                gt = 1 if cat in cats else 0
                b = models[rule]
                ext = extract(ast, rule)["features"]
                vec = np.array([[float(ext.get(k, 0)) for k in b["featureNames"]]])
                prob = float(b["model"].predict_proba(vec)[0, 1]) if hasattr(b["model"], "predict_proba") else float(b["model"].predict(vec)[0])
                pred = 1 if prob >= b.get("decisionThreshold", 0.5) else 0
                if gt and pred: counts[rule]["tp"] += 1
                elif not gt and pred: counts[rule]["fp"] += 1
                elif not gt and not pred: counts[rule]["tn"] += 1
                elif gt and not pred: counts[rule]["fn"] += 1
        except Exception:
            n_err += 1
    out = []
    for r, c in counts.items():
        m = compute_binary(c["tp"], c["fp"], c["tn"], c["fn"])
        out.append({"dataset": "smartbugs_curated", "rule": r, "n_evaluated": n_eval, "extractor_crashes": n_err, **m})
    with (PROC / "ablation_ml_generalization.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    return out


def compute_and_save_all_metrics(
    ss_all: dict[str, list[dict[str, Any]]],
    sl_all: dict[str, list[dict[str, Any]]],
    perf_summary: dict[str, Any],
    perf_rows: list[dict[str, Any]],
    rem_rows: list[dict[str, Any]],
    ml_rows: list[dict[str, Any]],
) -> None:
    # 1. Coverage & Function Coverage tables
    comp_rows = []
    func_rows = []
    for ds in ("smartbugs_curated", "solidifi", "smartbugs_wild"):
        rows = ss_all[ds]
        comp_rows.append({
            "dataset": ds,
            "tool": "SmartShield_v2",
            "total": len(rows),
            "compile_ok": sum(1 for r in rows if r["compile_ok"]),
            "analysis_ok": sum(1 for r in rows if r["analysis_ok"]),
            "full_completed": sum(1 for r in rows if r["status"] == "completed"),
            "partial": sum(1 for r in rows if r["status"] == "partial"),
            "compile_failed": sum(1 for r in rows if r["status"] == "compile_failed"),
            "analyzer_failed": sum(1 for r in rows if r["status"] == "analyzer_failed"),
        })
        if ds in sl_all:
            srows = sl_all[ds]
            comp_rows.append({
                "dataset": ds,
                "tool": "Slither_0.11.6",
                "total": len(srows),
                "compile_ok": sum(1 for r in srows if r["compile_ok"]),
                "analysis_ok": sum(1 for r in srows if r["analysis_ok"]),
                "full_completed": sum(1 for r in srows if r["status"] == "completed"),
                "partial": 0,
                "compile_failed": sum(1 for r in srows if not r["compile_ok"]),
                "analyzer_failed": sum(1 for r in srows if r["compile_ok"] and not r["analysis_ok"]),
            })
        fn_tot = sum(int(r["functions_total"]) for r in rows if r["analysis_ok"])
        fn_comp = sum(int(r["functions_completed"]) for r in rows if r["analysis_ok"])
        fn_part = sum(int(r["functions_partial"]) for r in rows if r["analysis_ok"])
        fn_unsup = sum(int(r["functions_unsupported"]) for r in rows if r["analysis_ok"])
        func_rows.append({
            "dataset": ds,
            "analyzed_contracts": sum(1 for r in rows if r["analysis_ok"]),
            "functions_total": fn_tot,
            "functions_completed": fn_comp,
            "functions_completed_pct": round(100.0 * fn_comp / max(fn_tot, 1), 2),
            "functions_partial": fn_part,
            "functions_unsupported": fn_unsup,
        })

    with (PROC / "compiler_compatibility.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
        w.writeheader()
        w.writerows(comp_rows)

    with (PROC / "function_coverage_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(func_rows[0].keys()))
        w.writeheader()
        w.writerows(func_rows)

    # 2. Detection Metrics vs Slither (matched eligible pairs + full analyzed counts)
    rule_rows = []
    cur_manifest = {r["contract_id"]: r for r in load_manifest("smartbugs_curated")}
    ss_cur = {r["contract_id"]: r for r in ss_all["smartbugs_curated"]}
    sl_cur = {r["contract_id"]: r for r in sl_all["smartbugs_curated"]}

    for cat, rule in [("reentrancy", "REN-001"), ("unchecked_low_level_calls", "UEC-001"), ("time_manipulation", "TMP-001"), ("access_control", "ACC-001")]:
        for cohort, pred_fn in [
            ("all_analyzed", lambda r: bool(r["analysis_ok"])),
            ("completed_only", lambda r: r["status"] == "completed"),
        ]:
            tp = fp = tn = fn = 0
            stp = sfp = stn = sfn = 0
            n_elig = 0
            for cid, m in cur_manifest.items():
                rss = ss_cur.get(cid)
                rsl = sl_cur.get(cid)
                if not rss or not pred_fn(rss) or not rsl or not rsl["analysis_ok"]:
                    continue
                n_elig += 1
                gt = 1 if cat in set(m["categories"].split(";")) else 0
                ss_p = 1 if rule in set(rss["findings_rules"].split(";")) else 0
                sl_c = set(rsl["findings_rules"].split(";")) if rsl["findings_rules"] else set()
                sl_p = 1 if slither_maps_to_rule(sl_c, rule) else 0
                if gt and ss_p: tp += 1
                elif not gt and ss_p: fp += 1
                elif not gt and not ss_p: tn += 1
                elif gt and not ss_p: fn += 1
                if gt and sl_p: stp += 1
                elif not gt and sl_p: sfp += 1
                elif not gt and not sl_p: stn += 1
                elif gt and not sl_p: sfn += 1
            rule_rows.append({"dataset": "smartbugs_curated", "cohort": cohort, "tool": "SmartShield_v2", "rule": rule, "n_eligible": n_elig, **compute_binary(tp, fp, tn, fn)})
            rule_rows.append({"dataset": "smartbugs_curated", "cohort": cohort, "tool": "Slither_0.11.6", "rule": rule, "n_eligible": n_elig, **compute_binary(stp, sfp, stn, sfn)})

    sol_manifest = {r["contract_id"]: r for r in load_manifest("solidifi")}
    ss_sol = {r["contract_id"]: r for r in ss_all["solidifi"]}
    sl_sol = {r["contract_id"]: r for r in sl_all["solidifi"]}
    for cat, rule in [("Re-entrancy", "REN-001"), ("Timestamp-Dependency", "TMP-001"), ("tx.origin", "TXO-001"), ("Unhandled-Exceptions", "UEC-001"), ("Unchecked-Send", "UEC-001")]:
        for cohort, pred_fn in [
            ("all_analyzed", lambda r: bool(r["analysis_ok"])),
            ("completed_only", lambda r: r["status"] == "completed"),
        ]:
            tp = fp = tn = fn = 0
            stp = sfp = stn = sfn = 0
            n_elig = 0
            for cid, m in sol_manifest.items():
                mc = m["category"]
                if mc != cat and mc not in ("Overflow-Underflow", "TOD"):
                    continue
                rss = ss_sol.get(cid)
                rsl = sl_sol.get(cid)
                if not rss or not pred_fn(rss) or not rsl or not rsl["analysis_ok"]:
                    continue
                n_elig += 1
                gt = 1 if mc == cat else 0
                ss_p = 1 if rule in set(rss["findings_rules"].split(";")) else 0
                sl_c = set(rsl["findings_rules"].split(";")) if rsl["findings_rules"] else set()
                sl_p = 1 if slither_maps_to_rule(sl_c, rule) else 0
                if gt and ss_p: tp += 1
                elif not gt and ss_p: fp += 1
                elif not gt and not ss_p: tn += 1
                elif gt and not ss_p: fn += 1
                if gt and sl_p: stp += 1
                elif not gt and sl_p: sfp += 1
                elif not gt and not sl_p: stn += 1
                elif gt and not sl_p: sfn += 1
            rule_rows.append({"dataset": f"solidifi_{cat}", "cohort": cohort, "tool": "SmartShield_v2", "rule": rule, "n_eligible": n_elig, **compute_binary(tp, fp, tn, fn)})
            rule_rows.append({"dataset": f"solidifi_{cat}", "cohort": cohort, "tool": "Slither_0.11.6", "rule": rule, "n_eligible": n_elig, **compute_binary(stp, sfp, stn, sfn)})

    with (PROC / "per_rule_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rule_rows[0].keys()))
        w.writeheader()
        w.writerows(rule_rows)

    # 3. Unsupported reasons aggregation across v2 raw JSONs
    reason_rows = []
    for ds in ("smartbugs_curated", "solidifi", "smartbugs_wild"):
        counts = Counter()
        files = list((RAW / ds).glob("*.json"))
        for jf in files:
            d = json.loads(jf.read_text(encoding="utf-8"))
            seen = set()
            for fr in d.get("functionResults", []):
                for msg in fr.get("reasons", []):
                    seen.add(msg)
            for m in seen:
                counts[m] += 1
        for m, cnt in counts.most_common(25):
            reason_rows.append({"dataset": ds, "analyzed_contracts": len(files), "contracts_affected": cnt, "pct": round(100.0 * cnt / max(len(files), 1), 2), "reason": m})
    with (PROC / "unsupported_reasons_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(reason_rows[0].keys()))
        w.writeheader()
        w.writerows(reason_rows)

    # 4. Generate publication charts for v2
    VIZ.mkdir(parents=True, exist_ok=True)
    # Coverage chart
    datasets = ["smartbugs_curated", "solidifi", "smartbugs_wild"]
    labels = ["SmartBugs Curated\n(N=143)", "SolidiFI\n(N=350)", "SmartBugs Wild\n(N=300)"]
    va_comp = [100.0 * next(r["compile_ok"] / r["total"] for r in comp_rows if r["dataset"] == d and r["tool"] == "SmartShield_v2") for d in datasets]
    va_ana = [100.0 * next(r["analysis_ok"] / r["total"] for r in comp_rows if r["dataset"] == d and r["tool"] == "SmartShield_v2") for d in datasets]
    va_full = [100.0 * next(r["full_completed"] / r["total"] for r in comp_rows if r["dataset"] == d and r["tool"] == "SmartShield_v2") for d in datasets]
    fn_comp_pct = [next(r["functions_completed_pct"] for r in func_rows if r["dataset"] == d) for d in datasets]

    x = np.arange(3)
    w = 0.2
    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    b1 = ax.bar(x - 1.5*w, va_comp, w, label="Compile OK (%)", color="#1f77b4")
    b2 = ax.bar(x - 0.5*w, va_ana, w, label="Analyzer OK (%)", color="#17becf")
    b3 = ax.bar(x + 0.5*w, fn_comp_pct, w, label="Completed Functions (%)", color="#2ca02c")
    b4 = ax.bar(x + 1.5*w, va_full, w, label="Fully Completed Contracts (%)", color="#ff7f0e")
    for bars in (b1, b2, b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{h:.1f}%", xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)
    ax.set_ylabel("Percentage (%)")
    ax.set_title("SmartShield v2 Coverage: Contract & Function Completion Across 793 External Contracts")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 118)
    ax.legend(ncol=2, fontsize=8)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    fig.tight_layout()
    fig.savefig(VIZ / "coverage_v2.png", dpi=220)
    fig.savefig(VIZ / "coverage_v2.pdf")
    plt.close(fig)

    # Save master summary JSON
    summary_payload = {
        "compiler_compatibility": comp_rows,
        "function_coverage": func_rows,
        "per_rule_detection": rule_rows,
        "ml_generalization": ml_rows,
        "performance": perf_summary,
        "remediation_summary": {
            "internal_total": sum(1 for r in rem_rows if r["dataset"] == "internal_ml_corpus"),
            "internal_recompiled": sum(1 for r in rem_rows if r["dataset"] == "internal_ml_corpus" and r["recompiled"]),
            "internal_ss_cleared": sum(1 for r in rem_rows if r["dataset"] == "internal_ml_corpus" and r["smartshield_target_cleared"]),
            "internal_slither_cleared": sum(1 for r in rem_rows if r["dataset"] == "internal_ml_corpus" and r["slither_verified_cleared"]),
            "curated_total": sum(1 for r in rem_rows if r["dataset"] == "smartbugs_curated"),
            "curated_recompiled": sum(1 for r in rem_rows if r["dataset"] == "smartbugs_curated" and r["recompiled"]),
            "curated_ss_cleared": sum(1 for r in rem_rows if r["dataset"] == "smartbugs_curated" and r["smartshield_target_cleared"]),
            "curated_slither_cleared": sum(1 for r in rem_rows if r["dataset"] == "smartbugs_curated" and r["slither_verified_cleared"]),
        },
    }
    (V2 / "benchmark_summary_v2.json").write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")
    print("=== V2 BENCHMARK SUMMARY GENERATED ===")


def main() -> None:
    PROC.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    VIZ.mkdir(parents=True, exist_ok=True)

    ss_all = {}
    sl_all = {}
    for ds in ("smartbugs_curated", "solidifi", "smartbugs_wild"):
        ss_all[ds] = run_parallel_eval(ds, "smartshield", workers=4)
    for ds in ("smartbugs_curated", "solidifi"):
        sl_all[ds] = run_parallel_eval(ds, "slither", workers=4)

    print("Running repeated latency evaluation...")
    perf_rows, perf_summary = run_latency_eval()
    print("Running remediation evaluation...")
    rem_rows = run_remediation_eval(ss_all["smartbugs_curated"])
    print("Running ML generalization check...")
    ml_rows = run_ml_generalization_check()
    compute_and_save_all_metrics(ss_all, sl_all, perf_summary, perf_rows, rem_rows, ml_rows)


if __name__ == "__main__":
    main()
