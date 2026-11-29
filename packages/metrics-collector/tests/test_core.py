import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from metrics_collector import (
    AggregationError,
    CollectorError,
    MetricsCollector,
    UnknownSourceError,
)


@pytest.fixture
def collector():
    return MetricsCollector()


def test_record_and_latest(collector):
    sample = collector.record("cpu", "percent", 42.5)
    latest = collector.latest("cpu", "percent")
    assert latest is not None
    assert latest.value == 42.5
    assert latest.captured_at == sample.captured_at


def test_series_preserves_order(collector):
    class Clock:
        now = 0.0
        def __call__(self):
            self.now += 1
            return self.now

    timed = MetricsCollector(clock=Clock())
    for value in (10, 20, 30):
        timed.record("mem", "mb", value)
    values = [s.value for s in timed.series("mem", "mb")]
    assert values == [10.0, 20.0, 30.0]


def test_aggregate_statistics():
    collector = MetricsCollector()
    for value in (2, 4, 4, 4, 14):
        collector.record("latency", "ms", value)
    agg = collector.aggregate("latency", "ms")
    assert agg.count == 5
    assert agg.minimum == 2.0
    assert agg.maximum == 14.0
    assert agg.mean == pytest.approx(5.6)
    assert agg.median == 4.0
    assert agg.range == 12.0


def test_aggregate_without_samples_raises(collector):
    with pytest.raises(AggregationError):
        collector.aggregate("ghost", "key")


def test_stability_flag():
    stable = MetricsCollector()
    for value in (10, 10, 10):
        stable.record("steady", "load", value)
    assert stable.aggregate("steady", "load").is_stable

    volatile = MetricsCollector()
    for value in (-100, 100, -100, 100):
        volatile.record("wild", "load", value)
    assert not volatile.aggregate("wild", "load").is_stable


def test_source_collection_via_registered_callable(collector):
    readings = {"temperature": 55.0, "fan_rpm": 2200}
    collector.register_source("hardware", lambda: readings)
    written = collector.collect_from("hardware")
    assert written == 2
    assert collector.latest("hardware", "fan_rpm").value == 2200


def test_collect_all_sums_everything(collector):
    collector.register_source("a", lambda: {"x": 1})
    collector.register_source("b", lambda: {"y": 2, "z": 3})
    assert collector.collect_all() == 3


def test_unknown_source_rejected(collector):
    with pytest.raises(UnknownSourceError):
        collector.collect_from("nope")


def test_non_callable_source_rejected(collector):
    with pytest.raises(CollectorError):
        collector.register_source("bad", "not-callable")  # type: ignore[arg-type]


def test_non_numeric_reading_rejected(collector):
    collector.register_source("broken", lambda: {"value": "high"})
    with pytest.raises(AggregationError):
        collector.collect_from("broken")


def test_retention_bounds_memory():
    tiny = MetricsCollector(retention=5)
    for i in range(20):
        tiny.record("ring", "buffer", i)
    history = tiny.series("ring", "buffer")
    assert len(history) == 5
    assert [s.value for s in history] == [15, 16, 17, 18, 19]


def test_invalid_retention_rejected():
    with pytest.raises(CollectorError):
        MetricsCollector(retention=0)


def test_sample_as_dict_roundtrip(collector):
    payload = collector.record("api", "rps", 12.5).as_dict()
    assert payload["source"] == "api"
    assert payload["key"] == "rps"
    assert isinstance(payload["captured_at"], float)
