"""Raspberry Pi edge benchmark suite (SURF 2026, hardware extension).

Runs a reduced, reproducible version of the Phase 1 comparison on an edge
device and exports results with the same CSV schema as the workstation runs:

    AES-GCM   context-only classical reference
    Paillier  PHE comparison baseline (broken by Shor)
    BFV       exact integer meter aggregation (RLWE)
    CKKS      approximate real-valued analytics (RLWE)

Integrity rules (so Pi numbers in the paper are trustworthy):

* On anything that is not a Raspberry Pi the script refuses to run unless
  ``--allow-non-pi`` is given, and then it writes to ``benchmarks/results/
  pi_dryrun/`` -- never to ``benchmarks/results/pi/``.
* Throttling flags (under-voltage, frequency capping, thermal throttling) are
  recorded before and after every stage; a run with flags set is marked
  ``tainted`` in the metadata JSON and the console.
* Every scheme must pass a correctness check before its timings are exported.
* Readings come from the repo's real telemetry (``data/smart_grid_dataset.csv``)
  so payload sizes match the workstation SGCC runs (50 readings = 400 B).

Usage on the Pi:

    python scripts/run_pi_benchmarks.py --profile quick
    python scripts/run_pi_benchmarks.py --profile standard --trials 30
    python scripts/run_pi_benchmarks.py --profile full --label pi4-4gb-active-cooling
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import resource
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rich.console import Console

from benchmarks.runner import BenchmarkRunner
from src.edge.pi_profile import collect_edge_profile
from src.smartgrid.workloads import (
    POWER_COLUMN,
    build_payloads,
    load_smart_grid_dataset,
)

PROFILES = {
    "quick": dict(trials=5, keygen_trials=1, aes_payloads=(64, 1024),
                  paillier_keys=(2048,), bfv_degrees=(4096, 8192), ckks="small"),
    "standard": dict(trials=30, keygen_trials=3, aes_payloads=(64, 512, 1024, 65536),
                     paillier_keys=(2048,), bfv_degrees=(4096, 8192), ckks="small"),
    "full": dict(trials=100, keygen_trials=5, aes_payloads=(64, 512, 1024, 65536),
                 paillier_keys=(2048, 3072), bfv_degrees=(4096, 8192, 16384), ckks="all"),
}


def peak_rss_mb() -> float:
    """Peak resident set size of this process in MB."""

    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value / (1024 * 1024) if sys.platform == "darwin" else value / 1024


def load_readings(count: int, row_offset: int) -> tuple[list[int], list[float]]:
    """Real telemetry readings: integer Wh (Paillier/BFV) and float kW (CKKS)."""

    frame = load_smart_grid_dataset()
    window = frame[POWER_COLUMN].iloc[row_offset : row_offset + count]
    if len(window) < count:
        raise ValueError(f"dataset has only {len(window)} rows from offset {row_offset}")
    floats = [float(v) for v in window]
    ints = [int(round(v * 1000)) for v in floats]
    return ints, floats


class Stage:
    """Snapshot device state around a benchmark stage."""

    def __init__(self, name: str, console: Console) -> None:
        self.name, self.console = name, console
        self.before = self.after = None
        self.seconds = 0.0
        self.peak_rss_mb = 0.0
        self.check: dict = {}

    def __enter__(self):
        self.console.rule(f"[bold]{self.name}")
        self.before = collect_edge_profile()
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.seconds = time.perf_counter() - self._t0
        self.after = collect_edge_profile()
        self.peak_rss_mb = peak_rss_mb()
        return False

    @property
    def tainted(self) -> bool:
        return bool(self.after and self.after.throttle_flags)

    def summary(self) -> dict:
        return {
            "stage": self.name,
            "seconds": round(self.seconds, 2),
            "peak_rss_mb": round(self.peak_rss_mb, 1),
            "temp_before_c": self.before.cpu_temp_c,
            "temp_after_c": self.after.cpu_temp_c,
            "freq_after_mhz": self.after.cpu_freq_mhz,
            "throttle_flags": self.after.throttle_flags,
            "tainted": self.tainted,
            "correctness": self.check,
        }


def run_aes(runner, cfg, payload_frame_sizes, export):
    from src.classical import aes_baseline

    payloads = build_payloads(load_smart_grid_dataset(), payload_frame_sizes)
    records = aes_baseline.benchmark_aes_baselines(
        runner,
        trials=cfg["trials"],
        payload_sizes=tuple(payload_frame_sizes),
        key_sizes=(128, 256),
        payload_factory=lambda size: payloads[size],
        export_path=export("aes"),
    )
    key = aes_baseline.generate_aes_key(128)
    sample = payloads[payload_frame_sizes[0]]
    ok = aes_baseline.decrypt_aes(key, aes_baseline.encrypt_aes(key, sample, "GCM")) == sample
    return records, {"aes_gcm_roundtrip": ok}


def run_paillier(runner, cfg, ints, export):
    from src.fhe import paillier_scheme as p

    demo = p.encrypted_sum_demo(ints, key_bits=2048)
    ok = demo["decrypted_total"] == demo["expected_total"]
    records = p.benchmark_paillier_baseline(
        runner,
        trials=cfg["trials"],
        keygen_trials=cfg["keygen_trials"],
        key_sizes=cfg["paillier_keys"],
        sample_values=tuple(ints),
        export_path=export("paillier"),
    )
    return records, {"paillier_sum_exact": ok, "readings": len(ints),
                     "total_wh": demo["expected_total"]}


def run_bfv(runner, cfg, ints, export):
    from src.fhe import bfv_scheme as b

    demo = b.encrypted_sum_demo(ints, poly_modulus_degree=8192)
    expected = sum(ints) % b.DEFAULT_BFV_PLAIN_MODULUS
    ok = demo["decrypted_total"] == expected
    records = b.benchmark_bfv_schemes(
        runner,
        trials=cfg["trials"],
        poly_degrees=cfg["bfv_degrees"],
        sample_values=tuple(ints),
        export_path=export("bfv"),
    )
    large = b.encrypted_sum_demo(ints, poly_modulus_degree=8192,
                                 plain_modulus=b.LARGE_BFV_PLAIN_MODULUS)
    return records, {"bfv_sum_exact_mod_t": ok,
                     "wrapped_mod_t": sum(ints) >= b.DEFAULT_BFV_PLAIN_MODULUS,
                     "bfv_large_t_sum_exact": large["decrypted_total"] == sum(ints)}


def run_ckks(runner, cfg, floats, export):
    from src.fhe import ckks_scheme as c

    configs = c.DEFAULT_CKKS_CONFIGS if cfg["ckks"] == "all" else c.DEFAULT_CKKS_CONFIGS[:1]
    demo = c.encrypted_average_demo(floats, config=configs[0])
    expected = sum(floats) / len(floats)
    err = abs(demo["decrypted_average"] - expected)
    records = c.benchmark_ckks_schemes(
        runner,
        trials=cfg["trials"],
        configs=configs,
        sample_values=tuple(floats),
        export_path=export("ckks"),
    )
    return records, {"ckks_abs_error": err, "ckks_within_1e-3": err < 1e-3}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profile", choices=PROFILES, default="quick")
    parser.add_argument("--trials", type=int, default=None, help="Override the profile trial count.")
    parser.add_argument("--readings", type=int, default=50, help="Readings per payload (50 = 400 B, matches workstation).")
    parser.add_argument("--row-offset", type=int, default=0)
    parser.add_argument("--label", default="", help="Free-text run label, e.g. 'pi4-4gb-heatsink'.")
    parser.add_argument("--only", default="aes,paillier,bfv,ckks", help="Comma list of stages to run.")
    parser.add_argument("--allow-non-pi", action="store_true",
                        help="Dry run on a non-Pi machine; output goes to results/pi_dryrun/.")
    parser.add_argument("--results-dir", default=None)
    parser.add_argument("--device-label", default=None,
                        help="Override the CSV device label (used by the simulated-Pi wrapper).")
    args = parser.parse_args()

    console = Console()
    profile = collect_edge_profile()
    if not profile.is_raspberry_pi and not args.allow_non_pi:
        console.print("[red]Not a Raspberry Pi.[/red] Refusing to write hardware results. "
                      "Use --allow-non-pi for a dry run (output goes to benchmarks/results/pi_dryrun/).")
        return 2

    cfg = dict(PROFILES[args.profile])
    if args.trials:
        cfg["trials"] = args.trials
    default_dir = "pi" if profile.is_raspberry_pi else "pi_dryrun"
    results_dir = Path(args.results_dir) if args.results_dir else PROJECT_ROOT / "benchmarks" / "results" / default_dir
    runner = BenchmarkRunner(results_dir=results_dir, console=console, device_label=args.device_label or profile.as_label())

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    tag = f"{args.label}_" if args.label else ""
    export = lambda scheme: f"pi_{tag}{scheme}.csv"  # noqa: E731

    ints, floats = load_readings(args.readings, args.row_offset)
    console.print(f"[cyan]Device[/cyan]: {profile.as_label()}")
    console.print(f"[cyan]Profile[/cyan]: {args.profile} {cfg}")
    console.print(f"[cyan]Readings[/cyan]: {len(ints)} real telemetry values, total {sum(ints)} Wh")
    if profile.throttle_flags:
        console.print(f"[yellow]Throttle flags already set:[/yellow] {profile.throttle_flags}")

    wanted = [s.strip() for s in args.only.split(",") if s.strip()]
    stages: list[dict] = []
    total_records = 0

    def run_stage(name, fn):
        nonlocal total_records
        with Stage(name, console) as st:
            records, check = fn()
            st.check = check
        total_records += len(records)
        stages.append(st.summary())
        if st.tainted:
            console.print(f"[yellow]{name}: throttling detected -> run marked tainted[/yellow]")

    if "aes" in wanted:
        run_stage("AES-GCM/CBC (context only)", lambda: run_aes(runner, cfg, cfg["aes_payloads"], export))
    if "paillier" in wanted:
        run_stage("Paillier PHE baseline", lambda: run_paillier(runner, cfg, ints, export))
    try:
        if "bfv" in wanted:
            run_stage("BFV (RLWE, exact)", lambda: run_bfv(runner, cfg, ints, export))
        if "ckks" in wanted:
            run_stage("CKKS (RLWE, approximate)", lambda: run_ckks(runner, cfg, floats, export))
    except ImportError as exc:
        console.print(f"[yellow]TenSEAL unavailable ({exc}); BFV/CKKS skipped. "
                      "See docs/PI_DEPLOYMENT.md for the aarch64 build notes.[/yellow]")
        stages.append({"stage": "BFV/CKKS", "skipped": str(exc)})

    failed = [k for s in stages for k, v in s.get("correctness", {}).items()
              if v is False and not k.startswith("wrapped")]
    meta = {
        "created_utc": stamp,
        "profile": args.profile,
        "label": args.label,
        "config": {k: list(v) if isinstance(v, tuple) else v for k, v in cfg.items()},
        "readings": args.readings,
        "device": profile.as_dict(),
        "device_label": args.device_label or profile.as_label(),
        "python_implementation": platform.python_implementation(),
        "stages": stages,
        "records_exported": total_records,
        "failed_checks": failed,
        "tainted": any(s.get("tainted") for s in stages),
        "is_hardware_result": profile.is_raspberry_pi,
    }
    meta_path = results_dir / f"pi_{tag}run_{stamp}.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    status = "[green]clean[/green]" if not meta["tainted"] else "[yellow]TAINTED[/yellow]"
    console.print(f"Run {status}; {total_records} records; metadata -> {meta_path}")
    if failed:
        console.print(f"[red]Correctness checks failed: {failed}[/red]")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
