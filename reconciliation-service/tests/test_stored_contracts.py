"""Lock on the names that stored data depends on: record keys, document ids, record field names,
idempotency keys, the bank line fingerprint and the triage agent's state fields. Records written
before a change must still be read and completed after it, so these values are written out here.
A test that needs a new value here means behaviour changed."""
import json
from decimal import Decimal

from conftest import ACCOUNT, TENANT, line
from e2a.messaging import body_fingerprint
from reconciliation_service.services.ledger_client import adjustment_request
from reconciliation_service.services.llm import build_triage_llm
from reconciliation_service.services.recon_service import ReconciliationService
from reconciliation_service.services.repository import ReconRepository
from reconciliation_service.services.repository_firestore import FirestoreReconRepository

SETTLEMENT = "3933386b-5140-5cc4-99fa-bbca411d4067"
L1_FINGERPRINT = "fc8e1c6359ec543d444a7613549c43d56ffc7b7ca5c9739d86b40796ae69dd66"
LINE_FIELDS = {"line_id", "bank_txn_id", "value_date", "amount", "currency", "counterparty_account", "reference"}
OPEN_ITEM_FIELDS = {"settlement_id", "account", "amount", "currency", "settled_at", "status", "version"}
CASE_FIELDS = {"line_id", "kind", "detail", "candidates", "duplicate_of", "agent_proposal", "agent_proposal_valid",
               "validation_reason", "proposal", "status", "resolution", "ledger_request", "ledger_status",
               "ledger_detail", "ledger_adjustment_id"}


def _service(table, feed):
    return ReconciliationService(ReconRepository(table), feed, build_triage_llm(), TENANT)


def test_dynamodb_keys_and_record_fields(table, feed):
    service = _service(table, feed)
    feed.completed("S1", "100.00")
    service.poll_settlements()
    service.reconcile(line("L1", "100.00"))
    service.reconcile(line("L2", "55.00"))
    service.retry_ledger_postings()
    items_by_key = {(i["pk"], i["sk"]): i for i in table.scan()["Items"]}

    assert set(items_by_key) == {
        ("OPEN#acme#ACC-PAYEE-1", f"ITEM#{SETTLEMENT}"), ("LINE#acme", "L1"), ("LINE#acme", "L2"),
        ("EXC#acme", "L2"), ("CURSOR#acme", "settlement-feed"), ("E2A#IDEM#acme#L1", "idem"),
        ("E2A#IDEM#acme#L2", "idem"), ("E2A#LEASE#ledger-retry#acme", "lease")}
    assert set(items_by_key["OPEN#acme#ACC-PAYEE-1", f"ITEM#{SETTLEMENT}"]) == \
        {"pk", "sk", "matched_line"} | OPEN_ITEM_FIELDS
    assert set(items_by_key["LINE#acme", "L1"]) == \
        {"pk", "sk", "status", "matched_settlements", "match_type", "write_off"} | LINE_FIELDS
    assert set(items_by_key["LINE#acme", "L2"]) == {"pk", "sk", "status"} | LINE_FIELDS
    assert set(items_by_key["EXC#acme", "L2"]) == {"pk", "sk"} | CASE_FIELDS
    assert set(items_by_key["CURSOR#acme", "settlement-feed"]) == {"pk", "sk", "position"}

    claim = items_by_key["E2A#IDEM#acme#L1", "idem"]
    assert claim["state"] == "SUCCEEDED" and claim["fp"] == L1_FINGERPRINT
    assert json.loads(claim["result"]) == {"line_id": "L1", "status": "MATCHED", "match_type": "FIFO",
                                           "settlement_ids": [SETTLEMENT], "physical_success": True}


def test_the_bank_line_fingerprint_and_the_ledger_key():
    assert body_fingerprint(line("L1", "100.00").model_dump(mode="json")) == L1_FINGERPRINT
    assert adjustment_request("acme", "L1", "WRITE_OFF", SETTLEMENT, Decimal("2"), "short payment") == {
        "key": "recon-acme-L1", "settlement_id": SETTLEMENT, "type": "WRITE_OFF", "amount": "2.00",
        "reason": "short payment", "reference": "L1"}


def test_the_triage_agent_state_fields(table, feed, monkeypatch):
    service = _service(table, feed)
    real, seen = service.agent.run, []

    def run(state, *args, **kwargs):
        seen.append((set(state), kwargs))
        return real(state, *args, **kwargs)

    monkeypatch.setattr(service.agent, "run", run)
    service.reconcile(line("L2", "55.00"))
    assert seen == [({"tenant_id", "kind", "detail", "line", "candidates"},
                     {"tenant_id": "acme", "idempotency_key": "L2"})]


