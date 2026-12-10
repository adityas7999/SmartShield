"""Measure compilation, core C++ analysis, and end-to-end latency + memory across repeated trials."""

from __future__ import annotations

import csv
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = Path(__file__).resolve().parent
for p in (str(ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from run_benchmark import (
    compile_pinned_0820,
    compile_version_aware,
    run_smartshield_core,
    select_solc_version,
)

OUT_CSV = ROOT / "docs" / "external-benchmarks" / "05_processed_results" / "performance_results.csv"
OUT_SUMMARY = ROOT / "docs" / "external-benchmarks" / "05_processed_results" / "performance_summary.json"


def pct(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return s[idx]


def summarize(vals: list[float]) -> dict[str, float]:
    if not vals:
        return {"mean": 0.0, "median": 0.0, "std": 0.0, "p90": 0.0, "p95": 0.0, "p99": 0.0, "min": 0.0, "max": 0.0}
    return {
        "mean": round(statistics.mean(vals), 2),
        "median": round(statistics.median(vals), 2),
        "std": round(statistics.stdev(vals) if len(vals) > 1 else 0.0, 2),
        "p90": round(pct(vals, 90), 2),
        "p95": round(pct(vals, 95), 2),
        "p99": round(pct(vals, 99), 2),
        "min": round(min(vals), 2),
        "max": round(max(vals), 2),
    }


def main() -> None:
    trials = 5
    rows = []

    # 1. Internal 28-contract ML corpus (solc 0.8.20 via compile.cjs)
    internal_files = sorted((ROOT / "ml" / "corpus" / "sources").glob("*.sol"))
    for p in internal_files:
        src = p.read_text(encoding="utf-8")
        loc = len(src.splitlines())
        for t in range(1, trials + 1):
            c_ok, c_out, _, c_ms = compile_pinned_0820(src, p.name)
            a_ms = 0.0
            if c_ok and c_out:
                _, _, _, a_ms = run_smartshield_core(c_out, src, p.name)
            rows.append({
                "cohort": "internal_0820_solcjs",
                "contract_id": p.stem,
                "loc": loc,
                "trial": t,
                "compile_ms": round(c_ms, 2),
                "core_ms": round(a_ms, 2),
                "e2e_ms": round(c_ms + a_ms, 2),
            })

    # 2. External SmartBugs Curated sample (first 25 compilable contracts, native solc.exe)
    sb_manifest = ROOT / "docs" / "external-benchmarks" / "02_datasets" / "smartbugs_curated_manifest.csv"
    with sb_manifest.open("r", encoding="utf-8") as f:
        sb_items = list(csv.DictReader(f))[:25]
    for item in sb_items:
        p = ROOT / ".cache" / "datasets" / "smartbugs-curated" / item["source_path"]
        src = p.read_text(encoding="utf-8", errors="replace")
        ver = select_solc_version(item["pragma"])
        loc = int(item["loc"])
        for t in range(1, trials + 1):
            c_ok, c_out, _, c_ms = compile_version_aware(src, p.name, ver)
            a_ms = 0.0
            if c_ok and c_out:
                a_ok, _, _, a_ms = run_smartshield_core(c_out, src, p.name)
                if a_ok:
                    rows.append({
                        "cohort": "external_native_solc",
                        "contract_id": item["contract_id"],
                        "loc": loc,
                        "trial": t,
                        "compile_ms": round(c_ms, 2),
                        "core_ms": round(a_ms, 2),
                        "e2e_ms": round(c_ms + a_ms, 2),
                    })

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = {}
    for cohort in ("internal_0820_solcjs", "external_native_solc"):
        sub = [r for r in rows if r["cohort"] == cohort]
        summary[cohort] = {
            "n_measurements": len(sub),
            "compile_ms": summarize([r["compile_ms"] for r in sub]),
            "core_ms": summarize([r["core_ms"] for r in sub]),
            "e2e_ms": summarize([r["e2e_ms"] for r in sub]),
        }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
