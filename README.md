# aikit-observability

Metrics, structured logging, tracing and outbound webhooks for AI services.

6 packages, one repository, one CI, one license. Every package keeps its own `src/` layout, its own tests and its own `pyproject.toml`, so any of them still installs and runs on its own. Importing them side by side is the first step: shared helpers and a common release come next.

Why one repo instead of 6: a dozen separate repositories of one module each gave no shared tests, no CI and no release. Side by side, the suite runs in one job and a change in one package can be tested against the rest.

## Packages

| Package | What it does | Python LOC | Tests |
|---|---|---:|---|
| [`logging-framework-lite`](packages/logging-framework-lite) | Structured logging setup in one call: JSON or plain output, console + file handlers, bound context fields, and config validation that fails fast on ty | 231 | pass |
| [`metrics-collector`](packages/metrics-collector) | A metrics aggregation collector: register callable sources, capture numeric readings with retention bounds, and summarize each series as min/max/mean/ | 284 | pass |
| [`observability-kit`](packages/observability-kit) | An observability toolkit: context-managed tracing with error capture, counters/gauges/histograms with percentile snapshots, and threshold alert rules  | 327 | pass |
| [`simple-metrics-collector`](packages/simple-metrics-collector) | In-process metrics: monotonic counters, timestamped gauges, and histograms with percentile statistics (p50/p95/p99) — Prometheus-style semantics with  | 319 | pass |
| [`structured-logging-kit`](packages/structured-logging-kit) | Structured JSON logging for AI services: level filtering, bound context, automatic secret redaction, timed blocks with slow-warning thresholds, and pl | 364 | pass |
| [`webhook-dispatcher`](packages/webhook-dispatcher) | Outbound webhook delivery: HMAC-signed payloads, per-endpoint subscriptions with event filters, automatic retry with attempt tracking, fan-out to mult | 379 | pass |

## Run everything

```bash
make test
```

## Run one package

```bash
PYTHONPATH=packages/<name>/src python -m pytest -q packages/<name>/tests
```

## Layout

```
packages/<name>/
  pyproject.toml
  README.md
  src/<package>/
  tests/
```

Local suite at merge time: 6 of 6 packages passing on Python 3.15, Windows.

Every package is dependency-light on purpose: the standard library carries most of it, and `duckdb` is the only heavier one.

## License

MIT, see [LICENSE](LICENSE).
