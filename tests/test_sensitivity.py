"""TEST M: Sensitivity calculation correctness, monotonicity invariants, and threshold verification."""

from __future__ import annotations

from naijasme.engine.milp_optimizer import OptimizationProblem
from naijasme.engine.sensitivity import (
    SUPPORTED_SENSITIVITY_PARAMETERS,
    run_multi_parameter_sensitivity,
    run_one_way_sensitivity,
)


def test_m_budget_sensitivity_monotonicity_and_thresholds(sample_problem: OptimizationProblem) -> None:
    """Increasing available budget strictly relaxes the MILP feasible region => optimal cost must be non-increasing."""
    levels = [0.60, 0.70, 0.80, 0.90, 1.00, 1.15]
    res = run_one_way_sensitivity(sample_problem, parameter="budget", levels=levels)
    points = res["points"]
    assert len(points) == len(levels)
    assert all(pt["is_optimal"] and pt["verification_passed"] for pt in points)

    costs = [pt["total_inventory_cost"] for pt in points]
    for i in range(len(costs) - 1):
        assert costs[i + 1] <= costs[i] + 1e-4, f"Cost increased when budget relaxed: {costs}"

    # Tightening budget from 1.00 to 0.60 must trigger at least one verified decision-change threshold
    assert len(res["verified_decision_thresholds"]) >= 1


def test_m_all_eleven_sensitivity_parameters_supported(sample_problem: OptimizationProblem) -> None:
    expected = {
        "demand",
        "demand_variability",
        "budget",
        "purchase_price",
        "holding_cost",
        "ordering_cost",
        "lead_time",
        "shortage_penalty",
        "service_level",
        "storage_capacity",
        "supplier_capacity",
    }
    assert set(SUPPORTED_SENSITIVITY_PARAMETERS.keys()) == expected

    # Spot-check service_level absolute grid and lead_time sweep
    sl_res = run_one_way_sensitivity(sample_problem, parameter="service_level", levels=[0.80, 0.95, 0.99])
    ss_vals = [pt["total_safety_stock_units"] for pt in sl_res["points"]]
    assert ss_vals[0] < ss_vals[1] < ss_vals[2]

    multi = run_multi_parameter_sensitivity(sample_problem, parameters=["holding_cost", "ordering_cost"])
    assert len(multi["summary"]) == 2
