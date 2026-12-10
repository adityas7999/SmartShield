# Targeted Scientific Quality Revision Report — `research_paper/ieee_revised/main.tex`

**Baseline:** 9-page revised IEEE manuscript (`research_paper/ieee_revised/main.tex` -> `main.pdf`)  
**Verification:** Compiled cleanly via Tectonic (`9` pages, `0` `Overfull \hbox` warnings, `20/20` verified bibliography entries cited, `0` undefined references).

---

## 1. Corrections Implemented

1. **Table I Slither Comparability (`tab:coverage`):** Marked Slither's `Full Compl.` and `Func. Compl.` cells as `N/A*` with an explicit footnote explaining that Slither runs heuristic detectors across compiled contracts without per-function fail-closed semantic gates, so its execution completion (`138/143`, `294/350`) is not comparable to SmartShield's semantic completion (`71/143`, `40/350`).
2. **Primary vs. Deduplicated Curated Function Completion (Section V-B):** Designated `500/748 (66.8%)` across the `141` compiled manifest entries as the **primary** benchmark cohort (retaining every Curated manifest row) and explicitly justified `493/740 (66.6%)` across `140` unique compiled contracts as a **secondary deduplicated check** accounting for `0x627fa62ccbb1c1b04ffaecd72a53e37fc0e17839.sol` appearing under two Curated categories.
3. **Literature-Grounded Novelty Positioning (Abstract, Section I, Section IX):** Removed blanket claims that other static tools silently treat unsupported code as safe; reframed SmartShield's distinction around explicit per-function coverage boundaries (`functionResults` separating `completed` vs. `unsupported` with reason strings) operationalizing soundiness~\cite{livshits2015soundiness} alongside bounded IR/CFG analysis.
4. **Source-Matched Formal Definitions (Section IV-B):** Verified against `core/src/analyzer.cpp` and refined:
   - `Path(c, w) != \emptyset`: bounded iterative worklist path (`depth <= 3`, `visits <= 4096`) from callback-capable call `c` to later statement `w` (`stmt(w) != stmt(c)`) without an intervening check-clearing write.
   - `Alias(s_r, s_w) in {-1, 0, 1}`: exact three-valued tuple comparison over `(base, member, keys)`.
   - `Mutex(f)` (`detect_mutex_guards`): expanded modifier sequence (`seq.size() >= 4`) with `require`/`assert` guard, pre-body lock write, `seq.back()` unlock write, and cross-function non-interference.
   - `ACC-001` immediate-caller authorization (`effective_auth` + `auth_predicate` + `unresolved_authorization`).
   - `UEC-001` symbolic Boolean return tracking (`st.pending`, direct aliases, `require`/`assert`, dominating error-branch handling, and `escaped` `unsupported` states).
5. **Narrowed `ACC-001` Scope (Abstract, Section IV-B):** Scoped consistently as **authority-slot access control** (writes to identified `address` authority variables), explicitly excluding arbitrary non-authority state writes or asset transfers.
6. **Proportional Remediation Claims (Abstract, Section VII, Table V):** Separated (1) patch generation, (2) recompilation, (3) SmartShield / pre-flagged Slither detector clearance (`8/18` internal, `23/89` Curated), and (4) semantic vulnerability elimination (not established by static detector absence).
7. **Table IV Gate-Trigger Accounting (Section VI-A, Table IV):** Clarified that percentages are computed over unique analyzed JSONs (`140` Curated, `294` SolidiFI, `261` Wild) and that multiple gate reasons frequently co-occur within a single contract, so columns do not sum to 100%.
8. **Implementation & Numerical Consistency Audit:** Verified compiler versions (`0.4.25`, `0.5.17`, `0.6.12`, `0.7.6`, `0.8.20`), bounds (`depth <= 3`, `visits <= 4096`), all `20/20` cited references (`[1]`–`[20]`), and exact numerical consistency across Abstract, Tables I–V, and Sections V–VII.

---

## 2. Remaining Scientific Concerns (Transparently Documented in Paper)
- **SolidiFI Template Clustering:** `294` analyzed SolidiFI contracts derive from `42` shared base templates, so nominal Wilson CIs understate clustered variance.
- **SolidiFI `Unchecked-Send` Operationalisation:** `1,266/1,266` injected stubs use `.transfer()` rather than `.send()` (`$^\dagger$` in Table II), making that category unsuitable for testing `.send()` detection.
- **Single Local Baseline:** Only Slither `0.11.6` was executed locally under matched compilers; other tools in Table VI rely on published literature comparisons.
- **Static Remediation Audit:** Post-patch Slither checks measure pattern/rule clearance (where informational `low-level-calls` persists on checked calls) rather than behavioral equivalence via functional tests.
