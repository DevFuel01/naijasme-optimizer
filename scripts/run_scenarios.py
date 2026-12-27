"""Reproducible Scenario Stress-Test runner -> outputs/scenarios_expected.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from naijasme.config import DEFAULT_SERVICE_LEVEL, OUTPUTS_DIR
from naijasme.engine.data_loader import build_problem_from_dict, load_sample_dataset
from naijasme.engine.scenarios import run_default_scenarios


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    problem = build_problem_from_dict(load_sample_dataset())
    res = run_default_scenarios(problem, service_level=DEFAULT_SERVICE_LEVEL)
    out = OUTPUTS_DIR / "scenarios_expected.json"
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    for row in res["summary_table"]:
        print(f"  {row['scenario_name']:46s} | opt={row['is_optimal']} | "
              f"MILP=NGN {row['optimized_total_cost']:,.0f} ({row['optimized_fill_rate_pct']:.1f}%) | "
              f"Base=NGN {row['baseline_total_cost']:,.0f} ({row['baseline_fill_rate_pct']:.1f}%)")
    print(f"Saved -> {out}")


if __name__ == "__main__":
    main()
