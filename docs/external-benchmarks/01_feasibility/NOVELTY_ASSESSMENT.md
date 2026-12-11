> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Literature Review & Novelty Assessment

## 1. Key Primary Literature Comparison

| Work | Venue / Year | Paradigm | Scope / IR | Auto-Remediation | Key Limitation vs. SmartShield |
|---|---|---|---|---|---|
| **Slither** (Feist et al.) | WETSEB / ICSE 2019 | Static AST + SlithIR (SSA) | Interprocedural, inheritance-aware | None (detector only) | Higher false-positive rate on custom inline guards / access patterns |
| **SmartCheck** (Tikhomirov et al.) | WETSEB 2018 | XPath over XML AST | Syntactic AST patterns | None | Lacks CFG/path sensitivity |
| **Securify / Securify2** (Tsankov et al.) | ACM CCS 2018 | Datalog over EVM/IR | Semantic fact inference | None | Higher analysis latency (~10+ s); decompilation/version fragility |
| **Mythril** (Mueller) | HITBSecConf 2018 | Symbolic execution + Z3 SMT | Bytecode-level | None | Path explosion & timeouts on loops/complex state |
| **ContractWard** (Wang et al.) | IEEE TDSC 2020 | ML (XGBoost/RF on opcode n-grams) | Bytecode statistical | None | Black-box; no source localization |
| **TMP / Line-GNN** (Liao et al. / Liu et al.) | IEEE S&P 2023 / TKDE 2023 | Graph Neural Networks | Contract/line graph | None | Statistical; requires large labeled corpora |
| **GPTScan** (Sun et al.) | ICSE 2024 | LLM + static confirmation | Logic vulnerabilities | Textual | Non-deterministic; API latency/cost |

## 2. Novelty & Contribution Assessment for SmartShield

1. **What is already established in literature:**
   - AST/CFG static analysis for Solidity (Slither, Securify).
   - Path-sensitive checks-effects-interactions and taint tracking.
   - Heuristic/template-based source patching.
2. **What is an engineering combination (not standalone novelty):**
   - Pairing a C++20 `solc`-AST analyzer with a FastAPI/React web interface and regex/line-based Python remediation.
   - Running Logistic Regression in shadow mode over 8 AST counters per rule.
3. **What is genuinely defensible as a research contribution (if scoped honestly):**
   - **Fail-Closed Sound-Intentionality Analysis:** Explicitly distinguishing `completed` vs. `unsupported` (partial) outcomes via conservative AST/CFG gates (`contract->inherited`, unresolved modifiers, loops, storage aliases, internal calls) rather than silently producing false negatives or unsound guesses.
   - **Empirical Quantification of the Precision–Coverage Trade-off:** Demonstrating on 793 external contracts (SmartBugs Curated, SolidiFI, SmartBugs Wild) how pinned `solc 0.8.20` (0% historical compilation) vs. version-aware compilation, and fail-closed intraprocedural gates (1.0%–25.2% full completion), govern real-world applicability.
   - **Closed-Loop Patch + Independent Scanner Verification:** Evaluating automated patching not merely by re-running the tool's own detector, but by independent compilation and Slither re-verification.
