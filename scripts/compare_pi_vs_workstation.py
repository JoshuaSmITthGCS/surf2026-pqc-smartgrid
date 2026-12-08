"""Compare Raspberry Pi benchmark CSVs against the workstation baseline.

Joins on (scheme, mode, key_size, operation) and reports the Pi slowdown
factor (pi_mean / workstation_mean), plus an optional energy-per-operation
estimate when you supply the measured load power from a USB power meter:

    energy_mJ = load_watts * mean_ms        (W * ms = mJ)

Energy is only an estimate from average power, not a per-operation
measurement; the report says so.

    python scripts/compare_pi_vs_workstation.py
    python scripts/compare_pi_vs_workstation.py --load-watts 6.4 --idle-watts 2.7
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KEY = ["scheme", "mode", "key_size", "operation"]


def load_latest(paths: list[Path]) -> pd.DataFrame:
    """Concatenate CSVs, keeping the most recent row per join key."""

    if not paths:
        return pd.DataFrame(columns=KEY + ["mean_ms", "p95_ms", "payload_bytes", "timestamp"])
    frame = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    frame = frame.sort_values("timestamp").drop_duplicates(KEY + ["payload_bytes"], keep="last")
    return frame


def compare(pi: pd.DataFrame, ws: pd.DataFrame, *, load_watts: float | None = None,
            idle_watts: float | None = None) -> pd.DataFrame:
    merged = pi.merge(ws, on=KEY, suffixes=("_pi", "_ws"), how="inner")
    out = merged[KEY + ["payload_bytes_pi", "payload_bytes_ws", "mean_ms_pi", "mean_ms_ws",
                        "p95_ms_pi", "p95_ms_ws"]].copy()
    out["slowdown_mean"] = out["mean_ms_pi"] / out["mean_ms_ws"]
    out["slowdown_p95"] = out["p95_ms_pi"] / out["p95_ms_ws"]
    out["payload_match"] = out["payload_bytes_pi"] == out["payload_bytes_ws"]
    if load_watts is not None:
        out["energy_mJ_est"] = load_watts * out["mean_ms_pi"]
        if idle_watts is not None:
            out["energy_above_idle_mJ_est"] = (load_watts - idle_watts) * out["mean_ms_pi"]
    return out.sort_values(["scheme", "mode", "operation"]).reset_index(drop=True)


def to_markdown(table: pd.DataFrame) -> str:
    cols = [c for c in table.columns if c not in ("payload_bytes_pi", "payload_bytes_ws")]
    shown = table[cols].copy()
    for c in shown.select_dtypes("float").columns:
        shown[c] = shown[c].map(lambda v: f"{v:.3f}")
    header = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    rows = "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in shown.itertuples(index=False))
    return header + rows + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pi-dir", default=str(PROJECT_ROOT / "benchmarks/results/pi"))
    ap.add_argument("--ws-dir", default=str(PROJECT_ROOT / "benchmarks/results/workstation"))
    ap.add_argument("--ws-glob", default="he_comparison_sgcc_latest_*.csv")
    ap.add_argument("--load-watts", type=float, default=None)
    ap.add_argument("--idle-watts", type=float, default=None)
    ap.add_argument("--out", default=None, help="Output prefix (default: <pi-dir>/pi_vs_workstation).")
    args = ap.parse_args()

    pi_dir, ws_dir = Path(args.pi_dir), Path(args.ws_dir)
    pi_paths = sorted(p for p in pi_dir.glob("pi_*.csv"))
    if not pi_paths:
        print(f"No Pi CSVs in {pi_dir}. Run scripts/run_pi_benchmarks.py on the Pi first.", file=sys.stderr)
        return 1
    ws_paths = sorted(ws_dir.glob(args.ws_glob))
    table = compare(load_latest(pi_paths), load_latest(ws_paths),
                    load_watts=args.load_watts, idle_watts=args.idle_watts)
    if table.empty:
        print("No overlapping (scheme, mode, key_size, operation) rows to compare.", file=sys.stderr)
        return 1

    prefix = Path(args.out) if args.out else pi_dir / "pi_vs_workstation"
    table.to_csv(prefix.with_suffix(".csv"), index=False)
    prefix.with_suffix(".md").write_text(to_markdown(table), encoding="utf-8")
    print(to_markdown(table))
    mism = int((~table["payload_match"]).sum())
    if mism:
        print(f"WARNING: {mism} rows have different payload sizes on Pi vs workstation.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
