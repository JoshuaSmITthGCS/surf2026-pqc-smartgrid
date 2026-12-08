"""Summarize simulated-edge runs into markdown tables for the report.

Reads ``benchmarks/results/simulated_pi/*/`` (CSV rows plus the
``sim_summary_*.json`` written by ``run_simulated_pi.py``) and prints:

1. an envelope outcome table (completed / OOM-killed, peak memory, throttling),
2. encrypt/decrypt/multiply latency per envelope for the headline modes,
3. run-to-run variability for the repeated envelope.

Everything it prints is SIMULATED: x86 host, resource-constrained, not Pi
hardware. Absolute latencies must not be quoted as Raspberry Pi results.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / "benchmarks/results/simulated_pi"
HEADLINE = [("Paillier", "PHE-2048"), ("BFV", "poly-8192"), ("CKKS", "balanced-8192")]


def outcomes() -> pd.DataFrame:
    rows = []
    for path in sorted(SIM.glob("*/sim_summary_*.json")):
        for run in json.loads(path.read_text()):
            thr = run.get("cpu_throttled_periods") or {}
            periods = int(thr.get("nr_periods", 0) or 0)
            throttled = int(thr.get("nr_throttled", 0) or 0)
            rows.append({
                "envelope": run["name"], "repeat": run["repeat"], "profile": run["profile"],
                "mem_GB": run["mem_gb"], "cpu_quota_%": run["cpu_share_pct"],
                "outcome": "OOM-killed" if run["oom_killed"] else ("ok" if run["returncode"] == 0 else f"rc={run['returncode']}"),
                "seconds": run["seconds"], "peak_cgroup_MB": run.get("peak_cgroup_mem_mb"),
                "throttled_periods_%": round(100 * throttled / periods, 1) if periods else None,
            })
    return pd.DataFrame(rows)


def latencies() -> pd.DataFrame:
    frames = []
    for env in sorted(SIM.glob("sim-*")):
        for csv in env.glob("pi_*_*.csv"):
            f = pd.read_csv(csv)
            f["envelope"] = env.name
            frames.append(f)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def md(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "_no data_\n"
    cols = list(frame.columns)
    out = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for row in frame.itertuples(index=False):
        out += "| " + " | ".join("" if pd.isna(v) else (f"{v:.3f}" if isinstance(v, float) else str(v)) for v in row) + " |\n"
    return out


def main() -> int:
    print("### Envelope outcomes (SIMULATED)\n")
    print(md(outcomes()))
    lat = latencies()
    if lat.empty:
        return 0
    rows = []
    for scheme, mode in HEADLINE:
        for op in ("encrypt", "decrypt", "multiply"):
            sub = lat[(lat.scheme == scheme) & (lat["mode"] == mode) & (lat.operation == op)]
            if sub.empty:
                continue
            per_env = sub.groupby("envelope")["mean_ms"].mean()
            row = {"scheme": f"{scheme} {mode}", "op": op}
            row.update({k.replace("sim-", ""): v for k, v in per_env.items()})
            rows.append(row)
    print("### Mean latency per envelope, ms (SIMULATED)\n")
    print(md(pd.DataFrame(rows)))

    rep = lat[lat.envelope == "sim-4gb-cpu100-repeats"]
    if not rep.empty:
        rows = []
        for scheme, mode in HEADLINE:
            sub = rep[(rep.scheme == scheme) & (rep["mode"] == mode) & (rep.operation == "encrypt")]
            if len(sub) > 1:
                rows.append({"scheme": f"{scheme} {mode}", "repeats": len(sub),
                             "mean_of_means_ms": sub.mean_ms.mean(),
                             "cv_between_repeats_%": 100 * sub.mean_ms.std() / sub.mean_ms.mean()})
        print("### Repeat variability, encrypt (SIMULATED)\n")
        print(md(pd.DataFrame(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
