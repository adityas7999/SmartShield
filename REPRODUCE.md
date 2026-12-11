# Reproducing SmartShield Results

For the complete v2 external benchmark reproduction workflow, see [`docs/external-benchmarks/v2_improved/REPRODUCE_V2.md`](docs/external-benchmarks/v2_improved/REPRODUCE_V2.md).

## Pinned Tool Versions
- **C++20 Compiler:** `g++ 13.2.0` (MSYS2 / Ninja + CMake)
- **Python:** `3.13.5` (`.venv`)
- **Solidity Compilers (`solc`):** `0.4.25`, `0.5.17`, `0.6.12`, `0.7.6`, `0.8.20` (native dispatch via `backend/app/compiler.py`, with `solc 0.8.20` Node fallback in `backend/solc/compile.cjs`)
- **Baseline Static Analyzer:** Slither `0.11.6` (`crytic-compile 0.4.2`, `solc-select 1.2.0`)

## External Dataset Commits & Sampling
- **SmartBugs Curated (`N=143`):** commit `230e649` (`230e6491`)
- **SolidiFI-benchmark (`N=350`):** commit `72ab2fc` (`72ab2fc5`)
- **SmartBugs Wild (`N=300` sample):** commit `91ec175` (`91ec1757`), random seed `42` (manifest at [`docs/external-benchmarks/02_datasets/smartbugs_wild_sample_manifest.csv`](docs/external-benchmarks/02_datasets/smartbugs_wild_sample_manifest.csv))

## Quick Reproduction Commands

```powershell
# 1. Build and test C++20 core analyzer
cmake -S core -B build/core -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/core --parallel
ctest --test-dir build/core --output-on-failure

# 2. Run backend and ML tests
.venv\Scripts\python.exe -m pytest backend/tests ml/tests -q

# 3. Run full v2 external evaluation (requires cached datasets and native solc binaries)
.venv\Scripts\python.exe docs\external-benchmarks\v2_improved\scripts\refresh_v2_final.py
```
