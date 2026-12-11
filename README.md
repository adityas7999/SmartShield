# SmartShield

> **A fail-closed C++20 Solidity static analyzer and heuristic remediation workspace.**
> SmartShield parses Solidity via multi-version `solc` dispatch, builds a declaration-linked IR and intraprocedural CFG, evaluates five bounded security rules, and provides regex/line-based patch templates with compilation and detector-clearance re-checks.

---

## Architecture & Design Scope

SmartShield is designed around explicit, fail-closed boundaries rather than silent heuristics:

1. **Multi-Version `solc` AST Dispatch (`backend/app/compiler.py`):** Automatically selects native `solc` (`0.4.25`, `0.5.17`, `0.6.12`, `0.7.6`, `0.8.20`) based on `pragma solidity`, with a pinned `solc 0.8.20` Node fallback (`backend/solc/compile.cjs`).
2. **C++20 Intraprocedural IR/CFG Engine (`core/src/`):** Lowers the compiler AST into a declaration-linked IR (`ir.cpp`), builds per-function CFGs with short-circuit `&&`/`||` edges and BFS-based dominance (`cfg.cpp`), merges `linearizedBaseContracts` inheritance, expands simple guard-only modifiers, and traverses bounded internal call summaries (`depth <= 3`) using a heap worklist (`analyzer.cpp`).
3. **Fail-Closed Reporting (`completed` / `partial` / `unsupported`):** Every function and rule explicitly reports `completed`, `partial`, or `unsupported` with machine-readable reasons rather than silently dropping constructs outside the bounded model.
4. **Shadow-Only ML Layer (`backend/app/ml_adapter.py`, disabled by default):** Logistic Regression models over 8 semantic features per rule (`semantic-cfg-v1`) can run in advisory shadow mode (`SMARTSHIELD_ENABLE_ML=true`). They never alter deterministic findings and failed to generalize on external contracts (see benchmarks below).
5. **Heuristic Remediation & Detector Clearance (`backend/app/remediation.py`):** Generates regex/line-based patch templates, recompiles the patched source, and re-runs the analyzer to check **detector clearance**. Patches are **not** behavior-verified or proven semantically equivalent.
6. **100% Offline & Local Workspace:** FastAPI backend + React/Monaco frontend running locally with line-by-line evidence navigation, diff preview, and JSON report export (`docs/report.schema.json`).

---

## Supported Vulnerability Rules

SmartShield evaluates **five bounded rules**:

| Rule ID | SWC Mapping | Vulnerability Class | Bounded Check | Heuristic Remediation Strategy |
|:---:|:---:|---|---|---|
| **TXO-001** | SWC-115 | `tx.origin` Authorization Misuse | Reachable `==`/`!=` between `tx.origin` and an authority state variable guarding a state write or external call. | Replaces `tx.origin` with `msg.sender` on the flagged guard line/function. |
| **REN-001** | SWC-107 | Reentrancy (Checks-Effects-Interactions) | State read, callback-capable external interaction, and later write to the same storage location without an intervening write or mutex guard. | Reorders source lines to move the state write before the external call (CEI pattern). |
| **ACC-001** | SWC-105 / SWC-106 | Unrestricted Authority Replacement | Unprotected write to an authority state variable (`owner`, `admin`, `administrator`, or authority operand of an identity guard). | Inserts a `require(msg.sender == <authority>, ...)` guard. |
| **UEC-001** | SWC-104 | Unchecked Low-Level Calls | Low-level `.call`, `.delegatecall`, `.staticcall`, or `.send` whose return boolean is discarded or can reach normal exit unhandled. | Captures the boolean return flag and inserts `require(success, "call failed")`. |
| **TMP-001** | SWC-116 / SWC-120 | Timestamp Dependence | `block.timestamp` / `now` used in `==`/`!=` guards controlling state changes/calls or `%` modulo arithmetic. | Replaces `==` with `>=` or adds advisory/guard adjustments. |

