> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Metric Definitions & Statistical Validity

## 1. Classification Metrics (Per Vulnerability Rule)
- **TP, FP, TN, FN:** Evaluated strictly per vulnerability class on contracts where both compilation and analyzer execution succeeded.
- **Precision:** $\mathrm{TP} / (\mathrm{TP} + \mathrm{FP})$
- **Recall (TPR):** $\mathrm{TP} / (\mathrm{TP} + \mathrm{FN})$
- **Specificity (TNR):** $\mathrm{TN} / (\mathrm{TN} + \mathrm{FP})$
- **F1 Score:** $2 \cdot \mathrm{Precision} \cdot \mathrm{Recall} / (\mathrm{Precision} + \mathrm{Recall})$
- **FPR:** $\mathrm{FP} / (\mathrm{FP} + \mathrm{TN})$
- **FNR:** $\mathrm{FN} / (\mathrm{FN} + \mathrm{TP})$
- **95% Confidence Intervals:** Wilson score interval for binomial proportions (Precision and Recall).

## 2. Coverage & Failure Accounting
- **Compilation Coverage:** $\mathrm{CompileOK} / N_{\text{total}}$
- **Analyzer Execution Rate:** $\mathrm{AnalysisOK} / N_{\text{total}}$
- **Full Completion Rate:** Contracts where `status == "completed"` (none of the 5 rules hit a fail-closed `unsupported` gate) divided by $N_{\text{total}}$.
- **Strict Non-Inflation Rule:** Compilation failures, timeouts, analyzer crashes, and `unsupported` outcomes are NEVER counted as True Negatives.

## 3. Cohort Definitions
- **`all_analyzed`:** All contracts where compilation and analyzer execution succeeded (`analysis_ok == True`), including `partial` results where some functions/rules hit fail-closed gates.
- **`completed_only`:** Subset where `status == "completed"` (no fail-closed gates triggered anywhere in the contract).
