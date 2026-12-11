> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Experimental Results Summary

**Experiment Date:** 2026-12-09
**Git Commit:** `4fd7154` (branch `main`)
**Datasets Evaluated:** SmartBugs Curated (N=143), SolidiFI-benchmark (N=350), SmartBugs Wild stratified sample (N=300, seed=42), plus SmartShield internal ML corpus (N=28).

---

## 1. Compiler Compatibility & Fail-Closed Completion Coverage

| Dataset | Config | Total | Compile OK | Analysis OK | Full `completed` | `partial` (Unsupported Gates) |
|---|---|---:|---:|---:|---:|---:|
| SmartBugs Curated | Pinned `solc 0.8.20` | 143 | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 |
| SmartBugs Curated | Version-Aware `solc` | 143 | 141 (98.6%) | 127 (88.8%) | 36 (25.2%) | 91 (63.6%) |
| SmartBugs Curated | Slither `0.11.6` | 143 | 138 (96.5%) | 138 (96.5%) | 138 (96.5%) | 0 |
| SolidiFI-benchmark | Pinned `solc 0.8.20` | 350 | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 |
| SolidiFI-benchmark | Version-Aware `solc` | 350 | 310 (88.6%) | 310 (88.6%) | 6 (1.7%) | 304 (86.9%) |
| SolidiFI-benchmark | Slither `0.11.6` | 350 | 308 (88.0%) | 308 (88.0%) | 308 (88.0%) | 0 |
| SmartBugs Wild (sample) | Pinned `solc 0.8.20` | 300 | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 |
| SmartBugs Wild (sample) | Version-Aware `solc` | 300 | 262 (87.3%) | 237 (79.0%) | 3 (1.0%) | 234 (78.0%) |

---

## 2. Detection Performance vs. Slither (All Analyzed Eligible Contracts)

### 2.1 SmartBugs Curated ($n=123$ contracts analyzed by both SmartShield and Slither)

| Rule | Tool | TP | FP | TN | FN | Precision | Recall | F1 | FPR |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **REN-001** | SmartShield | 0 | 6 | 96 | 21 | 0.000 | 0.000 | **0.000** | 0.059 |
| | Slither 0.11.6 | 21 | 22 | 80 | 0 | 0.488 | 1.000 | **0.656** | 0.216 |
| **UEC-001** | SmartShield | 2 | 0 | 75 | 46 | 1.000 | 0.042 | **0.080** | 0.000 |
| | Slither 0.11.6 | 48 | 27 | 48 | 0 | 0.640 | 1.000 | **0.780** | 0.360 |
| **TMP-001** | SmartShield | 1 | 0 | 119 | 3 | 1.000 | 0.250 | **0.400** | 0.000 |
| | Slither 0.11.6 | 4 | 15 | 104 | 0 | 0.210 | 1.000 | **0.348** | 0.126 |
| **ACC-001** | SmartShield | 11 | 15 | 92 | 5 | 0.423 | 0.688 | **0.524** | 0.140 |
| | Slither 0.11.6 | 4 | 23 | 84 | 12 | 0.148 | 0.250 | **0.186** | 0.215 |

### 2.2 SolidiFI-Benchmark (Positive category vs. `Overflow-Underflow` + `TOD` negatives)

| Category / Rule | $n$ | Tool | TP | FP | TN | FN | Precision | Recall | F1 |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `Re-entrancy` (`REN-001`) | 130 | SmartShield | 34 | 33 | 56 | 7 | 0.507 | 0.829 | **0.630** |
| | 130 | Slither 0.11.6 | 41 | 51 | 38 | 0 | 0.446 | 1.000 | **0.617** |
| `Timestamp-Dependency` (`TMP-001`) | 137 | SmartShield | 36 | 0 | 89 | 12 | **1.000** | 0.750 | **0.857** |
| | 137 | Slither 0.11.6 | 48 | 58 | 31 | 0 | 0.453 | 1.000 | **0.623** |
| `tx.origin` (`TXO-001`) | 130 | SmartShield | 0 | 0 | 89 | 41 | 0.000 | 0.000 | **0.000** |
| | 130 | Slither 0.11.6 | 41 | 2 | 87 | 0 | 0.954 | 1.000 | **0.976** |
| `Unhandled-Exceptions` (`UEC-001`) | 130 | SmartShield | 0 | 0 | 89 | 41 | 0.000 | 0.000 | **0.000** |
| | 130 | Slither 0.11.6 | 41 | 4 | 85 | 0 | 0.911 | 1.000 | **0.954** |
| `Unchecked-Send` (`UEC-001`) | 137 | SmartShield | 0 | 0 | 89 | 48 | 0.000 | 0.000 | **0.000** |
| | 137 | Slither 0.11.6 | 2 | 4 | 85 | 46 | 0.333 | 0.042 | **0.074** |

---

## 3. ML Generalization & Ablation (`05_processed_results/ablation_ml_generalization.csv`)

Evaluating the 24-contract-trained Logistic Regression models (`ml/models/*.joblib`) on 141 compiled SmartBugs Curated contracts (with 4 AST extractor crashes on `body: null`):
- `REN-001`: TP=0, FP=16, TN=91, FN=30 -> Precision=0.000, Recall=0.000, **F1=0.000**
- `UEC-001`: TP=12, FP=2, TN=86, FN=37 -> Precision=0.857, Recall=0.245, **F1=0.381**
- `TMP-001`: TP=2, FP=1, TN=131, FN=3 -> Precision=0.667, Recall=0.400, **F1=0.500**
- `ACC-001`: TP=9, FP=22, TN=98, FN=8 -> Precision=0.290, Recall=0.529, **F1=0.375**

---

## 4. Performance & Latency (`05_processed_results/performance_summary.json`)

| Cohort | Measurements | Compile Mean (ms) | Core Mean (ms) | E2E Mean (ms) | E2E P95 (ms) | E2E P99 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Internal 28 (`solc-js` 0.8.20) | 140 | 1092.19 | 59.70 | 1151.89 | 1367.74 | 1547.37 |
| External 23 (native `solc.exe`) | 115 | 66.09 | 59.06 | 125.15 | 227.64 | 319.45 |

---

## 5. Automated Remediation & Independent Slither Verification (`05_processed_results/remediation_results.csv`)

- **Internal ML Corpus (21 rule-contract pairs):** 20/21 patches generated & recompiled; 17/21 cleared SmartShield's target rule (3 had multiple findings of the same rule). Under independent Slither verification, 5 `UEC-001` / `TMP-001` patches that cleared SmartShield still triggered Slither post-patch.
- **SmartBugs Curated (31 rule-contract pairs):** 25/31 patches generated & recompiled (6 `ACC-001` cases failed to locate target function); 22/31 cleared SmartShield's target rule. Independent Slither confirmed `TXO-001` (`mycontract.sol`, `phishable.sol`) and `REN-001` (`wallet_02`, `wallet_03`, `wallet_04`) eliminated the vulnerability (`slither_pre_hits=1 -> slither_post_hits=0`).