---

## System Pipeline

```text
                       Solidity Source Code (.sol)
                                   │
                                   ▼
            Multi-Version solc Dispatch (0.4.25–0.8.20)
                        Semantic JSON AST
                                   │
                                   ▼
                 C++20 Core Analyzer (core/src/)
     ┌───────────────────────────────────────────────────────┐
     │  • Declaration-linked IR & linearizedBaseContracts    │
     │  • Intraprocedural CFG + short-circuit edges + BFS dom│
     │  • Bounded internal call summaries (depth <= 3)       │
     │  • 5 Deterministic Rules + Fail-Closed Function Gates │
     └─────────────────────────────┬─────────────────────────┘
                                   │
            ┌──────────────────────┴──────────────────────┐
            ▼                                             ▼
   Shadow ML (Disabled by Default)           Heuristic Remediation Engine
   • LogReg, 8 features/rule                 • Regex/line-based templates
   • Advisory only; failed external          • Recompile + detector clearance
     generalization                            (not behavior-verified)
            │                                             │
            └──────────────────────┬──────────────────────┘
                                   ▼
               FastAPI Report (1.0.0) & React Workspace
```

---

## Measured Performance & Benchmarks (v2)

All figures below come directly from [`docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md`](docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md) and `docs/external-benchmarks/v2_improved/05_processed_results/`.

### 1. Compiler Compatibility & Fail-Closed Coverage

| Dataset | Tool | Total Entries | Compile OK | Crash-Free Runs | Full Contract Completed | Partial (Func-Level Unsupported) | Function-Level Completed |
|---|---|---:|---:|---:|---:|---:|---:|
| SmartBugs Curated | **SmartShield v2** | 143 | 141 (98.6%) | 141 (98.6%) | 71 (49.7%) | 70 (49.0%) | 500 / 748 (66.84%) |
| SmartBugs Curated | Slither 0.11.6 | 143 | 138 (96.5%) | 138 (96.5%) | 138 (96.5%) | 0 | — |
| SolidiFI-benchmark | **SmartShield v2** | 350 | 294 (84.0%) | 294 (84.0%) | 40 (11.4%) | 254 (72.6%) | 10,721 / 12,109 (88.54%) |
| SolidiFI-benchmark | Slither 0.11.6 | 350 | 294 (84.0%) | 294 (84.0%) | 294 (84.0%) | 0 | — |
| SmartBugs Wild (sample, seed 42) | **SmartShield v2** | 300 | 261 (87.0%) | 261 (87.0%) | 63 (21.0%) | 198 (66.0%) | 2,610 / 3,739 (69.80%) |

- **Zero process crashes** across all `696` compiled external runs (`141 + 294 + 261`), though full-contract completion remains `11.4%–49.7%` due to fail-closed unsupported gates (unresolved callees, loops, assembly, composite predicates).
- On SmartBugs Wild (`261` analyzed), SmartShield v2 emitted `36` findings across `29` contracts (`REN-001`: 29, `UEC-001`: 5, `ACC-001`: 2).

### 2. Per-Rule Detection vs. Slither 0.11.6

