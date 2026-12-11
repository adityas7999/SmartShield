"""Test suite for SmartShield Automated Remediation & Re-verification Engine."""
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[2]


def test_tx_origin_remediation():
    path = ROOT / "tests" / "contracts" / "vulnerable" / "TxOriginWallet.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate",
        json={"source": source, "fileName": "TxOriginWallet.sol", "ruleId": "TXO-001"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["compilationPassed"] is True
    assert data["targetEliminated"] is True
    assert "msg.sender" in data["patchedSource"]
    assert "tx.origin" not in data["patchedSource"]
    assert "diff" in data and len(data["diff"]) > 0


def test_reentrancy_remediation():
    path = ROOT / "tests" / "contracts" / "vulnerable" / "ReentrantVault.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate",
        json={"source": source, "fileName": "ReentrantVault.sol", "ruleId": "REN-001"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["compilationPassed"] is True
    assert data["targetEliminated"] is True
    assert data["remainingFindingsCount"] == 0
    assert "diff" in data and len(data["diff"]) > 0


def test_unchecked_call_remediation():
    path = ROOT / "tests" / "acceptance" / "Multi.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate",
        json={"source": source, "fileName": "Multi.sol", "ruleId": "UEC-001"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["compilationPassed"] is True
    assert data["targetEliminated"] is True
    assert "require(" in data["patchedSource"]


def test_access_control_remediation():
    path = ROOT / "tests" / "acceptance" / "Multi.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate",
        json={"source": source, "fileName": "Multi.sol", "ruleId": "ACC-001"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["compilationPassed"] is True
    assert data["targetEliminated"] is True
    assert "require(msg.sender == owner" in data["patchedSource"]


def test_contract_full_cumulative_remediation():
    path = ROOT / "tests" / "acceptance" / "Multi.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate",
        json={"source": source, "fileName": "Multi.sol"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["initialFindingsCount"] == 4
    assert data["remainingFindingsCount"] == 0
    assert len(data["fixedFindings"]) == 4
    fixed_rules = {f["ruleId"] for f in data["fixedFindings"]}
    assert fixed_rules == {"TXO-001", "REN-001", "ACC-001", "UEC-001"}
    assert data["reverified"] is True
    assert "diff" in data and len(data["diff"]) > 0


def test_clean_contract_remediation():
    path = ROOT / "tests" / "contracts" / "benign" / "MsgSenderWallet.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate",
        json={"source": source, "fileName": "MsgSenderWallet.sol"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "clean"
    assert data["reverified"] is True


def test_timestamp_dependency_remediation():
    path = ROOT / "tests" / "fixtures" / "vulnerable" / "TimestampLottery.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate",
        json={"source": source, "fileName": "TimestampLottery.sol", "ruleId": "TMP-001"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["compilationPassed"] is True
    assert data["targetEliminated"] is True
    assert ">=" in data["patchedSource"]
    assert "diff" in data and len(data["diff"]) > 0


def test_remediate_all_sequential_with_shifted_lines():
    path = ROOT / "tests" / "acceptance" / "Multi.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate/all",
        json={"source": source, "fileName": "Multi.sol"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["originalSource"] == source
    assert data["finalPatchedSource"] != source
    assert data["compiles"] is True
    assert data["counts"]["attempted"] == 4
    assert data["counts"]["applied"] == 4
    assert data["counts"]["failed"] == 0
    assert data["remainingFindingsCount"] == 0
    assert data["afterSummary"]["total"] == 0
    assert data["newFindingIds"] == []
    assert data["beforeStatus"] in ("completed", "partial")
    assert data["afterStatus"] in ("completed", "partial")
    assert len(data["perFinding"]) == 4
    assert all(p["status"] == "applied" for p in data["perFinding"])
    assert any(p["ruleId"] == "ACC-001" and p["riskNote"] for p in data["perFinding"])


def test_remediate_all_one_failing_patch_does_not_abort_others(monkeypatch):
    from app import main as main_mod

    orig_remediate_finding = main_mod.remediation.remediate_finding

    def failing_for_acc(src, fname, finding, compile_fn, analyze_fn):
        if finding.get("ruleId") == "ACC-001":
            return {
                "status": "compilation_failed",
                "findingId": finding.get("id"),
                "ruleId": "ACC-001",
                "explanation": "Simulated compile error",
                "originalSource": src,
                "patchedSource": src,
                "diff": "--- a\n+++ b",
                "compilationPassed": False,
                "targetEliminated": False,
                "reverified": True,
                "error": "Simulated syntax error",
            }
        return orig_remediate_finding(src, fname, finding, compile_fn, analyze_fn)

    monkeypatch.setattr(main_mod.remediation, "remediate_finding", failing_for_acc)

    path = ROOT / "tests" / "acceptance" / "Multi.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate/all",
        json={"source": source, "fileName": "Multi.sol"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["counts"]["applied"] == 3
    assert data["counts"]["failed"] == 1
    acc_entry = next(p for p in data["perFinding"] if p["ruleId"] == "ACC-001")
    assert acc_entry["status"] == "compile_failed"
    assert "Simulated syntax error" in acc_entry["reason"]


def test_remediate_all_combined_recompile_failure(monkeypatch):
    from app import main as main_mod

    orig_compile = main_mod._compile_source
    orig_remediate_finding = main_mod.remediation.remediate_finding
    remediate_calls = {"count": 0}

    def counting_remediate(src, fname, finding, compile_fn, analyze_fn):
        remediate_calls["count"] += 1
        return orig_remediate_finding(src, fname, finding, compile_fn, analyze_fn)

    def fail_final_compile(src, fname):
        # Fail only on the final recompile after all 4 findings have been processed
        if remediate_calls["count"] == 4 and "tx.origin" not in src and "require(msg.sender == owner" in src:
            # Allow the per-iteration next_comp once, fail on the final check
            fail_final_compile.seen = getattr(fail_final_compile, "seen", 0) + 1
            if fail_final_compile.seen >= 2:
                raise main_mod._error(422, "parse_failed", "Combined compilation error")
        return orig_compile(src, fname)

    monkeypatch.setattr(main_mod.remediation, "remediate_finding", counting_remediate)
    monkeypatch.setattr(main_mod, "_compile_source", fail_final_compile)

    path = ROOT / "tests" / "acceptance" / "Multi.sol"
    source = path.read_text(encoding="utf-8")
    response = client.post(
        "/api/remediate/all",
        json={"source": source, "fileName": "Multi.sol"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "combined_failed"
    assert data["compiles"] is False
    assert "lastCompilingSource" in data and len(data["lastCompilingSource"]) > 0
    assert len(data["perFinding"]) == 4
    assert "Combined compilation error" in data["error"]


def test_remediate_all_excluded_finding_ids_and_no_server_mutation():
    path = ROOT / "tests" / "acceptance" / "Multi.sol"
    source = path.read_text(encoding="utf-8")
    analyze_resp = client.post("/api/analyze", json={"source": source, "fileName": "Multi.sol"})
    findings = analyze_resp.json()["findings"]
    acc_id = next(f["id"] for f in findings if f["ruleId"] == "ACC-001")

    resp = client.post(
        "/api/remediate/all",
        json={"source": source, "fileName": "Multi.sol", "excludedFindingIds": [acc_id]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["originalSource"] == source
    assert data["counts"]["applied"] == 3
    assert data["remainingFindingsCount"] == 1
    assert data["afterFindings"][0]["ruleId"] == "ACC-001"
