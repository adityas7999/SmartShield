> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Reproducibility Guide

## 1. Environment
- **OS:** Windows (AMD64)
- **Python:** 3.13.5 (`.venv`)
- **Node.js:** v22.13.0 (with `backend/solc/node_modules/solc` 0.8.20)
- **C++ Compiler:** g++ 13.2.0 (MSYS2), CMake 4.4.3, C++20
- **Slither:** `0.11.6` (`crytic-compile 0.4.2`, `solc-select 1.2.0`)
- **Historical `solc` binaries:** `0.4.25`, `0.5.17`, `0.7.6`, `0.8.20` (installed via `solc-select` and isolated in `.cache/solc-bins/<version>/solc.exe`)

## 2. Dataset Acquisition (Official Sources)
```powershell
New-Item -ItemType Directory -Force -Path .cache\datasets
git clone --depth 1 https://github.com/smartbugs/smartbugs-curated.git .cache\datasets\smartbugs-curated
git clone --depth 1 https://github.com/DependableSystemsLab/SolidiFI-benchmark.git .cache\datasets\SolidiFI-benchmark
git clone --depth 1 https://github.com/smartbugs/smartbugs-wild.git .cache\datasets\smartbugs-wild
```

## 3. Reproduction Commands
```powershell
# 1. Audit datasets & generate manifests (seed=42 for SmartBugs Wild)
.venv\Scripts\python.exe docs\external-benchmarks\scripts\audit_datasets.py
.venv\Scripts\python.exe docs\external-benchmarks\scripts\sample_wild.py

# 2. Run SmartShield (pinned 0.8.20 & version-aware) and Slither
.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_benchmark.py --dataset smartbugs-curated --config pinned_0820 --out-csv docs\external-benchmarks\04_raw_results\smartbugs_curated\pinned_0820.csv --raw-dir docs\external-benchmarks\04_raw_results\smartbugs_curated\pinned_0820
.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_benchmark.py --dataset smartbugs-curated --config version_aware --out-csv docs\external-benchmarks\04_raw_results\smartbugs_curated\version_aware.csv --raw-dir docs\external-benchmarks\04_raw_results\smartbugs_curated\version_aware
.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_benchmark.py --dataset smartbugs-curated --config slither --out-csv docs\external-benchmarks\04_raw_results\baselines\slither_curated.csv --raw-dir docs\external-benchmarks\04_raw_results\baselines\slither_curated

.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_benchmark.py --dataset solidifi --config version_aware --out-csv docs\external-benchmarks\04_raw_results\solidifi\version_aware.csv --raw-dir docs\external-benchmarks\04_raw_results\solidifi\version_aware
.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_benchmark.py --dataset solidifi --config pinned_0820 --out-csv docs\external-benchmarks\04_raw_results\solidifi\pinned_0820.csv --raw-dir docs\external-benchmarks\04_raw_results\solidifi\pinned_0820
.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_benchmark.py --dataset solidifi --config slither --out-csv docs\external-benchmarks\04_raw_results\baselines\slither_solidifi.csv --raw-dir docs\external-benchmarks\04_raw_results\baselines\slither_solidifi

.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_benchmark.py --dataset smartbugs-wild --config version_aware --out-csv docs\external-benchmarks\04_raw_results\smartbugs_wild\version_aware.csv --raw-dir docs\external-benchmarks\04_raw_results\smartbugs_wild\version_aware
.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_benchmark.py --dataset smartbugs-wild --config pinned_0820 --out-csv docs\external-benchmarks\04_raw_results\smartbugs_wild\pinned_0820.csv --raw-dir docs\external-benchmarks\04_raw_results\smartbugs_wild\pinned_0820

# 3. Performance, Remediation, and Statistical Aggregation
.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_performance_eval.py
.venv\Scripts\python.exe docs\external-benchmarks\scripts\run_remediation_eval.py
.venv\Scripts\python.exe docs\external-benchmarks\scripts\analyze_results.py
```
