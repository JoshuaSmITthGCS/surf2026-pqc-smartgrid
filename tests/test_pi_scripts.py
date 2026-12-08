import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, capture_output=True, text=True)


def test_runner_refuses_to_write_hardware_results_off_pi():
    result = run("scripts/run_pi_benchmarks.py", "--profile", "quick")
    assert result.returncode == 2
    assert "Not a Raspberry Pi" in result.stdout + result.stderr


@pytest.mark.slow
def test_dry_run_exports_schema_and_passes_correctness(tmp_path):
    pytest.importorskip("tenseal")
    result = run("scripts/run_pi_benchmarks.py", "--profile", "quick", "--allow-non-pi",
                 "--only", "aes,bfv,ckks", "--results-dir", tmp_path, "--label", "t")
    assert result.returncode == 0, result.stdout + result.stderr
    meta = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert meta["is_hardware_result"] is False and meta["failed_checks"] == []
    assert {s["stage"] for s in meta["stages"]} >= {"BFV (RLWE, exact)", "CKKS (RLWE, approximate)"}
    assert list(pd.read_csv(tmp_path / "pi_t_bfv.csv").columns)[:3] == ["scheme", "mode", "key_size"]


def test_comparison_slowdown_math(tmp_path):
    from scripts.compare_pi_vs_workstation import compare

    cols = ["scheme", "mode", "key_size", "operation", "payload_bytes", "mean_ms", "p95_ms", "timestamp"]
    ws = pd.DataFrame([["BFV", "poly-8192", 8192, "encrypt", 400, 2.0, 2.5, "t"]], columns=cols)
    pi = pd.DataFrame([["BFV", "poly-8192", 8192, "encrypt", 400, 10.0, 12.0, "t"]], columns=cols)
    out = compare(pi, ws, load_watts=5.0, idle_watts=3.0)
    assert out.loc[0, "slowdown_mean"] == pytest.approx(5.0)
    assert out.loc[0, "energy_mJ_est"] == pytest.approx(50.0)
    assert out.loc[0, "energy_above_idle_mJ_est"] == pytest.approx(20.0)
    assert bool(out.loc[0, "payload_match"])
