# webhook-dispatcher

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Outbound webhook delivery: HMAC-signed payloads, per-endpoint subscriptions with event filters, automatic retry with attempt tracking, fan-out to multiple endpoints, and failed-delivery replay.

## 🚀 Overview

Webhooks that silently vanish erode trust in your system. `webhook-dispatcher` makes every delivery explicit: payloads are serialized deterministically and **signed with HMAC-SHA256** (`X-Webhook-Signature`), endpoints subscribe to specific event types, failures retry up to each endpoint's budget with full attempt records, and anything still failing lands in history for one-call replay.

## ✨ Features

- **HMAC signatures:** `sha256=` prefixed, verified with constant-time comparison
- **Event filtering:** endpoints receive only their subscribed event types
- **Fan-out:** one event → every matching endpoint, independent results
- **Retry per endpoint:** `max_retries` with attempt counts and durations recorded
- **Replay:** `replay_failed()` re-attempts every failed delivery
- **Dual transport:** real HTTP via urllib; `SimulatedTransport` with injectable failure for tests
- **Delivery history:** every result (delivered/failed) retained with response status
- **Zero dependencies**

## 🚧 Structure

```
webhook-dispatcher/
├── src/webhook_dispatcher/
│   ├── __init__.py
│   └── core.py
├── tests/
│   └── test_core.py
├── README.md
└── pyproject.toml
```

## 📦 Installation

```bash
git clone https://github.com/supremeloki/webhook-dispatcher.git
cd webhook-dispatcher
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

## 📋 Requirements

- Python 3.11+
- No runtime dependencies

## 🏃 Quick Start

```python
from webhook_dispatcher import Endpoint, WebhookDispatcher, WebhookEvent

dispatcher = WebhookDispatcher()
dispatcher.subscribe(Endpoint(
    url="https://hooks.example.com/ai",
    secret="whsec_123",
    events=frozenset({"user.created", "order.placed"}),
))

results = dispatcher.dispatch(WebhookEvent("user.created", {"name": "koor"}))
print(results[0].status, results[0].attempts)

if any(not r.succeeded for r in results):
    dispatcher.replay_failed()
```

## 🔧 Error Handling

```text
WebhookError          # invalid endpoint URL scheme
SignatureError        # signature verification mismatch
```

Failed deliveries are data on the result object — the dispatcher keeps running.

## 🧪 Testing

```bash
pytest tests/ -v
```

## 📝 Code Quality

- Full type hints (`X | None` style), frozen events/results/endpoints
- Zero comments — names carry the meaning
- Signature round-trip, retry curves, and replay recovery covered against an injectable transport

## 📄 License

MIT — see [LICENSE](LICENSE).

## 👤 Author

**Kooroush Masoumi** - [kooroushmasoumi@gmail.com](mailto:kooroushmasoumi@gmail.com)

---

⭐ Star this repo if you find it useful!
