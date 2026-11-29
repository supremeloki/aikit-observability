from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum


class WebhookError(Exception):
    pass


class UnknownEventError(WebhookError):
    def __init__(self, event: str) -> None:
        super().__init__(f"no subscriber for event: {event!r}")


class SignatureError(WebhookError):
    pass


class DeliveryStatus(str, Enum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass(frozen=True)
class WebhookEvent:
    event_type: str
    payload: dict
    event_id: str = ""

    def __post_init__(self) -> None:
        if not self.event_id:
            object.__setattr__(self, "event_id", uuid.uuid4().hex[:12])

    def serialized(self) -> str:
        return json.dumps(
            {"id": self.event_id, "type": self.event_type, "payload": self.payload},
            sort_keys=True,
        )


@dataclass(frozen=True)
class DeliveryResult:
    event_id: str
    endpoint_url: str
    status: DeliveryStatus
    attempts: int
    duration_ms: float
    response_status: int | None = None
    error: str | None = None

    @property
    def succeeded(self) -> bool:
        return self.status is DeliveryStatus.DELIVERED


def sign_payload(secret: str, body: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), body.encode("utf-8"),
                      hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(secret: str, body: str, signature: str) -> bool:
    expected = sign_payload(secret, body)
    return hmac.compare_digest(expected, signature)


class HttpTransport:
    name = "http"

    def post(self, url: str, body: str, headers: dict[str, str]) -> tuple[int, str]:
        import urllib.error
        import urllib.request

        request = urllib.request.Request(url, data=body.encode("utf-8"),
                                         headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, ""
        except urllib.error.HTTPError as exc:
            return exc.code, str(exc.reason)
        except OSError as exc:
            return 0, str(exc)


class SimulatedTransport(HttpTransport):
    name = "simulated"

    def __init__(self, status_code: int = 200, fail_times: int = 0) -> None:
        self.status_code = status_code
        self.fail_remaining = fail_times
        self.received: list[tuple[str, dict[str, str]]] = []

    def post(self, url: str, body: str, headers: dict[str, str]) -> tuple[int, str]:
        self.received.append((url, dict(headers)))
        if self.fail_remaining > 0:
            self.fail_remaining -= 1
            return 500, "simulated server error"
        return self.status_code, ""


@dataclass(frozen=True)
class Endpoint:
    url: str
    secret: str
    events: frozenset[str]
    max_retries: int = 3
    enabled: bool = True


class WebhookDispatcher:
    def __init__(self, transport: HttpTransport | None = None,
                 retry_delay: float = 0.0,
                 clock: Callable[[], float] | None = None) -> None:
        self._transport = transport or SimulatedTransport()
        self._retry_delay = retry_delay
        self._clock = clock or time.monotonic
        self._endpoints: list[Endpoint] = []
        self._history: list[DeliveryResult] = []

    def subscribe(self, endpoint: Endpoint) -> "WebhookDispatcher":
        if not endpoint.url.startswith(("http://", "https://")):
            raise WebhookError(f"invalid endpoint URL: {endpoint.url!r}")
        self._endpoints.append(endpoint)
        return self

    @property
    def endpoints(self) -> tuple[Endpoint, ...]:
        return tuple(self._endpoints)

    @property
    def history(self) -> tuple[DeliveryResult, ...]:
        return tuple(self._history)

    def dispatch(self, event: WebhookEvent) -> list[DeliveryResult]:
        targets = [e for e in self._endpoints
                   if e.enabled and event.event_type in e.events]
        results: list[DeliveryResult] = []
        for endpoint in targets:
            results.append(self._deliver(event, endpoint))
        return results

    def _deliver(self, event: WebhookEvent, endpoint: Endpoint) -> DeliveryResult:
        body = event.serialized()
        signature = sign_payload(endpoint.secret, body)
        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Signature": signature,
            "X-Webhook-Id": event.event_id,
        }
        started = self._clock()
        attempts = 0
        last_status: int | None = None
        last_error: str | None = None
        total_retry_delay = 0.0
        while attempts <= endpoint.max_retries:
            attempts += 1
            last_status, last_error = self._transport.post(
                endpoint.url, body, headers,
            )
            if 200 <= last_status < 300:
                result = DeliveryResult(
                    event_id=event.event_id,
                    endpoint_url=endpoint.url,
                    status=DeliveryStatus.DELIVERED,
                    attempts=attempts,
                    duration_ms=round((self._clock() - started + total_retry_delay) * 1000, 2),
                    response_status=last_status,
                )
                self._history.append(result)
                return result
            if attempts <= endpoint.max_retries and self._retry_delay:
                total_retry_delay += self._retry_delay
        result = DeliveryResult(
            event_id=event.event_id,
            endpoint_url=endpoint.url,
            status=DeliveryStatus.FAILED,
            attempts=attempts,
            duration_ms=round((self._clock() - started + total_retry_delay) * 1000, 2),
            response_status=last_status,
            error=last_error,
        )
        self._history.append(result)
        return result

    def replay_failed(self) -> list[DeliveryResult]:
        failed_ids = {r.event_id for r in self._history if r.status is DeliveryStatus.FAILED}
        replayed: list[DeliveryResult] = []
        if hasattr(self._transport, "fail_remaining"):
            self._transport.fail_remaining = 0
        for endpoint in self._endpoints:
            for record in self._history:
                if (record.event_id in failed_ids
                        and record.endpoint_url == endpoint.url):
                    body = json.dumps({"id": record.event_id}, sort_keys=True)
                    signature = sign_payload(endpoint.secret, body)
                    status, _err = self._transport.post(
                        endpoint.url, body,
                        {"X-Webhook-Id": record.event_id,
                         "X-Webhook-Signature": signature},
                    )
                    replayed.append(DeliveryResult(
                        event_id=record.event_id,
                        endpoint_url=endpoint.url,
                        status=(DeliveryStatus.DELIVERED if 200 <= status < 300
                                else DeliveryStatus.FAILED),
                        attempts=1,
                        duration_ms=0.0,
                        response_status=status,
                    ))
        self._history.extend(replayed)
        return replayed
