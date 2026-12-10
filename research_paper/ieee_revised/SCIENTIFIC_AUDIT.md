# Scientific Consistency and Evidence Audit — Revised IEEE Manuscript

**Target Manuscript:** [research_paper/ieee_revised/main.tex](file:///e:/html/SmartShield/research_paper/ieee_revised/main.tex) → [research_paper/ieee_revised/main.pdf](file:///e:/html/SmartShield/research_paper/ieee_revised/main.pdf)  
**Authoritative Implementation:** `core/src/*.cpp`, `backend/app/*.py`, `ml/`  
**Authoritative Benchmark Evidence:** `docs/external-benchmarks/v2_improved/` (`04_raw_results/`, `05_processed_results/`, `06_analysis/`)

---

## 1. Technical & Architectural Truth Audit

| Component / Claim in Revised Manuscript | Source Code Verification | Status |
|---|---|---|
| Semver multi-version `solc` (`0.4.25`–`0.8.20`) + local import gathering + `compilerVersion` field | `backend/app/compiler.py`, `backend/app/main.py` | Verified |
| Null/type-safe AST ingestion (`str_or`, `bool_or`, `int_or`, `obj_or`, `arr_or`), `.call.value()` unwrapping, `0.4.x` named constructors, pure builtins | `core/src/ir.cpp` | Verified |
| C3 `linearizedBaseContracts` inheritance merging, modifier expansion, short-circuit `&&`/`||` CFG lowering | `core/src/ir.cpp`, `core/src/cfg.cpp` | Verified |
| Heap-allocated iterative DFS worklist (`WorkItem`), `depth <= 3`, `visits <= 4096`, BFS `dominates(d, t)` | `core/src/cfg.cpp`, `core/src/analyzer.cpp` | Verified |
| Per-function fail-closed reporting (`functionResults` with `completed`/`partial`/`unsupported`) | `core/src/analyzer.cpp`, `backend/app/report.py` | Verified |
| 5 deterministic rules (`REN-001` mutex/alias, `TXO-001` EOA filter, `ACC-001` authority slot, `UEC-001` incl. `CallKind::send`, `TMP-001`) | `core/src/analyzer.cpp` | Verified |
| Shadow ML disabled by default (`SMARTSHIELD_ENABLE_ML`), `LogisticRegression` advisory only | `ml/features/extractor.py`, `ml/models/training_summary.json` | Verified |
| Regex/line-based remediation (`0.4.x`–`0.8.x`, `.send()`) | `backend/app/remediation.py` | Verified |
| Lattice / Tarski–Knaster / 40-feature SHAP / asymmetric fusion gate (`EDI_paper.pdf`) | Not present in active C++20 analyzer | Removed |

---

## 2. Numerical & Methodological Audit

1. **All 36 rows of `per_rule_results.csv` (`TP`, `FP`, `TN`, `FN`, `Precision`, `Recall`, `F1`, `FPR`, `95% Wilson CI`)** were independently recalculated from raw CSVs (`smartshield_*.csv`, `baselines/slither_*.csv`) and dataset manifests with **0 discrepancies**.
2. **Remediation accounting reconciled:** Internal (`21` attempted → `20` recompiled → `17` SmartShield cleared; `18` Slither pre-flagged → `8/18` cleared: `4/4 REN-001`, `4/4 TXO-001`, `0/9 UEC-001`, `0/1 TMP-001`) and Curated (`103` attempted → `81` recompiled → `70` SmartShield cleared; `89` Slither pre-flagged → `23/89` cleared: `20/25 REN-001`, `2/2 TXO-001`, `1/60 UEC-001`, `0/2 TMP-001`). Unflagged pre-patch cases (`3 ACC-001` internal; `12 ACC-001`, `1 TXO-001` Curated) are excluded from Slither clearance denominators, and detector clearance is explicitly distinguished from semantic equivalence.
3. **SolidiFI `Unchecked-Send` qualified:** Raw inspection across all `50` files verified `1,266/1,266` injected `bug_unchk_send*` stubs use reverting `.transfer()` (`0` `.send()`). Marked `$^\dagger$` as an unsuitable operationalisation in Table II and Section V-C.
4. **Curated unique vs. manifest counts (`140` vs. `141`):** Documented `0x627fa62c...sol` appearing in two Curated categories (`500/748 = 66.8%` manifest-entry functions; `493/740 = 66.6%` unique-contract functions).
5. **SolidiFI base-template clustering & Slither mapping limits:** Explicitly noted in Sections V-A, V-C, and VIII that SolidiFI derives `294` compiled variants from `42` base templates and that Slither's `low-level-calls` is informational.
6. **Verified References:** All `20` bibliography entries (`[1]`–`[20]`) match the verified records in [REFERENCE_VERIFICATION_REPORT.md](file:///e:/html/SmartShield/research_paper/REFERENCE_VERIFICATION_REPORT.md) with 0 uncited or fabricated keys.
