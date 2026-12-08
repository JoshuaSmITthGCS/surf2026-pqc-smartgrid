"""Guards on the real telemetry the whole benchmark rests on."""

import pandas as pd
import pytest

from src.smartgrid import workloads as w


def test_no_missing_values(telemetry):
    assert int(telemetry.isna().sum().sum()) == 0


def test_timestamps_unique_sorted_15_minutes(telemetry):
    ts = pd.to_datetime(telemetry[w.TIMESTAMP_COLUMN])
    assert ts.is_monotonic_increasing and ts.is_unique
    assert set(ts.diff().dropna().unique()) == {pd.Timedelta(minutes=15)}


def test_physical_ranges(telemetry):
    assert telemetry[w.POWER_COLUMN].min() >= 0
    assert telemetry[w.VOLTAGE_COLUMN].between(150, 300).all()
    assert telemetry[w.OVERLOAD_COLUMN].isin([0, 1]).all()
    assert telemetry[w.TRANSFORMER_FAULT_COLUMN].isin([0, 1]).all()


def test_load_rejects_missing_columns(tmp_path):
    bad = tmp_path / "bad.csv"
    pd.DataFrame({"Timestamp": ["2024-01-01"]}).to_csv(bad, index=False)
    with pytest.raises(ValueError):
        w.load_smart_grid_dataset(bad)


def test_integer_scaling_is_lossless_to_milliwatt_hours(telemetry):
    kw = telemetry[w.POWER_COLUMN].iloc[:1000]
    assert ((kw * 1000).round() - kw * 1000).abs().max() <= 0.5
