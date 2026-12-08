# Raspberry Pi Edge Benchmarking: Deployment and Test Protocol

**Purpose:** measure whether Paillier, BFV and CKKS are practical on
meter-class hardware, using the same code, payloads and CSV schema as the
workstation results, so the two device classes can be compared directly.

**Simulated study:** a resource-capped x86 run (`scripts/run_simulated_pi.py`) is reported in `docs/FINAL_REPORT.md` Section 5.5. It is not Pi data.

**Status (2026-12-08):** tooling, safeguards and tests are complete and
validated on an x86 Linux container. **No measurements from physical
Raspberry Pi hardware exist in this repository yet.** `benchmarks/results/pi/`
is intentionally empty until the protocol below is run on a board. Nothing in
this document or in `docs/FINAL_REPORT.md` reports Pi timings.

## 1. What was built

| Component | File | Role |
|---|---|---|
| Device profiler | `src/edge/pi_profile.py` | Board model, CPU freq/governor, SoC temperature, firmware throttle flags (`vcgencmd get_throttled`) |
| Edge runner | `scripts/run_pi_benchmarks.py` | Reduced AES / Paillier / BFV / CKKS suite with correctness gates and run metadata |
| Comparison | `scripts/compare_pi_vs_workstation.py` | Pi-vs-workstation slowdown factors, optional energy estimate |
| Bootstrap | `scripts/pi_setup.sh` | aarch64 venv with the edge dependency subset, then a quick smoke run |
| Tests | `tests/test_edge_profile.py`, `tests/test_pi_scripts.py` | Fake-sysfs profiling tests, refusal test, dry-run schema test, slowdown/energy math |

### Integrity safeguards (why the numbers can be trusted)

1. **Off-Pi refusal.** On a non-Pi the runner exits with code 2 unless
   `--allow-non-pi` is passed; even then it writes to
   `benchmarks/results/pi_dryrun/` (gitignored), never `results/pi/`.
2. **Throttle tainting.** Throttle flags are read before and after every stage.
   Any flag (under-voltage, frequency capping, thermal throttling) marks the run
   `tainted: true` in its JSON; tainted runs are not used in the paper.
3. **Correctness before timing.** Each scheme must pass its check (AES-GCM round
   trip, Paillier exact sum, BFV exact sum mod t, CKKS error < 1e-3) or the
   script exits non-zero.
4. **Same workload as the workstation.** 50 real readings from
   `data/smart_grid_dataset.csv` (400 B payload, same as the SGCC workstation
   run), so `payload_bytes` matches in the join.
5. **Provenance in every CSV.** The `device` column holds the board model,
   architecture, CPU frequency and governor.

## 2. Hardware and OS

| Item | Requirement |
|---|---|
| Board | Raspberry Pi 4 Model B, 4 GB minimum (8 GB preferred for BFV/CKKS 16384). A Pi 5 is a valid second device class; label it separately. |
| OS | Raspberry Pi OS **64-bit** (the setup script rejects 32-bit) |
| Cooling | Record which: bare / heatsink / fan. Thermal state changes results |
| Power | Official PSU. Under-voltage invalidates a run |
| Meter | USB inline power meter (optional, for the energy experiment) |
| Storage | 16 GB+ A1-class microSD or SSD; record which |

## 3. Setup

```bash
git clone https://github.com/JoshuaSmITthGCS/surf2026-pqc-smartgrid.git
cd surf2026-pqc-smartgrid
bash scripts/pi_setup.sh
```

The script installs only the edge subset (no Jupyter, Qiskit or Plotly).
**Known risk:** a prebuilt TenSEAL wheel for your Python/aarch64 combination may
not exist. If `pip install tenseal` fails, the runner still benchmarks AES and
Paillier and reports BFV/CKKS as skipped; building TenSEAL from source on the Pi
is the fallback and is itself a result worth recording (build time, memory).
This has not been verified on hardware.

## 4. Test protocol

Run every experiment three times on separate days or after a cool-down, and keep
all three result sets.

