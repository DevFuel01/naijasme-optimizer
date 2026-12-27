"""Run every reproducible experiment (dataset, baseline, optimization, scenarios, sensitivity, Monte Carlo, validation)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

COMMANDS = [
    ("Generate Synthetic Dataset (seed=42)", [sys.executable, "data/generate_dataset.py"]),
    ("Baseline Experiment", [sys.executable, "scripts/run_baseline.py"]),
    ("MILP Optimization Experiment", [sys.executable, "scripts/run_optimization.py"]),
    ("Default Scenarios Experiment", [sys.executable, "scripts/run_scenarios.py"]),
    ("Sensitivity Analysis Experiment", [sys.executable, "scripts/run_sensitivity.py"]),
    ("Monte Carlo Experiment (1,000 runs, seed=42)", [sys.executable, "scripts/run_monte_carlo.py"]),
    ("Core Validation Suite", [sys.executable, "scripts/run_validation.py"]),
]


def main() -> int:
    for title, cmd in COMMANDS:
        print(f"\n--- {title} ---")
        rc = subprocess.call(cmd, cwd=str(ROOT))
        if rc != 0:
            print(f"FAILED: {title} (exit code {rc})")
            return rc
    print("\nALL REPRODUCIBLE EXPERIMENTS AND VALIDATIONS SUCCEEDED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
