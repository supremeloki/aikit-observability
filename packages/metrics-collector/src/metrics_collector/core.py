from __future__ import annotations

import statistics
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Sequence


class CollectorError(Exception):
    pass


class UnknownSourceError(CollectorError):
    def __init__(self, source: str) -> None:
        super().__init__(f"unknown metric source: {source!r}")


class AggregationError(CollectorError):
    pass


@dataclass(frozen=True)
class Sample:
    source: str
    key: str
    value: float
    captured_at: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "key": self.key,
            "value": self.value,
            "captured_at": self.captured_at,
        }


@dataclass(frozen=True)
class AggregatedMetric:
    source: str
    key: str
    count: int
    minimum: float
    maximum: float
    mean: float
    median: float
    stddev: float

    @property
    def range(self) -> float:
        return round(self.maximum - self.minimum, 6)

    @property
    def is_stable(self) -> bool:
        return self.stddev <= (abs(self.mean) * 0.5 + 1e-9)


MetricSource = Callable[[], dict[str, float]]


class MetricsCollector:
    def __init__(self, retention: int = 1000,
                 clock: Callable[[], float] | None = None) -> None:
        if retention < 1:
            raise CollectorError("retention must be >= 1")
        self._retention = retention
        self._clock = clock or time.time
        self._samples: dict[tuple[str, str], list[Sample]] = defaultdict(list)
        self._sources: dict[str, MetricSource] = {}

    def register_source(self, name: str, source_fn: MetricSource) -> "MetricsCollector":
        if not callable(source_fn):
            raise CollectorError(f"source {name!r} must be callable")
        self._sources[name] = source_fn
        return self

    def collect_from(self, source_name: str) -> int:
        source_fn = self._require_source(source_name)
        readings = source_fn()
        now = self._clock()
        written = 0
        for key, value in readings.items():
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise AggregationError(
                    f"source {source_name!r} returned non-numeric value for {key!r}"
                )
            self._append(Sample(source=source_name, key=key,
                                value=float(value), captured_at=now))
            written += 1
        return written

    def collect_all(self) -> int:
        total = 0
        for name in sorted(self._sources):
            total += self.collect_from(name)
        return total

    def record(self, source: str, key: str, value: float) -> Sample:
        sample = Sample(source=source, key=key, value=float(value),
                        captured_at=self._clock())
        self._append(sample)
        return sample

    def series(self, source: str, key: str) -> list[Sample]:
        return list(self._samples.get((source, key), []))

    def latest(self, source: str, key: str) -> Sample | None:
        history = self.series(source, key)
        return history[-1] if history else None

    def aggregate(self, source: str, key: str) -> AggregatedMetric:
        samples = self.series(source, key)
        if not samples:
            raise AggregationError(f"no samples for {source}.{key}")
        values = [s.value for s in samples]
        count = len(values)
        mean = sum(values) / count
        variance = sum((v - mean) ** 2 for v in values) / count
        return AggregatedMetric(
            source=source, key=key, count=count,
            minimum=min(values), maximum=max(values),
            mean=round(mean, 6),
            median=round(statistics.median(values), 6),
            stddev=round(math_sqrt(variance), 6),
        )

    def _append(self, sample: Sample) -> None:
        bucket = self._samples[(sample.source, sample.key)]
        bucket.append(sample)
        if len(bucket) > self._retention:
            del bucket[: len(bucket) - self._retention]

    def _require_source(self, source_name: str) -> MetricSource:
        source_fn = self._sources.get(source_name)
        if source_fn is None:
            raise UnknownSourceError(source_name)
        return source_fn


def math_sqrt(value: float) -> float:
    import math as _math

    return _math.sqrt(max(0.0, value))