| ID | Experiment | Command | Pass criterion |
|---|---|---|---|
| P0 | Smoke | `python scripts/run_pi_benchmarks.py --profile quick` | exit 0, `tainted: false` |
| P1 | Baseline latency | `... --profile standard --label pi4-4gb-<cooling>` | 30 trials per op, all checks pass, clean |
| P2 | Full parameter sweep | `... --profile full` | Adds Paillier-3072, BFV-16384, CKKS-16384; record any out-of-memory |
| P3 | Per-stage memory | run each stage alone: `--only paillier`, `--only bfv`, `--only ckks` | `peak_rss_mb` is a process-wide high-water mark, so only a single-stage run gives a per-scheme peak |
| P4 | Thermal soak | `--profile standard --trials 300` after 10 min idle, then again hot | Compare mean and p95 cold vs hot; report throttle flags |
| P5 | Energy | read the USB meter at idle, then during `--only paillier --trials 100` etc. | Pass watts to `compare_pi_vs_workstation.py --load-watts W --idle-watts W0` |
| P6 | Workstation comparison | `python scripts/compare_pi_vs_workstation.py` | `payload_match` true on every row |

Energy per operation is estimated as `watts x mean_ms` (W x ms = mJ). It uses
average power, not a per-operation measurement, and must be reported that way.

## 5. What to report from the Pi

For each scheme and operation: mean, median, p95, std over the trials; slowdown
vs workstation; peak RSS; throttle status; cooling and PSU. Then answer the
research question in terms a meter engineer would use:

* Can a meter encrypt one reading-batch every 15 minutes (96 per day) within a
  stated CPU budget? Use `encrypt` mean x calls/day, as the workstation
  `calls_per_day_projection` does.
* Which scheme has an unacceptable p95 on the Pi?
* What does the extra ciphertext size cost in bandwidth (Section 6)?

## 6. Hardware-independent facts to carry into the Pi analysis

Measured with the pinned library versions (TenSEAL 0.3.16, phe 1.5.0) for 50
readings; sizes do not depend on the device:

| Scheme | Ciphertext for 50 readings | Note |
|---|---|---|
| Paillier-2048 | 50 x 512 B = 25,600 B | one value per ciphertext |
| Paillier-3072 | 50 x 768 B = 38,400 B | |
| BFV n=4096 | 88,582 B | batched, one ciphertext |
| BFV n=8192 | 432,346 B | |
| BFV n=16384 | 1,825,774 B | |
| CKKS n=8192 | 331,593 B | |

The raw payload is 400 B. BFV/CKKS are far faster per payload but send roughly
13x to 17x more bytes than Paillier-2048 at n=8192. On a metered or low-rate
smart-meter link this can matter more than CPU time, so the paper should present
both axes.

## 7. Result template (fill only from real Pi runs)

| Scheme / mode | Op | Pi mean ms | Pi p95 ms | Workstation mean ms | Slowdown | Clean? |
|---|---|---|---|---|---|---|
| Paillier PHE-2048 | encrypt | `[pending hardware]` | | 125.842 | | |
| Paillier PHE-2048 | decrypt | `[pending hardware]` | | 33.223 | | |
| BFV poly-8192 | encrypt | `[pending hardware]` | | 2.168 | | |
| BFV poly-8192 | multiply | `[pending hardware]` | | 9.045 | | |
| CKKS balanced-8192 | encrypt | `[pending hardware]` | | 2.568 | | |
| CKKS balanced-8192 | multiply | `[pending hardware]` | | 1.956 | | |

Workstation column: Apple-silicon MacBook Pro, SGCC run,
`benchmarks/results/workstation/he_comparison_sgcc_latest_*.csv`.

## 8. Troubleshooting

* `Not a Raspberry Pi` on a real Pi: `/proc/device-tree/model` is unreadable;
  check you are not inside a container without that mount.
* `throttled` flags set: fix the PSU or cooling and rerun; do not average a
  tainted run in.
* `MemoryError` / OOM-killer on BFV or CKKS 16384: add swap only as a recorded
  exception, or report the failure as a finding.
* Wildly high variance: set the governor to `performance` for the experiment
  and record it (`sudo cpupower frequency-set -g performance`); the governor is
  captured in the device label.
