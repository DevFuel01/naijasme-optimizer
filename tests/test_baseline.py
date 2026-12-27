"""TEST K: Baseline reproducibility, feasibility verification, and fair MILP comparison."""

from __future__ import annotations

from naijasme.engine.baseline import compare_optimized_vs_baseline, simulate_baseline_policy
from naijasme.engine.milp_optimizer import OptimizationProblem, solve_inventory_milp


def test_k_baseline_reproducibility_and_constraint_feasibility(sample_problem: OptimizationProblem) -> None:
    run1 = simulate_baseline_policy(sample_problem, service_level=0.95)
    run2 = simulate_baseline_policy(sample_problem, service_level=0.95)

    assert run1["verification"]["passed"] is True
    assert run1["decisions"] == run2["decisions"]
    assert run1["metrics"]["costs"] == run2["metrics"]["costs"]


def test_milp_does_not_exceed_baseline_cost_on_identical_problem(sample_problem: OptimizationProblem) -> None:
    """Since baseline is feasible for the MILP, proven optimal Z*_MILP must be <= Z_baseline."""
    opt = solve_inventory_milp(sample_problem)
    base = simulate_baseline_policy(sample_problem)

    assert opt["solver"]["is_optimal"] is True
    assert opt["verification"]["passed"] is True
    assert base["verification"]["passed"] is True

    z_opt = opt["metrics"]["costs"]["total_inventory_cost"]
    z_base = base["metrics"]["costs"]["total_inventory_cost"]
    assert z_opt <= z_base + 1e-6

    comp = compare_optimized_vs_baseline(opt, base)
    assert comp["comparable"] is True
    assert comp["metrics_comparison"]["total_inventory_cost"]["absolute_diff"] <= 1e-6
