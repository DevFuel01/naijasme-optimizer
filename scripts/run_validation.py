"""One-command reproducible core validation suite runner.

Executes:
1. Full pytest suite (Tests A-M, verifier, metrics, scenarios, API integration).
2. Independent 8-point verification audit on the default Nigerian SME dataset.
3. Saves auditable JSON validation report to outputs/validation_report.json.
"""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
import scipy

from naijasme.config import APP_VERSION, DEFAULT_SEED, OUTPUTS_DIR
from naijasme.engine.baseline import compare_optimized_vs_baseline, simulate_baseline_policy
from naijasme.engine.data_loader import build_problem_from_dict, load_sample_dataset
from naijasme.engine.milp_optimizer import solve_inventory_milp


def main() -> int:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    print("=== NaijaSME Optimizer — Core Validation Suite ===")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-v"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr)

    data = load_sample_dataset()
    problem = build_problem_from_dict(data)
    opt = solve_inventory_milp(problem)
    base = simulate_baseline_policy(problem)
    comp = compare_optimized_vs_baseline(opt, base)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "app_version": APP_VERSION,
        "seed": DEFAULT_SEED,
        "runtime": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "pandas": pd.__version__,
        },
        "pytest_exit_code": proc.returncode,
        "pytest_passed": proc.returncode == 0,
        "milp_is_optimal": opt["solver"]["is_optimal"],
        "milp_independent_verification": opt["verification"],
        "baseline_independent_verification": base["verification"],
        "baseline_comparison_summary": comp.get("summary"),
        "all_validations_passed": bool(
            proc.returncode == 0
            and opt["solver"]["is_optimal"]
            and opt["verification"]["passed"]
            and base["verification"]["passed"]
        ),
    }

    out_path = OUTPUTS_DIR / "validation_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Saved validation report -> {out_path}")
    print(f"ALL VALIDATIONS PASSED: {report['all_validations_passed']}")
    return 0 if report["all_validations_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
