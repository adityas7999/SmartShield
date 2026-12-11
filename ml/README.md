# SmartShield ML Subsystem (Shadow-Only)

This directory contains the ML feature extractor, training pipeline, 28-contract internal corpus, and Logistic Regression model bundles used in **shadow ML** mode (`backend/app/ml_adapter.py`).

- **Current Status:** **Disabled by default** (`SMARTSHIELD_ENABLE_ML=false`). When enabled, `evaluate_shadow` runs alongside the deterministic C++20 analyzer for advisory logging only and never modifies deterministic findings.
- **Architecture:** Per-rule Logistic Regression models trained on 8 semantic AST/CFG features per rule (`semantic-cfg-v1` in `ml/features/schema.py`) for `TXO-001`, `REN-001`, `ACC-001`, `UEC-001`, and `TMP-001`.
- **External Generalization (SmartBugs Curated, `n=141`):** Failed to generalize externally (`REN-001` F1=`0.0000`, `UEC-001` F1=`0.3636`, `TMP-001` F1=`0.5000`, `ACC-001` F1=`0.3750`; see `docs/external-benchmarks/v2_improved/05_processed_results/ablation_ml_generalization.csv`). Consequently, ML remains gated off in production.
- **Related Docs:** [dataset feasibility report](results/dataset_feasibility_report.md), [annotation guide](docs/ANNOTATION_GUIDE.md), [progress record](docs/PROGRESS.md).
