# Experimental Results Summary — Improved SmartShield (v2)

**Evaluation Target:** Improved SmartShield (multi-version `solc` dispatch, JSON null/type-safe AST ingestion, `CallKind::send`, modifier expansion, bounded internal call summaries, `linearizedBaseContracts` inheritance merging, short-circuit `&&`/`||` CFG edges, heap worklist DFS, and function-level fail-closed reporting).  
**Preserved Historical v1 Baseline:** `docs/external-benchmarks/01..08/`  
**Datasets Evaluated:** SmartBugs Curated (`N=143` manifest entries / `142` unique contracts), SolidiFI-benchmark (`N=350` variants from `50` base templates), SmartBugs Wild stratified sample (`N=300`, seed `42`), plus SmartShield internal ML corpus (`N=28`).

---

## 1. Compiler Compatibility & Coverage (`05_processed_results/compiler_compatibility.csv` & `function_coverage_summary.csv`)

| Dataset | Tool | Total Entries | Compile OK | Crash-Free Runs (0 Crashes) | Full Contract Completed | Partial (Func-Level Unsupported) | Function-Level Completed |
|---|---|---:|---:|---:|---:|---:|---:|
| SmartBugs Curated | **SmartShield v2** | 143 | 141 (98.6%) | **141 (98.6%)** | 71 (49.7%) | 70 (49.0%) | **500 / 748 (66.84%)** |
| SmartBugs Curated | Slither 0.11.6 | 143 | 138 (96.5%) | 138 (96.5%) | 138 (96.5%) | 0 | — |
| SolidiFI-benchmark | **SmartShield v2** | 350 | 294 (84.0%) | **294 (84.0%)** | 40 (11.4%) | 254 (72.6%) | **10,721 / 12,109 (88.54%)** |
| SolidiFI-benchmark | Slither 0.11.6 | 350 | 294 (84.0%) | 294 (84.0%) | 294 (84.0%) | 0 | — |
| SmartBugs Wild (sample) | **SmartShield v2** | 300 | 261 (87.0%) | **261 (87.0%)** | 63 (21.0%) | 198 (66.0%) | **2,610 / 3,739 (69.80%)** |

Notes:
- **Zero process crashes** across all `696` compiled external executions (`141 + 294 + 261`); crash-free execution does not imply complete semantic analysis, as `partial` contracts retain explicit per-function `unsupported` flags.
- In SmartBugs Curated, `0x627fa62ccbb1c1b04ffaecd72a53e37fc0e17839.sol` appears in two manifest categories (`reentrancy` and `unchecked_low_level_calls`), giving `141` analyzed manifest entries (`500/748 = 66.84%` functions) and `140` unique compiled contracts (`493/740 = 66.62%` functions in deduplicated JSON files).
- On SmartBugs Wild (`261` analyzed), SmartShield v2 emitted **36 findings across 29 contracts** (`REN-001`: 29, `UEC-001`: 5, `ACC-001`: 2).

---

## 2. Detection Performance vs. Slither 0.11.6 (`05_processed_results/per_rule_results.csv`)

### 2.1 SmartBugs Curated (`n=137` mutually analyzed entries; `completed_only` self-selected subset `n=69`)

