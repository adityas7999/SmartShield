# Final Experimental Audit Report — SmartShield v2

**Audit Scope:** Independent verification of raw outputs (`docs/external-benchmarks/v2_improved/04_raw_results/`), processed summaries (`05_processed_results/`), `06_analysis/RESULTS.md`, and the six-page manuscript (`research_paper/six_page/main.tex` -> `main.pdf`).

---

## 1. Discrepancies Identified and Resolutions

### Discrepancy 1 — Remediation Category Denominator Sum (`87` vs. `89`) & Inflated Overall Clearance (`11/21`, `36/103`)
- **Finding:** In `main.tex` Sec. IV-D, Curated Slither clearance among pre-flagged cases was reported as `23/89 Curated cases (20/25 REN-001, 2/2 TXO-001, 1/60 UEC-001; 36/103 overall)`, and internal as `8/18 ... (11/21 overall)`.
  1. `25 + 2 + 60 = 87`, omitting **`0/2` `TMP-001`** (`25 + 2 + 60 + 2 = 89`). Similarly, internal `18` pre-flagged cases comprise `4/4 REN-001`, `4/4 TXO-001`, `0/9 UEC-001`, and `0/1 TMP-001` (`4 + 4 + 9 + 1 = 18`).
  2. The parenthetical "overall" counts (`11/21` internal, `36/103` Curated) come from `remediation_results.csv:slither_verified_cleared`, which sets `True` whenever `slither_post_hits == 0` — even when `slither_pre_hits == 0` (`3` internal `ACC-001`, `12` Curated `ACC-001`, and `1` Curated `TXO-001`). Counting unflagged pre-patch contracts as "Slither-verified cleared" is invalid.
  3. On `UEC-001` (`0/9` internal, `1/60` Curated), `slither_pre_hits` includes Slither's informational `low-level-calls` detector, which flags *every* `.call` even after `require(ok)` is added.
  4. Detector clearance (`smartshield_target_cleared` or `slither_post_hits == 0`) confirms absence of static pattern alerts, **not** semantic equivalence or complete vulnerability elimination.
- **Resolution:** Removed `11/21` and `36/103` from clearance claims; separated all 5 remediation stages explicitly in `RESULTS.md` and `main.tex` (attempted -> recompiled -> SmartShield detector clearance -> initially Slither-flagged -> post-patch Slither detector clearance, including `0/2 TMP-001` and `0/9 UEC-001`/`0/1 TMP-001`); added explicit caveat on `low-level-calls` and non-equivalence.

### Discrepancy 2 — SolidiFI `Unchecked-Send` Operationalisation Validity
- **Finding:** Across all `50` SolidiFI `Unchecked-Send/buggy_*.sol` files, automated inspection of all `1,266` injected `bug_unchk_send*` functions found **`0` `.send()` calls, `1,266` `.transfer()` calls, and `0` `.call` calls**. Because `.transfer()` reverts on failure rather than returning an unchecked Boolean, neither SmartShield `UEC-001` nor Slither `unchecked-send` should flag it.
- **Resolution:** Retained the raw `TP=0, FN=42` record in `per_rule_results.csv`, `RESULTS.md`, and `main.tex` Table II for transparency, marked it (`\dagger`) as an **unsuitable operationalisation of unchecked-send detection**, and explicitly prohibited interpreting it as `.send()` detection failure.

### Discrepancy 3 — SmartBugs Curated `140` Unique Contracts / JSONs vs. `141` CSV Rows (`740` vs. `748` Functions)
- **Finding:** Raw recalculation from `04_raw_results/smartbugs_curated/*.json` yielded `140` files (`740` functions, `493` completed = `66.62%`, `1` partial, `246` unsupported), whereas `smartshield_smartbugs_curated.csv` and `function_coverage_summary.csv` report `141` analyzed rows (`748` functions, `500` completed = `66.84%`, `1` partial, `247` unsupported).
- **Root Cause:** `0x627fa62ccbb1c1b04ffaecd72a53e37fc0e17839.sol` appears twice in `smartbugs_curated_manifest.csv` (under `reentrancy` and `unchecked_low_level_calls`). The CSV preserved both manifest executions (`141` analyzed of `143` manifest entries), whereas the flat JSON output directory overwrote the second JSON with the same filename stem (`140` unique JSONs).
- **Resolution:** Documented both numbers transparently in `RESULTS.md` and `METRIC_RECONCILIATION.md` (`141/143` manifest entries, `500/748 = 66.84%` entry-level functions; `140` unique compiled contracts, `493/740 = 66.62%` deduplicated functions).

### Discrepancy 4 — Methodological Wording in `main.tex`
- **Finding:**
  1. Sec. I claimed `"a formal specification of SmartShield's C++20 IR/CFG engine"`, despite no mechanized semantics or formal proof existing. Replaced with `"an architectural and rule-level specification"`.
  2. Sec. IV-A parenthetical `"(100% execution completion)"` conflated crash-free execution (`0/696` process crashes) with semantic analysis completion (`11.4%–49.7%` contracts, `66.8%–88.5%` functions). Clarified to `"(zero process crashes across all compiled sources)"`.
  3. `completed-only` (`n=69/137`) Curated subset was presented without explicitly noting selection bias from fail-closed filtering. Added explicit qualification that `completed-only` metrics apply only to the gate-passing subset.
  4. Slither detector mapping (`UEC-001` including `low-level-calls`; `ACC-001` vs. `arbitrary-send-eth`/`suicidal`) was not explicitly flagged as approximate/non-equivalent. Added explicit caveat in Sec. III-B and V-A.
  5. SolidiFI `n=126` per category derives from `42` shared base templates (`42` positive + `84` negative variants from the same templates), making observations non-independent and Wilson CIs narrower than clustered variance. Explicitly noted in Sec. III-B, V-A, and `RESULTS.md`.
  6. Wild `smartbugs_wild_v2.csv` vs. `smartshield_smartbugs_wild.csv`: confirmed raw filename is `smartshield_smartbugs_wild.csv` (`261/300` analyzed, `36` findings across `29` contracts: `29 REN-001`, `5 UEC-001`, `2 ACC-001`).

---

## 2. Verification Summary
- Independent recalculation (`audit_recalculate.py`) confirmed **exact agreement (0 mismatches)** across all `36` rows of `per_rule_results.csv` (TP, FP, TN, FN, Accuracy, Precision, Recall, Specificity, F1, FPR, FNR, and 95% Wilson CIs), all dataset compilation counts, and all latency means/medians in `performance_summary.json`.
