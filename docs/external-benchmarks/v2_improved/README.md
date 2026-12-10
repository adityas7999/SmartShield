# SmartShield v2 Benchmark Evaluation Package

This versioned evaluation directory (`docs/external-benchmarks/v2_improved/`) stores the complete, reproducible experimental re-evaluation of the improved SmartShield architecture, keeping all original v1 baseline data under `docs/external-benchmarks/01..08/` intact and unmodified.

## Summary of Implemented Improvements Evaluated
1. **Multi-Version Pragma Compilation (`backend/app/compiler.py`):** Automatic semver resolution across native `solc` binaries (`0.4.25`, `0.5.17`, `0.6.12`, `0.7.6`, `0.8.20`) with multi-file relative import gathering and explicit conflict/unsupported errors.
2. **AST Null Safety & Legacy Solidity Lowering (`core/src/ir.cpp`):** Null-safe JSON helpers eliminating `nlohmann::json` crashes, pre-0.6.2 `.call.value()`/`.gas()` unwrapping, `0.4.x` old-style constructor detection, and pure builtin `typeIdentifier` recognition.
3. **Function-Level Fail-Closed Reporting (`core/src/analyzer.cpp`, `backend/app/report.py`):** Per-function `functionResults` isolation plus heap-allocated worklist (`WorkItem`) preventing call-depth stack overflows.
4. **Expanded Sound Modeling (`ir.cpp`, `cfg.cpp`, `analyzer.cpp`):** `CallKind::send` in `UEC-001`, modifier expansion, mutex-guard recognition, `linearizedBaseContracts` inheritance merging, bounded internal call traversal (`depth <= 3`), and short-circuit `&&`/`||` CFG branch edges.

## Contents
- [06_analysis/RESULTS.md](file:///e:/html/SmartShield/docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md) — Verified coverage, detection vs. Slither 0.11.6, latency, ML, and remediation tables.
- [06_analysis/FAILURE_ANALYSIS_V2.md](file:///e:/html/SmartShield/docs/external-benchmarks/v2_improved/06_analysis/FAILURE_ANALYSIS_V2.md) — Resolved bugs vs. remaining compilation, gate, and detector boundaries.
- [REPRODUCE_V2.md](file:///e:/html/SmartShield/docs/external-benchmarks/v2_improved/REPRODUCE_V2.md) — Exact environment, regression tests, and reproduction commands.
- [benchmark_summary_v2.json](file:///e:/html/SmartShield/docs/external-benchmarks/v2_improved/benchmark_summary_v2.json) & [benchmark_summary_v2.csv](file:///e:/html/SmartShield/docs/external-benchmarks/v2_improved/benchmark_summary_v2.csv) — Machine-readable summary outputs.
- `04_raw_results/` — All raw SmartShield v2 JSON/CSV outputs, matched Slither 0.11.6 runs, and remediation diffs.
- `05_processed_results/` — Processed CSVs (`per_rule_results.csv`, `confusion_matrices.csv`, `compiler_compatibility.csv`, `function_coverage_summary.csv`, `performance_results.csv`, `performance_summary.json`, `remediation_results.csv`, `ablation_ml_generalization.csv`, `unsupported_reasons_summary.csv`).
- `07_visualisations/` — Publication figures (`fig_coverage`, `fig_detection_comparison`, `fig_latency`, `fig_remediation`, `fig_ml_generalization`, `fig_architecture`).
