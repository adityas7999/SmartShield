# SmartShield Documentation Index

| Document | Status | Description |
|---|---|---|
| [`README.md`](../README.md) | **Current** | Project overview, five-rule architecture, v2 benchmark summary, and setup/test commands. |
| [`REPRODUCE.md`](../REPRODUCE.md) | **Current** | Top-level reproduction entry point with exact tool versions and dataset commits. |
| [`DOC_AUDIT.md`](DOC_AUDIT.md) | **Current** | Audit of documentation claims against `v2_improved` results and source code, plus open author TODOs. |
| [`DETECTION_RESULT.md`](DETECTION_RESULT.md) | **Current** | Report schema contract (`1.0.0`) shared by C++, FastAPI, and React, with v2 scope note. |
| [`report.schema.json`](report.schema.json) | **Current** | Machine-readable JSON Schema (`1.0.0`) validated by `backend/app/report.py`. |
| [`specifications/FOUR_RULE_MVP.md`](specifications/FOUR_RULE_MVP.md) | **Current (Baseline Spec)** | Bounded four-rule MVP specification (`TXO-001`, `REN-001`, `ACC-001`, `UEC-001`); extended in v2 with `TMP-001` and multi-version `solc`. |
| [`external-benchmarks/v2_improved/README.md`](external-benchmarks/v2_improved/README.md) | **Current** | Index of the authoritative v2 external benchmark package (`SmartBugs Curated`, `SolidiFI`, `SmartBugs Wild`). |
| [`external-benchmarks/v2_improved/06_analysis/RESULTS.md`](external-benchmarks/v2_improved/06_analysis/RESULTS.md) | **Current** | Authoritative v2 coverage, per-rule F1 vs. Slither `0.11.6`, latency, shadow ML generalization, and remediation funnel. |
| [`external-benchmarks/v2_improved/06_analysis/FAILURE_ANALYSIS_V2.md`](external-benchmarks/v2_improved/06_analysis/FAILURE_ANALYSIS_V2.md) | **Current** | Resolved v1 crashes and remaining fail-closed `unsupported` boundaries in v2. |
| [`external-benchmarks/v2_improved/06_analysis/FINAL_EXPERIMENTAL_AUDIT.md`](external-benchmarks/v2_improved/06_analysis/FINAL_EXPERIMENTAL_AUDIT.md) | **Current** | Independent audit reconciling raw v2 outputs and remediation denominators. |
| [`external-benchmarks/v2_improved/06_analysis/METRIC_RECONCILIATION.md`](external-benchmarks/v2_improved/06_analysis/METRIC_RECONCILIATION.md) | **Current** | Traceability table mapping v2 metrics to `04_raw_results/` and `05_processed_results/`. |
| [`external-benchmarks/v2_improved/REPRODUCE_V2.md`](external-benchmarks/v2_improved/REPRODUCE_V2.md) | **Current** | Exact environment, build commands, and `refresh_v2_final.py` reproduction steps. |
| [`architecture/CFG_IMPLEMENTATION.md`](architecture/CFG_IMPLEMENTATION.md) | **Current** | C++20 statement CFG implementation notes (`core/src/cfg.cpp`). |
| [`architecture/IR_IMPLEMENTATION.md`](architecture/IR_IMPLEMENTATION.md) | **Current** | C++20 declaration-linked IR implementation notes (`core/src/ir.cpp`). |
| [`architecture/system-architecture.md`](architecture/system-architecture.md) | **Current** | High-level modular pipeline overview. |
| [`architecture/module-boundaries.md`](architecture/module-boundaries.md) | **Current** | Separation of responsibilities across `core/`, `backend/`, and `frontend/`. |
| [`SmartShield_Project_Explained_Simply.docx`](SmartShield_Project_Explained_Simply.docx) | **Current (Overview)** | Plain-language walkthrough of the SmartShield project. |
| [`experimental_evaluation.md`](experimental_evaluation.md) | **Historical** | Pre-v2 internal 28-contract evaluation snapshot; superseded by `v2_improved/06_analysis/RESULTS.md`. |
| [`external-benchmarks/README.md`](external-benchmarks/README.md) | **Historical / Index** | Index for historical v1 external benchmarks (`01..08`) and pointer to `v2_improved/`. |
| [`external-benchmarks/01..08/`](external-benchmarks/06_analysis/RESULTS.md) | **Historical** | Preserved v1 feasibility audits, dataset manifests, protocol, and v1 results; superseded by `v2_improved/`. |
| [`specifications/DETECTOR_SPEC.md`](specifications/DETECTOR_SPEC.md) | **Historical** | Sprint 0 detector proposal; superseded by `FOUR_RULE_MVP.md` and `v2_improved/`. |
| [`specifications/ML_Baseline.md`](specifications/ML_Baseline.md) | **Historical** | Early ML baseline proposal; superseded by `ml/README.md` and `ablation_ml_generalization.csv`. |
| [`architecture/API_INTEGRATION.md`](architecture/API_INTEGRATION.md) | **Historical** | Early v0.1 TXO-only integration doc; superseded by `DETECTION_RESULT.md` and `README.md`. |
| [`architecture/GRAPH_REQUIREMENTS.md`](architecture/GRAPH_REQUIREMENTS.md) | **Historical** | Sprint 0 graph design proposal; superseded by `CFG_IMPLEMENTATION.md`. |
| [`architecture/INTERFACE_CONTRACTS.md`](architecture/INTERFACE_CONTRACTS.md) | **Historical** | Sprint 0 interface contract; superseded by `report.schema.json` and `backend/app/report.py`. |
| [`architecture/IR_REQUIREMENTS.md`](architecture/IR_REQUIREMENTS.md) | **Historical** | Sprint 0 IR design proposal; superseded by `IR_IMPLEMENTATION.md`. |
| [`IMPLEMENTATION_INVENTORY.md`](IMPLEMENTATION_INVENTORY.md) | **Historical** | Pre-MVP implementation gap inventory; superseded by `v2_improved/README.md`. |
| [`MVP_VERIFICATION.md`](MVP_VERIFICATION.md) | **Historical** | Four-rule MVP verification log; superseded by `v2_improved/06_analysis/RESULTS.md`. |
| [`PROTOTYPE_RUNBOOK.md`](PROTOTYPE_RUNBOOK.md) | **Historical** | Early runbook; superseded by `README.md` and `REPRODUCE.md`. |
| [`ML_INTEGRATION_PLAN.md`](ML_INTEGRATION_PLAN.md) | **Historical** | Phase 0/1 ML integration plan; superseded by `ml/README.md`. |
| [`project-management/scope.md`](project-management/scope.md) | **Historical** | Sprint 0 project scope; superseded by `README.md` and `FOUR_RULE_MVP.md`. |
| [`project-management/PARIT_CFG_V1_REPORT.md`](project-management/PARIT_CFG_V1_REPORT.md) | **Historical** | Sprint 1 CFG progress report. |
| [`research/EVALUATION_PLAN.md`](research/EVALUATION_PLAN.md) | **Historical** | Corpus v1 evaluation plan; superseded by `v2_improved/06_analysis/RESULTS.md`. |
| [`research/Vulnerability_Research.md`](research/Vulnerability_Research.md) | **Historical** | Early vulnerability research notes; superseded by `FOUR_RULE_MVP.md`. |
| [`research/PATHAK_DELIVERABLES.md`](research/PATHAK_DELIVERABLES.md) | **Historical** | Sprint 1 research deliverables record. |
| [`Dataset_Analysis.md`](Dataset_Analysis.md) | **Historical** | Early dataset investigation notes. |
| [`Parit_Instruction.md`](Parit_Instruction.md) | **Historical** | Internal sprint instructions. |
| [`REFERENCES.md`](REFERENCES.md) | **Current (Reference)** | Project reference list. |
