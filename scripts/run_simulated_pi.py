"""Run the Pi benchmark suite inside a *simulated* edge envelope.

This is NOT hardware and NOT ARM emulation. It constrains the resources of an
ordinary (x86) Linux host so the edge suite runs under Pi-shaped limits:

* one CPU core (affinity pinning),
* a CPU quota expressed as a percentage of that core (cgroup ``cfs_quota``),
* a hard memory cap (cgroup ``memory.limit_in_bytes``; an OOM kill is recorded
  as a *result*, not an error).

What it can tell you: whether a scheme fits in 1/2/4/8 GB of RAM, how latency
degrades as the core gets slower (a sensitivity curve), and whether the
pipeline works end to end. What it cannot tell you: absolute Raspberry Pi
latencies. The CPU architecture, cache, memory bandwidth and clock all differ,
and CFS quotas add scheduling jitter at the 100 ms period (visible in p95).
Every output carries ``SIMULATED`` in its device label and lives under
``benchmarks/results/simulated_pi/``, never under ``results/pi/``.

Falls back to ``taskset`` plus ``RLIMIT_AS`` when cgroups are not writable
(weaker enforcement; recorded in the summary JSON).

    sudo python scripts/run_simulated_pi.py --name sim-4gb-100 --mem-gb 4 --cpu-share 100
    python scripts/run_simulated_pi.py --matrix           # whole default matrix
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = PROJECT_ROOT / "benchmarks" / "results" / "simulated_pi"
CG_CPU = Path("/sys/fs/cgroup/cpu")
CG_MEM = Path("/sys/fs/cgroup/memory")

# (name, memory GB, CPU share % of one core, profile)
DEFAULT_MATRIX = (
    ("sim-1gb-cpu100", 1, 100, "full"),
    ("sim-2gb-cpu100", 2, 100, "full"),
    ("sim-4gb-cpu100", 4, 100, "full"),
    ("sim-4gb-cpu50", 4, 50, "standard"),
    ("sim-4gb-cpu25", 4, 25, "standard"),
    ("sim-8gb-cpu100", 8, 100, "full"),
)


def cgroups_available() -> bool:
    try:
        probe = CG_CPU / f"simpi_probe_{os.getpid()}"
        probe.mkdir()
        probe.rmdir()
        probe = CG_MEM / f"simpi_probe_{os.getpid()}"
        probe.mkdir()
        probe.rmdir()
        return True
    except OSError:
        return False


def device_label(name: str, mem_gb: float, share: int, enforcement: str) -> str:
    return (f"SIMULATED edge ({name}): x86_64 host, 1 core @ {share}% quota, "
            f"{mem_gb:g} GB cap, {enforcement} [not Raspberry Pi hardware]")


def run_one(name: str, mem_gb: float, share: int, profile: str, repeat: int,
            only: str | None = None, trials: int | None = None) -> dict:
    use_cg = cgroups_available()
    enforcement = "cgroup-v1" if use_cg else "taskset+RLIMIT_AS"
    out_dir = OUT_ROOT / name
    out_dir.mkdir(parents=True, exist_ok=True)
    label = device_label(name, mem_gb, share, enforcement)

    cmd = [sys.executable, str(PROJECT_ROOT / "scripts/run_pi_benchmarks.py"),
           "--allow-non-pi", "--profile", profile, "--results-dir", str(out_dir),
           "--device-label", label]
    if only:
        cmd += ["--only", only]
    if trials:
        cmd += ["--trials", str(trials)]

    cg_cpu = CG_CPU / f"simpi_{name}"
    cg_mem = CG_MEM / f"simpi_{name}"
    mem_bytes = int(mem_gb * 1024**3)

    if use_cg:
        cg_cpu.mkdir(exist_ok=True)
        cg_mem.mkdir(exist_ok=True)
        (cg_cpu / "cpu.cfs_period_us").write_text("100000")
        (cg_cpu / "cpu.cfs_quota_us").write_text(str(share * 1000))
        (cg_mem / "memory.limit_in_bytes").write_text(str(mem_bytes))
        swap = cg_mem / "memory.memsw.limit_in_bytes"
        if swap.exists():
            try:
                swap.write_text(str(mem_bytes))
            except OSError:
                pass

    def preexec():
        os.sched_setaffinity(0, {0})
        if use_cg:
            for cg in (cg_cpu, cg_mem):
                (cg / "cgroup.procs").write_text(str(os.getpid()))
        else:
            resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))

    outputs = []
    for i in range(repeat):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_cmd = cmd + ["--label", f"{name}_r{i + 1}"]
        t0 = time.perf_counter()
        proc = subprocess.run(run_cmd, cwd=PROJECT_ROOT, preexec_fn=preexec,
                              capture_output=True, text=True)
        elapsed = time.perf_counter() - t0
        record = {
            "name": name, "repeat": i + 1, "profile": profile, "mem_gb": mem_gb,
            "cpu_share_pct": share, "enforcement": enforcement, "started_utc": stamp,
            "returncode": proc.returncode, "seconds": round(elapsed, 1),
            "oom_killed": proc.returncode in (-9, 137) or "MemoryError" in proc.stderr
                          or "std::bad_alloc" in proc.stderr or "Killed" in proc.stderr,
            "stderr_tail": proc.stderr[-400:],
            "is_hardware_result": False,
        }
        if use_cg:
            for key, fname in (("peak_cgroup_mem_mb", "memory.max_usage_in_bytes"),
                               ("mem_failcnt", "memory.failcnt")):
                try:
                    v = int((cg_mem / fname).read_text())
                    record[key] = round(v / 1024**2, 1) if "mb" in key else v
                except OSError:
                    pass
            try:
                record["cpu_throttled_periods"] = dict(
                    line.split() for line in (cg_cpu / "cpu.stat").read_text().splitlines())
            except OSError:
                pass
        outputs.append(record)
        print(f"[{name} r{i + 1}] rc={proc.returncode} oom={record['oom_killed']} {elapsed:.0f}s")

    if use_cg:
        for cg in (cg_cpu, cg_mem):
            try:
                cg.rmdir()
            except OSError:
                pass
    (out_dir / f"sim_summary_{name}.json").write_text(json.dumps(outputs, indent=2))
    return {"name": name, "runs": outputs}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="sim-4gb-cpu100")
    ap.add_argument("--mem-gb", type=float, default=4)
    ap.add_argument("--cpu-share", type=int, default=100, help="Percent of one core (1-100).")
    ap.add_argument("--profile", default="standard", choices=("quick", "standard", "full"))
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--only", default=None)
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--matrix", action="store_true", help="Run the default envelope matrix.")
    args = ap.parse_args()

    if args.matrix:
        results = [run_one(n, m, c, p, args.repeat) for n, m, c, p in DEFAULT_MATRIX]
    else:
        results = [run_one(args.name, args.mem_gb, args.cpu_share, args.profile, args.repeat,
                           args.only, args.trials)]
    bad = [r["name"] for r in results for x in r["runs"] if x["returncode"] not in (0,) and not x["oom_killed"]]
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
