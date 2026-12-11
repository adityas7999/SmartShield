# Shadow ML Model Artifacts

Contains five per-rule Logistic Regression `.joblib` bundles (`txo-001_model.joblib`, `ren-001_model.joblib`, `acc-001_model.joblib`, `uec-001_model.joblib`, `tmp-001_model.joblib`) trained on the 28-contract internal corpus over 8 features per rule (`semantic-cfg-v1`).

These models are loaded **only** in **shadow ML** advisory mode when `SMARTSHIELD_ENABLE_ML=true`. They failed external generalization on SmartBugs Curated (`docs/external-benchmarks/v2_improved/05_processed_results/ablation_ml_generalization.csv`) and are not approved for production gating.
