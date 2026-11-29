# metrics-collector

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A metrics aggregation collector: register callable sources, capture numeric readings with retention bounds, and summarize each series as min/max/mean/median/stddev — the sampling layer under any monitoring stack.

## 🚀 Overview

Monitoring starts with *collecting* numbers reliably. `metrics-collector` registers named sources (any callable returning a `{key: value}` dict), captures readings with timestamps from an injectable clock, enforces non-numeric rejection at the boundary, and keeps per-series ring buffers bounded by `retention`. Every series aggregates into a frozen `AggregatedMetric` — including an `is_stable` flag that flags series whose standard deviation dwarfs their mean.

## ✨ Features

- **Callable sources:** `register_source("hardware", probe_fn)`; `collect_from` / `collect_all`
- **Boundary validation:** non-callable sources and non-numeric readings raise typed errors
- **Ring-buffer retention:** old samples evicted beyond `retention` — memory bounded forever
- **Aggregation:** count/min/max/mean/median/stddev/range per series
- **Stability detection:** stddev > 50% of mean flags unstable series
- **Injectable clock:** deterministic time in tests
- **Zero dependencies**

## 🚧 Structure

```
metrics-collector/
├── src/metrics_collector/
│   ├── __init__.py
│   └── core.py
├── tests/
│   └── test_core.py
├── README.md
└── pyproject.toml
```

## 📦 Installation

```bash
git clone https://github.com/supremeloki/metrics-collector.git
cd metrics-collector
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

## 📋 Requirements

- Python 3.11+
- No runtime dependencies

## 🏃 Quick Start

```python
import psutil
from metrics_collector import MetricsCollector

collector = MetricsCollector(retention=500)
collector.register_source(
    "system",
    lambda: {
        "cpu_percent": psutil.cpu_percent(),
        "memory_mb": psutil.virtual_memory().used / 1e6,
    },
)

collector.collect_all()
summary = collector.aggregate("system", "cpu_percent")
print(summary.mean, summary.is_stable)
```

## 🔧 Error Handling

```text
CollectorError
├── UnknownSourceError    # collect_from on unregistered source
└── AggregationError      # empty series or non-numeric readings
```

## 🧪 Testing

```bash
pytest tests/ -v
```

## 📝 Code Quality

- Full type hints (`X | None` style), frozen samples/aggregates
- Zero comments — names carry the meaning
- Retention eviction verified against exact expected windows

## 📄 License

MIT — see [LICENSE](LICENSE).

## 👤 Author

**Kooroush Masoumi** - [kooroushmasoumi@gmail.com](mailto:kooroushmasoumi@gmail.com)

---

⭐ Star this repo if you find it useful!
