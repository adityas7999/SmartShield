> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Evaluation Protocol & Research Questions

## 1. Revised Research Questions (Grounded in Verified Implementation)

- **RQ1 — Detection Effectiveness on External Benchmarks:** How accurately does SmartShield's deterministic C++20 AST/IR/CFG engine detect its supported vulnerability classes (`REN-001`, `TXO-001`, `ACC-001`, `UEC-001`, `TMP-001`) on independently labelled datasets (SmartBugs Curated, SolidiFI-benchmark) under both pinned (`solc 0.8.20`) and version-aware (`solc-select`) compilation?
- **RQ2 — Comparative Effectiveness:** How does SmartShield compare with Slither (`0.11.6`) on the exact same eligible contracts under controlled timeout and compiler conditions?
- **RQ3 — Compiler & Structural Coverage (Fail-Closed Trade-off):** What fraction of real-world and historical contracts fail compilation under `solc 0.8.20` vs version-aware `solc`, and what fraction are marked `unsupported` by SmartShield's intraprocedural/non-inherited fail-closed gates?
- **RQ4 — Performance & Scalability:** What are the separated compilation (`solc`) and core C++ analysis latencies, memory footprint, and throughput across contract sizes?
- **RQ5 — Remediation Reliability:** How often do SmartShield's generated patches compile, eliminate target findings, pass Slither re-verification, and avoid introducing new findings?

*(Note: ML/HistGB ablation and Mythril/SmartCheck/Securify2/Line-GNN/GPTScan comparisons from the original 6-page paper are excluded from primary claims where unimplemented or unavailable in the environment, and evaluated honestly as limitations.)*

## 2. Compiler & Execution Configurations

- **Configuration A (Production Pinned):** `backend/solc/compile.cjs` (`solc 0.8.20+commit.a1b79de6`).
- **Configuration B (Version-Aware):** `solc-select` (`0.4.25`, `0.5.17`, `0.6.12`, `0.7.6`, `0.8.20`) matched to the contract's `pragma solidity`, outputting `--standard-json` AST for `smartshield-analyzer.exe` and Slither.
- **Timeout Policy:** 30 seconds per contract for compilation/SmartShield, 60 seconds per contract for Slither.
- **No Silent Rewrites:** Source code and pragmas are NEVER modified to force compilation.
- **Failure Accounting:** Compilation failures, timeouts, and `unsupported` statuses are reported separately from detection metrics and NEVER counted as true negatives.
