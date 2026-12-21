"""The triage agent's structured-output check: a proposal of the wrong shape scores 0.0, so E2A
routes the request to _fallback (the safe default). The deterministic rules still decide every
proposal that passes; this only stops malformed ones earlier."""
import json

from reconciliation_service.agents.exception_triage_agent import ExceptionTriageAgent

CANDIDATES = [{"settlement_id": "stl-1", "amount": "100.00"}]


def score(proposal, kind="UNMATCHED"):
    state = {"kind": kind, "candidates": CANDIDATES}
    return ExceptionTriageAgent()._evaluate_output({"text": json.dumps(proposal)}, state, None), state


def test_a_match_with_a_known_candidate_is_accepted():
    value, state = score({"action": "MATCH", "settlement_ids": ["stl-1"]})
    assert value == 1.0 and state["proposal"].settlement_ids == ["stl-1"]


def test_a_match_that_names_no_settlement_goes_to_the_fallback():
    for action in ("MATCH", "MATCH_WITH_WRITE_OFF"):
        value, state = score({"action": action, "settlement_ids": []})
        assert value == 0.0 and "proposal" not in state


def test_a_refund_is_accepted_only_for_a_duplicate():
    assert score({"action": "REFUND_DUPLICATE", "settlement_ids": []}, kind="DUPLICATE")[0] == 1.0
    assert score({"action": "REFUND_DUPLICATE", "settlement_ids": []}, kind="UNMATCHED")[0] == 0.0


def test_a_request_for_remittance_needs_no_settlement():
    assert score({"action": "REQUEST_REMITTANCE", "settlement_ids": []})[0] == 1.0


def test_an_unknown_candidate_is_still_refused():
    assert score({"action": "MATCH", "settlement_ids": ["stl-9"]})[0] == 0.0
