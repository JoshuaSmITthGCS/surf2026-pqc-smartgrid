import pytest

from src.smartgrid import workloads as w


def test_dataset_has_required_columns_and_rows(telemetry):
    assert set(w.REQUIRED_COLUMNS) <= set(telemetry.columns)
    assert len(telemetry) == 50_000


def test_dataset_summary_reports_clean_data(telemetry):
    summary = w.summarize_smart_grid_dataset(telemetry)
    assert summary.rows == 50_000
    assert summary.columns == 16


@pytest.mark.parametrize("size", [1, 64, 513, 4096])
def test_payloads_are_exact_size_and_deterministic(telemetry, size):
    first = w.payload_from_dataset(telemetry, size)
    assert len(first) == size
    assert first == w.payload_from_dataset(telemetry, size)


def test_build_payloads_keys_match_sizes(telemetry):
    payloads = w.build_payloads(telemetry, (64, 1024))
    assert {k: len(v) for k, v in payloads.items()} == {64: 64, 1024: 1024}


def test_pi_reading_loader_scales_kw_to_wh():
    from scripts.run_pi_benchmarks import load_readings

    ints, floats = load_readings(10, 0)
    assert len(ints) == len(floats) == 10
    assert all(i == round(f * 1000) for i, f in zip(ints, floats))