| Rule | Cohort | Tool | TP | FP | TN | FN | Precision (95% CI) | Recall (95% CI) | F1 |
|---|---|---|---:|---:|---:|---:|---|---|---:|
| **REN-001** | `all_analyzed` (`n=137`) | **SmartShield v2** | 16 | 8 | 101 | 12 | 0.6667 `(0.4671, 0.8203)` | 0.5714 `(0.3907, 0.7349)` | **0.6154** |
| | | Slither 0.11.6 | 28 | 29 | 80 | 0 | 0.4912 `(0.3662, 0.6174)` | 1.0000 `(0.8794, 1.0000)` | **0.6588** |
| **UEC-001** | `all_analyzed` (`n=137`) | **SmartShield v2** | 37 | 22 | 64 | 14 | 0.6271 `(0.4995, 0.7392)` | 0.7255 `(0.5905, 0.8289)` | **0.6727** |
| | | Slither 0.11.6 | 51 | 35 | 51 | 0 | 0.5930 `(0.4874, 0.6907)` | 1.0000 `(0.9300, 1.0000)` | **0.7445** |
| **UEC-001** | `completed_only` (`n=69`) | **SmartShield v2** | 24 | 3 | 42 | 0 | **0.8889** `(0.7194, 0.9615)` | **1.0000** `(0.8620, 1.0000)` | **0.9412** |
| | | Slither 0.11.6 | 24 | 7 | 38 | 0 | 0.7742 `(0.6019, 0.8861)` | 1.0000 `(0.8620, 1.0000)` | 0.8727 |
| **TMP-001** | `all_analyzed` (`n=137`) | **SmartShield v2** | 2 | 0 | 132 | 3 | **1.0000** `(0.3424, 1.0000)` | 0.4000 `(0.1176, 0.7693)` | **0.5714** |
| | | Slither 0.11.6 | 5 | 26 | 106 | 0 | 0.1613 `(0.0709, 0.3263)` | 1.0000 `(0.5655, 1.0000)` | 0.2778 |
| **ACC-001** | `all_analyzed` (`n=137`) | **SmartShield v2** | 6 | 5 | 115 | 11 | **0.5455** `(0.2801, 0.7873)` | **0.3529** `(0.1731, 0.5870)` | **0.4286** |
| | | Slither 0.11.6 | 5 | 26 | 94 | 12 | 0.1613 `(0.0709, 0.3263)` | 0.2941 `(0.1328, 0.5313)` | 0.2083 |
| **ACC-001** | `completed_only` (`n=69`) | **SmartShield v2** | 5 | 0 | 56 | 8 | **1.0000** `(0.5655, 1.0000)` | **0.3846** `(0.1771, 0.6448)` | **0.5556** |
| | | Slither 0.11.6 | 3 | 18 | 38 | 10 | 0.1429 `(0.0498, 0.3464)` | 0.2308 `(0.0818, 0.5026)` | 0.1765 |

### 2.2 SolidiFI-Benchmark (`n=126` variants per category from 42 shared base templates: 42 positive + 84 negative controls)

| Category / Rule | Tool | TP | FP | TN | FN | Precision (95% CI) | Recall (95% CI) | F1 |
|---|---|---:|---:|---:|---:|---|---|---:|
| `Re-entrancy` (`REN-001`) | **SmartShield v2** | 42 | 43 | 41 | 0 | **0.4941** `(0.3904, 0.5983)` | **1.0000** `(0.9162, 1.0000)` | **0.6614** |
| | Slither 0.11.6 | 42 | 47 | 37 | 0 | 0.4719 `(0.3715, 0.5746)` | 1.0000 `(0.9162, 1.0000)` | 0.6412 |
| `Timestamp-Dependency` (`TMP-001`) | **SmartShield v2** | 40 | 0 | 84 | 2 | **1.0000** `(0.9124, 1.0000)` | 0.9524 `(0.8421, 0.9868)` | **0.9756** |
| | Slither 0.11.6 | 42 | 48 | 36 | 0 | 0.4667 `(0.3671, 0.5690)` | 1.0000 `(0.9162, 1.0000)` | 0.6364 |
| `tx.origin` (`TXO-001`) | **SmartShield v2** | 42 | 0 | 84 | 0 | **1.0000** `(0.9162, 1.0000)` | **1.0000** `(0.9162, 1.0000)` | **1.0000** |
| | Slither 0.11.6 | 42 | 0 | 84 | 0 | 1.0000 `(0.9162, 1.0000)` | 1.0000 `(0.9162, 1.0000)` | 1.0000 |
| `Unhandled-Exceptions` (`UEC-001`) | **SmartShield v2** | 42 | 0 | 84 | 0 | **1.0000** `(0.9162, 1.0000)` | **1.0000** `(0.9162, 1.0000)` | **1.0000** |
| | Slither 0.11.6 | 42 | 0 | 84 | 0 | 1.0000 `(0.9162, 1.0000)` | 1.0000 `(0.9162, 1.0000)` | 1.0000 |
| `Unchecked-Send` (`UEC-001`)* | **SmartShield v2** | 0 | 0 | 84 | 42 | 0.0000 `(0.0000, 0.0000)` | 0.0000 `(0.0000, 0.0838)` | **0.0000** |
| | Slither 0.11.6 | 0 | 0 | 84 | 42 | 0.0000 `(0.0000, 0.0000)` | 0.0000 `(0.0000, 0.0838)` | 0.0000 |

