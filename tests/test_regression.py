"""Regression tests verifying live engine outputs match committed expected output files."""

from __future__ import annotations

import json
import math

from naijasme.config import DEFAULT_MONTE_CARLO_RUNS, DEFAULT_SEED, DEFAULT_SERVICE_LEVEL, OUTPUTS_DIR
from naijasme.engine.baseline import simulate_baseline_policy
from naijasme.engine.milp_optimizer import OptimizationProblem, solve_inventory_milp
from naijasme.engine.monte_carlo import run_monte_carlo_evaluation


def test_regression_optimization_matches_expected_output(sample_problem: OptimizationProblem) -> None:
    expected_path = OUTPUTS_DIR / "optimization_expected.json"
    assert expected_path.exists(), "outputs/optimization_expected.json must exist"
    expected = json.loads(expected_path.read_text(encoding="utf-8"))

    live = solve_inventory_milp(sample_problem)
    assert live["solver"]["is_optimal"] is True
    assert live["verification"]["passed"] is True

    exp_cost = expected["optimization"]["metrics"]["costs"]["total_inventory_cost"]
    live_cost = live["metrics"]["costs"]["total_inventory_cost"]
    assert math.isclose(live_cost, exp_cost, abs_tol=1e-2)

    exp_fill = expected["optimization"]["metrics"]["service_and_demand"]["fill_rate_pct"]
    live_fill = live["metrics"]["service_and_demand"]["fill_rate_pct"]
    assert math.isclose(live_fill, exp_fill, abs_tol=1e-4)


def test_regression_baseline_matches_expected_output(sample_problem: OptimizationProblem) -> None:
    expected_path = OUTPUTS_DIR / "baseline_expected.json"
    assert expected_path.exists(), "outputs/baseline_expected.json must exist"
    expected = json.loads(expected_path.read_text(encoding="utf-8"))

    live = simulate_baseline_policy(sample_problem, service_level=DEFAULT_SERVICE_LEVEL)
    assert live["verification"]["passed"] is True
    assert live["decisions"] == expected["decisions"]
    assert math.isclose(
        live["metrics"]["costs"]["total_inventory_cost"],
        expected["metrics"]["costs"]["total_inventory_cost"],
        abs_tol=1e-6,
    )


def test_regression_monte_carlo_matches_expected_output(sample_problem: OptimizationProblem) -> None:
    expected_path = OUTPUTS_DIR / "monte_carlo_expected.json"
    assert expected_path.exists(), "outputs/monte_carlo_expected.json must exist"
    expected = json.loads(expected_path.read_text(encoding="utf-8"))["normal_truncated"]

    live = run_monte_carlo_evaluation(
        sample_problem,
        n_simulations=DEFAULT_MONTE_CARLO_RUNS,
        seed=DEFAULT_SEED,
        distribution="normal_truncated",
        service_level=DEFAULT_SERVICE_LEVEL,
    )
    assert live["feasible"] is True
    assert math.isclose(
        live["optimized_summary"]["total_inventory_cost"]["mean"],
        expected["optimized_summary"]["total_inventory_cost"]["mean"],
        abs_tol=1e-2,
    )
    assert math.isclose(
        live["baseline_summary"]["total_inventory_cost"]["mean"],
        expected["baseline_summary"]["total_inventory_cost"]["mean"],
        abs_tol=1e-2,
    )
    assert math.isclose(
        live["paired_comparison"]["optimized_beats_baseline_cost_pct"],
        expected["paired_comparison"]["optimized_beats_baseline_cost_pct"],
        abs_tol=1e-6,
    )
