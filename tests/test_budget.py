import pytest

from src.edge import budget as b


def test_duty_cycle_and_cpu_seconds():
    assert b.cpu_seconds_per_day(125.0, 96) == pytest.approx(12.0)
    assert b.duty_cycle_pct(125.0, 96) == pytest.approx(12.0 / 864.0)


def test_tolerable_slowdown_inverse_of_duty():
    duty = b.duty_cycle_pct(100.0, 1000)
    assert b.tolerable_slowdown(100.0, 1000, budget_pct=duty) == pytest.approx(1.0)
    assert b.tolerable_slowdown(100.0, 1000, budget_pct=2 * duty) == pytest.approx(2.0)


def test_max_calls_per_day_consistent_with_duty_budget():
    calls = b.max_calls_per_day(10.0, slowdown=4.0, budget_pct=1.0)
    assert b.duty_cycle_pct(10.0 * 4.0, calls) <= 1.0
    assert b.duty_cycle_pct(10.0 * 4.0, calls + 1) > 1.0 - 1e-9


@pytest.mark.parametrize("bad", [(-1, 5), (5, -1)])
def test_negative_inputs_rejected(bad):
    with pytest.raises(ValueError):
        b.cpu_seconds_per_day(*bad)


def test_zero_budget_rejected():
    with pytest.raises(ValueError):
        b.tolerable_slowdown(1.0, 10, budget_pct=0)


def test_uplink_bytes():
    assert b.uplink_bytes_per_day(512, 96) == 49_152


def test_ciphertext_size_ordering_matches_report():
    pytest.importorskip("tenseal")
    sizes = {(r["scheme"], r["mode"]): r["bytes"] for r in b.ciphertext_sizes(50)}
    assert 24_000 < sizes[("Paillier", "PHE-2048")] <= 25_600
    assert sizes[("Paillier", "PHE-3072")] > sizes[("Paillier", "PHE-2048")]
    assert sizes[("BFV", "poly-4096")] < sizes[("BFV", "poly-8192")] < sizes[("BFV", "poly-16384")]
    assert sizes[("Paillier", "PHE-2048")] < sizes[("CKKS", "balanced-8192")] < sizes[("BFV", "poly-8192")]
