"""Reproducible external benchmark runner for SmartShield and Slither.

Supports:
- Config A: Pinned solc 0.8.20 (backend/solc/compile.cjs)
- Config B: Version-aware solc (solc-select artifacts: 0.4.25, 0.5.17, 0.6.12, 0.7.6, 0.8.20)
- Baseline: Slither 0.11.6 with matching solc binary

Records per-contract compilation, analyzer status, findings, timings, and raw JSON outputs.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
ANALYZER_EXE = ROOT / "build" / "core" / "smartshield-analyzer.exe"
COMPILE_CJS = ROOT / "backend" / "solc" / "compile.cjs"
SLITHER_EXE = ROOT / ".venv" / "Scripts" / "slither.exe"
SOLC_ARTIFACTS = ROOT / ".cache" / "solc-bins"

PRAGMA_RE = re.compile(r"pragma\s+solidity\s+([^;]+);")


def select_solc_version(pragma: str) -> str:
    """Map a Solidity pragma string to the closest available solc-select version."""
    p = pragma.lower()
    if "0.4." in p or "0.4" in p:
        if "0.5" in p and ("^0.5" in p or ">=0.4" in p):
            # e.g. >=0.4.22 <0.6.0 -> 0.5.17 works cleanly
            if "<0.6" in p or "<0.5" not in p:
                return "0.5.17"
        return "0.4.25"
    if "0.5." in p or "0.5" in p:
        return "0.5.17"
    if "0.6." in p or "0.6" in p:
        return "0.6.12"
    if "0.7." in p or "0.7" in p:
        return "0.7.6"
    return "0.8.20"


def get_solc_bin(version: str) -> Path | None:
    exe = SOLC_ARTIFACTS / version / "solc.exe"
    if exe.exists():
        return exe
    # Fallback to 0.5.17 if 0.6.12 wasn't extracted, etc.
    return None


def compile_pinned_0820(source: str, file_name: str, timeout_s: int = 30) -> tuple[bool, dict[str, Any] | None, str, float]:
    t0 = time.perf_counter()
    payload = {
        "language": "Solidity",
        "sources": {file_name: {"content": source}},
        "settings": {"outputSelection": {"*": {"": ["ast"]}}},
    }
    try:
        proc = subprocess.run(
            ["node", str(COMPILE_CJS)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=timeout_s,
            encoding="utf-8",
            errors="replace",
        )
        ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0:
            return False, None, f"compile_cjs_exit_{proc.returncode}: {proc.stderr[:200]}", ms
        out = json.loads(proc.stdout)
        errors = [e for e in out.get("errors", []) if e.get("severity") == "error"]
        if errors:
            return False, out, f"solc_0820_error: {errors[0].get('message', '')[:200]}", ms
        return True, out, "ok", ms
    except subprocess.TimeoutExpired:
        return False, None, "compile_timeout", (time.perf_counter() - t0) * 1000.0
    except Exception as exc:
        return False, None, f"compile_exception: {exc}", (time.perf_counter() - t0) * 1000.0


def compile_version_aware(source: str, file_name: str, version: str, timeout_s: int = 30) -> tuple[bool, dict[str, Any] | None, str, float]:
    solc_bin = get_solc_bin(version)
    if solc_bin is None:
        return False, None, f"solc_{version}_not_installed", 0.0
    t0 = time.perf_counter()
    payload = {
        "language": "Solidity",
        "sources": {file_name: {"content": source}},
        "settings": {"outputSelection": {"*": {"": ["ast"]}}},
    }
    try:
        proc = subprocess.run(
            [str(solc_bin), "--standard-json"],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=timeout_s,
            encoding="utf-8",
            errors="replace",
        )
        ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0:
            return False, None, f"solc_{version}_exit_{proc.returncode}: {proc.stderr[:200]}", ms
        out = json.loads(proc.stdout)
        errors = [e for e in out.get("errors", []) if e.get("severity") == "error"]
        if errors:
            return False, out, f"solc_{version}_error: {errors[0].get('message', '')[:200]}", ms
        return True, out, "ok", ms
    except subprocess.TimeoutExpired:
        return False, None, "compile_timeout", (time.perf_counter() - t0) * 1000.0
    except Exception as exc:
        return False, None, f"compile_exception: {exc}", (time.perf_counter() - t0) * 1000.0


def run_smartshield_core(compiler_output: dict[str, Any], source: str, file_name: str, timeout_s: int = 30) -> tuple[bool, dict[str, Any] | None, str, float]:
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


def run_slither(sol_path: Path, solc_version: str, timeout_s: int = 60) -> tuple[bool, dict[str, Any] | None, str, float]:
    solc_bin = get_solc_bin(solc_version)
    if solc_bin is None:
        return False, None, f"solc_{solc_version}_not_installed", 0.0
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            [str(SLITHER_EXE), str(sol_path), "--solc", str(solc_bin), "--json", "-"],
            text=True,
            capture_output=True,
            timeout=timeout_s,
            encoding="utf-8",
            errors="replace",
        )
        ms = (time.perf_counter() - t0) * 1000.0
        # Slither returns non-zero when findings are present; parse stdout JSON regardless
        if not proc.stdout.strip():
            return False, None, f"slither_empty_stdout_exit_{proc.returncode}: {proc.stderr[:200]}", ms
        out = json.loads(proc.stdout)
        if not out.get("success", False):
            err = out.get("error") or proc.stderr[:200]
            return False, out, f"slither_failed: {str(err)[:200]}", ms
        return True, out, "ok", ms
    except subprocess.TimeoutExpired:
        return False, None, "slither_timeout", (time.perf_counter() - t0) * 1000.0
    except Exception as exc:
        return False, None, f"slither_exception: {exc}", (time.perf_counter() - t0) * 1000.0


def load_targets(dataset: str, limit: int | None = None) -> list[dict[str, str]]:
    ds_dir = ROOT / "docs" / "external-benchmarks" / "02_datasets"
    if dataset == "smartbugs-curated":
        manifest = ds_dir / "smartbugs_curated_manifest.csv"
        base = ROOT / ".cache" / "datasets" / "smartbugs-curated"
    elif dataset == "solidifi":
        manifest = ds_dir / "solidifi_manifest.csv"
        base = ROOT / ".cache" / "datasets" / "SolidiFI-benchmark"
    elif dataset == "smartbugs-wild":
        manifest = ds_dir / "smartbugs_wild_sample_manifest.csv"
        base = ROOT / ".cache" / "datasets" / "smartbugs-wild"
    else:
        raise ValueError(f"Unknown dataset: {dataset}")

    with manifest.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["_full_path"] = str(base / r["source_path"])
    if limit:
        rows = rows[:limit]
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True, choices=["smartbugs-curated", "solidifi", "smartbugs-wild"])
    parser.add_argument("--config", required=True, choices=["pinned_0820", "version_aware", "slither"])
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--raw-dir", required=True)
    args = parser.parse_args()

    targets = load_targets(args.dataset, args.limit)
    raw_dir = Path(args.raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    results = []
    for idx, row in enumerate(targets, 1):
        sol_path = Path(row["_full_path"])
        cid = row["contract_id"]
        source = sol_path.read_text(encoding="utf-8", errors="replace")
        pragma = row.get("pragma", "")
        solc_ver = "0.8.20" if args.config == "pinned_0820" else select_solc_version(pragma)

        if args.config == "slither":
            ok, raw_out, msg, elapsed_ms = run_slither(sol_path, solc_ver)
            detectors = []
            if ok and raw_out:
                for d in raw_out.get("results", {}).get("detectors", []):
                    detectors.append(d.get("check", ""))
                (raw_dir / f"{cid}.json").write_text(json.dumps(raw_out), encoding="utf-8")
            results.append({
                "dataset": args.dataset,
                "contract_id": cid,
                "sha256": row["sha256"],
                "pragma": pragma,
                "solc_version": solc_ver,
                "config": args.config,
                "compile_ok": ok,
                "analysis_ok": ok,
                "status": "completed" if ok else "failed",
                "error_msg": "" if ok else msg,
                "compile_ms": "",
                "core_ms": "",
                "total_ms": round(elapsed_ms, 2),
                "findings_total": len(detectors),
                "findings_rules": ";".join(sorted(set(detectors))),
                "unsupported_rules": "",
            })
        else:
            if args.config == "pinned_0820":
                c_ok, c_out, c_msg, c_ms = compile_pinned_0820(source, sol_path.name)
            else:
                c_ok, c_out, c_msg, c_ms = compile_version_aware(source, sol_path.name, solc_ver)

            if not c_ok or c_out is None:
                results.append({
                    "dataset": args.dataset,
                    "contract_id": cid,
                    "sha256": row["sha256"],
                    "pragma": pragma,
                    "solc_version": solc_ver,
                    "config": args.config,
                    "compile_ok": False,
                    "analysis_ok": False,
                    "status": "compile_failed",
                    "error_msg": c_msg,
                    "compile_ms": round(c_ms, 2),
                    "core_ms": 0.0,
                    "total_ms": round(c_ms, 2),
                    "findings_total": 0,
                    "findings_rules": "",
                    "unsupported_rules": "",
                })
                continue

            a_ok, a_out, a_msg, a_ms = run_smartshield_core(c_out, source, sol_path.name)
            if not a_ok or a_out is None:
                results.append({
                    "dataset": args.dataset,
                    "contract_id": cid,
                    "sha256": row["sha256"],
                    "pragma": pragma,
                    "solc_version": solc_ver,
                    "config": args.config,
                    "compile_ok": True,
                    "analysis_ok": False,
                    "status": "analyzer_failed",
                    "error_msg": a_msg,
                    "compile_ms": round(c_ms, 2),
                    "core_ms": round(a_ms, 2),
                    "total_ms": round(c_ms + a_ms, 2),
                    "findings_total": 0,
                    "findings_rules": "",
                    "unsupported_rules": "",
                })
                continue

            (raw_dir / f"{cid}.json").write_text(json.dumps(a_out), encoding="utf-8")
            rules_found = sorted({f["ruleId"] for f in a_out.get("findings", [])})
            unsup_rules = sorted({r["ruleId"] for r in a_out.get("ruleResults", []) if r.get("status") == "unsupported"})
            results.append({
                "dataset": args.dataset,
                "contract_id": cid,
                "sha256": row["sha256"],
                "pragma": pragma,
                "solc_version": solc_ver,
                "config": args.config,
                "compile_ok": True,
                "analysis_ok": True,
                "status": a_out.get("status", "unknown"),
                "error_msg": "",
                "compile_ms": round(c_ms, 2),
                "core_ms": round(a_ms, 2),
                "total_ms": round(c_ms + a_ms, 2),
                "findings_total": len(a_out.get("findings", [])),
                "findings_rules": ";".join(rules_found),
                "unsupported_rules": ";".join(unsup_rules),
            })

        if idx % 25 == 0 or idx == len(targets):
            print(f"[{args.dataset} | {args.config}] Processed {idx}/{len(targets)}", flush=True)

    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    comp_ok = sum(1 for r in results if r["compile_ok"])
    ana_ok = sum(1 for r in results if r["analysis_ok"])
    completed_full = sum(1 for r in results if r["status"] == "completed")
    print(f"DONE [{args.dataset} | {args.config}]: total={len(results)}, compile_ok={comp_ok}, analysis_ok={ana_ok}, full_completed={completed_full}")


if __name__ == "__main__":
    main()