*\*Methodological classification: Across all 50 `Unchecked-Send` contracts, all `1,266` injected `bug_unchk_send*` stubs use reverting `.transfer()` (`0` use `.send()`). This category is therefore an **unsuitable operationalisation** of unchecked `.send()` detection; raw `0/42` counts are retained for transparency and do not represent `.send()` detection failure. Note also that SolidiFI variants share `42` base templates, so Wilson CIs treat nominal variants as independent and understate clustered variance; Slither detector mappings are approximate (notably `UEC-001` includes Slither's informational `low-level-calls`).*

---

## 3. Internal Corpus, Shadow ML Generalization & Runtime (`ablation_ml_generalization.csv`, `performance_summary.json`)

- **Internal 28-Contract Solidity 0.8.20 Corpus:** Deterministic C++20 engine attains **Macro F1 = 0.9333** (`REN-001`, `TXO-001`, `ACC-001`, `UEC-001` at F1=`1.0000`; `TMP-001` F1=`0.6667`).
- **ML Generalization (`n=141` Curated entries, 0 extractor crashes):** `REN-001` F1=`0.0000`, `UEC-001` F1=`0.3636` (P=`0.8571`, R=`0.2308`), `TMP-001` F1=`0.5000`, `ACC-001` F1=`0.3750`. Shadow ML fails to generalize externally and remains disabled by default.
- **Native Multi-Version Performance (5 repeated trials/contract):**
  - `internal_28_native_solc` (`n=140` runs): compile mean `35.78 ms`, C++20 core mean `22.59 ms` (P95 `25.89 ms`, P99 `26.47 ms`), end-to-end mean **`58.38 ms`** (P95 `64.69 ms`, P99 `66.19 ms`).
  - `external_curated_native_solc` (`n=120` runs across 24 contracts): compile mean `38.91 ms`, C++20 core mean `24.87 ms` (P95 `47.17 ms`, P99 `62.10 ms`), end-to-end mean **`63.78 ms`** (med `55.46 ms`, std `23.48 ms`, P95 `125.02 ms`, P99 `153.72 ms`).

---

## 4. Automated Remediation & Detector-Clearance Audit (`remediation_results.csv`)

Detector clearance indicates only that the target detector or mapped Slither rule no longer fires post-patch; it does **not** prove semantic equivalence or full vulnerability elimination.

| Cohort | Rule | Attempted | Recompiled | SmartShield Cleared | Slither Pre-Flagged (`pre > 0`) | Slither Post-Patch Cleared (`pre > 0` -> `post == 0`) |
|---|---|---:|---:|---:|---:|---:|
| **Internal Corpus** | `REN-001` | 4 | 4 | 4 | 4 | **4 / 4** |
| | `TXO-001` | 4 | 4 | 4 | 4 | **4 / 4** |
| | `ACC-001` | 3 | 3 | 2 | 0 | `—` *(not pre-flagged)* |
| | `UEC-001` | 9 | 8 | 6 | 9 | **0 / 9** *(`low-level-calls` persists)* |
| | `TMP-001` | 1 | 1 | 1 | 1 | **0 / 1** *(`weak-prng` persists)* |
| | **Total Internal** | **21** | **20 (95.2%)** | **17 (81.0%)** | **18** | **8 / 18 (44.4%)** |
| **SmartBugs Curated** | `REN-001` | 26 | 25 | 23 | 25 | **20 / 25** |
| | `TXO-001` | 3 | 3 | 3 | 2 | **2 / 2** |
| | `ACC-001` | 12 | 12 | 12 | 0 | `—` *(not pre-flagged)* |
| | `UEC-001` | 60 | 40 | 32 | 60 | **1 / 60** *(`low-level-calls` persists)* |
| | `TMP-001` | 2 | 1 | 0 | 2 | **0 / 2** |
| | **Total Curated** | **103** | **81 (78.6%)** | **70 (68.0%)** | **89** | **23 / 89 (25.8%)** |
