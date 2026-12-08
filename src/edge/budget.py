"""Edge feasibility arithmetic: CPU duty cycle, tolerable slowdown, uplink bytes.

Turns a measured per-call latency into the questions a meter engineer asks:
how much of the CPU does this consume per day, how much slower can the target
CPU be before it exceeds a stated budget, and how many bytes go on the wire.

These are first-order models. They assume one encryption call per reporting
interval and ignore key generation, radio time and idle power.
"""

from __future__ import annotations

SECONDS_PER_DAY = 86_400


def cpu_seconds_per_day(mean_ms: float, calls_per_day: int) -> float:
    if mean_ms < 0 or calls_per_day < 0:
        raise ValueError("mean_ms and calls_per_day must be non-negative")
    return mean_ms / 1000.0 * calls_per_day


def duty_cycle_pct(mean_ms: float, calls_per_day: int) -> float:
    """Percent of one core busy with this operation, averaged over a day."""

    return 100.0 * cpu_seconds_per_day(mean_ms, calls_per_day) / SECONDS_PER_DAY


def tolerable_slowdown(mean_ms: float, calls_per_day: int, budget_pct: float = 1.0) -> float:
    """How many times slower the target CPU may be before duty exceeds budget.

    Values below 1 mean the workload already exceeds the budget on the
    reference machine.
    """

    duty = duty_cycle_pct(mean_ms, calls_per_day)
    if budget_pct <= 0:
        raise ValueError("budget_pct must be positive")
    return float("inf") if duty == 0 else budget_pct / duty


def max_calls_per_day(mean_ms: float, slowdown: float = 1.0, budget_pct: float = 1.0) -> int:
    """Largest reporting rate that stays inside the duty budget at a slowdown."""

    if mean_ms <= 0 or slowdown <= 0:
        raise ValueError("mean_ms and slowdown must be positive")
    return int(budget_pct / 100.0 * SECONDS_PER_DAY / (mean_ms / 1000.0 * slowdown))


def uplink_bytes_per_day(ciphertext_bytes: int, calls_per_day: int) -> int:
    return ciphertext_bytes * calls_per_day


def ciphertext_sizes(readings: int = 50) -> list[dict]:
    """Serialized ciphertext sizes for ``readings`` values, per scheme.

    Sizes are device independent. TenSEAL rows are omitted when it is not
    installed.
    """

    from src.fhe import paillier_scheme as paillier

    rows: list[dict] = []
    raw = readings * 8
    for bits in paillier.DEFAULT_PAILLIER_KEY_SIZES:
        per = paillier.ciphertext_expansion(bits).ciphertext_bytes
        rows.append({"scheme": "Paillier", "mode": f"PHE-{bits}", "bytes": per * readings,
                     "bytes_per_reading": per, "raw_bytes": raw})
    try:
        from src.fhe import bfv_scheme, ckks_scheme
    except ImportError:
        return _with_ratio(rows)

    values = list(range(readings))
    for degree in bfv_scheme.DEFAULT_BFV_POLY_DEGREES:
        ctx = bfv_scheme.create_bfv_context(degree)
        size = len(bfv_scheme.encrypt_integers(ctx, values).serialize())
        rows.append({"scheme": "BFV", "mode": f"poly-{degree}", "bytes": size,
                     "bytes_per_reading": size / readings, "raw_bytes": raw})
    for cfg in ckks_scheme.DEFAULT_CKKS_CONFIGS:
        ctx = ckks_scheme.create_ckks_context(cfg)
        size = len(ckks_scheme.encrypt_floats(ctx, [float(v) for v in values]).serialize())
        rows.append({"scheme": "CKKS", "mode": cfg.name, "bytes": size,
                     "bytes_per_reading": size / readings, "raw_bytes": raw})
    return _with_ratio(rows)


def _with_ratio(rows: list[dict]) -> list[dict]:
    for row in rows:
        row["expansion_x"] = row["bytes"] / row["raw_bytes"]
    return rows


__all__ = [
    "SECONDS_PER_DAY",
    "ciphertext_sizes",
    "cpu_seconds_per_day",
    "duty_cycle_pct",
    "max_calls_per_day",
    "tolerable_slowdown",
    "uplink_bytes_per_day",
]
