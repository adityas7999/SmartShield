> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Failure Analysis

## 1. Compiler Version Mismatch (`pinned_0820` vs. Historical Solidity)
- **Observation:** `0/143` SmartBugs Curated, `0/350` SolidiFI, and `0/300` SmartBugs Wild contracts compiled under SmartShield's production `backend/solc/compile.cjs` (`solc 0.8.20`).
- **Mechanism:** Historical contracts carry `pragma solidity ^0.4.x` / `^0.5.x` and pre-0.8 syntax (`throw`, `var`, `sha3`, `now`, unindexed constructor names).

## 2. AST Schema Failures on `solc 0.4.25`
- **Observation:** `14/141` compiled SmartBugs Curated contracts and `25/262` compiled SmartBugs Wild contracts crashed `smartshield-analyzer.exe` with `[json.exception.type_error.306] cannot use value() with null` (e.g., `parity_wallet_bug_2.sol`).
- **Mechanism:** `solc 0.4.x` emits JSON `null` for optional AST attributes (such as `documentation` or `scope`/`typeDescriptions`), whereas `nlohmann::json::value(key, default)` throws `type_error.306` when the key exists with value `null`.

## 3. Fail-Closed Intraprocedural Gates (`partial` Status)
- **Observation:** `91/127` (71.7%) Curated, `304/310` (98.1%) SolidiFI, and `234/237` (98.7%) SmartBugs Wild analyzed contracts returned `status: "partial"`.
- **Root Causes (`05_processed_results/unsupported_reasons_summary.csv`):**
  1. `Inherited declarations/restrictions are not resolved` (`analyzer.cpp:795`) — blocks every contract inheriting `Ownable`, `ERC20`, `Pausable`, etc.
  2. `Internal/library/dynamic callee effects and restrictions are unresolved` (`analyzer.cpp:821`) — blocks any function calling an internal helper or library (`SafeMath`).
  3. `Unsupported expression or composite predicate` (`analyzer.cpp:852`) — blocks `&&` / `||` in `require` or `if` guards.

## 4. Detector-Specific False Negatives
- **`REN-001` on SmartBugs Curated (`TP=0, FN=21`):** Historical `0.4.x` reentrancy contracts frequently use `msg.sender.call.value(amt)()` without a preceding storage-backed `require` check in the same function, or reside in contracts with internal calls/inheritance.
- **`UEC-001` on `Unchecked-Send` (`TP=0, FN=48`) & Curated (`TP=2, FN=46`):** `low(c)` in `analyzer.cpp:71` includes `low_level`, `delegatecall`, and `staticcall`, explicitly omitting `CallKind::send`.
- **`TXO-001` on SolidiFI (`TP=0, FN=41`):** SolidiFI's injected `tx.origin` functions either sit inside inherited contracts (blocked by `contract->inherited`) or compare `tx.origin` to a function parameter/literal rather than a recognized `authority` state variable (`analyzer.cpp:436`).

## 5. ML Extractor & Generalization Failures
- `ml/features/extractor.py:128` crashes (`AttributeError: 'NoneType' object has no attribute 'get'`) on 4 SmartBugs Curated contracts containing interface/abstract functions (`body: null`).
- Models trained on 24 synthetic `0.8.20` contracts failed to generalize to `0.4.x` real-world contracts (`REN-001` F1=0.000).
