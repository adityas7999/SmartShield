"""Audit SmartBugs Wild and generate a reproducible stratified 300-contract sample manifest.

Random seed: 42
"""

from __future__ import annotations

import csv
import hashlib
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WILD_DIR = ROOT / ".cache" / "datasets" / "smartbugs-wild" / "contracts"
OUT_PATH = ROOT / "docs" / "external-benchmarks" / "02_datasets" / "smartbugs_wild_sample_manifest.csv"

PRAGMA_RE = re.compile(r"pragma\s+solidity\s+([^;]+);")
IMPORT_RE = re.compile(r"^\s*import\s+", re.MULTILINE)
INHERIT_RE = re.compile(r"\b(?:contract|library|abstract\s+contract)\s+(\w+)\s+is\s+")
LOOP_RE = re.compile(r"\b(?:for|while)\s*\(")


def pragma_bucket(pragma: str) -> str:
    if "0.4" in pragma:
        return "0.4.x"
    if "0.5" in pragma:
        return "0.5.x"
    if "0.6" in pragma:
        return "0.6.x"
    if "0.7" in pragma:
        return "0.7.x"
    if "0.8" in pragma:
        return "0.8.x"
    return "other"


def main() -> None:
    sol_files = sorted(WILD_DIR.glob("*.sol"))
    print(f"SmartBugs Wild total .sol files: {len(sol_files)}")

    # Deterministic stratified sampling by file size quartile (fast without reading all 47k files)
    sized = [(p.stat().st_size, p) for p in sol_files]
    sized.sort(key=lambda x: x[0])
    n = len(sized)
    quartiles = [
        ("Q1_small", sized[: n // 4]),
        ("Q2_med_small", sized[n // 4 : n // 2]),
        ("Q3_med_large", sized[n // 2 : (3 * n) // 4]),
        ("Q4_large", sized[(3 * n) // 4 :]),
    ]

    rng = random.Random(42)
    sample_items: list[tuple[str, int, Path]] = []
    per_q = 75  # 4 * 75 = 300 contracts
    for qname, group in quartiles:
        chosen = rng.sample(group, min(per_q, len(group)))
        for sz, p in chosen:
            sample_items.append((qname, sz, p))

    rows = []
    buckets = Counter()
    for qname, sz, p in sample_items:
        text = p.read_text(encoding="utf-8", errors="replace")
        m = PRAGMA_RE.search(text)
        pragma = m.group(1).strip() if m else "missing"
        b = pragma_bucket(pragma)
        buckets[b] += 1
        fhash = hashlib.sha256(p.read_bytes()).hexdigest()
        rows.append({
            "contract_id": p.stem,
            "source_path": str(p.relative_to(ROOT / ".cache" / "datasets" / "smartbugs-wild")).replace("\\", "/"),
            "sha256": fhash,
            "size_bytes": sz,
            "size_quartile": qname,
            "loc": len(text.splitlines()),
            "pragma": pragma,
            "pragma_bucket": b,
            "has_imports": bool(IMPORT_RE.search(text)),
            "has_inheritance": bool(INHERIT_RE.search(text)),
            "has_loops": bool(LOOP_RE.search(text)),
            "random_seed": 42,
        })

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"Sampled {len(rows)} contracts -> {OUT_PATH}")
    print(f"Pragma buckets in sample: {buckets}")
    print(f"Inheritance in sample: {sum(1 for r in rows if r['has_inheritance'])}/{len(rows)}")
    print(f"Loops in sample: {sum(1 for r in rows if r['has_loops'])}/{len(rows)}")


if __name__ == "__main__":
    main()
