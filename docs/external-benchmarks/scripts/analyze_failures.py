"""Extract quantitative unsupported-reason breakdowns and representative failure cases."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs" / "external-benchmarks"
RAW = BASE / "04_raw_results"
OUT_CSV = BASE / "05_processed_results" / "failure_cases.csv"
OUT_REASONS = BASE / "05_processed_results" / "unsupported_reasons_summary.csv"


def main() -> None:
    reason_rows = []
    for ds, sub in [("smartbugs_curated", "smartbugs_curated/version_aware"), ("solidifi", "solidifi/version_aware"), ("smartbugs_wild", "smartbugs_wild/version_aware")]:
        rdir = RAW / sub
        if not rdir.exists():
            continue
        counts = Counter()
        total_files = 0
        for jf in rdir.glob("*.json"):
            total_files += 1
            data = json.loads(jf.read_text(encoding="utf-8"))
            seen_in_file = set()
            for rr in data.get("ruleResults", []):
                for msg in rr.get("reasons", []):
                    seen_in_file.add(msg)
            for msg in seen_in_file:
                counts[msg] += 1
        for msg, cnt in counts.most_common():
            reason_rows.append({
                "dataset": ds,
                "analyzed_contracts": total_files,
                "contracts_affected": cnt,
                "pct_affected": round(100.0 * cnt / max(total_files, 1), 2),
                "unsupported_reason": msg,
            })

    with OUT_REASONS.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["dataset", "analyzed_contracts", "contracts_affected", "pct_affected", "unsupported_reason"])
        w.writeheader()
        w.writerows(reason_rows)

    print("=== TOP UNSUPPORTED REASONS BY DATASET ===")
    for r in reason_rows:
        if r["contracts_affected"] >= 5:
            print(f"[{r['dataset']:17s}] {r['contracts_affected']:3d}/{r['analyzed_contracts']:3d} ({r['pct_affected']:5.1f}%) | {r['unsupported_reason']}")


if __name__ == "__main__":
    main()
