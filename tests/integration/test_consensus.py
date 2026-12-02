import json
from pathlib import Path

from glsim.consensus import run_consensus
from glsim.engine import SimEngine
from glsim.state import StateStore, TxStatus
from gltest.direct import sdk_loader

from tests.fda_fixture import BASE_URL, EXPANSION, ORIGINAL, REVISED, UPC_100, UPC_200, page


def test_consensus_accepts_matching_sources_and_rejects_drift(monkeypatch):
    # This version provides the legacy SDK expected by genlayer-test 0.29.
    monkeypatch.setattr(sdk_loader, "get_latest_version", lambda: "v0.2.16")
    responses = {
        BASE_URL + ORIGINAL: page(revised=False),
        BASE_URL + REVISED: page(revised=True),
    }
    revised_requests = 0
    split_evidence = False

    def web_response(request):
        nonlocal revised_requests
        url = request["url"]
        body = responses[url]
        if split_evidence and url == BASE_URL + REVISED:
            revised_requests += 1
            # Only the leader receives the first copy. Each validator reads
            # a different copy, with the same scope but a different digest.
            copy = "leader" if revised_requests == 1 else "validator"
            body = body.replace("<table>", f"<p>Publication copy {copy}.</p><table>")
        return {"ok": {"response": {"status": 200, "headers": {}, "body": body.encode()}}}

    engine = SimEngine(StateStore(seed="recall-delta"), web_handler=web_response)
    engine.activate()
    try:
        path = Path(__file__).parents[2] / "contracts" / "recall_delta.py"
        address, _ = engine.deploy(str(path))
        engine.vm.mock_llm(r"Verify whether the two FDA publications", json.dumps(EXPANSION))

        def register():
            comparison_id = engine.call_method(address, "register_expansion", [ORIGINAL, REVISED])
            return comparison_id, b""

        accepted = run_consensus(engine, register, num_validators=5, max_rotations=1)
        assert accepted.status == TxStatus.FINALIZED
        assert accepted.error is None
        assert accepted.votes == ["agree"] * 5
        comparison_id = accepted.result
        receipt = engine.call_method(address, "get_comparison", [comparison_id])
        assert receipt
        assert engine.call_method(
            address, "compare_lot", [comparison_id, UPC_100, "25E04", "05/27"]
        ) == "NEWLY_COVERED"
        assert engine.call_method(
            address, "compare_lot", [comparison_id, UPC_200, "25E04", "05/27"]
        ) == "NO_MATCH"

        split_evidence = True
        disputed = run_consensus(engine, register, num_validators=5, max_rotations=1)
        assert disputed.status == TxStatus.UNDETERMINED
        assert disputed.votes == ["disagree"] * 5
        assert revised_requests == 6
        assert disputed.result and disputed.result != comparison_id
        assert engine.call_method(address, "get_comparison", [comparison_id]) == receipt
    finally:
        engine.deactivate()
