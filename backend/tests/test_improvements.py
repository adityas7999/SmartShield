"""Regression & integration tests for SmartShield improvements (Tasks 3A-3E)."""
from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.report import Report

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[2]


def _analyze(source: str, file_name: str = "Test.sol", extra_sources: dict[str, str] | None = None):
    payload = {"fileName": file_name, "source": source}
    if extra_sources is not None:
        payload["sources"] = extra_sources
    return client.post("/api/analyze", json=payload)


# --- Task 3A: Multi-version Solidity compiler support ---

def test_multiversion_04x_selection_and_compiler_version():
    src = """pragma solidity ^0.4.24;
contract LegacySend {
    function pay(address dst, uint amount) public {
        dst.send(amount);
    }
}
"""
    res = _analyze(src, "LegacySend.sol")
    assert res.status_code == 200, res.text
    rep = Report.model_validate(res.json())
    assert rep.compilerVersion and rep.compilerVersion.startswith("0.4.25")
    assert rep.summary.byRule["UEC-001"] == 1
    assert rep.status == "completed"


def test_multiversion_range_pragma_selects_highest_0517():
    src = """pragma solidity >=0.4.22 <0.6.0;
contract PayableRange {
    function sweep(address payable recipient) public {
        if (tx.origin == msg.sender) {}
        recipient.transfer(address(this).balance);
    }
}
"""
    res = _analyze(src, "PayableRange.sol")
    assert res.status_code == 200, res.text
    rep = Report.model_validate(res.json())
    assert rep.compilerVersion and rep.compilerVersion.startswith("0.5.17")
    assert rep.summary.byRule["TXO-001"] == 0  # EOA check tx.origin == msg.sender is not phishing


def test_conflicting_pragmas_rejected_explicitly():
    main_src = """pragma solidity ^0.8.20;
import "./LegacyBase.sol";
contract Derived is LegacyBase {}
"""
    base_src = """pragma solidity ^0.4.24;
contract LegacyBase { address owner; }
"""
    res = _analyze(main_src, "Derived.sol", extra_sources={"LegacyBase.sol": base_src})
    assert res.status_code == 422
    detail = res.json()["detail"]
    assert detail["code"] == "compiler_version_conflict"
    rep = Report.model_validate(detail["report"])
    assert rep.status == "compilation_error"
    assert rep.compilerVersion is None


def test_unsupported_pragma_rejected_explicitly():
    src = """pragma solidity ^0.3.0;
contract TooOld {}
"""
    res = _analyze(src, "TooOld.sol")
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "compiler_version_unsupported"


# --- Task 3B: AST null-safety real-world regression contracts ---

def test_legacy_04x_ast_null_regression_ether_lotto():
    path = ROOT / ".cache" / "datasets" / "smartbugs-curated" / "dataset" / "time_manipulation" / "ether_lotto.sol"
    if not path.exists():
        pytest.skip("External dataset not present")
    src = path.read_text(encoding="utf-8", errors="replace")
    res = _analyze(src, "ether_lotto.sol")
    assert res.status_code == 200, res.text
    rep = Report.model_validate(res.json())
    assert rep.summary.byRule["TMP-001"] >= 1


def test_legacy_04x_call_value_unwrapped():
    src = """pragma solidity ^0.4.24;
contract LegacyVault {
    mapping(address => uint256) balances;
    function withdraw(uint256 amount) public {
        require(balances[msg.sender] >= amount);
        require(msg.sender.call.value(amount)());
        balances[msg.sender] -= amount;
    }
}
"""
    res = _analyze(src, "LegacyVault.sol")
    assert res.status_code == 200, res.text
    rep = Report.model_validate(res.json())
    assert rep.status == "completed"
    assert rep.summary.byRule["REN-001"] == 1
    assert rep.summary.byRule["UEC-001"] == 0


# --- Task 3C: Function-level fail-closed partial isolation ---

