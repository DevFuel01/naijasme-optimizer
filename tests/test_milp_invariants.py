"""TESTS D through J: MILP mathematical invariant, constraint, integrality, and infeasibility tests."""

from __future__ import annotations

import math

import numpy as np

from naijasme.engine.milp_optimizer import OptimizationProblem, ProductSpec, solve_inventory_milp


def _make_sku(
    pid: str = "P1",
    unit_cost: float = 100.0,
    fixed_order_cost: float = 0.0,
    holding_cost: float = 5.0,
    shortage_penalty: float = 500.0,
    storage_volume: float = 1.0,
    moq: int = 0,
    max_qty: int = 100,
    initial_inventory: int = 0,
) -> ProductSpec:
    return ProductSpec(
        product_id=pid,
        product_name=f"Product {pid}",
        unit_cost=unit_cost,
        fixed_order_cost=fixed_order_cost,
        holding_cost_per_period=holding_cost,
        shortage_penalty=shortage_penalty,
        storage_volume=storage_volume,
        moq=moq,
        max_supplier_qty=max_qty,
        initial_inventory=initial_inventory,
    )


def test_d_inventory_conservation_analytical_reference() -> None:
    """TEST D: Reference Case 2 — exact 3-period inventory balance and horizon flow conservation."""
    problem = OptimizationProblem(
        products=[_make_sku("P1", unit_cost=100.0, holding_cost=5.0, shortage_penalty=500.0, max_qty=50, initial_inventory=20)],
        demands=np.array([[30.0, 40.0, 25.0]]),
        budgets=np.array([5000.0, 0.0, 1000.0]),
        storage_capacities=np.array([100.0, 100.0, 100.0]),
    )
    res = solve_inventory_milp(problem)
    assert res["solver"]["is_optimal"] is True
    assert res["verification"]["passed"] is True
    assert res["decisions"]["purchase_quantities"] == [[50, 0, 10]]
    assert res["decisions"]["ending_inventory"] == [[40, 0, 0]]
    assert res["decisions"]["unmet_demand"] == [[0.0, 0.0, 15.0]]
    assert math.isclose(res["solver"]["objective_value"], 13700.0, abs_tol=1e-4)


def test_e_budget_constraint_analytical_reference() -> None:
    """TEST E: Reference Case 3 — tight budget prioritizes higher (p - c)/c SKU exactly."""
    p1 = _make_sku("P1", unit_cost=1000.0, holding_cost=10.0, shortage_penalty=2500.0)
    p2 = _make_sku("P2", unit_cost=2000.0, holding_cost=10.0, shortage_penalty=3000.0)
    problem = OptimizationProblem(
        products=[p1, p2],
        demands=np.array([[10.0], [10.0]]),
        budgets=np.array([16000.0]),
        storage_capacities=np.array([1000.0]),
    )
    res = solve_inventory_milp(problem)
    assert res["solver"]["is_optimal"] is True
    assert res["verification"]["passed"] is True
    assert res["decisions"]["purchase_quantities"] == [[10], [3]]
    assert res["decisions"]["unmet_demand"] == [[0.0], [7.0]]
    assert math.isclose(res["solver"]["objective_value"], 37000.0, abs_tol=1e-4)
    assert math.isclose(res["metrics"]["purchasing_and_resources"]["budget_utilization_pct"], 100.0, abs_tol=1e-6)
    assert math.isclose(res["metrics"]["service_and_demand"]["fill_rate_pct"], 65.0, abs_tol=1e-6)


def test_f_storage_capacity_enforcement() -> None:
    """TEST F: Shared storage capacity strictly limits carried ending inventory across periods."""
    # Period 2 has budget=0, so the solver wants to pre-buy in Period 1 and carry inventory.
    # Storage capacity W[1] = 10.0 with v = 2.0 caps ending inventory at floor(10/2) = 5 units.
    p1 = _make_sku("P1", unit_cost=100.0, holding_cost=1.0, shortage_penalty=1000.0, storage_volume=2.0, max_qty=100)
    problem = OptimizationProblem(
        products=[p1],
        demands=np.array([[10.0, 20.0]]),
        budgets=np.array([10000.0, 0.0]),
        storage_capacities=np.array([10.0, 10.0]),
    )
    res = solve_inventory_milp(problem)
    assert res["solver"]["is_optimal"] is True
    assert res["verification"]["passed"] is True
    # Period 1 can buy 10 (for period 1 demand) + 5 (max ending stock fitting 10 m^3) = 15 units
    assert res["decisions"]["purchase_quantities"] == [[15, 0]]
    assert res["decisions"]["ending_inventory"] == [[5, 0]]
    assert res["decisions"]["unmet_demand"] == [[0.0, 15.0]]


