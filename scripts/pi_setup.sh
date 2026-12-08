#!/usr/bin/env bash
# Set up the SURF 2026 benchmark environment on a Raspberry Pi (64-bit OS).
# NOT yet validated on physical hardware -- see docs/PI_DEPLOYMENT.md.
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ "$(uname -m)" != "aarch64" ]]; then
  echo "Expected a 64-bit OS (aarch64), got $(uname -m). Re-flash Raspberry Pi OS 64-bit." >&2
  exit 1
fi

sudo apt-get update
sudo apt-get install -y python3-venv python3-dev build-essential cmake git libffi-dev libssl-dev libopenblas-dev

python3 -m venv .venv-pi
source .venv-pi/bin/activate
pip install --upgrade pip wheel

# Edge subset only: no jupyter/qiskit/plotly. TenSEAL is optional; the runner
# skips BFV/CKKS cleanly if it cannot be installed (see docs/PI_DEPLOYMENT.md).
pip install numpy pandas scipy pycryptodome phe psutil rich pytest
if ! pip install "tenseal==0.3.16"; then
  echo "WARNING: TenSEAL wheel unavailable for this Python/aarch64; BFV/CKKS will be skipped." >&2
fi

python scripts/run_pi_benchmarks.py --profile quick
echo "Setup OK. Next: python scripts/run_pi_benchmarks.py --profile standard --label <your-label>"