def test_function_level_isolation_preserves_valid_findings():
    src = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract MixedFunctions {
    address public owner;
    uint256 public sum;

    function unsafeSetOwner(address next) external {
        owner = next;
    }

    function unsupportedLoop(uint256 n) external {
        for (uint256 i = 0; i < n; i++) {
            sum += i;
        }
    }

    function safePing(uint256 v) external {
        require(msg.sender == owner);
        sum = v;
    }
}
"""
    res = _analyze(src, "MixedFunctions.sol")
    assert res.status_code == 200, res.text
    rep = Report.model_validate(res.json())
    assert rep.status == "partial"
    assert rep.summary.byRule["ACC-001"] == 1
    by_fn = {fr.function: fr for fr in rep.functionResults}
    assert by_fn["unsafeSetOwner"].status == "completed"
    assert by_fn["unsafeSetOwner"].findingCount == 1
    assert by_fn["safePing"].status == "completed"
    assert by_fn["safePing"].findingCount == 0
    assert by_fn["unsupportedLoop"].status == "unsupported"
    assert len(by_fn["unsupportedLoop"].reasons) > 0


# --- Task 3D: Unchecked .send() detection and safe handling ---

@pytest.mark.parametrize(
    "body,expected_uec",
    [
        ("to.send(1);", 1),
        ("bool ok = to.send(1);", 1),
        ("if (!to.send(1)) { }", 1),
        ("require(to.send(1));", 0),
        ("assert(to.send(1));", 0),
        ("bool ok = to.send(1); require(ok);", 0),
        ("if (!to.send(1)) { emit Failed(); return; }", 0),
    ],
)
def test_send_handling_matrix(body: str, expected_uec: int):
    src = f"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract SendMatrix {{
    event Failed();
    function exec(address payable to) external {{
        {body}
    }}
}}
"""
    res = _analyze(src, "SendMatrix.sol")
    assert res.status_code == 200, res.text
    rep = Report.model_validate(res.json())
    assert rep.status == "completed"
    assert rep.summary.byRule["UEC-001"] == expected_uec


def test_send_remediation_compiles_and_clears():
    src = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract BareSend {
    function payout(address payable to, uint256 amt) external {
        to.send(amt);
    }
}
"""
    rem = client.post("/api/remediate", json={"fileName": "BareSend.sol", "source": src, "ruleId": "UEC-001"})
    assert rem.status_code == 200, rem.text
    data = rem.json()
    assert data["status"] == "verified"
    assert data["compilationPassed"] is True
    assert data["targetEliminated"] is True
    assert "require(success" in data["patchedSource"]


# --- Task 3E: Modifiers, internal calls, short-circuit &&/||, inheritance ---

def test_short_circuit_and_or_semantics():
    safe_and = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract SafeAnd {
    address owner;
    function set(address next, bool flag) external {
        require(msg.sender == owner && flag);
        owner = next;
    }
}
"""
    r1 = Report.model_validate(_analyze(safe_and, "SafeAnd.sol").json())
    assert r1.status == "completed" and r1.summary.byRule["ACC-001"] == 0

    vuln_or = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract VulnOr {
    address owner;
    function set(address next, bool bypass) external {
        require(msg.sender == owner || bypass);
        owner = next;
    }
}
"""
    r2 = Report.model_validate(_analyze(vuln_or, "VulnOr.sol").json())
    assert r2.status == "completed" and r2.summary.byRule["ACC-001"] == 1


def test_bounded_internal_calls_and_inheritance():
    src = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract BaseOwnable {
    address internal owner;
    modifier onlyOwner() { require(msg.sender == owner); _; }
    function _payout(address payable to, uint256 amt) internal {
        (bool ok, ) = to.call{value: amt}("");
        require(ok);
    }
}
contract Vault is BaseOwnable {
    mapping(address => uint256) balances;
    function setOwner(address n) external onlyOwner { owner = n; }
    function vulnerableWithdraw(uint256 amt) external {
        require(balances[msg.sender] >= amt);
        _payout(payable(msg.sender), amt);
        balances[msg.sender] -= amt;
    }
}
"""
    rep = Report.model_validate(_analyze(src, "Vault.sol").json())
    assert rep.status == "completed"
    assert rep.summary.byRule["ACC-001"] == 0
    assert rep.summary.byRule["REN-001"] == 1


def test_multifile_import_inheritance_and_super_fail_closed():
    base = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract Ownable {
    address public owner;
    modifier onlyOwner() { require(msg.sender == owner); _; }
    function ping() public virtual {}
}
"""
    child_ok = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import "./Ownable.sol";
contract App is Ownable {
    function rotate(address n) external onlyOwner { owner = n; }
}
"""
    rep_ok = Report.model_validate(_analyze(child_ok, "App.sol", extra_sources={"Ownable.sol": base}).json())
    assert rep_ok.status == "completed" and rep_ok.summary.byRule["ACC-001"] == 0

    child_super = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import "./Ownable.sol";
contract AppSuper is Ownable {
    function ping() public override { super.ping(); }
}
"""
    rep_sup = Report.model_validate(_analyze(child_super, "AppSuper.sol", extra_sources={"Ownable.sol": base}).json())
    assert rep_sup.status == "partial"
    assert rep_sup.functionResults[0].status == "unsupported"
