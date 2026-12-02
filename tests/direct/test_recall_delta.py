import hashlib
import json
import re
from pathlib import Path

import pytest
from gltest.direct.loader import deploy_contract
from gltest.direct.vm import VMContext

from tests.fda_fixture import (
    BASE_URL,
    EXPANSION,
    ORIGINAL,
    REVISED,
    UNSUPPORTED,
    UPC_100,
    UPC_200,
    UPDATE_QUOTE,
    page,
)


def mock_pair(vm, *, original=None, revised=None, decision=EXPANSION, revised_status=200):
    vm.clear_mocks()
    vm.mock_web(
        re.escape(BASE_URL + ORIGINAL) + "$",
        {"status": 200, "body": page(revised=False) if original is None else original},
    )
    vm.mock_web(
        re.escape(BASE_URL + REVISED) + "$",
        {"status": revised_status, "body": page(revised=True) if revised is None else revised},
    )
    vm.mock_llm(r"Verify whether the two FDA publications", json.dumps(decision))


@pytest.fixture(scope="module")
def deployment():
    # GenVM 0.2 registers the contract class once per Python process.
    vm = VMContext()
    with vm.activate():
        path = Path(__file__).parents[2] / "contracts" / "recall_delta.py"
        yield vm, deploy_contract(path, vm, sdk_version="v0.2.16")


@pytest.fixture
def direct_vm(deployment):
    vm, _ = deployment
    snapshot = vm.snapshot()
    mock_pair(vm)
    try:
        yield vm
    finally:
        vm.clear_validators()
        vm.revert(snapshot)


@pytest.fixture
def contract(deployment, direct_vm):
    return deployment[1]


@pytest.mark.parametrize(("upc", "lot", "expiry", "expected"), [
    (UPC_100, "25E04", "05/27", "NEWLY_COVERED"),
    (UPC_100, "25E04-B", "05/27", "ALREADY_COVERED"),
    (UPC_200, "25E04", "05/27", "NO_MATCH"),
    (UPC_100, "25E04", "", "REVIEW_REQUIRED"),
    (UPC_100, "25E04", "13/27", "REVIEW_REQUIRED"),
    (UPC_100, "25E04", "06/27", "NO_MATCH"),
    (UPC_100, " 25e04 ", "05/27", "NEWLY_COVERED"),
    ("693465524114", "25E04", "05/27", "NEWLY_COVERED"),
])
def test_scope_by_upc_lot_and_expiry(contract, upc, lot, expiry, expected):
    comparison = contract.register_expansion(ORIGINAL, REVISED)
    assert contract.compare_lot(comparison, upc, lot, expiry) == expected


def test_content_addressed_receipt(contract, direct_vm):
    comparison = contract.register_expansion(ORIGINAL, REVISED)
    receipt = contract.get_comparison(comparison)
    assert hashlib.sha256(receipt.encode()).hexdigest() == comparison
    assert contract.register_expansion(ORIGINAL, REVISED) == comparison
    data = json.loads(receipt)
    assert data["relation"] == "consolidated_expansion"
    original, revised = data["snapshots"]
    assert [original["published"], revised["published"]] == ["2026-03-27", "2026-04-10"]
    assert original["url"] == BASE_URL + ORIGINAL
    assert revised["url"] == BASE_URL + REVISED
    assert len(original["scope"]) == 6
    assert len(revised["scope"]) == 8
    assert original["evidence_sha256"] != revised["evidence_sha256"]
    assert direct_vm.run_validator() is True

    mock_pair(direct_vm, revised=page(revised=True).replace("FDA Publish Date:", "FDA Publish Date: "))
    assert contract.register_expansion(ORIGINAL, REVISED) == comparison

    mock_pair(direct_vm, revised=page(revised=True).replace("2026-04-10", "2026-04-11"))
    assert contract.register_expansion(ORIGINAL, REVISED) != comparison
    assert contract.get_comparison(comparison) == receipt


def test_validator_accepts_different_grounded_excerpt(contract, direct_vm):
    contract.register_expansion(ORIGINAL, REVISED)
    mock_pair(direct_vm, decision={**EXPANSION, "quote": UPDATE_QUOTE[37:]})
    assert direct_vm.run_validator() is True


def test_validator_rejects_upc_scope_misassignment(contract, direct_vm):
    comparison = contract.register_expansion(ORIGINAL, REVISED)
    forged = json.loads(contract.get_comparison(comparison))
    forged["snapshots"][1]["scope"].append([UPC_200, "25E04", "05/27"])
    proposed = json.dumps(forged, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    assert direct_vm.run_validator(leader_result=proposed) is False


def test_validator_rejects_evidence_drift(contract, direct_vm):
    contract.register_expansion(ORIGINAL, REVISED)
    altered = page(revised=True).replace("Company Announcement</h2>", "Company Announcement</h2><p>Editor's note.</p>")
    mock_pair(direct_vm, revised=altered)
    assert direct_vm.run_validator() is False


@pytest.mark.parametrize("change", [
    {"decision": UNSUPPORTED},
    {"decision": {**EXPANSION, "quote": "This excerpt was fabricated by the model."}},
    {"revised_status": 503},
    {"revised": page(revised=True).replace("25E04, 25E04-A,", "25E04,")},
    {"revised": page(revised=True).replace("<td>200", '<td rowspan="2">200')},
])
def test_validator_rejects_unsupported_or_missing_evidence(contract, direct_vm, change):
    contract.register_expansion(ORIGINAL, REVISED)
    mock_pair(direct_vm, **change)
    assert direct_vm.run_validator() is False


def test_registration_rejects_invalid_source_and_reverse_order(contract, direct_vm):
    with direct_vm.expect_revert("Expected an FDA notice slug"):
        contract.register_expansion(ORIGINAL, "https://example.com/notice")
    with direct_vm.expect_revert("Expected two different FDA notices"):
        contract.register_expansion(ORIGINAL, ORIGINAL)
    with direct_vm.expect_revert("Expected a later notice"):
        contract.register_expansion(REVISED, ORIGINAL)


def test_unknown_receipt_requires_review(contract):
    assert contract.get_comparison("missing") == ""
    assert contract.compare_lot("missing", UPC_100, "25E04", "05/27") == "REVIEW_REQUIRED"
