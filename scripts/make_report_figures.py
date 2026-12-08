"""Build the figures embedded in docs/FINAL_REPORT.md from committed CSVs.

Every figure is generated from files in ``benchmarks/results/``; nothing is
typed in by hand. Simulated-edge figures are titled SIMULATED on the chart.

    python scripts/make_report_figures.py
"""

from __future__ import annotations

from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.edge import budget

WS = ROOT / "benchmarks/results/workstation"
SIM = ROOT / "benchmarks/results/simulated_pi"
OUT = ROOT / "docs/figures"
COLORS = {"Paillier": "#d95f02", "BFV": "#1b9e77", "CKKS": "#7570b3", "AES": "#888888"}


def load_workstation() -> pd.DataFrame:
    frames = [pd.read_csv(WS / f"he_comparison_sgcc_latest_{s}.csv") for s in ("paillier", "bfv", "ckks")]
    return pd.concat(frames, ignore_index=True)


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", alpha=0.25)


def fig_latency(df: pd.DataFrame) -> Path:
    enc = df[df.operation == "encrypt"].copy()
    enc["label"] = enc["scheme"] + "\n" + enc["mode"].str.replace("balanced-", "").str.replace("high-depth-", "")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    bars = ax.bar(enc["label"], enc["mean_ms"], color=[COLORS[s] for s in enc["scheme"]])
    ax.set_yscale("log")
    ax.set_ylabel("Mean encrypt latency (ms, log scale)")
    ax.set_title("Workstation (Apple silicon, SGCC, 400 B payload): encryption latency", loc="left", fontsize=11)
    for b, v in zip(bars, enc["mean_ms"]):
        ax.text(b.get_x() + b.get_width() / 2, v * 1.12, f"{v:.1f}" if v >= 10 else f"{v:.2f}", ha="center", fontsize=8)
    style(ax)
    fig.tight_layout()
    path = OUT / "fig_encrypt_latency.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def fig_sizes() -> Path:
    rows = pd.DataFrame(budget.ciphertext_sizes(50))
    rows["label"] = rows["scheme"] + "\n" + rows["mode"].str.replace("balanced-", "").str.replace("high-depth-", "")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    bars = ax.bar(rows["label"], rows["bytes"] / 1024, color=[COLORS[s] for s in rows["scheme"]])
    ax.axhline(400 / 1024, color="#333", ls="--", lw=1)
    ax.text(len(rows) - 0.5, 400 / 1024 * 1.4, "raw payload 400 B", ha="right", fontsize=8)
    ax.set_yscale("log")
    ax.set_ylabel("Ciphertext for 50 readings (KiB, log scale)")
    ax.set_title("Bandwidth cost: serialized ciphertext size (device independent)", loc="left", fontsize=11)
    for b, v in zip(bars, rows["bytes"]):
        ax.text(b.get_x() + b.get_width() / 2, v / 1024 * 1.12, f"{v / 1024:.0f}", ha="center", fontsize=8)
    style(ax)
    fig.tight_layout()
    path = OUT / "fig_ciphertext_size.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def payload_ms(scheme: str, mean_ms: float, readings: int = 50) -> float:
    """Cost to encrypt a ``readings``-value report: Paillier is one value per
    ciphertext (so ``readings`` encryptions); BFV/CKKS pack the report into one."""

    return mean_ms * readings if scheme == "Paillier" else mean_ms


def fig_headroom(df: pd.DataFrame, calls_per_day: int = 96, budget_pct: float = 1.0) -> Path:
    enc = df[df.operation == "encrypt"].copy()
    enc["headroom"] = [budget.tolerable_slowdown(payload_ms(s, m), calls_per_day, budget_pct)
                       for s, m in zip(enc["scheme"], enc["mean_ms"])]
    enc["label"] = enc["scheme"] + " " + enc["mode"].str.replace("balanced-", "").str.replace("high-depth-", "")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.barh(enc["label"], enc["headroom"], color=[COLORS[s] for s in enc["scheme"]])
    ax.set_xscale("log")
    ax.axvline(1, color="#333", lw=1)
    ax.axvline(5, color="#b30000", ls="--", lw=1)
    ax.text(5.6, 0.5, "illustrative 5x slowdown\n(assumed, NOT measured)", fontsize=8, color="#b30000", va="center")
    ax.set_xlabel(f"Tolerable CPU slowdown before exceeding {budget_pct:g}% duty\n({calls_per_day} reports/day, 50 readings per report)")
    ax.set_title("Edge headroom from measured workstation latency (like-for-like 50-reading report)", loc="left", fontsize=11, pad=10)
    ax.invert_yaxis()
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    path = OUT / "fig_edge_headroom.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def load_sim_means() -> pd.DataFrame:
    """Mean encrypt latency per (envelope, scheme, mode) averaged over repeats."""

    rows = []
    for env_dir in sorted(SIM.glob("sim-*")):
        for csv in env_dir.glob("pi_*_*.csv"):
            frame = pd.read_csv(csv)
            frame = frame[frame.operation == "encrypt"]
            frame["envelope"] = env_dir.name
            rows.append(frame)
    if not rows:
        return pd.DataFrame()
    allrows = pd.concat(rows, ignore_index=True)
    return (allrows.groupby(["envelope", "scheme", "mode", "payload_bytes"], as_index=False)["mean_ms"].mean())


def fig_sim_cpu(sim: pd.DataFrame) -> Path | None:
    wanted = [("Paillier", "PHE-2048"), ("BFV", "poly-8192"), ("CKKS", "balanced-8192")]
    shares = {"sim-4gb-cpu100-repeats": 100, "sim-4gb-cpu50": 50, "sim-4gb-cpu25": 25}
    fig, ax = plt.subplots(figsize=(8, 4.2))
    plotted = False
    for scheme, mode in wanted:
        pts = []
        for env, share in shares.items():
            hit = sim[(sim.envelope == env) & (sim.scheme == scheme) & (sim["mode"] == mode)]
            if len(hit):
                pts.append((share, float(hit["mean_ms"].iloc[0])))
        if len(pts) >= 2:
            pts.sort(reverse=True)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], "o-", color=COLORS[scheme], label=f"{scheme} {mode}")
            plotted = True
    if not plotted:
        plt.close(fig)
        return None
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.invert_xaxis()
    from matplotlib.ticker import NullFormatter

    ax.set_xticks([100, 50, 25], ["100%", "50%", "25%"])
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("CPU quota (% of one core)  - slower to the right")
    ax.set_ylabel("Mean encrypt latency (ms)")
    ax.set_title("SIMULATED edge: latency vs CPU quota (x86 host, not Pi hardware)", loc="left", fontsize=11)
    ax.legend(frameon=False)
    style(ax)
    fig.tight_layout()
    path = OUT / "fig_sim_cpu_sensitivity.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    df = load_workstation()
    made = [fig_latency(df), fig_sizes(), fig_headroom(df)]
    sim = load_sim_means()
    if len(sim):
        p = fig_sim_cpu(sim)
        if p:
            made.append(p)
    from scripts.semester_schedule import make_gantt

    made.append(make_gantt(OUT / "fig_gantt.png"))
    for p in made:
        print("wrote", p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
