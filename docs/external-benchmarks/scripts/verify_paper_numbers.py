"""Verify exact numerical summaries from raw/processed artifacts for manuscript drafting."""
import csv
import json
import statistics
from collections import Counter
from pathlib import Path

br = json.loads(Path("ml/results/benchmark_results.json").read_text(encoding="utf-8"))
print("INTERNAL_CORPUS_MACRO:", json.dumps(br["evaluations"]["fullCorpus"]["macroAverage"]))
er = json.loads(Path("ml/results/evaluation_report.json").read_text(encoding="utf-8"))
print("LOCKED_TEST_SIZE:", er["lockedTestSize"])
for rule in ("TXO-001", "REN-001", "ACC-001", "UEC-001", "TMP-001"):
    r = br["evaluations"]["fullCorpus"]["rules"][rule]
    print(
        f"INTERNAL_{rule}: det_f1={r['deterministicBaseline']['f1']} "
        f"ml_f1={r['mlModel']['f1']} brier={r['mlModel']['brierScore']} hyb_f1={r['hybrid']['f1']}"
    )

perf_rows = list(csv.DictReader(Path("docs/external-benchmarks/05_processed_results/performance_results.csv").open()))
for cohort in ("internal_0820_solcjs", "external_native_solc"):
    sub = [r for r in perf_rows if r["cohort"] == cohort]
    locs = sorted({int(r["loc"]) for r in sub})
    med_loc = statistics.median(locs)
    small = [r for r in sub if int(r["loc"]) <= med_loc]
    large = [r for r in sub if int(r["loc"]) > med_loc]
    print(
        f"PERF_{cohort}: n_contracts={len(locs)}, med_loc={med_loc}, "
        f"small_core={statistics.mean(float(r['core_ms']) for r in small):.2f}, "
        f"large_core={statistics.mean(float(r['core_ms']) for r in large):.2f}, "
        f"small_e2e={statistics.mean(float(r['e2e_ms']) for r in small):.2f}, "
        f"large_e2e={statistics.mean(float(r['e2e_ms']) for r in large):.2f}"
    )

rem_rows = list(csv.DictReader(Path("docs/external-benchmarks/05_processed_results/remediation_results.csv").open()))
for ds in ("internal_ml_corpus", "smartbugs_curated"):
    sub = [r for r in rem_rows if r["dataset"] == ds]
    by_rule = Counter()
    for r in sub:
        key = (
            r["rule_id"],
            r["patch_generated"] == "True",
            r["recompiled"] == "True",
            r["smartshield_target_cleared"] == "True",
            int(r["slither_pre_hits"]) > 0,
            r["slither_verified_cleared"] == "True",
        )
        by_rule[key] += 1
    print(f"REM_{ds}:")
    for k, v in sorted(by_rule.items()):
        print(" ", k, v)

for ds, p in [
    ("CURATED", "docs/external-benchmarks/04_raw_results/smartbugs_curated/version_aware.csv"),
    ("WILD", "docs/external-benchmarks/04_raw_results/smartbugs_wild/version_aware.csv"),
    ("SOLIDIFI", "docs/external-benchmarks/04_raw_results/solidifi/version_aware.csv"),
]:
    rows = list(csv.DictReader(Path(p).open()))
    errs = Counter(r["error_msg"].splitlines()[0][:90] for r in rows if r["error_msg"])
    print(f"{ds}_ERRS:", dict(errs.most_common(6)))
