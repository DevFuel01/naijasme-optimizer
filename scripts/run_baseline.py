"""Reproducible Baseline Experiment runner -> outputs/baseline_expected.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from naijasme.config import DEFAULT_SERVICE_LEVEL, OUTPUTS_DIR
from naijasme.engine.baseline import simulate_baseline_policy
from naijasme.engine.data_loader import build_problem_from_dict, load_sample_dataset


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    problem = build_problem_from_dict(load_sample_dataset())
    res = simulate_baseline_policy(problem, service_level=DEFAULT_SERVICE_LEVEL)
    out = OUTPUTS_DIR / "baseline_expected.json"
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    m = res["metrics"]
    print(f"[Baseline] Verified={res['verification']['passed']} | "
          f"Total Cost=NGN {m['costs']['total_inventory_cost']:,.2f} | "
          f"Fill Rate={m['service_and_demand']['fill_rate_pct']:.2f}% | "
          f"Budget Util={m['purchasing_and_resources']['budget_utilization_pct']:.2f}%")
    print(f"Saved -> {out}")


if __name__ == "__main__":
    main()
