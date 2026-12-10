"""Audit SmartBugs Curated and SolidiFI-benchmark datasets.

Generates:
- 02_datasets/smartbugs_curated_manifest.csv
- 02_datasets/solidifi_manifest.csv
- 02_datasets/label_mapping.csv
- 02_datasets/duplicate_and_family_report.csv
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATASETS_CACHE = ROOT / ".cache" / "datasets"
OUT_DIR = ROOT / "docs" / "external-benchmarks" / "02_datasets"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PRAGMA_RE = re.compile(r"pragma\s+solidity\s+([^;]+);")
IMPORT_RE = re.compile(r"^\s*import\s+", re.MULTILINE)
INHERIT_RE = re.compile(r"\b(?:contract|library|abstract\s+contract)\s+(\w+)\s+is\s+([^{]+)\{")
LOOP_RE = re.compile(r"\b(?:for|while)\s*\(")
ASM_RE = re.compile(r"\bassembly\s*\{")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_pragma(text: str) -> str:
    m = PRAGMA_RE.search(text)
    return m.group(1).strip() if m else "missing"


def extract_sol_traits(text: str) -> dict[str, object]:
    pragma = extract_pragma(text)
    has_imports = bool(IMPORT_RE.search(text))
    has_inheritance = bool(INHERIT_RE.search(text))
    has_loops = bool(LOOP_RE.search(text))
    has_assembly = bool(ASM_RE.search(text))
    loc = len(text.splitlines())
    return {
        "pragma": pragma,
        "loc": loc,
        "has_imports": has_imports,
        "has_inheritance": has_inheritance,
        "has_loops": has_loops,
        "has_assembly": has_assembly,
    }


def write_label_mapping() -> None:
    rows = [
        # SmartBugs Curated (10 categories)
        ("smartbugs-curated", "reentrancy", "REN-001", "Directly supported", "SWC-107; single-function CEI supported; cross-function/inherited/looped contracts blocked"),
        ("smartbugs-curated", "time_manipulation", "TMP-001", "Partially supported", "SWC-116/120; strict ==/!= and % supported; inequality (<,>,<=,>=) not flagged by TMP-001"),
        ("smartbugs-curated", "unchecked_low_level_calls", "UEC-001", "Partially supported", "SWC-104; .call/.delegatecall/.staticcall supported; .send() excluded from low(c) in analyzer.cpp:71"),
        ("smartbugs-curated", "access_control", "ACC-001 / TXO-001", "Partially supported", "SWC-105/106/115; ACC-001 only flags unprotected writes to authority vars (owner/admin), not arbitrary unprotected withdraw/selfdestruct; TXO-001 flags tx.origin"),
        ("smartbugs-curated", "arithmetic", "None", "Unsupported", "SWC-101 integer overflow/underflow not implemented"),
        ("smartbugs-curated", "bad_randomness", "TMP-001 (partial)", "Partially supported", "Only block.timestamp % N is flagged; blockhash/block.number not covered"),
        ("smartbugs-curated", "denial_of_service", "None", "Unsupported", "SWC-113/128 DoS not implemented"),
        ("smartbugs-curated", "front_running", "None", "Unsupported", "SWC-114 TOD not implemented"),
        ("smartbugs-curated", "short_addresses", "None", "Unsupported", "SWC-129 not implemented"),
        ("smartbugs-curated", "other", "None", "Not comparable", "Miscellaneous category"),
        # SolidiFI-benchmark (7 categories)
        ("solidifi", "Re-entrancy", "REN-001", "Directly supported", "Injected reentrancy bugs; note SolidiFI contracts often use pragma ^0.5.x and loops/inheritance"),
        ("solidifi", "tx.origin", "TXO-001", "Directly supported", "Injected tx.origin authorization bugs"),
        ("solidifi", "Timestamp-Dependency", "TMP-001", "Partially supported", "Strict ==/!= and % supported; inequality-based timestamp checks unsupported"),
        ("solidifi", "Unchecked-Send", "UEC-001", "Unsupported (implementation gap)", "analyzer.cpp:71 low(c) checks low_level/delegatecall/staticcall and excludes CallKind::send!"),
        ("solidifi", "Unhandled-Exceptions", "UEC-001", "Directly supported", "Unchecked .call/.delegatecall return values"),
        ("solidifi", "Overflow-Underflow", "None", "Unsupported", "Arithmetic overflow/underflow not implemented"),
        ("solidifi", "TOD", "None", "Unsupported", "Transaction-Ordering Dependence not implemented"),
    ]
    out_path = OUT_DIR / "label_mapping.csv"
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "dataset_category", "smartshield_rule", "support_level", "notes"])
        w.writerows(rows)


def audit_smartbugs_curated() -> list[dict[str, str]]:
    sb_dir = DATASETS_CACHE / "smartbugs-curated"
    vulns_file = sb_dir / "vulnerabilities.json"
    vulns = json.loads(vulns_file.read_text(encoding="utf-8"))

    versions_map: dict[str, str] = {}
    ver_csv = sb_dir / "versions.csv"
    if ver_csv.exists():
        with ver_csv.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                versions_map[row.get("name", "")] = row.get("version", "")

    manifest_rows = []
    for entry in vulns:
        rel_path = entry["path"]
        full_path = sb_dir / rel_path
        text = full_path.read_text(encoding="utf-8", errors="replace")
        traits = extract_sol_traits(text)
        fhash = sha256_file(full_path)
        cats = sorted({v["category"] for v in entry.get("vulnerabilities", [])})
        lines = [f"{v['category']}@{v.get('lines', [])}" for v in entry.get("vulnerabilities", [])]
        sol_ver = versions_map.get(entry.get("name", ""), traits["pragma"])

        manifest_rows.append({
            "contract_id": entry.get("name", full_path.stem),
            "source_path": rel_path.replace("\\", "/"),
            "sha256": fhash,
            "pragma": str(traits["pragma"]),
            "recorded_version": str(sol_ver),
            "loc": str(traits["loc"]),
            "categories": ";".join(cats),
            "vuln_count": str(len(entry.get("vulnerabilities", []))),
            "annotations": "; ".join(lines),
            "has_imports": str(traits["has_imports"]),
            "has_inheritance": str(traits["has_inheritance"]),
            "has_loops": str(traits["has_loops"]),
            "has_assembly": str(traits["has_assembly"]),
        })

    out_path = OUT_DIR / "smartbugs_curated_manifest.csv"
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest_rows[0].keys()))
        w.writeheader()
        w.writerows(manifest_rows)
    return manifest_rows


def audit_solidifi() -> list[dict[str, str]]:
    sf_dir = DATASETS_CACHE / "SolidiFI-benchmark" / "buggy_contracts"
    manifest_rows = []
    for cat_dir in sorted(sf_dir.iterdir()):
        if not cat_dir.is_dir():
            continue
        cat_name = cat_dir.name
        # Map BugLog_N.csv if present
        bug_logs = {p.stem.replace("BugLog_", ""): p for p in cat_dir.glob("BugLog_*.csv")}
        for sol_file in sorted(cat_dir.glob("buggy_*.sol")):
            idx = sol_file.stem.replace("buggy_", "")
            text = sol_file.read_text(encoding="utf-8", errors="replace")
            traits = extract_sol_traits(text)
            fhash = sha256_file(sol_file)
            injected_count = 0
            if idx in bug_logs:
                with bug_logs[idx].open("r", encoding="utf-8", errors="replace") as lf:
                    injected_count = max(0, sum(1 for _ in lf) - 1)
            manifest_rows.append({
                "contract_id": f"{cat_name}_{sol_file.stem}",
                "category": cat_name,
                "contract_family": f"solidifi_base_{idx}",
                "source_path": str(sol_file.relative_to(DATASETS_CACHE / "SolidiFI-benchmark")).replace("\\", "/"),
                "sha256": fhash,
                "pragma": str(traits["pragma"]),
                "loc": str(traits["loc"]),
                "injected_bugs": str(injected_count),
                "has_imports": str(traits["has_imports"]),
                "has_inheritance": str(traits["has_inheritance"]),
                "has_loops": str(traits["has_loops"]),
                "has_assembly": str(traits["has_assembly"]),
            })

    out_path = OUT_DIR / "solidifi_manifest.csv"
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest_rows[0].keys()))
        w.writeheader()
        w.writerows(manifest_rows)
    return manifest_rows


def audit_duplicates(sb_rows: list[dict[str, str]], sf_rows: list[dict[str, str]]) -> None:
    hash_map: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for r in sb_rows:
        hash_map[r["sha256"]].append(("smartbugs-curated", r["source_path"]))
    for r in sf_rows:
        hash_map[r["sha256"]].append(("solidifi", r["source_path"]))

    dup_rows = []
    for h, items in hash_map.items():
        if len(items) > 1:
            for ds, path in items:
                dup_rows.append({"sha256": h, "dataset": ds, "source_path": path, "duplicate_group_size": len(items)})

    out_path = OUT_DIR / "duplicate_and_family_report.csv"
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["sha256", "dataset", "source_path", "duplicate_group_size"])
        w.writeheader()
        w.writerows(dup_rows)

    print(f"SmartBugs Curated: {len(sb_rows)} contracts")
    print(f"  Categories: {Counter(c for r in sb_rows for c in r['categories'].split(';') if c)}")
    print(f"  Pragmas (top 5): {Counter(r['pragma'] for r in sb_rows).most_common(5)}")
    print(f"  Inheritance: {sum(1 for r in sb_rows if r['has_inheritance'] == 'True')}/{len(sb_rows)}")
    print(f"  Loops: {sum(1 for r in sb_rows if r['has_loops'] == 'True')}/{len(sb_rows)}")
    print(f"SolidiFI: {len(sf_rows)} contracts, {sum(int(r['injected_bugs']) for r in sf_rows)} total injected bug rows")
    print(f"  Categories: {Counter(r['category'] for r in sf_rows)}")
    print(f"  Pragmas (top 5): {Counter(r['pragma'] for r in sf_rows).most_common(5)}")
    print(f"  Inheritance: {sum(1 for r in sf_rows if r['has_inheritance'] == 'True')}/{len(sf_rows)}")
    print(f"Exact SHA-256 duplicate rows across Curated+SolidiFI: {len(dup_rows)}")


if __name__ == "__main__":
    write_label_mapping()
    sb = audit_smartbugs_curated()
    sf = audit_solidifi()
    audit_duplicates(sb, sf)
