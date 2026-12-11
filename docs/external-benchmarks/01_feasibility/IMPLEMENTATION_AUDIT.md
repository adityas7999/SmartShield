> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# SmartShield Implementation Truth Audit

**Audit Date:** 2026-12-09
**Git Commit:** `4fd7154` (branch `main`, clean tracked tree, untracked paper-draft scripts present)
**Environment:** Windows (AMD64), Python 3.13.5 (`.venv`), Node.js v22.13.0, g++ 13.2.0 (MSYS2), CMake 4.4.3, pinned `solc 0.8.20+commit.a1b79de6` (via `solc-js` and `solc-select`).

---

## 1. Baseline Test Suite Verification (Pre-Modification)

All existing tests were executed before any changes:
- `build/core/smartshield-core-tests.exe`: **PASSED**
- `build/core/smartshield-cfg-tests.exe`: **PASSED**
- `node core/tests/acceptance.mjs ./build/core/smartshield-analyzer.exe`: **75/75 PASSED** (real `solc` -> IR -> CFG -> detector)
- `node core/tests/ir_fixtures.mjs ./build/core/smartshield-ir-tests.exe`: **PASSED** (14 compiled cases + 3 error checks)
- `node core/tests/cfg_fixtures.mjs ./build/core/smartshield-cfg-fixture-tests.exe`: **PASSED** (4 inline + 6 repository fixtures)
- `.venv/Scripts/python.exe -m pytest backend/tests tests -v`: **112/112 PASSED** (65.05s)
- `.venv/Scripts/python.exe -m pytest ml/tests -v`: **9/9 PASSED** (2.68s)

---

## 2. Actual System Architecture vs. Paper Claims

| Component | Paper Claim (`SmartShield_6Page_IEEE_Humanized.tex`) | Actual Implementation Verified in Source | Classification |
|---|---|---|---|
| **C++20 Core Engine** | C++20 AST/CFG engine (`solc 0.8.20` JSON AST ingestion) | `core/src/ir.cpp`, `core/src/cfg.cpp`, `core/src/analyzer.cpp`, `core/src/main.cpp` (C++20, `nlohmann_json`) | **Production** |
| **Compiler Frontend** | `solc 0.8.20` | `backend/solc/compile.cjs` strictly enforces `0.8.20+commit.a1b79de6` (throws on mismatch) | **Production** |
| **CFG & Dominance** | Lengauer-Tarjan $O(\|E\|\alpha(\|V\|))$ dominator & post-dominator trees | `core/src/cfg.cpp`: BFS-based `dominates()` (`seen{entry}` skipping dominator, L322-349); no Lengauer-Tarjan, no post-dominator tree | **Partial / Divergent** |
| **Lowering Passes** | 5 passes: constant folding, identifier dedup, C3 inheritance linearization, modifier inlining, memory-to-storage alias tagging | `core/src/ir.cpp` builds typed IR with modifier guard-prefix expansion and storage key tracking; `analyzer.cpp:795` **blocks** (`unknown`) any inherited contract (`contract->inherited`) and any internal call (`CallKind::internal`) | **Partial / Divergent** |
| **Five Detectors** | `REN-001`, `TXO-001`, `ACC-001`, `UEC-001`, `TMP-001` | All 5 implemented in `core/src/analyzer.cpp` via path-sensitive CFG traversal (bounded at 4096 node visits) | **Production** |
| **Semantic Features** | 40-dimensional vector per contract (20 lexical + 20 graph-structural) | `ml/features/schema.py`: 8 rule-specific features per rule (`semantic-cfg-v1`, 5×8=40 total slots); `ml/features/extractor.py` is a pure Python JSON-AST walker (does not call C++ IR/CFG) | **Experimental / Divergent** |
| **ML Classifiers** | `HistGradientBoostingClassifier` (256 bins, depth 6, lr 0.05) | `ml/models/training_summary.json` & `ml/training/train.py`: **Logistic Regression** (`StandardScaler` + `LogisticRegression`) was selected for all 5 rules; HistGB scored F1=0.40 on TXO-001 validation | **Experimental (Shadow Mode)** |
| **Fusion Gate** | Weighted score $\alpha=0.70$, $\vec{\theta}=[0.65,0.60,0.70,0.60,0.65]$, uncertainty $\sigma>0.15$ symbolic path slicing | `backend/app/ml_adapter.py`: Disabled by default (`SMARTSHIELD_ENABLE_ML=false`). When enabled, runs in shadow/advisory mode; `ml/evaluation/evaluate.py` uses simple OR (`D_r == 1 or P_ML >= theta_r`). No $\alpha=0.70$, no symbolic path slicing | **Proposed / Unimplemented** |
| **Automated Remediation** | 5-step AST rewriter; OpenZeppelin `ReentrancyGuard`/`nonReentrant`; `onlyOwner` + `_owner` | `backend/app/remediation.py`: Python regex/line-based text rewriter. Moves write line before call line for REN-001 (no `ReentrancyGuard`); inserts `require(msg.sender == <auth>)` for ACC-001 (no `onlyOwner` modifier) | **Production (Heuristic Text Rewriter)** |

---

## 3. Detector-by-Detector Audit (`core/src/analyzer.cpp`)

