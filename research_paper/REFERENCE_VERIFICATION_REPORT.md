# Editorial Reference Verification Report — Six-Page SmartShield Manuscript

**Target Manuscript:** [research_paper/six_page/main.tex](file:///e:/html/SmartShield/research_paper/six_page/main.tex) → [research_paper/six_page/main.pdf](file:///e:/html/SmartShield/research_paper/six_page/main.pdf)  
**BibTeX Database:** [research_paper/six_page/references.bib](file:///e:/html/SmartShield/research_paper/six_page/references.bib)  
**Compiled Bibliography:** [research_paper/six_page/main.bbl](file:///e:/html/SmartShield/research_paper/six_page/main.bbl) (`IEEEtran.bst`, 20 entries resolved `[1]`–`[20]`)  
**Compilation Status:** 6 pages exact, 0 LaTeX errors, 0 `Overfull \hbox` warnings (Tectonic 0.17.0 + BibTeX)

---

## 1. Domain Coverage Audit (All 8 Required Areas)

| Domain Area | References Included | Count |
|---|---|---|
| 1. Smart-contract security & vulnerability taxonomies | `[1]` Atzei et al. (2017), `[2]` Chen et al. (2020) | 2 |
| 2. Static analysis of Solidity & Ethereum smart contracts | `[3]` Feist et al. (2019), `[17]` Tikhomirov et al. (2018), `[18]` Tsankov et al. (2018) | 3 |
| 3. Symbolic execution & formal verification | `[4]` Luu et al. (2016), `[5]` Mueller (2018), `[16]` Permenev et al. (2020) | 3 |
| 4. Control-flow analysis, IR & program analysis | `[8]` Livshits et al. (2015), `[9]` Cytron et al. (1991) | 2 |
| 5. Vulnerability detection benchmarks & execution harnesses | `[6]` Durieux et al. (2020), `[7]` Ghaleb & Pattabiraman (2020), `[13]` di Angelo et al. (2023) | 3 |
| 6. Empirical evaluations & statistical methodology | `[6]` Durieux et al. (2020), `[7]` Ghaleb & Pattabiraman (2020), `[14]` Ren et al. (2021), `[15]` Wilson (1927) | 4 *(2 unique `[14]`,`[15]` + 2 shared `[6]`,`[7]`)* |
| 7. Machine-learning & LLM-hybrid vulnerability detection | `[10]` Wang et al. (2021), `[19]` Sun et al. (2024), `[20]` Zhuang et al. (2020) | 3 |
| 8. Automated vulnerability remediation & program repair | `[11]` Nguyen et al. (2021), `[12]` Rodler et al. (2021) | 2 |

Total distinct verified references cited in `six_page/main.pdf`: **20**.

---

## 2. Complete Reference Verification Table (`[1]`–`[20]`)

All reference numbers below match the exact compiled order emitted by `IEEEtran.bst` in `research_paper/six_page/main.bbl`. Bibliographic metadata (authors, title, venue, volume/pages, year, DOI or official URL) were verified against primary publisher records (ACM DL, IEEE Xplore, Springer LNCS, USENIX Security, IJCAI, JASA, and HITBSecConf). Section locations were extracted directly from `research_paper/six_page/sections/*.tex`.

| Ref # | Publication Title | Authors | Year | Venue | DOI / Official URL | Section(s) Cited in Manuscript |
|---|---|---|---|---|---|---|
| `[1]` | A Survey of Attacks on Ethereum Smart Contracts (SoK) | N. Atzei, M. Bartoletti, T. Cimoli | 2017 | Proc. 6th Int. Conf. Principles of Security and Trust (POST), Springer, pp. 164–186 | https://doi.org/10.1007/978-3-662-54455-6_8 | Sec. I (Introduction) |
| `[2]` | A Survey on Ethereum Systems Security: Vulnerabilities, Attacks, and Defenses | H. Chen, M. Pendleton, L. Njilla, S. Xu | 2020 | ACM Computing Surveys, vol. 53, no. 3, pp. 1–43 | https://doi.org/10.1145/3391195 | Sec. I (Introduction) |
| `[3]` | Slither: A Static Analysis Framework for Smart Contracts | J. Feist, G. Grieco, A. Groce | 2019 | Proc. 2019 IEEE/ACM 2nd Int. Workshop Emerging Trends Software Eng. Blockchain (WETSEB), pp. 8–15 | https://doi.org/10.1109/WETSEB.2019.00008 | Sec. I (Introduction); Sec. III-B (Compiler Configurations, Baseline, and Metrics); Sec. V-B (Related Work Comparison) |
| `[4]` | Making Smart Contracts Smarter | L. Luu, D.-H. Chu, H. Olickel, P. Saxena, A. Hobor | 2016 | Proc. 2016 ACM SIGSAC Conf. Computer and Communications Security (CCS), pp. 254–269 | https://doi.org/10.1145/2976749.2978309 | Sec. I (Introduction); Sec. V-A (Failure Mechanisms and Threats to Validity); Sec. V-B (Related Work Comparison) |
| `[5]` | Smashing Ethereum Smart Contracts for Fun and Actual Profit | B. Mueller | 2018 | HITB Security Conference (HITBSecConf), Amsterdam | No DOI assigned (HITBSecConf Amsterdam 2018 presentation; official conference record at hitb.org) | Sec. I (Introduction); Sec. V-A (Failure Mechanisms and Threats to Validity); Sec. V-B (Related Work Comparison) |
| `[6]` | Empirical Review of Automated Analysis Tools on 47,587 Ethereum Smart Contracts | T. Durieux, J. F. Ferreira, R. Abreu, P. Cruz | 2020 | Proc. ACM/IEEE 42nd Int. Conf. Software Engineering (ICSE), pp. 530–541 | https://doi.org/10.1145/3377811.3380364 | Sec. I (Introduction); Sec. V-B (Related Work Comparison) |
| `[7]` | How Effective Are Smart Contract Analysis Tools? Evaluating Smart Contract Static Analysis Tools Using Bug Injection | A. Ghaleb, K. Pattabiraman | 2020 | Proc. 29th ACM SIGSOFT Int. Symp. Software Testing and Analysis (ISSTA), pp. 415–427 | https://doi.org/10.1145/3395363.3397385 | Sec. I (Introduction); Sec. III-A (Datasets and Ground Truth); Sec. V-B (Related Work Comparison) |
| `[8]` | In Defense of Soundiness: A Manifesto | B. Livshits, M. Sridharan, Y. Smaragdakis, O. Lhoták, J. N. Amaral, B.-Y. E. Chang, S. Z. Guyer, U. P. Khedker, A. Møller, D. Vardoulakis | 2015 | Communications of the ACM, vol. 58, no. 2, pp. 44–46 | https://doi.org/10.1145/2644805 | Sec. I (Introduction); Sec. II-A (AST Ingestion, Typed IR, and Fail-Closed Gates); Sec. V-B (Related Work Comparison) |
| `[9]` | Efficiently Computing Static Single Assignment Form and the Control Dependence Graph | R. Cytron, J. Ferrante, B. K. Rosen, M. N. Wegman, F. K. Zadeck | 1991 | ACM Trans. Programming Languages and Systems (TOPLAS), vol. 13, no. 4, pp. 451–490 | https://doi.org/10.1145/115372.115320 | Sec. II-A (AST Ingestion, Typed IR, and Fail-Closed Gates) |
| `[10]` | ContractWard: Automated Vulnerability Detection Models for Ethereum Smart Contracts | W. Wang, J. Song, G. Xu, Y. Li, H. Wang, C. Su | 2021 | IEEE Trans. Network Science and Engineering, vol. 8, no. 2, pp. 1133–1144 | https://doi.org/10.1109/TNSE.2020.2968505 | Sec. II-C (Shadow ML and Line-Based Remediation); Sec. V-B (Related Work Comparison) |
| `[11]` | sGuard: Towards Fixing Vulnerable Smart Contracts Automatically | T. D. Nguyen, L. H. Pham, J. Sun | 2021 | Proc. 2021 IEEE Symp. Security and Privacy (SP), pp. 1215–1229 | https://doi.org/10.1109/SP40001.2021.00057 | Sec. II-C (Shadow ML and Line-Based Remediation); Sec. V-B (Related Work Comparison) |
| `[12]` | EVMPatch: Timely and Automated Patching of Ethereum Smart Contracts | M. Rodler, W. Li, G. O. Karame, L. Davi | 2021 | Proc. 30th USENIX Security Symposium (USENIX Security), pp. 1289–1306 | https://www.usenix.org/conference/usenixsecurity21/presentation/rodler | Sec. II-C (Shadow ML and Line-Based Remediation); Sec. V-B (Related Work Comparison) |
| `[13]` | SmartBugs 2.0: An Execution Framework for Weakness Detection in Ethereum Smart Contracts | M. di Angelo, T. Durieux, J. F. Ferreira, G. Salzer | 2023 | Proc. 38th IEEE/ACM Int. Conf. Automated Software Engineering (ASE), pp. 2102–2105 | https://doi.org/10.1109/ASE56229.2023.00060 | Sec. III-B (Compiler Configurations, Baseline, and Metrics); Sec. V-B (Related Work Comparison) |
| `[14]` | Empirical Evaluation of Smart Contract Testing: What Is the Best Choice? | M. Ren, Z. Yin, F. Ma, Z. Xu, Y. Jiang, C. Sun, H. Li, Y. Cai | 2021 | Proc. 30th ACM SIGSOFT Int. Symp. Software Testing and Analysis (ISSTA), pp. 566–579 | https://doi.org/10.1145/3460319.3464837 | Sec. III-B (Compiler Configurations, Baseline, and Metrics); Sec. V-B (Related Work Comparison) |
| `[15]` | Probable Inference, the Law of Succession, and Statistical Inference | E. B. Wilson | 1927 | Journal of the American Statistical Association, vol. 22, no. 158, pp. 209–212 | https://doi.org/10.1080/01621459.1927.10502953 | Sec. III-B (Compiler Configurations, Baseline, and Metrics) |
| `[16]` | VerX: Safety Verification of Smart Contracts | A. Permenev, D. Dimitrov, P. Tsankov, D. Drachsler-Cohen, M. Vechev | 2020 | Proc. 2020 IEEE Symp. Security and Privacy (SP), pp. 1661–1677 | https://doi.org/10.1109/SP40000.2020.00024 | Sec. V-A (Failure Mechanisms and Threats to Validity); Sec. V-B (Related Work Comparison) |
| `[17]` | SmartCheck: Static Analysis of Ethereum Smart Contracts | S. Tikhomirov, E. Voskresenskaya, I. Ivanitskiy, R. Takhaviev, E. Marchenko, Y. Alexandrov | 2018 | Proc. 2018 IEEE/ACM 1st Int. Workshop Emerging Trends Software Eng. Blockchain (WETSEB), pp. 9–16 | https://doi.org/10.1145/3194113.3194115 | Sec. V-A (Failure Mechanisms and Threats to Validity); Sec. V-B (Related Work Comparison) |
| `[18]` | Securify: Practical Security Analysis of Smart Contracts | P. Tsankov, A. Dan, D. Drachsler-Cohen, A. Gervais, F. Bünzli, M. Vechev | 2018 | Proc. 2018 ACM SIGSAC Conf. Computer and Communications Security (CCS), pp. 67–82 | https://doi.org/10.1145/3243734.3243780 | Sec. V-A (Failure Mechanisms and Threats to Validity); Sec. V-B (Related Work Comparison) |
| `[19]` | GPTScan: Detecting Logic Vulnerabilities in Smart Contracts by Combining GPT with Program Analysis | Y. Sun, D. Wu, Y. Xue, H. Liu, H. Wang, Z. Xu, X. Xie, Y. Liu | 2024 | Proc. IEEE/ACM 46th Int. Conf. Software Engineering (ICSE), pp. 1–13 | https://doi.org/10.1145/3597503.3639117 | Sec. V-A (Failure Mechanisms and Threats to Validity); Sec. V-B (Related Work Comparison) |
| `[20]` | Smart Contract Vulnerability Detection Using Graph Neural Network | Y. Zhuang, Z. Liu, P. Qian, Q. Liu, X. Wang, Q. He | 2020 | Proc. 29th Int. Joint Conf. Artificial Intelligence (IJCAI), pp. 3283–3290 | https://doi.org/10.24963/ijcai.2020/454 | Sec. V-B (Related Work Comparison) |

---

## 3. Editorial Corrections Made During Verification

1. **Corrected Venue Metadata for `wang2021contractward` (`[10]`):** An earlier draft in the repository cited *ContractWard* as published in *IEEE Transactions on Dependable and Secure Computing, vol. 18, no. 6*. Primary bibliographic verification confirmed the actual journal record is *IEEE Transactions on Network Science and Engineering*, vol. 8, no. 2, pp. 1133–1144, 2021 (`10.1109/TNSE.2020.2968505`). Fixed in [research_paper/six_page/references.bib](file:///e:/html/SmartShield/research_paper/six_page/references.bib).
2. **Removed Unreferenced Entries & Preserved 1:1 Mapping:** All 20 entries in [research_paper/six_page/references.bib](file:///e:/html/SmartShield/research_paper/six_page/references.bib) are actively cited in context across Sections I, II, III, and V (0 uncited `.bib` keys).
3. **Six-Page Constraint Compliance:** Fitting 20 IEEE-formatted references required tightening redundant prose in Section V (`sections/05_discussion.tex`) while retaining all technical claims, metrics, and citations; [research_paper/six_page/main.pdf](file:///e:/html/SmartShield/research_paper/six_page/main.pdf) remains **exactly 6 pages** with balanced final-page columns and zero clipping.
