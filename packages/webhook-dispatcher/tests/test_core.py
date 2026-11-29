import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from webhook_dispatcher import (
    DeliveryStatus,
    Endpoint,
    SimulatedTransport,
    WebhookDispatcher,
    WebhookEvent,
    sign_payload,
    verify_signature,
)


@pytest.fixture
def transport():
    return SimulatedTransport()


@pytest.fixture
def endpoint():
    return Endpoint(url="https://hooks.example.com/ai",
                    secret="whsec_123", events=frozenset({"user.created"}))


def test_sign_and_verify_roundtrip():
    body = '{"a":1}'
    signature = sign_payload("secret", body)
    assert signature.startswith("sha256=")
    assert verify_signature("secret", body, signature)
    assert not verify_signature("secret", body, "sha256=deadbeef")
    assert not verify_signature("wrong", body, signature)


def test_event_gets_automatic_id():
    event = WebhookEvent(event_type="user.created", payload={"id": 7})
    again = WebhookEvent(event_type="user.created", payload={"id": 7})
    assert event.event_id and again.event_id
    assert event.event_id != again.event_id


def test_dispatch_delivers_to_matching_endpoint(transport, endpoint):
    dispatcher = WebhookDispatcher(transport=transport).subscribe(endpoint)
    event = WebhookEvent(event_type="user.created", payload={"name": "koor"})
    results = dispatcher.dispatch(event)
    assert len(results) == 1
    result = results[0]
    assert result.succeeded
    assert result.attempts == 1
    sent_url, sent_headers = transport.received[0]
    assert sent_url == endpoint.url
    assert sent_headers["X-Webhook-Id"] == event.event_id


def test_signature_header_is_correct(transport, endpoint):
    dispatcher = WebhookDispatcher(transport=transport).subscribe(endpoint)
    event = WebhookEvent(event_type="user.created", payload={})
    dispatcher.dispatch(event)
    _url, headers = transport.received[0]
    body = event.serialized()
    assert verify_signature(endpoint.secret, body, headers["X-Webhook-Signature"])


def test_non_subscribed_event_no_delivery(transport, endpoint):
    dispatcher = WebhookDispatcher(transport=transport).subscribe(endpoint)
    results = dispatcher.dispatch(
        WebhookEvent(event_type="invoice.paid", payload={})
    )
    assert results == []
    assert transport.received == []


def test_multiple_endpoints_fanout(transport):
    dispatcher = WebhookDispatcher(transport=transport)
    dispatcher.subscribe(Endpoint(url="https://a.example/hook", secret="s1",
                                  events=frozenset({"order.placed"})))
    dispatcher.subscribe(Endpoint(url="https://b.example/hook", secret="s2",
                                  events=frozenset({"order.placed", "order.paid"})))
    results = dispatcher.dispatch(WebhookEvent("order.placed", {"total": 5}))
    assert {r.endpoint_url for r in results} == {
        "https://a.example/hook", "https://b.example/hook",
    }


def test_retry_until_success(endpoint):
    transport = SimulatedTransport(fail_times=2)
    dispatcher = WebhookDispatcher(transport=transport).subscribe(endpoint)
    result = dispatcher.dispatch(WebhookEvent("user.created", {}))[0]
    assert result.succeeded
    assert result.attempts == 3
    assert len(transport.received) == 3


def test_failure_after_max_retries(endpoint):
    transport = SimulatedTransport(status_code=500)
    dispatcher = WebhookDispatcher(transport=transport).subscribe(endpoint)
    result = dispatcher.dispatch(WebhookEvent("user.created", {}))[0]
    assert result.status is DeliveryStatus.FAILED
    assert result.attempts == endpoint.max_retries + 1


def test_disabled_endpoints_skipped(transport, endpoint):
    disabled = Endpoint(url="https://off.example/x", secret="s",
                        events=frozenset({"user.created"}), enabled=False)
    dispatcher = (WebhookDispatcher(transport=transport)
                  .subscribe(endpoint).subscribe(disabled))
    results = dispatcher.dispatch(WebhookEvent("user.created", {}))
    assert len(results) == 1


def test_invalid_url_rejected(transport):
    bad = Endpoint(url="ftp://not-http", secret="s", events=frozenset({"x"}))
    with pytest.raises(Exception):
        WebhookDispatcher(transport=transport).subscribe(bad)


def test_replay_failed_recovers(endpoint):
    transport = SimulatedTransport(fail_times=99)
    dispatcher = WebhookDispatcher(transport=transport).subscribe(endpoint)
    failed = dispatcher.dispatch(WebhookEvent("user.created", {}))[0]
    assert failed.status is DeliveryStatus.FAILED
    transport.fail_remaining = 0
    replayed = dispatcher.replay_failed()
    assert replayed[0].succeeded
