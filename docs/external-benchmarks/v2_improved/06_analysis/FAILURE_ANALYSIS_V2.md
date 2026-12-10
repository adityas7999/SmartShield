# Failure Analysis — Improved SmartShield (v2)

This document details the resolved failure modes from v1 and the remaining measured failure and fail-closed boundary mechanisms observed across `SmartBugs Curated (N=143)`, `SolidiFI (N=350)`, and `SmartBugs Wild Sample (N=300)` in `docs/external-benchmarks/v2_improved/`.

---

## 1. Resolved Failures vs. Historical v1

1. **Zero-to-High Legacy Compilation Coverage:** Replacing pinned `solc 0.8.20` (`compile.cjs` only) with semver-aware `backend/app/compiler.py` across `.cache/solc-bins/{0.4.25,0.5.17,0.6.12,0.7.6,0.8.20}` raised compilation coverage from `0.0%` to `98.6%` (141/143 Curated), `84.0%` (294/350 SolidiFI), and `87.0%` (261/300 Wild).
2. **Elimination of `nlohmann::json` Null/Type Crashes:** Adding defensive `str_or`/`bool_or`/`int_or`/`obj_or`/`arr_or` helpers in `core/src/ir.cpp` and `body = func.get("body") or {}` in `ml/features/extractor.py` reduced analyzer crashes from 14 Curated + 25 Wild + 4 ML extractor crashes down to **0 analyzer crashes across all 696 compiled external contracts** and **0 ML extractor crashes**.
3. **Elimination of Recursive CFG Stack Overflow:** Converting recursive path exploration in `core/src/analyzer.cpp` to an explicit heap worklist (`WorkItem`) resolved the Windows `0xC00000FD` stack overflow on SmartBugs Wild contract `0x27421fa936230e577ee4e91f983e788adb85ac85` (`Bingo`), which now exits 0 cleanly as `status: "partial"` across 27 functions.
4. **Function-Level Partial Reporting & Capability Expansion:**
   - Function-level isolation (`functionResults`) lifted contract full completion from `25.2% -> 49.7%` (Curated), `1.7% -> 11.4%` (SolidiFI), and `1.0% -> 21.0%` (Wild), while achieving **66.84% (500/748)**, **88.54% (10,721/12,109)**, and **69.80% (2,610/3,739)** function-level completion.
   - Supporting `linearizedBaseContracts` inheritance merging, modifier expansion, `CallKind::send` (`UEC-001`), short-circuit `&&`/`||` CFG lowering, pre-0.6.2 `.call.value()`, and `0.4.x` named constructors pushed Curated `REN-001` F1 from `0.000 -> 0.6154`, Curated `UEC-001` F1 from `0.080 -> 0.6727` (`0.9412` on `completed_only`), SolidiFI `tx.origin` F1 from `0.000 -> 1.0000`, SolidiFI `Unhandled-Exceptions` F1 from `0.000 -> 1.0000`, and SolidiFI `Timestamp-Dependency` F1 from `0.857 -> 0.9756`.

---

## 2. Remaining Compilation Failures

- **SmartBugs Curated (2 / 143):** `parity_wallet_bug_1.sol` (`pragma solidity 0.4.9`) and `send_loop.sol` (`pragma solidity 0.4.24`) specify exact historical versions below the installed `0.4.25` minimum and are rejected explicitly with `compiler_version_unsupported` rather than compiled silently with an incompatible compiler.
- **SolidiFI-benchmark (56 / 350):** Eight base contract templates carry unbounded pragmas (`>=0.5.9`, `>=0.5.1`, `>=0.5.11`, etc.), which strict semver resolution dispatches to the highest matching binary (`0.8.20`); 0.5-era syntax inside those templates fails under `0.8.20` (identical `56/350` compile failure count for Slither `0.11.6` under identical compiler selection).
- **SmartBugs Wild Sample (39 / 300):** `18` `parse_failed` (source/legacy syntax incompatibilities), `20` `compiler_version_unsupported` (exact `<0.4.25`, `^0.4.26` or missing `0.5.0`), and `1` `compiler_version_conflict` (`0x0146baf...`).

---

## 3. Remaining Fail-Closed Function Gates (`05_processed_results/unsupported_reasons_summary.csv`)

Even with per-function isolation, conservative soundness gates emit explicit `unsupported` outcomes for functions whose semantics exceed the bounded IR/CFG model:

| Top Unresolved Gate Reason | Curated (n=140) | SolidiFI (n=294) | Wild (n=261) |
|---|---:|---:|---:|
| Internal/library/dynamic callee effects & restrictions unresolved | 46 (32.86%) | 149 (50.68%) | 86 (32.95%) |
| Unsupported statement / control flow (e.g., loops, assembly, `try/catch`) | 38 (27.14%) | 98 (33.33%) | 101 (38.70%) |
| Unsupported expression or composite predicate | 19 (13.57%) | 114 (38.78%) | 73 (27.97%) |
| Multiple internal calls in one statement have unresolved order | 12 (8.57%) | 126 (42.86%) | 66 (25.29%) |
| Increment/decrement data flow outside bounded model | 13 (9.29%) | 14 (4.76%) | 27 (10.34%) |
| Eligibility check uses local snapshot from before storage update | 1 (0.71%) | 35 (11.90%) | 30 (11.49%) |
| Internal call depth bound (3) exceeded | 0 (0.00%) | 7 (2.38%) | 32 (12.26%) |

---

## 4. Detector-Specific Limitations

1. **`solidifi_Unchecked-Send` (`TP=0, FN=42` for BOTH SmartShield v2 and Slither 0.11.6):** Inspection of `.cache/datasets/SolidiFI-benchmark/buggy_contracts/Unchecked-Send/buggy_1.sol` shows all injected `bug_unchk_send*` stubs use `msg.sender.transfer(1 ether);`, which reverts on failure rather than returning an unchecked boolean via `.send()`. Neither SmartShield `UEC-001` nor Slither `unchecked-send` emits false positives on reverting `.transfer()` calls.
2. **`solidifi_Re-entrancy` Precision (`49.4%`, `FP=43`):** SolidiFI's `Overflow-Underflow` and `TOD` negative controls frequently contain legitimate external calls followed by non-vulnerable state mutations (matching generic check-external-write ordering), yielding similar precision for both SmartShield (`0.4941`) and Slither (`0.4719`).
3. **`ACC-001` Narrow Scope (`Recall=35.29%` on Curated all-analyzed, `38.46%` on `completed_only`):** `ACC-001` models unprotected authority-variable (`owner`/`admin`/`administrator`) overwriting with high precision (`1.000` on `completed_only`, `5/5`, `0` FPs), intentionally excluding arbitrary unprotected ETH drains or constructor misnaming idioms unless they overwrite authority slots (e.g., `rubixi.sol`).
4. **Remediation & ML Constraints:** Regex/line-based `remediation.py` fails to generate patches on Curated multi-line/complex low-level call patterns (`40/60` UEC-001 recompiled) and does not replace `.transfer`/complex PRNG heuristics sufficiently to clear Slither's broader `low-level-calls` or `weak-prng` rules. Shadow ML (24-contract logistic regression) runs with 0 extractor crashes on `141` Curated contracts, yet remains unsuitable for detection (`REN-001` F1=`0.000`, `UEC-001` F1=`0.3636`, `ACC-001` F1=`0.3750`, `TMP-001` F1=`0.5000`).