def test_g_supplier_maximum_quantity_restriction() -> None:
    """TEST G: q[i,t] <= M[i]*y[i,t] caps replenishment even when budget and storage are abundant."""
    p1 = _make_sku("P1", unit_cost=100.0, fixed_order_cost=50.0, holding_cost=2.0, shortage_penalty=500.0, max_qty=12)
    problem = OptimizationProblem(
        products=[p1],
        demands=np.array([[25.0]]),
        budgets=np.array([100000.0]),
        storage_capacities=np.array([1000.0]),
    )
    res = solve_inventory_milp(problem)
    assert res["solver"]["is_optimal"] is True
    assert res["verification"]["passed"] is True
    assert res["decisions"]["purchase_quantities"] == [[12]]
    assert res["decisions"]["order_placed"] == [[1]]
    assert res["decisions"]["unmet_demand"] == [[13.0]]


def test_h_minimum_order_quantity_restriction() -> None:
    """TEST H: MOQ enforces binary jump (either q=0,y=0 OR q>=MOQ,y=1)."""
    # Demand is 5, MOQ is 20. Buying 20 costs 20*100 + 15*5(hold) = 2075; not buying costs 5*500 = 2500.
    # So optimal action must jump to q=20 (not 5!).
    p1 = _make_sku("P1", unit_cost=100.0, fixed_order_cost=0.0, holding_cost=5.0, shortage_penalty=500.0, moq=20, max_qty=100)
    problem = OptimizationProblem(
        products=[p1],
        demands=np.array([[5.0]]),
        budgets=np.array([10000.0]),
        storage_capacities=np.array([100.0]),
    )
    res = solve_inventory_milp(problem)
    assert res["solver"]["is_optimal"] is True
    assert res["verification"]["passed"] is True
    assert res["decisions"]["purchase_quantities"] == [[20]]
    assert res["decisions"]["order_placed"] == [[1]]
    assert res["decisions"]["ending_inventory"] == [[15]]

    # Now lower budget to 1500 (can afford at most 15 < MOQ=20) => MUST order 0 with y=0!
    problem_tight = OptimizationProblem(
        products=[p1],
        demands=np.array([[5.0]]),
        budgets=np.array([1500.0]),
        storage_capacities=np.array([100.0]),
    )
    res_tight = solve_inventory_milp(problem_tight)
    assert res_tight["solver"]["is_optimal"] is True
    assert res_tight["verification"]["passed"] is True
    assert res_tight["decisions"]["purchase_quantities"] == [[0]]
    assert res_tight["decisions"]["order_placed"] == [[0]]
    assert res_tight["decisions"]["unmet_demand"] == [[5.0]]


def test_i_integer_purchasing_and_inventory_quantities(sample_problem: OptimizationProblem) -> None:
    """TEST I: Full sample SME problem yields strictly integer q, I and binary y."""
    res = solve_inventory_milp(sample_problem)
    assert res["solver"]["is_optimal"] is True
    assert res["verification"]["passed"] is True

    q = np.array(res["decisions"]["purchase_quantities"])
    inv = np.array(res["decisions"]["ending_inventory"])
    y = np.array(res["decisions"]["order_placed"])

    assert np.issubdtype(q.dtype, np.integer)
    assert np.issubdtype(inv.dtype, np.integer)
    assert set(np.unique(y)).issubset({0, 1})


def test_j_infeasible_model_detection() -> None:
    """TEST J: Unavoidable storage overflow from initial stock is honestly reported as INFEASIBLE."""
    p1 = _make_sku("P1", unit_cost=100.0, storage_volume=1.0, initial_inventory=200)
    problem = OptimizationProblem(
        products=[p1],
        demands=np.array([[10.0]]),
        budgets=np.array([10000.0]),
        storage_capacities=np.array([50.0]),  # Forced ending stock >= 190 > 50!
    )
    res = solve_inventory_milp(problem)
    assert res["solver"]["status"] == "infeasible"
    assert res["solver"]["is_optimal"] is False
    assert res["solver"]["is_feasible"] is False
    assert res["decisions"] is None
    assert res["verification"]["passed"] is False
    assert len(res["solver"]["infeasibility_reasons"]) >= 1


def test_economic_warning_when_penalty_below_unit_cost() -> None:
    """Solver emits an explicit warning if p[i] <= c[i] and rationally declines ordering."""
    p1 = _make_sku("P1", unit_cost=500.0, shortage_penalty=300.0)
    problem = OptimizationProblem(
        products=[p1],
        demands=np.array([[10.0]]),
        budgets=np.array([10000.0]),
        storage_capacities=np.array([100.0]),
    )
    res = solve_inventory_milp(problem)
    assert res["solver"]["is_optimal"] is True
    assert res["decisions"]["purchase_quantities"] == [[0]]
    assert any("Economic warning" in w for w in res["warnings"])
