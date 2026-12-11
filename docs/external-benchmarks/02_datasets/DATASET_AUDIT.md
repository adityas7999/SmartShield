> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# External Dataset Audit

**Audit Date:** 2026-12-09
**Storage Location:** `.cache/datasets/` (gitignored local cache; source files not redistributed)

## 1. Dataset Provenance & Counts

| Dataset | Official Repository | Commit Hash | Total Contracts | Total Labelled Instances | Primary Pragmas |
|---|---|---|---|---|---|
| **SmartBugs Curated** | `https://github.com/smartbugs/smartbugs-curated` | `230e649123477eff332742a59a1c7cc6dc286cab` | 143 | 208 vulnerability annotations across 10 categories | `^0.4.18`–`^0.4.25` |
| **SolidiFI-benchmark** | `https://github.com/DependableSystemsLab/SolidiFI-benchmark` | `72ab2fc54b3f69f86692bbbd327b42659fb73612` | 350 (50 base contracts × 7 categories) | 9,369 injected bug rows (`BugLog_*.csv`) | `^0.5.0`–`^0.5.11` |
| **SmartBugs Wild** | `https://github.com/smartbugs/smartbugs-wild` | `91ec17573d3e0f42cc7d4a6d2883b941901c26e5` | 47,398 | Unlabelled (300-contract stratified pilot sampled, seed=42) | `0.4.x` (90.3%), `0.5.x` (5.7%), other (4.0%) |

## 2. Structural & Compatibility Findings

- **SmartBugs Curated (143 contracts):**
  - Relevant categories to SmartShield's 5 rules: `reentrancy` (31), `unchecked_low_level_calls` (52), `access_control` (18), `time_manipulation` (5), plus `bad_randomness` (8, partial overlap with `TMP-001` only if `%` on `block.timestamp`).
  - **20/143** contracts use inheritance (`contract X is Y`); **28/143** use loops (`for`/`while`).
  - Nearly all contracts target Solidity `0.4.x` (`^0.4.19` most common).
- **SolidiFI-benchmark (350 contracts):**
  - 50 base contracts per category across 7 categories (`Re-entrancy`, `tx.origin`, `Timestamp-Dependency`, `Unchecked-Send`, `Unhandled-Exceptions`, `Overflow-Underflow`, `TOD`).
  - **252/350 (72.0%)** use inheritance (`contract X is Y`), which triggers `analyzer.cpp:795`'s fail-closed gate (`contract->inherited` -> `unknown`).
  - `Unchecked-Send` (50 contracts) is **unsupported** by `UEC-001` because `low(c)` in `analyzer.cpp:71` excludes `CallKind::send`.
- **SmartBugs Wild (300-contract stratified sample, seed=42):**
  - Sampled 75 contracts from each file-size quartile (`Q1_small` to `Q4_large`).
  - **228/300 (76.0%)** use inheritance; **92/300 (30.7%)** use loops.
  - Zero independent ground-truth labels exist in `smartbugs-wild`; evaluated strictly for compilation coverage, analysis completion rate, runtime, memory, and finding distribution (zero findings is NEVER treated as proof of security).
- **Duplicates:**
  - 14 exact SHA-256 duplicate rows detected across SmartBugs Curated + SolidiFI (`02_datasets/duplicate_and_family_report.csv`).

## 3. Generated Manifests

- `02_datasets/smartbugs_curated_manifest.csv`
- `02_datasets/solidifi_manifest.csv`
- `02_datasets/smartbugs_wild_sample_manifest.csv`
- `02_datasets/label_mapping.csv`
- `02_datasets/duplicate_and_family_report.csv`