> **Note on Slither mapping:** Slither detector mappings are approximate and affect precision/recall (notably `UEC-001` maps to Slither's informational `low-level-calls`, and `ACC-001` has no 1:1 Slither equivalent).

**SmartBugs Curated (`all_analyzed`, `n=137` mutually analyzed entries):**

| Rule | SmartShield v2 (P / R / F1) | Slither 0.11.6 (P / R / F1) | SmartShield `completed_only` (`n=69`) F1 |
|---|---:|---:|---:|
| **REN-001** | 0.6667 / 0.5714 / **0.6154** | 0.4912 / 1.0000 / **0.6588** | 0.5000 (Slither: 0.5455) |
| **UEC-001** | 0.6271 / 0.7255 / **0.6727** | 0.5930 / 1.0000 / **0.7445** | 0.9412 (Slither: 0.8727) |
| **TMP-001** | 1.0000 / 0.4000 / **0.5714** | 0.1613 / 1.0000 / **0.2778** | 0.6667 (Slither: 0.5714) |
| **ACC-001** | 0.5455 / 0.3529 / **0.4286** | 0.1613 / 0.2941 / **0.2083** | 0.5556 (Slither: 0.1765) |

**SolidiFI-Benchmark (`n=126` per category: 42 positive + 84 negative controls):**

| Category / Rule | SmartShield v2 F1 | Slither 0.11.6 F1 |
|---|---:|---:|
| `Re-entrancy` (`REN-001`) | **0.6614** | 0.6412 |
| `Timestamp-Dependency` (`TMP-001`) | **0.9756** | 0.6364 |
| `tx.origin` (`TXO-001`) | **1.0000** | 1.0000 |
| `Unhandled-Exceptions` (`UEC-001`) | **1.0000** | 1.0000 |
| `Unchecked-Send` (`UEC-001`)* | **0.0000** | 0.0000 |

*\*Invalid category operationalisation:* All `1,266` injected `bug_unchk_send*` stubs in SolidiFI `Unchecked-Send` use `.transfer()` (`0` use `.send()`), which reverts on failure. Raw `0/42` counts are retained for transparency.

**Internal Corpus & Shadow ML Generalization:**
- **Internal 28-Contract Corpus (`0.8.20`):** Deterministic C++20 engine attains **Macro F1 = 0.9333** (`REN-001`, `TXO-001`, `ACC-001`, `UEC-001` at `1.0000`; `TMP-001` at `0.6667`).
- **Shadow ML External Generalization (SmartBugs Curated, `n=141`, 0 extractor crashes):** `REN-001` F1=`0.0000`, `UEC-001` F1=`0.3636` (P=`0.8571`, R=`0.2308`), `TMP-001` F1=`0.5000`, `ACC-001` F1=`0.3750`. Shadow ML failed to generalize externally and remains disabled by default.

### 3. Native Multi-Version Latency (`performance_summary.json`)

Measured over 5 repeated trials per contract with native `solc`:
- **`internal_28_native_solc` (`n=140` runs):** compile mean `35.78 ms`, C++20 core mean **`22.59 ms`** (P95 `25.89 ms`, P99 `26.47 ms`), end-to-end mean **`58.38 ms`** (P95 `64.69 ms`, P99 `66.19 ms`).
- **`external_curated_native_solc` (`n=120` runs, 24 contracts):** compile mean `38.91 ms`, C++20 core mean **`24.87 ms`** (P95 `47.17 ms`, P99 `62.10 ms`), end-to-end mean **`63.78 ms`** (median `55.46 ms`, P95 `125.02 ms`, P99 `153.72 ms`).

### 4. Remediation & Detector-Clearance Funnel (`remediation_results.csv`)

Detector clearance means only that the target detector or mapped Slither rule no longer fires post-patch; it does **not** prove semantic equivalence or full vulnerability elimination.

| Cohort | Attempted | Recompiled | SmartShield Cleared | Slither Pre-Flagged | Slither Post-Patch Cleared |
|---|---:|---:|---:|---:|---:|
| **Internal Corpus** | 21 | 20 (95.2%) | 17 (81.0%) | 18 | 8 / 18 (44.4%) |
| **SmartBugs Curated** | 103 | 81 (78.6%) | 70 (68.0%) | 89 | 23 / 89 (25.8%) |

---

## Getting Started

### Prerequisites
- **Node.js** (v20 or v22+)
- **Python** (v3.12 or v3.13+) with `venv`
- **CMake** (v3.20+) and a **C++20 compiler** (GCC 13+, Clang 13+, or MSVC 2022)

### One-Command Setup & Launch

**Windows (PowerShell):**
```powershell
./scripts/start-local.ps1
```

**Linux / macOS (Bash):**
```bash
chmod +x ./scripts/*.sh
./scripts/start-local.sh
```

### Manual Setup

```bash
# 1. Build C++20 Core Analyzer
cmake -S core -B build/core -DCMAKE_BUILD_TYPE=Release
cmake --build build/core --parallel

# 2. Set up Python Backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt

# 3. Install Frontend & Start Dev Server
cd frontend
npm install
npm run dev

# 4. Start FastAPI Backend (from repo root)
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

For full v2 external benchmark reproduction, see [`REPRODUCE.md`](REPRODUCE.md) and [`docs/external-benchmarks/v2_improved/REPRODUCE_V2.md`](docs/external-benchmarks/v2_improved/REPRODUCE_V2.md).

---

## Running the Test Suite

```bash
# 1. C++ Core Analyzer Tests
ctest --test-dir build/core --output-on-failure

# 2. Python Backend & ML Tests
.venv/Scripts/python.exe -m pytest backend/tests ml/tests -q

# 3. Corpus Manifest & Solc Validation
node --test scripts/corpus-manifest.test.mjs
node scripts/validate-corpus.mjs --output build/corpus-validation.json

# 4. Frontend Unit Tests (Vitest)
npm test --prefix frontend -- --run

# 5. Live Frontend-to-API-to-Analyzer E2E
node scripts/run-live-e2e.mjs

# 6. Playwright Browser Tests
npm run test:browser --prefix frontend

# 7. Internal Benchmark Script
.venv/Scripts/python.exe scripts/benchmark_evaluation.py
```

---

## Project Structure

```text
SmartShield/
├── core/                         # C++20 Static Analysis Engine
│   ├── include/smartshield/      # analyzer.hpp, cfg.hpp, ir.hpp, ir_builder.hpp
│   ├── src/                      # analyzer.cpp, cfg.cpp, ir.cpp, main.cpp
│   └── CMakeLists.txt
├── backend/                      # FastAPI Service & Multi-Version Compiler
│   ├── app/                      # main.py, compiler.py, remediation.py, ml_adapter.py, report.py
│   ├── solc/                     # Pinned solc 0.8.20 Node wrapper fallback
│   └── tests/                    # Backend, API, remediation, and benchmark tests
├── frontend/                     # React 19 + Monaco Web Workspace
│   ├── src/                      # Workspace UI, evidence viewer, diff viewer
│   └── e2e/                      # Playwright browser tests
├── ml/                           # Shadow ML Subsystem (disabled by default)
│   ├── models/                   # 5 Logistic Regression .joblib bundles
│   ├── features/                 # 8 features/rule semantic-cfg-v1 extractor
│   ├── corpus/                   # 28-contract internal corpus + annotations
│   └── tests/                    # ML feature & schema tests
├── scripts/                      # Launchers, corpus validators, benchmark & doc checks
├── tests/                        # Core acceptance, corpus v1, fixtures, and unit tests
└── docs/                         # Index, specs, architecture, and external benchmarks
    ├── README.md                 # Documentation index (current vs historical)
    ├── DOC_AUDIT.md              # Documentation audit against v2_improved & code
    ├── external-benchmarks/
    │   ├── v2_improved/          # Authoritative v2 evaluation & RESULTS.md
    │   └── 01..08/               # Historical v1 baseline package
    └── specifications/           # FOUR_RULE_MVP.md and historical DETECTOR_SPEC.md
```

---

## Academic Context

**SmartShield** was developed as an **Engineering Design and Innovation (EDI)** project in the **Department of Computer Engineering** at **Vishwakarma Institute of Technology (VIT Pune)** for the academic year 2026–27.

### Group Members (TY CS - A, Group 1)
- **Aayush Pathrabe**
- **Aditya Arun Parit**
- **Aditya Bajirao Shermale**
- **Aditya Mukund Pathak**

---

## License

License pending confirmation by the SmartShield authors (see [`docs/DOC_AUDIT.md`](docs/DOC_AUDIT.md)).
