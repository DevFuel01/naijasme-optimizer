"""Reproducible Monte Carlo Experiment runner (1,000 runs, seed=42) -> outputs/monte_carlo_expected.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from naijasme.config import DEFAULT_MONTE_CARLO_RUNS, DEFAULT_SEED, DEFAULT_SERVICE_LEVEL, OUTPUTS_DIR
from naijasme.engine.data_loader import build_problem_from_dict, load_sample_dataset
from naijasme.engine.monte_carlo import run_monte_carlo_evaluation


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    problem = build_problem_from_dict(load_sample_dataset())
    res_norm = run_monte_carlo_evaluation(
        problem,
        n_simulations=DEFAULT_MONTE_CARLO_RUNS,
        seed=DEFAULT_SEED,
        distribution="normal_truncated",
        service_level=DEFAULT_SERVICE_LEVEL,
    )
    res_pois = run_monte_carlo_evaluation(
        problem,
        n_simulations=DEFAULT_MONTE_CARLO_RUNS,
        seed=DEFAULT_SEED,
        distribution="poisson",
        service_level=DEFAULT_SERVICE_LEVEL,
    )
    bundle = {"normal_truncated": res_norm, "poisson": res_pois}
    out = OUTPUTS_DIR / "monte_carlo_expected.json"
    out.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    for label, r in bundle.items():
        oc = r["optimized_summary"]["total_inventory_cost"]
        bc = r["baseline_summary"]["total_inventory_cost"]
        ofr = r["optimized_summary"]["fill_rate_pct"]
        bfr = r["baseline_summary"]["fill_rate_pct"]
        win = r["paired_comparison"]["optimized_beats_baseline_cost_pct"]
        print(f"  [{label:16s}] MILP mean=NGN {oc['mean']:,.0f} (FR {ofr['mean']:.2f}%) vs "
              f"Base mean=NGN {bc['mean']:,.0f} (FR {bfr['mean']:.2f}%) | MILP wins {win:.1f}%")
    print(f"Saved -> {out}")


if __name__ == "__main__":
    main()
