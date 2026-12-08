import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def runner(tmp_path):
    from benchmarks.runner import BenchmarkRunner

    return BenchmarkRunner(results_dir=tmp_path)


@pytest.fixture(scope="session")
def telemetry():
    from src.smartgrid.workloads import load_smart_grid_dataset

    return load_smart_grid_dataset()
