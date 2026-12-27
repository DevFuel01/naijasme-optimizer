"""Performance metrics zero-denominator safety and cost separation tests."""

from __future__ import annotations

import numpy as np

from naijasme.engine.metrics import compute_inventory_metrics, safe_policy_diff


def test_zero_denominator_metrics_return_explicit_undefined_state() -> None:
    metrics = compute_inventory_metrics(
        product_ids=["P1"],
        product_names=["Rice"],
        unit_costs=np.array([1000.0]),
        fixed_order_costs=np.array([500.0]),
        holding_costs=np.array([10.0]),
        shortage_penalties=np.array([1500.0]),
        storage_volumes=np.array([0.01]),
        initial_inventory=np.array([0.0]),
        demands=np.array([[0.0]]),
        quantities=np.array([[0.0]]),
        ending_inventory=np.array([[0.0]]),
        unmet_demand=np.array([[0.0]]),
        order_flags=np.array([[0.0]]),
        budgets=np.array([0.0]),
        storage_capacities=np.array([0.0]),
    )
    assert metrics["service_and_demand"]["fill_rate_pct"] is None
    assert metrics["service_and_demand"]["fill_rate_status"] == "undefined_zero_demand"
    assert metrics["purchasing_and_resources"]["budget_utilization_pct"] is None
    assert metrics["purchasing_and_resources"]["budget_utilization_status"] == "undefined_zero_budget"
    assert metrics["efficiency"]["inventory_turnover"] is None
    assert metrics["efficiency"]["inventory_turnover_status"] == "undefined_zero_average_inventory"


def test_safe_percentage_diff_zero_baseline_handling() -> None:
    diff = safe_policy_diff(optimized_value=150.0, baseline_value=0.0)
    assert diff["absolute_diff"] == 150.0
    assert diff["percentage_diff"] is None
    assert diff["status"] == "not_applicable_zero_baseline"
