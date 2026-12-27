"""Reproducible MILP Optimization Experiment runner -> outputs/optimization_expected.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from naijasme.config import DEFAULT_SERVICE_LEVEL, OUTPUTS_DIR
from naijasme.engine.baseline import compare_optimized_vs_baseline, simulate_baseline_policy
from naijasme.engine.data_loader import build_problem_from_dict, load_sample_dataset
from naijasme.engine.milp_optimizer import solve_inventory_milp


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    problem = build_problem_from_dict(load_sample_dataset())
    opt = solve_inventory_milp(problem)
    base = simulate_baseline_policy(problem, service_level=DEFAULT_SERVICE_LEVEL)
    comp = compare_optimized_vs_baseline(opt, base)
    bundle = {"optimization": opt, "baseline": base, "comparison": comp}
    out = OUTPUTS_DIR / "optimization_expected.json"
    out.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    m = opt["metrics"]
    print(f"[MILP] Status={opt['solver']['status']} | Optimal={opt['solver']['is_optimal']} | "
          f"Verified={opt['verification']['passed']} | "
          f"Total Cost=NGN {m['costs']['total_inventory_cost']:,.2f} | "
          f"Fill Rate={m['service_and_demand']['fill_rate_pct']:.2f}% | "
          f"Solve={opt['solver']['solve_time_ms']:.1f} ms")
    print(comp["summary"])
    print(f"Saved -> {out}")


if __name__ == "__main__":
    main()
