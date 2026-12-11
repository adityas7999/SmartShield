> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Feasibility Audit

**Audit Date:** 2026-12-09

## 1. Environment & Tooling Feasibility

| Component | Status | Details |
|---|---|---|
| **SmartShield C++20 Core** | Available & Built | `build/core/smartshield-analyzer.exe` (g++ 13.2.0, CMake 4.4.3) |
| **Pinned `solc 0.8.20` (`solc-js`)** | Available | `backend/solc/compile.cjs` (`0.8.20+commit.a1b79de6`) |
| **Version-Aware `solc` (`solc-select`)** | Available | `0.4.25`, `0.5.17`, `0.7.6`, `0.8.20` isolated in `.cache/solc-bins/` |
| **Slither (`0.11.6`)** | Available | `.venv/Scripts/slither.exe` (`crytic-compile 0.4.2`) |
| **Mythril / Manticore / Securify2 / SmartCheck / Line-GNN / GPTScan** | Unavailable in environment | No Docker engine; Mythril/Securify2/SmartCheck/Line-GNN not installed; GPTScan requires external LLM API credentials |

## 2. Dataset Feasibility

- **SmartBugs Curated (143 contracts):** Feasible under version-aware compilation (`0.4.25`/`0.5.17`). Under pinned `0.8.20`, 0/143 compile.
- **SolidiFI-benchmark (350 contracts, 9,369 injected bugs):** Feasible under version-aware compilation (`0.5.17`). High inheritance rate (72%) limits full-completion rate (`completed` vs `partial`). `Unchecked-Send` (50 contracts) is unsupported by `UEC-001` due to `CallKind::send` exclusion.
- **SmartBugs Wild (47,398 contracts):** 300-contract stratified sample (seed=42) feasible for coverage, completion rate, runtime, and finding distribution. No independent ground-truth labels exist.

## 3. ML Component Feasibility

- Existing ML corpus (`ml/corpus/sources/`) has only **28 contracts** (24 in train/val/test split, 8 in locked test).
- Existing models are **Logistic Regression** (`semantic-cfg-v1`, 8 features/rule), not `HistGradientBoostingClassifier` over 40 features.
- External generalization test on SmartBugs Curated (N=141) showed severe domain shift / overfitting (`REN-001` F1=0.000, `UEC-001` F1=0.381), plus 4 AST extractor crashes on `body: null`. Therefore, ML is **not** feasible as a central journal-paper contribution without a substantially larger, multi-version training corpus.
