> **Historical, superseded by [docs/external-benchmarks/v2_improved/06_analysis/RESULTS.md](../v2_improved/06_analysis/RESULTS.md).**

# Threats to Validity

1. **Internal Validity (Label & Taxonomy Alignment):**
   - SmartBugs Curated `access_control` includes `rubixi`/`wallet` constructor-name bugs and `tx.origin` (`phishable.sol`), whereas `ACC-001` targets authority-variable overwrites and Slither splits these across `suicidal`, `tx-origin`, and `unprotected-upgrade`. We report exact per-rule confusion matrices and mapping tables (`02_datasets/label_mapping.csv`) to keep comparisons transparent.
   - SolidiFI injects multiple bugs into 50 shared base contracts; `Re-entrancy`, `tx.origin`, etc. share contract families (`solidifi_base_1`..`50`). Negative controls (`Overflow-Underflow`, `TOD`) are used cleanly, and no ML training was performed on SolidiFI.
2. **External Validity (Solidity Version & Fail-Closed Scope):**
   - Production SmartShield pins `solc 0.8.20`, yielding 0% compilation on historical `0.4.x`/`0.5.x` benchmarks. Even with version-aware `solc`, `14/141` Curated and `25/262` Wild ASTs failed `ir.cpp` JSON parsing, and 71.7%–98.7% of analyzed contracts hit fail-closed `partial` gates.
   - Only Slither (`0.11.6`) was available in this environment for direct experimental execution; Mythril, Securify2, SmartCheck, Line-GNN, and GPTScan were not executed and must not be claimed as measured baselines.
3. **Construct Validity (Remediation Verification):**
   - Eliminating a SmartShield finding and passing Slither does not prove full semantic or functional equivalence; unit/exploit tests (e.g., Foundry/Hardhat) were not executed on patched contracts.
