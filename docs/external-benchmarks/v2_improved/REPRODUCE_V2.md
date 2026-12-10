# Reproducibility Guide — Improved SmartShield (v2)

All improved-system benchmark results in `docs/external-benchmarks/v2_improved/` are fully reproducible without altering or overwriting the historical v1 baseline evidence in `docs/external-benchmarks/01..08/`.

## 1. Environment & Tool Versions
- **OS:** Windows AMD64
- **C++20 Build:** MSYS2 `g++ 13.2.0`, CMake, Ninja (`build/core/smartshield-analyzer.exe`)
- **Python:** 3.13.5 (`.venv\Scripts\python.exe`)
- **Solidity Compiler Cache (`.cache/solc-bins/`):** Native `solc.exe` binaries for `0.4.25`, `0.5.17`, `0.6.12`, `0.7.6`, `0.8.20` dispatched automatically via `backend/app/compiler.py` (`solc 0.8.20` Node fallback `backend/solc/compile.cjs` preserved for API parity)
- **Baseline Tool:** Slither `0.11.6` (`crytic-compile 0.4.2`, `solc-select 1.2.0`) executed using the exact same selected native `solc.exe` per contract (60s timeout)

## 2. Preserved External Datasets
- **SmartBugs Curated (`N=143`, commit `230e6491`):** `.cache/datasets/smartbugs-curated`
- **SolidiFI-benchmark (`N=350`, commit `72ab2fc5`):** `.cache/datasets/SolidiFI-benchmark`
- **SmartBugs Wild Sample (`N=300` of 47,398, commit `91ec1757`, seed `42`):** `.cache/datasets/smartbugs-wild`, manifest in `docs/external-benchmarks/02_datasets/smartbugs_wild_sample_manifest.csv`

## 3. Build & Run Regression Suites
```powershell
cmake -S core -B build/core -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/core --parallel
ctest --test-dir build/core --output-on-failure

.venv\Scripts\python.exe -m pytest backend/tests
npm --prefix frontend test
```

## 4. Reproducing the Complete v2 Benchmark Evaluation
```powershell
# Full parallel benchmark, latency (5 trials/contract), remediation + Slither audit,
# ML generalization check, processed CSV/JSON metrics, and charts:
.venv\Scripts\python.exe docs\external-benchmarks\v2_improved\scripts\refresh_v2_final.py
```

Key output artifacts written under `docs/external-benchmarks/v2_improved/`:
- `benchmark_summary_v2.json` & `benchmark_summary_v2.csv`
- `04_raw_results/{smartbugs_curated,solidifi,smartbugs_wild,baselines,remediation}`
- `05_processed_results/{compiler_compatibility,function_coverage_summary,per_rule_results,confusion_matrices,performance_results,remediation_results,ablation_ml_generalization,unsupported_reasons_summary}.csv` and `performance_summary.json`
- `07_visualisations/fig_{coverage,detection_comparison,latency,remediation}.{pdf,png}`