def test_records_stored_before_a_change_are_read_and_completed(table, feed):
    """An open exception waiting for approval and a finished claim, written out as earlier versions
    stored them: accept() completes the first, and a redelivery replays the second."""
    proposal = {"action": "MATCH_WITH_WRITE_OFF", "settlement_ids": [SETTLEMENT], "rationale": "short payment"}
    line_fields = {"line_id": "L1", "bank_txn_id": "TXN-L1", "value_date": "2026-11-03", "amount": "100.00",
                   "currency": "EUR", "counterparty_account": ACCOUNT, "reference": None}
    table.put_item(Item={"pk": f"OPEN#acme#{ACCOUNT}", "sk": f"ITEM#{SETTLEMENT}", "settlement_id": SETTLEMENT,
                         "account": ACCOUNT, "amount": "102.00", "currency": "EUR",
                         "settled_at": "2026-11-02T09:00:00Z", "status": "OPEN", "version": 0})
    table.put_item(Item={"pk": "LINE#acme", "sk": "L1", "status": "EXCEPTION", **line_fields})
    table.put_item(Item={"pk": "EXC#acme", "sk": "L1", "line_id": "L1", "kind": "UNMATCHED", "detail": "short",
                         "candidates": [], "duplicate_of": None, "agent_proposal": proposal,
                         "agent_proposal_valid": True, "validation_reason": "within the limit",
                         "proposal": proposal, "status": "OPEN", "resolution": None, "ledger_request": None,
                         "ledger_status": None, "ledger_detail": None, "ledger_adjustment_id": None})
    table.put_item(Item={"pk": "E2A#IDEM#acme#L1", "sk": "idem", "write_id": "w1", "state": "SUCCEEDED",
                         "owner": "earlier", "lease_until": 1, "fp": L1_FINGERPRINT,
                         "result": '{"line_id":"L1","status":"EXCEPTION","kind":"UNMATCHED","physical_success":true}'})
    service = _service(table, feed)

    assert service.reconcile(line("L1", "100.00")) == {
        "line_id": "L1", "status": "ALREADY_RECEIVED",
        "outcome": {"line_id": "L1", "status": "EXCEPTION", "kind": "UNMATCHED"}}
    accepted = service.accept("L1")
    assert (accepted["status"], accepted["resolution"]) == ("RESOLVED", "MATCH_WITH_WRITE_OFF (write-off 2.00)")
    assert service.repo.get_open_item(TENANT, ACCOUNT, SETTLEMENT).status == "MATCHED"
    assert service.repo.get_exception(TENANT, "L1").ledger_request["key"] == "recon-acme-L1"


class _Document:
    def __init__(self, path, written):
        self.path, self.written = path, written
        self.exists = False

    def create(self, document_fields):
        self.written[self.path] = set(document_fields)

    def set(self, document_fields, merge=False):
        self.written.setdefault(self.path, set()).update(document_fields)

    def get(self):
        self.written.setdefault(self.path, set())
        return self


class _Client:
    """Records the collection, the document id and the field names a repository writes."""
    def __init__(self):
        self.written = {}

    def collection(self, name):
        client = self

        class _Collection:
            def document(self, document_id):
                return _Document(f"{name}/{document_id}", client.written)

        return _Collection()


def test_firestore_collections_document_ids_and_fields(table, feed):
    service = _service(table, feed)
    feed.completed("S1", "100.00")
    service.poll_settlements()
    service.reconcile(line("L2", "55.00"))
    client = _Client()
    repo = FirestoreReconRepository(client)

    repo.add_open_item("acme", service.repo.open_items("acme", ACCOUNT, "EUR")[0])
    repo.add_line("acme", line("L/2", "55.00"))
    repo.set_line_status("acme", "L/2", "EXCEPTION")
    repo.put_exception("acme", service.repo.get_exception("acme", "L2"))
    repo.get_cursor("acme")

    assert client.written == {
        f"recon_open/acme#ACC-PAYEE-1#{SETTLEMENT}": {"tenant"} | OPEN_ITEM_FIELDS,
        "recon_lines/acme#L%2F2": {"tenant", "status"} | LINE_FIELDS,
        "recon_exceptions/acme#L2": {"tenant"} | CASE_FIELDS,
        "recon_cursors/acme#settlement-feed": set()}
