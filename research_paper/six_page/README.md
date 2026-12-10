# SmartShield Six-Page Manuscript

Concise IEEE conference-format manuscript (`IEEEtran`, target: exactly 6 pages including references, figures, and tables).

## Compilation
From `research_paper/six_page/`:
```powershell
..\..\.cache\tools\tectonic\tectonic.exe main.tex
```
(Or with standard TeX Live / MiKTeX: `pdflatex main && bibtex main && pdflatex main && pdflatex main`.)

## Structure
- `main.tex` — Root IEEEtran conference document (exact 6 pages compiled, including 20 verified references)
- `references.bib` — Verified BibTeX database (20 primary scholarly references; see `../REFERENCE_VERIFICATION_REPORT.md`)
- `sections/` — Modular paper sections (`01_introduction.tex` through `05_discussion.tex`)
- `tables/` — Verified LaTeX tables (`tab_coverage.tex`, `tab_detection.tex`, `tab_latency_remediation.tex`)
- `figures/` — Vector PDF and 300-DPI PNG plots generated from `docs/external-benchmarks/`
