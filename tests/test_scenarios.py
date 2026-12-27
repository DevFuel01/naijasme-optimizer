"""Scenario Laboratory engine tests (Scenarios 1 through 6)."""

from __future__ import annotations

from naijasme.engine.milp_optimizer import OptimizationProblem
from naijasme.engine.scenarios import run_default_scenarios, run_single_scenario


def test_all_twelve_predefined_scenarios_run_and_verify(sample_problem: OptimizationProblem) -> None:
    res = run_default_scenarios(sample_problem)
    scenarios = res["scenarios"]
    # 12 predefined scenarios (Scenario 5 expands to -10/-20/-30% budget tiers) = 14 runs
    assert len(scenarios) == 14
    ids = [s["scenario_id"] for s in scenarios]
    assert ids == [
        "normal_operations",
        "demand_shock",
        "demand_decrease",
        "supply_disruption",
        "capital_reduction_10",
        "capital_reduction_20",
        "capital_reduction_30",
        "budget_increase",
        "holding_cost_increase",
        "purchase_price_increase",
        "storage_reduction",
        "supplier_capacity_reduction",
        "seasonal_demand_increase",
        "combined_economic_pressure",
    ]
    for sc in scenarios:
        assert sc["optimized"]["solver"]["is_optimal"] is True
        assert sc["optimized"]["verification"]["passed"] is True
        assert sc["baseline"]["verification"]["passed"] is True

    # Capital reduction monotonicity: -30% budget cost >= -20% >= -10% >= normal >= +20% increase
    by_id = {s["scenario_id"]: s for s in scenarios}
    c_inc = by_id["budget_increase"]["optimized"]["metrics"]["costs"]["total_inventory_cost"]
    c_norm = by_id["normal_operations"]["optimized"]["metrics"]["costs"]["total_inventory_cost"]
    c_10 = by_id["capital_reduction_10"]["optimized"]["metrics"]["costs"]["total_inventory_cost"]
    c_20 = by_id["capital_reduction_20"]["optimized"]["metrics"]["costs"]["total_inventory_cost"]
    c_30 = by_id["capital_reduction_30"]["optimized"]["metrics"]["costs"]["total_inventory_cost"]
    assert c_inc <= c_norm + 1e-4 <= c_10 + 1e-4 <= c_20 + 1e-4 <= c_30 + 1e-4

    # Supply disruption increases safety stock strictly
    sd = by_id["supply_disruption"]
    assert sd["rop_safety_stock_analysis"]["total_safety_stock_delta_units"] > 0.0


def test_custom_scenario_execution(sample_problem: OptimizationProblem) -> None:
    custom = run_single_scenario(
        sample_problem,
        scenario_id="custom_stress",
        scenario_name="Custom Stress Test",
        description="Combined +15% demand and -15% budget.",
        demand_multiplier=1.15,
        budget_multiplier=0.85,
    )
    assert custom["optimized"]["solver"]["is_optimal"] is True
    assert custom["optimized"]["verification"]["passed"] is True
