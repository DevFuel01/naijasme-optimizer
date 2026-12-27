"""TEST L: Monte Carlo reproducibility (CRN, seed=42), distribution validity, and statistical orderings."""

from __future__ import annotations

import pytest

from naijasme.engine.milp_optimizer import OptimizationProblem
from naijasme.engine.monte_carlo import run_monte_carlo_evaluation


def test_l_monte_carlo_exact_reproducibility(sample_problem: OptimizationProblem) -> None:
    res1 = run_monte_carlo_evaluation(
        sample_problem, n_simulations=200, seed=42, distribution="normal_truncated"
    )
    res2 = run_monte_carlo_evaluation(
        sample_problem, n_simulations=200, seed=42, distribution="normal_truncated"
    )
    assert res1["feasible"] is True
    assert res1["optimized_summary"] == res2["optimized_summary"]
    assert res1["baseline_summary"] == res2["baseline_summary"]
    assert res1["paired_comparison"] == res2["paired_comparison"]


@pytest.mark.parametrize("dist", ["normal_truncated", "poisson", "negative_binomial"])
def test_monte_carlo_all_distributions_statistical_invariants(
    sample_problem: OptimizationProblem, dist: str
) -> None:
    res = run_monte_carlo_evaluation(sample_problem, n_simulations=150, seed=42, distribution=dist)
    assert res["feasible"] is True
    assert res["configuration"]["common_random_numbers"] is True
    assert "not a two-stage stochastic" in res["configuration"]["methodology_disclosure"].lower()

    for summary in (res["optimized_summary"], res["baseline_summary"]):
        cost_stats = summary["total_inventory_cost"]
        assert cost_stats["p5"] <= cost_stats["median"] <= cost_stats["p95"]
        assert cost_stats["min"] <= cost_stats["p5"]
        assert cost_stats["p95"] <= cost_stats["max"]
        assert cost_stats["std"] >= 0.0

        fr_stats = summary["fill_rate_pct"]
        assert 0.0 <= fr_stats["min"] <= fr_stats["max"] <= 100.0 + 1e-9
        assert fr_stats["p5"] <= fr_stats["median"] <= fr_stats["p95"]
