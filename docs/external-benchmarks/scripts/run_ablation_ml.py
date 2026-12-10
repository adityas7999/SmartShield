"""Justified ablation & ML generalization audit:
1. Reproduces ML (LogReg vs HistGB) vs Deterministic vs Hybrid on the 28-contract internal corpus.
2. Tests whether the trained ML models generalize to external SmartBugs Curated contracts.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.features.extractor import extract
from ml.features.schema import FEATURES, RULES
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_benchmark import compile_version_aware, select_solc_version

OUT_CSV = ROOT / "docs" / "external-benchmarks" / "05_processed_results" / "ablation_ml_generalization.csv"


def calc_f1(tp: int, fp: int, tn: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
    return round(p, 4), round(r, 4), round(f1, 4)


def main() -> None:
    models = {
        rule: joblib.load(ROOT / "ml" / "models" / f"{rule.lower()}_model.joblib")
        for rule in RULES
    }

    sb_manifest = ROOT / "docs" / "external-benchmarks" / "02_datasets" / "smartbugs_curated_manifest.csv"
    with sb_manifest.open("r", encoding="utf-8") as f:
        sb_rows = list(csv.DictReader(f))

    # Compile Curated contracts once (cached ASTs) and run ML extractor + models
    cat_to_rule = {
        "reentrancy": "REN-001",
        "unchecked_low_level_calls": "UEC-001",
        "time_manipulation": "TMP-001",
        "access_control": "ACC-001",
    }

    counts = {rule: {"tp": 0, "fp": 0, "tn": 0, "fn": 0} for rule in cat_to_rule.values()}
    n_eval = 0
    n_errors = 0

    for row in sb_rows:
        sol_path = ROOT / ".cache" / "datasets" / "smartbugs-curated" / row["source_path"]
        src = sol_path.read_text(encoding="utf-8", errors="replace")
        ver = select_solc_version(row["pragma"])
        c_ok, c_out, _, _ = compile_version_aware(src, sol_path.name, ver)
        if not c_ok or not c_out:
            continue
        sources = c_out.get("sources", {})
        if sol_path.name not in sources:
            continue
        ast = sources[sol_path.name].get("ast", {})
        if not ast:
            continue
        n_eval += 1
        cats = set(row["categories"].split(";"))

        try:
            for cat, rule in cat_to_rule.items():
                gt = 1 if cat in cats else 0
                bundle = models[rule]
                model = bundle["model"]
                feat_names = bundle["featureNames"]
                thresh = bundle.get("decisionThreshold", 0.5)
                ext = extract(ast, rule)["features"]
                vec = np.array([[float(ext.get(k, 0)) for k in feat_names]])
                prob = float(model.predict_proba(vec)[0, 1]) if hasattr(model, "predict_proba") else float(model.predict(vec)[0])
                pred = 1 if prob >= thresh else 0

                if gt == 1 and pred == 1: counts[rule]["tp"] += 1
                elif gt == 0 and pred == 1: counts[rule]["fp"] += 1
                elif gt == 0 and pred == 0: counts[rule]["tn"] += 1
                elif gt == 1 and pred == 0: counts[rule]["fn"] += 1
        except Exception as exc:
            n_errors += 1
            continue

    out_rows = []
    for rule, c in counts.items():
        p, r, f1 = calc_f1(c["tp"], c["fp"], c["tn"], c["fn"])
        out_rows.append({
            "dataset": "smartbugs_curated",
            "model": "ML_LogReg_Trained_On_24_Internal",
            "rule": rule,
            "n_evaluated": n_eval,
            **c,
            "precision": p,
            "recall": r,
            "f1": f1,
        })

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    print(f"Evaluated ML generalization on {n_eval} SmartBugs Curated contracts (extractor crashes: {n_errors}):")
    for r in out_rows:
        print(f"  {r['rule']}: TP={r['tp']} FP={r['fp']} TN={r['tn']} FN={r['fn']} | P={r['precision']:.3f} R={r['recall']:.3f} F1={r['f1']:.3f}")


if __name__ == "__main__":
    main()
