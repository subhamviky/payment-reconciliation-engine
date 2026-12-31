"""BR-14, AC-19: a run over several items finishes the others and reports the ones that failed."""
from fastapi.testclient import TestClient

from conftest import ACCOUNT, TENANT, line, sid
from reconciliation_service import lambda_entry
from reconciliation_service.main import build_app


def poison(feed, position):
    """Make one event of the page unreadable and return its id."""
    feed.events[position]["settlement"]["amount"] = "not-a-number"
    return feed.events[position]["event_id"]


def open_items(service):
    return {name for name in ("S1", "S2", "S3")
            if service.repo.get_open_item(TENANT, ACCOUNT, sid(name)) is not None}


def test_one_bad_event_does_not_stop_the_others_and_is_read_again(service, feed):
    for name in ("S1", "S2", "S3"):
        feed.completed(name, "100.00")
    key = poison(feed, 1)
    result = service.poll_settlements()
    assert (result.data, result.failed_keys) == (2, (key,))
    assert result.messages == (f"settlement event {key} not ingested: InvalidOperation",)
    assert open_items(service) == {"S1", "S3"} and service.repo.get_cursor(TENANT) == 0
    feed.events[1]["settlement"]["amount"] = "100.00"              # the producer is fixed
    result = service.poll_settlements()
    assert (result.data, result.failed_keys) == (1, ())
    assert open_items(service) == {"S1", "S2", "S3"} and service.repo.get_cursor(TENANT) == 3


def test_an_item_without_an_event_is_reported_by_its_sequence(service, feed, monkeypatch):
    monkeypatch.setattr(feed, "events_after", lambda tenant, after: {"events": [{"sequence": 7}],
                                                                     "next_after_sequence": 7})
    assert service.poll_settlements().failed_keys == ("sequence:7",)
    assert service.repo.get_cursor(TENANT) == 0


class OneLineFails:
    """A ledger that is down while the lines are accepted and then cannot post L1."""

    def __init__(self):
        self.down = True

    def post_adjustment(self, tenant_id, request):
        if self.down:
            return {"outcome": "PENDING", "detail": "connection refused"}
        if request["reference"] == "L1":
            raise ValueError("an answer that cannot be read")
        return {"outcome": "POSTED", "adjustment_id": "adj-2", "detail": "ok"}


def test_one_failed_posting_does_not_stop_the_others_and_stays_pending(service, feed):
    service.ledger = OneLineFails()
    for name, line_id, amount in (("S1", "L1", "250.00"), ("S2", "L2", "300.00")):
        feed.completed(name, amount)
        service.poll_settlements()
        service.reconcile(line(line_id, f"{float(amount) - 2.50:.2f}"))
        service.accept(line_id)
    service.ledger.down = False
    result = service.retry_ledger_postings()
    assert (result.data, result.failed_keys) == (1, ("L1",))
    assert result.messages == ("ledger posting of line L1 failed: ValueError",)
    assert service.repo.get_exception(TENANT, "L1").ledger_status == "PENDING"
    assert service.repo.get_exception(TENANT, "L2").ledger_status == "POSTED"


def test_the_routes_and_the_schedule_report_the_failures_only_when_there_are_any(service, feed, monkeypatch):
    feed.completed("S1", "100.00")
    feed.completed("S2", "100.00")
    key = poison(feed, 0)
    message = f"settlement event {key} not ingested: InvalidOperation"
    client = TestClient(build_app(service))
    assert client.post("/api/v1/settlements/poll").json() == \
        {"ingested": 1, "failed_keys": [key], "messages": [message]}
    assert client.post("/api/v1/ledger/retry").json() == {"posted": 0}
    monkeypatch.delenv("QUEUE_URL", raising=False)
    original = lambda_entry.app.state.recon_service    # by hand: monkeypatch would delete a State attribute
    lambda_entry.app.state.recon_service = service
    try:
        report = lambda_entry.handler({"source": "aws.events", "detail-type": "Scheduled Event"}, None)
    finally:
        lambda_entry.app.state.recon_service = original
    assert report == {"ingested": 0, "ledger_posted": 0,
                      "ingest_failures": {"failed_keys": [key], "messages": [message]}}
