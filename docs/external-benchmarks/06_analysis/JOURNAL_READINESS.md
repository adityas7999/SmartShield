> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Journal Readiness Assessment

**Readiness Classification:** **Requires a revised research contribution and substantial experimental revision**

## 1. Why the Current 6-Page Paper Cannot Be Submitted As-Is
Our independent audit of `SmartShield_6Page_IEEE_Humanized.tex` against the codebase and external benchmarks found **13 major claim discrepancies** (`paper_claim_status.csv`):
- The 60-contract / 300-target benchmark (`Macro F1 = 0.9444`) does not exist in the repository (only 28 internal contracts exist).
- The 6 baseline comparisons (Slither, Mythril, SmartCheck, Securify2, Line-GNN, GPTScan), ablation numbers, and SHAP attributions have no execution artifacts in the repository.
- The described ML architecture (`HistGradientBoostingClassifier` over 40 features, $\alpha=0.70$ fusion gate, $\sigma>0.15$ symbolic path slicing) is not implemented; the repo uses Logistic Regression over 8 rule-specific features in disabled-by-default shadow mode, and failed to generalize externally (`REN-001` F1=0.000 on SmartBugs Curated).
- The described Lengauer-Tarjan dominators, post-dominator trees, C3 inheritance linearization, and AST rewriter (`ReentrancyGuard`/`onlyOwner`) contradict `core/src/cfg.cpp` (BFS dominance), `core/src/analyzer.cpp` (blocks all inherited contracts), and `backend/app/remediation.py` (regex/line rewriter).

## 2. Strongest Defensible Research Contribution
If rewritten around the **actual verified system** and **this external evidence package**, the strongest defensible contribution is:
1. **Explicit Fail-Closed Intraprocedural Static Analysis (`completed` vs. `partial`/`unsupported`):** A deterministic C++20 `solc`-AST/IR/CFG engine that refuses to guess on inheritance, internal calls, loops, and unresolved storage aliases, trading coverage for high precision on supported idioms (e.g., `TMP-001` P=1.000, F1=0.857 vs. Slither F1=0.623 on SolidiFI; `REN-001` F1=0.630 vs. Slither F1=0.617 on SolidiFI; `ACC-001` F1=0.524 vs. Slither F1=0.186 on Curated).
2. **Empirical Quantification of Compiler & Structural Coverage Gaps:** Demonstrating across 793 external contracts (SmartBugs Curated, SolidiFI, SmartBugs Wild) that pinned `solc 0.8.20` yields 0% historical coverage, native `solc` cuts E2E latency 9.2× (1151.9 ms -> 125.2 ms), and fail-closed gates leave 71.7%–98.7% of real-world contracts `partial`.
3. **Closed-Loop Remediation with Independent Scanner Verification:** Showing where lightweight line-based patching succeeds (e.g., `TXO-001` and `REN-001` verified cleared by Slither) and where single-finding patching or `ACC-001` function matching fails.

## 3. Recommended Next Engineering Steps Before Journal Submission
1. Fix `nlohmann::json` `null`-handling in `core/src/ir.cpp` (`value()` crash on `solc 0.4.x` ASTs).
2. Add `CallKind::send` to `low(c)` in `core/src/analyzer.cpp:71` so `UEC-001` covers `.send()`.
3. Implement basic inheritance flattening or C3 linearization so `contract->inherited` does not block 72%–76% of real-world contracts.
4. Either remove the ML component from the paper or retrain/evaluate it on a multi-hundred-contract external corpus with proper family splits.
