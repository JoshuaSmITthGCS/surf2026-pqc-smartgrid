import csv

import pytest

from benchmarks.runner import CSV_FIELDS, BenchmarkRunner


def test_csv_schema_is_stable():
    assert CSV_FIELDS == ("scheme", "mode", "key_size", "payload_bytes", "device",
                          "operation", "mean_ms", "median_ms", "std_ms", "p95_ms", "timestamp")


def test_benchmark_exports_schema_conformant_row(runner, tmp_path):
    record = runner.benchmark(lambda: sum(range(100)), scheme="T", mode="m", key_size=1,
                              payload_bytes=8, operation="op", trials=5, warmup=1,
                              export_path="t.csv")
    rows = list(csv.DictReader((tmp_path / "t.csv").open()))
    assert tuple(rows[0].keys()) == CSV_FIELDS
    assert float(rows[0]["mean_ms"]) == pytest.approx(record.mean_ms, abs=1e-5)
    assert float(rows[0]["p95_ms"]) >= float(rows[0]["median_ms"]) - 1e-9


def test_export_appends_without_duplicate_header(runner, tmp_path):
    for _ in range(2):
        runner.benchmark(lambda: None, scheme="T", mode="m", key_size=1, payload_bytes=1,
                         operation="o", trials=2, warmup=0, export_path="a.csv")
    lines = (tmp_path / "a.csv").read_text().strip().splitlines()
    assert len(lines) == 3 and lines.count(",".join(CSV_FIELDS)) == 1


def test_device_label_override(tmp_path):
    assert BenchmarkRunner(results_dir=tmp_path, device_label="rpi4").device_label == "rpi4"


@pytest.mark.parametrize("kwargs", [{"trials": 0}, {"trials": 1, "warmup": -1}])
def test_invalid_trial_args_rejected(runner, kwargs):
    with pytest.raises(ValueError):
        runner.time_callable(lambda: None, **kwargs)


def test_single_sample_has_zero_std(runner):
    assert runner._summarize([1.5])[2] == 0.0
