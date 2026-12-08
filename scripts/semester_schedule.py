"""Spring 2027 research schedule: single source of truth for dates and hours.

Generates the week-by-week markdown table and the Gantt chart used in
``docs/FINAL_REPORT.md``. Edit WEEK_ONE or the TRACKS below, then re-run:

    python scripts/semester_schedule.py            # prints the markdown tables
    python scripts/semester_schedule.py --figure   # also writes docs/figures/fig_gantt.png

ASSUMPTIONS (confirm against the College of Charleston academic calendar):
classes start Mon Jan 11 2027, spring break is the week of Mar 8, finals the
week of May 3, and research gets about 8 hours per week alongside classes and
leadership roles.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WEEK_ONE = date(2027, 1, 11)
BREAK_WEEK = 9
TOTAL_WEEKS = 17
HOURS_PER_WEEK = 8

# (track, first week, last week, color)
TRACKS = (
    ("A  Pi hardware campaign", 1, 5, "#d95f02"),
    ("B  Correctness and measurement gaps", 2, 6, "#1b9e77"),
    ("C  BGV third scheme", 5, 8, "#7570b3"),
    ("D  ML-KEM / ML-DSA (liboqs)", 7, 11, "#e7298a"),
    ("E  Combined secure-upload benchmark", 10, 11, "#66a61e"),
    ("F  Analysis and figures", 9, 12, "#e6ab02"),
    ("G  Paper draft", 10, 14, "#a6761d"),
    ("H  Mentor review and revision", 12, 15, "#666666"),
    ("I  Release, reproducibility, presentation", 15, 17, "#1f78b4"),
)

# week -> (focus, deliverable, exit criterion, hours)
WEEKS = {
    1: ("Pi bring-up", "OS flashed, `pi_setup.sh` run, TenSEAL aarch64 install resolved or documented; P0 smoke run", "`tainted: false` smoke run committed", 8),
    2: ("Pi baseline + fixes begin", "P1 baseline latency x3 repeats; start BFV large-modulus adoption and key/context timing", "3 clean P1 repeats in `results/pi/`", 8),
    3: ("Pi memory + sweep", "P3 per-stage peak memory; P2 full sweep incl. n=16384", "OOM limits recorded as findings", 8),
    4: ("Thermal + energy", "P4 thermal soak cold vs hot; P5 USB-meter energy readings", "Cooling and watts logged per run", 8),
    5: ("Pi write-up; BGV start", "P6 comparison table; BGV library chosen (OpenFHE or SEAL) and installed", "`pi_vs_workstation.md` committed; BGV hello-world", 8),
    6: ("Gaps closed; CI", "Ciphertext-size and keygen columns in benchmark output; GitHub Actions running `pytest -m 'not slow'`", "CI green on main", 8),
    7: ("BGV benchmarks; PQC start", "BGV encrypt/decrypt/add/multiply, depth-2 workload; liboqs-python installed", "BGV CSVs + correctness gate; ML-KEM keygen runs", 8),
    8: ("BGV on Pi; ML-KEM", "BGV on workstation and Pi; ML-KEM encaps/decaps benchmarks", "BGV and ML-KEM rows in schema", 8),
    9: ("Spring break (light)", "Reading and figure sketches only", "No new code required", 2),
    10: ("ML-DSA; secure upload; draft start", "ML-DSA sign/verify; combined ML-KEM + HE encrypt benchmark; paper outline and method section", "Secure-upload CSV; outline approved", 8),
    11: ("PQC on Pi; analysis", "ML-KEM/ML-DSA on Pi; load all CSVs into `full_analysis.ipynb`", "All benchmark data frozen", 8),
    12: ("Figures; mentor review #1", "6 publication figures to `docs/figures/`; results section; send draft to Dr. Baza", "Draft v1 delivered", 8),
    13: ("Draft v2", "Discussion, related work (20-30 citations), threat-model section", "Complete draft", 8),
    14: ("Revise from review", "Incorporate mentor feedback; re-run any requested experiment", "Draft v3", 8),
    15: ("Reproducibility", "Clean-clone reproduction of every table and figure; archive results", "One command reproduces results", 8),
    16: ("Release + presentation", "Polished README; final presentation prepared and rehearsed", "Repo tagged; slides done", 8),
    17: ("Finals buffer", "Submit paper to chosen venue if open; hand-off notes", "Buffer used or released", 4),
}


def week_start(week: int) -> date:
    return WEEK_ONE + timedelta(weeks=week - 1)


def markdown_table() -> str:
    lines = ["| Week | Dates | Focus | Deliverable | Exit criterion | Hrs |", "|---|---|---|---|---|---|"]
    for wk, (focus, deliverable, exit_, hrs) in WEEKS.items():
        start, end = week_start(wk), week_start(wk) + timedelta(days=4)
        lines.append(f"| {wk} | {start:%b %d} to {end:%b %d} | {focus} | {deliverable} | {exit_} | {hrs} |")
    total = sum(w[3] for w in WEEKS.values())
    lines.append(f"| | | **Total** | | | **{total}** |")
    return "\n".join(lines)


def track_table() -> str:
    lines = ["| Track | Weeks | Dates |", "|---|---|---|"]
    for name, first, last, _ in TRACKS:
        lines.append(f"| {name} | {first} to {last} | {week_start(first):%b %d} to "
                     f"{week_start(last) + timedelta(days=4):%b %d} |")
    return "\n".join(lines)


def make_gantt(path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11, 4.6))
    for row, (name, first, last, color) in enumerate(TRACKS):
        ax.barh(row, last - first + 1, left=first - 1, color=color, height=0.62)
    ax.axvspan(BREAK_WEEK - 1, BREAK_WEEK, color="#bbbbbb", alpha=0.35, lw=0)
    ax.text(BREAK_WEEK - 0.5, len(TRACKS) - 0.35, "spring break", ha="center", va="center", fontsize=8, color="#555")
    ax.set_yticks(range(len(TRACKS)), [t[0] for t in TRACKS])
    ax.set_xlim(0, TOTAL_WEEKS)
    ax.set_ylim(len(TRACKS) - 0.1, -0.6)
    ax.set_xticks([w - 0.5 for w in range(1, TOTAL_WEEKS + 1)],
                  [f"W{w}\n{week_start(w):%b %d}" for w in range(1, TOTAL_WEEKS + 1)], fontsize=7)
    ax.set_title("Spring 2027 research schedule (dates assumed; confirm academic calendar)", fontsize=11, loc="left", pad=10)
    ax.grid(axis="x", alpha=0.25)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--figure", action="store_true")
    args = ap.parse_args()
    print(track_table(), "\n")
    print(markdown_table())
    if args.figure:
        print("\nwrote", make_gantt(PROJECT_ROOT / "docs/figures/fig_gantt.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
