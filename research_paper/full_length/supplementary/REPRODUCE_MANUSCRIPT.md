# Supplementary Reproduction Instructions

1. Ensure the SmartShield C++20 analyzer is built at `build/core/smartshield-analyzer.exe` and Python `.venv` has `slither-analyzer==0.11.6`, `solc-select==1.2.0`, `scikit-learn`, `numpy`, and `matplotlib`.
2. Verify all baseline unit/acceptance tests pass before running benchmarks:
   - `.\build\core\smartshield-core-tests.exe`
   - `.\build\core\smartshield-cfg-tests.exe`
   - `node core\tests\acceptance.mjs .\build\core\smartshield-analyzer.exe`
   - `.venv\Scripts\python.exe -m pytest backend\tests tests ml\tests`
3. Follow `docs/external-benchmarks/08_reproduction/REPRODUCE.md` to regenerate all CSV/JSON tables from `.cache/datasets/`.
4. Re-generate vector figures using `.venv\Scripts\python.exe research_paper\build_verified_figures.py`.
