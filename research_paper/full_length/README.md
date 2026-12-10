# SmartShield Full-Length Research Manuscript

Comprehensive IEEE journal-format manuscript (`\documentclass[journal]{IEEEtran}`) with full technical depth, confidence intervals, failure categorization, and claim-audit appendices.

## Compilation
From `research_paper/full_length/`:
```powershell
..\..\.cache\tools\tectonic\tectonic.exe main.tex
```
(Or with standard TeX Live / MiKTeX: `pdflatex main && bibtex main && pdflatex main && pdflatex main`.)

## Structure
- `main.tex` — Root IEEEtran journal document
- `references.bib` — Verified BibTeX database
- `sections/` — Seven main sections (`01_introduction.tex` through `07_discussion_threats_conclusion.tex`)
- `tables/` — Ten full experimental and audit tables
- `figures/` — Independent copies of verified vector PDF and 300-DPI PNG plots
- `appendices/` — Claim verification reconciliation (`app_claim_verification.tex`) and reproducibility inventory (`app_reproducibility.tex`)
- `supplementary/` — Reproduction steps (`REPRODUCE_MANUSCRIPT.md`)
