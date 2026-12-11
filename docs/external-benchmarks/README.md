# SmartShield External Benchmark & Research Validation Package

This directory contains the reproducible external benchmark and audit packages for SmartShield. Folders `01_feasibility/` through `08_reproduction/` preserve the historical v1 audit (`commit 4fd7154`, branch `main`; external manuscript drafts are not tracked in this repository).

## Directory Structure
- `01_feasibility/` — `IMPLEMENTATION_AUDIT.md`, `PAPER_CLAIM_AUDIT.md`, `FEASIBILITY_AUDIT.md`, `NOVELTY_ASSESSMENT.md` (Historical v1)
- `02_datasets/` — `DATASET_AUDIT.md`, manifests (`smartbugs_curated_manifest.csv`, `solidifi_manifest.csv`, `smartbugs_wild_sample_manifest.csv`), `compiler_compatibility.csv`, `label_mapping.csv`, `duplicate_and_family_report.csv`
- `03_protocol/` — `EVALUATION_PROTOCOL.md`, `METRIC_DEFINITIONS.md`
- `04_raw_results/` — Historical v1 raw per-contract CSVs and JSON outputs
- `05_processed_results/` — Historical v1 processed CSVs and `performance_summary.json`
- `06_analysis/` — Historical v1 `RESULTS.md`, `FAILURE_ANALYSIS.md`, `THREATS_TO_VALIDITY.md`, `JOURNAL_READINESS.md`
- `07_visualisations/` — Historical v1 figures
- `08_reproduction/` — Historical v1 `REPRODUCE.md`
- `scripts/` — Reproducible Python scripts (`audit_datasets.py`, `sample_wild.py`, `run_benchmark.py`, `run_performance_eval.py`, `run_remediation_eval.py`, `run_ablation_ml.py`, `analyze_results.py`, `analyze_failures.py`)
- Root summaries: `benchmark_summary.json`, `paper_claim_status.csv`, `experiment_metadata.json`

## Updated v2 Evaluation Package (`v2_improved/`)
All post-improvement SmartShield benchmarks (multi-version `solc`, AST null safety, function-level `functionResults`, `CallKind::send`, modifier/inheritance/internal-call support, and stack-safe CFG DFS) are stored separately under `v2_improved/` without altering any historical files above:
- [v2_improved/README.md](v2_improved/README.md) — Overview & file index
- [v2_improved/06_analysis/RESULTS.md](v2_improved/06_analysis/RESULTS.md) — Verified v2 metrics vs. Slither `0.11.6`
- [v2_improved/06_analysis/FAILURE_ANALYSIS_V2.md](v2_improved/06_analysis/FAILURE_ANALYSIS_V2.md) — Resolved crashes and remaining fail-closed boundaries
- [v2_improved/REPRODUCE_V2.md](v2_improved/REPRODUCE_V2.md) — Reproduction commands & environment