All five detectors share `Analysis::run()` -> `Analysis::run_function()` -> `Analysis::traverse()` (path-sensitive DFS over intraprocedural `CfgGraph`, capped at `visits > 4096`).

### Global Fail-Closed Gates (`run_function`, L790-869)
A function is **blocked** (marking all 5 rules `"status": "unsupported"` in `ruleResults`) if ANY of the following occur:
1. `contract->inherited` is true (inheritance is NOT linearized; it is rejected).
2. Any modifier has `resolution != Resolution::resolved`.
3. Any statement has `StatementKind::unsupported` (loops `for`/`while`/`do-while`, `try/catch`, inline `assembly`).
4. Any local `storage` pointer declaration (`v.storage == "storage"`).
5. Any `CallKind::internal` or `CallKind::unknown` call (no interprocedural analysis).
6. Tuple assignment to storage.
7. Composite boolean predicates (`&&`, `||`) or `Resolution::unsupported` expressions.
8. Unary `++` or `--` operators.

### 3.1 `REN-001` (Reentrancy, SWC-107)
- **Entry & Predicate:** `process()` L613-652, L661-682; `traverse()` L784-785. Tracks `st.checks` (storage reads in branch predicates), opens `st.windows` on callback-capable external calls (`external(c) && c.kind != CallKind::staticcall`, excluding `_view`/`_pure`), and fires if a later `AccessKind::write` has `alias(window.check.storage, *location) == 1` on a different statement.
- **Supported:** Single-function CEI violations where a storage variable/mapping read in a `require`/`if` guard precedes an external call and is written after the call.
- **Unsupported / FN:** Cross-function reentrancy, inherited contracts, internal helper calls, loops, state writes without a preceding predicate check on the same storage slot, read-only reentrancy across contracts.
- **Known FP risk:** Unresolved storage aliasing (`relation == 0`) emits `unsupported("REN-001", ...)`; non-reentrant external targets (e.g., trusted immutable contracts) if not view/pure.

### 3.2 `TXO-001` (`tx.origin` Authorization, SWC-115)
- **Entry & Predicate:** `txo()` L420-458. On any statement with a storage write or external/`selfdestruct` call, checks `st.decisions` for `==` or `!=` comparing `tx.origin` against an identified `authority` state variable where the opposite CFG branch cannot reach `node` (`graph.branch_reachable(...) == QueryStatus::no`).
- **Supported:** Direct `require(tx.origin == owner)` or `if (tx.origin != owner) revert;` gating state writes or external calls.
- **Unsupported / FN:** `tx.origin` copied into a local variable (emits `unsupported("TXO-001", ...)`), `tx.origin` compared to a literal address or function parameter (`Origin comparison authority is unresolved`), composite guards (`&&`/`||`), or `tx.origin` used in `view` functions.

### 3.3 `ACC-001` (Broken Access Control, SWC-105/106)
- **Entry & Predicate:** `process()` L590-612; authority discovery in `run()` L881-908. Identifies `authorities` (state variables of type `address`/`address payable` named `owner`, `admin`, `administrator`, or compared to `msg.sender`/`tx.origin` in any predicate). Fires when a `public`/`external` non-constructor function writes to an `authority` variable without `effective_auth(st)` and without `unresolved_authorization(st, node)`.
- **Supported:** Unprotected authority replacement (`owner = newOwner`).
- **Unsupported / FN:** Arbitrary state mutation without access control (e.g., unprotected `withdraw()`, `mint()`, `pause()`, or `selfdestruct` that does NOT overwrite `owner`/`admin` — **critical scope limitation** compared to standard SWC-105/106!).

### 3.4 `UEC-001` (Unchecked Low-Level Call, SWC-104)
- **Entry & Predicate:** `process()` L568-589, L662, L683-734; `flush()` L528-548. Tracks `low(c)` (`low_level`, `delegatecall`, `staticcall` — note: `.send()` is `CallKind::send`, NOT in `low(c)`!) in `st.pending`. Marks `handled = true` if constrained in `require`/`assert` or if a failure branch emits/returns/writes. Fires in `flush()` at `normal_exit` if `!p.handled && !p.escaped` and not constrained true.
- **Supported:** Unchecked `.call`, `.delegatecall`, `.staticcall` whose boolean return is ignored or unused before normal exit.
- **Unsupported / FN:** `.send()` (excluded from `low(c)` at L71-74!), boolean result passed to helper or transformed via binary op (`escaped = true`, emits `unsupported("UEC-001")`).

### 3.5 `TMP-001` (Timestamp Dependence, SWC-116/120)
- **Entry & Predicate:** `tmp()` L459-527. Fires in two cases: (1) strict equality (`==` or `!=`) involving `block.timestamp` or `now` in a controlling branch over a state write or external/`selfdestruct` call; (2) modulo `%` with `block.timestamp`/`now` on the LHS (`x.children[0]`).
- **Supported:** Strict `block.timestamp == target` guards and `block.timestamp % N` pseudo-randomness.
- **Unsupported / FN:** Inequality comparisons (`<`, `<=`, `>`, `>=`) used for time-window manipulation, `block.timestamp` assigned to a local variable first (if not propagated), `keccak256(abi.encodePacked(block.timestamp))` without `%` or `==`.
