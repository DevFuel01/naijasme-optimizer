"""Automated Verification Tests R–U for Modules 06–10 Upgrades.

- TEST R (Module 06): All 13 mathematical calculators (analytical precision + zero-denominator safety + API).
- TEST S (Module 07): Multi-Supplier Selection MILP (cost switching, aggregate supplier cap, 8-point verifier),
  binding constraint slack diagnostics, and saved run history / side-by-side comparison API.
- TEST T (Module 08 & 09): MILP-driven Capital Allocation (-30% to +30% simulator) & all 12 Predefined Scenarios
  plus persistent SQLite Saved Scenarios (Save, Duplicate, Delete, Side-by-Side Compare).
- TEST U (Module 10): All 11 sensitivity parameters (including storage & supplier capacity), Tornado impact ranking,
  and 2-variable multi-parameter interaction grid.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from naijasme.api.app import create_app
from naijasme.engine.calculators import CALCULATOR_REGISTRY, run_calculator
from naijasme.engine.capital_financial import analyze_capital_allocation
from naijasme.engine.milp_optimizer import OptimizationProblem, solve_inventory_milp
from naijasme.engine.multi_supplier_milp import (
    MultiSupplierProblem,
    SupplierQuote,
    build_default_multi_supplier_quotes,
    solve_multi_supplier_milp,
)
from naijasme.engine.scenarios import PREDEFINED_SCENARIO_CATALOG, run_default_scenarios
from naijasme.engine.sensitivity import (
    SUPPORTED_SENSITIVITY_PARAMETERS,
    run_one_way_sensitivity,
    run_tornado_analysis,
    run_two_way_sensitivity,
)


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "test_m06_10.sqlite3")
    with TestClient(app) as tc:
        yield tc


# ===========================================================================
# TEST R — MODULE 06: ALL 13 MATHEMATICAL CALCULATORS
# ===========================================================================


def test_r_all_13_calculators_analytical_and_zero_safe() -> None:
    assert len(CALCULATOR_REGISTRY) == 13

    # 1. EOQ
    r_eoq = run_calculator("eoq", {"annual_demand": 2000, "ordering_cost": 4000, "holding_cost": 400})
    assert math.isclose(r_eoq["result"]["primary_value"], 200.0, rel_tol=1e-9)
    assert r_eoq["result"]["recommended_integer"] == 200

    # 2. ROP & 3. Safety Stock
    r_ss = run_calculator("safety_stock", {"daily_demand_std": 5.0, "lead_time_days": 4.0, "service_level": 0.95})
    assert r_ss["result"]["primary_value"] > 0.0
    r_rop = run_calculator(
        "rop",
        {"avg_daily_demand": 20.0, "lead_time_days": 4.0, "daily_demand_std": 5.0, "service_level": 0.95},
    )
    assert math.isclose(r_rop["result"]["primary_value"], 80.0 + r_ss["result"]["primary_value"], rel_tol=1e-9)

    # 4. Total Inventory Cost
    r_tot = run_calculator(
        "total_inventory_cost",
        {"purchase_cost": 100000, "ordering_cost": 15000, "holding_cost": 5000, "stockout_cost": 2500},
    )
    assert math.isclose(r_tot["result"]["primary_value"], 122500.0, rel_tol=1e-9)
    assert math.isclose(r_tot["result"]["inventory_operating_cost_ngn"], 22500.0, rel_tol=1e-9)

    # 5. Holding Cost
    r_hold = run_calculator("holding_cost", {"average_inventory": 100, "safety_stock": 20, "holding_cost_per_unit": 250})
    assert math.isclose(r_hold["result"]["primary_value"], 30000.0, rel_tol=1e-9)

    # 6. Ordering Cost
    r_ord = run_calculator("ordering_cost", {"annual_demand": 2400, "order_quantity": 200, "fixed_order_cost": 5000})
    assert math.isclose(r_ord["result"]["primary_value"], 60000.0, rel_tol=1e-9)

    # 7. Stockout Cost
    r_stk = run_calculator(
        "stockout_cost",
        {"unmet_units": 30, "shortage_penalty_per_unit": 1500, "unit_cost": 1000, "retail_price": 1300},
    )
    assert math.isclose(r_stk["result"]["primary_value"], 45000.0, rel_tol=1e-9)
    assert math.isclose(r_stk["result"]["lost_gross_margin_ngn"], 9000.0, rel_tol=1e-9)

    # 8. Inventory Turnover + zero-denominator guard
    r_turn = run_calculator("inventory_turnover", {"cogs": 600000, "average_inventory_value": 100000, "period_days": 365})
    assert math.isclose(r_turn["result"]["primary_value"], 6.0, rel_tol=1e-9)
    r_turn_zero = run_calculator("inventory_turnover", {"cogs": 600000, "average_inventory_value": 0})
    assert r_turn_zero["result"]["primary_value"] is None
    assert r_turn_zero["result"]["status"] == "undefined_zero_average_inventory"

    # 9. Fill Rate + zero-denominator guard
    r_fr = run_calculator("fill_rate", {"total_demand_units": 500, "unmet_demand_units": 25})
    assert math.isclose(r_fr["result"]["primary_value"], 95.0, rel_tol=1e-9)
    r_fr_zero = run_calculator("fill_rate", {"total_demand_units": 0, "unmet_demand_units": 0})
    assert r_fr_zero["result"]["primary_value"] is None

    # 10. Budget Utilization + zero-denominator guard
    r_bu = run_calculator("budget_utilization", {"purchase_expenditure": 640000, "available_budget": 800000})
    assert math.isclose(r_bu["result"]["primary_value"], 80.0, rel_tol=1e-9)
    assert math.isclose(r_bu["result"]["remaining_budget_ngn"], 160000.0, rel_tol=1e-9)
    r_bu_zero = run_calculator("budget_utilization", {"purchase_expenditure": 100, "available_budget": 0})
    assert r_bu_zero["result"]["primary_value"] is None

    # 11. Average Inventory (both cycle & midpoint modes)
    r_avg1 = run_calculator("average_inventory", {"order_quantity": 200, "safety_stock": 25, "unit_cost": 1000})
    assert math.isclose(r_avg1["result"]["primary_value"], 125.0, rel_tol=1e-9)
    assert math.isclose(r_avg1["result"]["average_inventory_value_ngn"], 125000.0, rel_tol=1e-9)
    r_avg2 = run_calculator("average_inventory", {"beginning_inventory": 100, "ending_inventory": 40})
    assert math.isclose(r_avg2["result"]["primary_value"], 70.0, rel_tol=1e-9)

    # 12. ABC Classification
    r_abc = run_calculator(
        "abc_classification",
        {
            "items": [
                {"sku": "A1", "name": "High", "annual_demand": 1000, "unit_cost": 1000},
                {"sku": "B1", "name": "Mid", "annual_demand": 200, "unit_cost": 500},
                {"sku": "C1", "name": "Low", "annual_demand": 50, "unit_cost": 100},
            ]
        },
    )
    assert r_abc["result"]["classified_items"][0]["abc_class"] == "A"
    assert math.isclose(r_abc["result"]["primary_value"], 1105000.0, rel_tol=1e-9)

    # 13. Reorder Frequency
    r_rf = run_calculator("reorder_frequency", {"annual_demand": 3650, "order_quantity": 365, "operating_days_per_year": 365})
    assert math.isclose(r_rf["result"]["primary_value"], 10.0, rel_tol=1e-9)
    assert math.isclose(r_rf["result"]["cycle_length_days"], 36.5, rel_tol=1e-9)


def test_r_calculator_api_endpoints(client: TestClient) -> None:
    r_list = client.get("/api/calculators")
    assert r_list.status_code == 200
    assert r_list.json()["results"]["count"] == 13

    r_run = client.post("/api/calculators/fill_rate", json={"inputs": {"total_demand_units": 400, "unmet_demand_units": 40}})
    assert r_run.status_code == 200
    assert math.isclose(r_run.json()["results"]["result"]["primary_value"], 90.0, rel_tol=1e-9)


# ===========================================================================
# TEST S — MODULE 07: MULTI-SUPPLIER MILP, BINDING CONSTRAINTS & RUN COMPARE
# ===========================================================================


def test_s_multi_supplier_milp_switching_capacity_and_verifier(sample_problem: OptimizationProblem, sample_dataset: dict) -> None:
    single_res = solve_inventory_milp(sample_problem)
    assert single_res["solver"]["is_optimal"] is True
    assert "binding_constraints" in single_res
    assert "Budget" in single_res["binding_constraints"]["active_constraint_types"]

    quotes = [SupplierQuote(**q) for q in build_default_multi_supplier_quotes(sample_dataset["products"])]
    ms_prob = MultiSupplierProblem(
        products=sample_problem.products,
        quotes=quotes,
        demands=sample_problem.demands,
        budgets=sample_problem.budgets,
        storage_capacities=sample_problem.storage_capacities,
        supplier_aggregate_capacities={"SUP-BULK-ALT": 600},
        period_days=sample_problem.period_days,
    )
    ms_res = solve_multi_supplier_milp(ms_prob)
    assert ms_res["solver"]["is_optimal"] is True
    assert ms_res["verification"]["passed"] is True
    assert len(ms_res["verification"]["checks"]) == 8

    # Secondary bulk quote (4% cheaper) must yield strictly lower or equal total cost vs single-supplier benchmark
    single_cost = single_res["metrics"]["costs"]["total_inventory_cost"]
    ms_cost = ms_res["costs"]["total_inventory_cost"]
    assert ms_cost <= single_cost + 1e-4

    # Verify aggregate supplier capacity check passed
    agg_check = next(c for c in ms_res["verification"]["checks"] if c["name"] == "supplier_quotes_moq_and_capacity")
    assert agg_check["passed"] is True


def test_s_optimize_history_compare_and_multi_supplier_api(client: TestClient) -> None:
    r1 = client.post("/api/optimize/run", json={"run_label": "Run Alpha", "budgets": [800000, 800000, 800000, 800000]})
    assert r1.status_code == 200
    id1 = r1.json()["results"]["run_id"]

    r2 = client.post("/api/optimize/run", json={"run_label": "Run Tight", "budgets": [600000, 600000, 600000, 600000]})
    assert r2.status_code == 200
    id2 = r2.json()["results"]["run_id"]

    hist = client.get("/api/optimize/history")
    assert hist.status_code == 200
    assert hist.json()["results"]["count"] >= 2

    cmp_r = client.post("/api/optimize/compare", json={"run_id_a": id1, "run_id_b": id2})
    assert cmp_r.status_code == 200
    deltas = cmp_r.json()["results"]["deltas_b_minus_a"]
    assert deltas["total_cost_ngn"] > 0.0  # Tighter budget cannot decrease optimal cost

    ms_r = client.post("/api/optimize/multi-supplier", json={})
    assert ms_r.status_code == 200
    assert ms_r.json()["results"]["multi_supplier"]["verification"]["passed"] is True


# ===========================================================================
# TEST T — MODULES 08 & 09: CAPITAL ALLOCATION + 12 PREDEFINED & SAVED SCENARIOS
# ===========================================================================


def test_t_capital_allocation_milp_reduction_and_increase(sample_problem: OptimizationProblem) -> None:
    cap = analyze_capital_allocation(sample_problem, instant_cash_ngn=500000.0)
    ms = cap["milp_allocation_summary"]
    assert ms["available"] is True
    assert ms["is_optimal"] is True
    assert abs((ms["total_allocated_capital_ngn"] + ms["remaining_capital_ngn"]) - ms["total_available_budget_ngn"]) < 1e-2
    assert len(cap["milp_product_allocation"]) == len(sample_problem.products)

    fr = cap["efficiency_frontier"]
    assert len(fr) == 7  # -30, -20, -10, 0, +10, +20, +30%
    dirs = [f["direction"] for f in fr]
    assert dirs.count("reduction") == 3
    assert dirs.count("baseline") == 1
    assert dirs.count("increase") == 3
    # Non-increasing cost as budget increases
    costs = [f["total_inventory_cost"] for f in fr]
    for i in range(len(costs) - 1):
        assert costs[i + 1] <= costs[i] + 1e-4


def test_t_all_12_predefined_scenarios_and_saved_crud(client: TestClient, sample_problem: OptimizationProblem) -> None:
    assert len(PREDEFINED_SCENARIO_CATALOG) == 12
    sc_res = run_default_scenarios(sample_problem)
    assert len(sc_res["scenarios"]) == 14  # 12 predefined including 3 capital-reduction tiers
    assert all(s["optimized"]["solver"]["is_optimal"] for s in sc_res["scenarios"])
    assert all(s["optimized"]["verification"]["passed"] for s in sc_res["scenarios"])

    # API saved scenarios CRUD + duplicate + side-by-side compare
    r_save = client.post(
        "/api/scenarios/saved",
        json={
            "name": "Q4 Festive Surge",
            "description": "High demand + tighter supplier cap",
            "demand_multiplier": 1.25,
            "supplier_capacity_multiplier": 0.85,
            "seasonal_multipliers": [1.0, 1.1, 1.2, 1.3],
        },
    )
    assert r_save.status_code == 200
    sc_id = r_save.json()["results"]["scenario"]["scenario_id"]

    r_dup = client.post(f"/api/scenarios/saved/{sc_id}/duplicate")
    assert r_dup.status_code == 200
    dup_id = r_dup.json()["results"]["scenario"]["scenario_id"]
    assert dup_id != sc_id

    r_cmp = client.post(
        "/api/scenarios/compare",
        json={"predefined_keys": ["normal_operations", "purchase_price_increase"], "saved_scenario_ids": [sc_id]},
    )
    assert r_cmp.status_code == 200
    assert r_cmp.json()["results"]["side_by_side_comparison"]["scenario_count"] == 3

    r_del = client.delete(f"/api/scenarios/saved/{dup_id}")
    assert r_del.status_code == 200


# ===========================================================================
# TEST U — MODULE 10: 11 PARAMETERS, TORNADO RANKING & 2-VARIABLE GRID
# ===========================================================================


def test_u_sensitivity_11_params_tornado_and_two_way(client: TestClient, sample_problem: OptimizationProblem) -> None:
    assert len(SUPPORTED_SENSITIVITY_PARAMETERS) == 11
    assert "storage_capacity" in SUPPORTED_SENSITIVITY_PARAMETERS
    assert "supplier_capacity" in SUPPORTED_SENSITIVITY_PARAMETERS

    # Sweep new supplier_capacity parameter and verify binding constraint detection
    sup_res = run_one_way_sensitivity(sample_problem, parameter="supplier_capacity", levels=[0.50, 0.75, 1.00], include_baseline=False)
    assert len(sup_res["points"]) == 3
    assert all(p["is_optimal"] and p["verification_passed"] for p in sup_res["points"])
    assert "Supplier Max" in sup_res["points"][0]["binding_constraints"]

    # Tornado ranking
    tor = run_tornado_analysis(sample_problem, perturbation_pct=0.20)
    assert len(tor["bars"]) == 8
    assert len(tor["analytical_risk_bars"]) == 3
    # Bars must be sorted descending by cost_swing_ngn
    swings = [b["cost_swing_ngn"] for b in tor["bars"]]
    assert swings == sorted(swings, reverse=True)

    # 2-Variable grid (3 x 3)
    tw = run_two_way_sensitivity(sample_problem, "budget", "demand", [0.80, 1.00, 1.20], [0.80, 1.00, 1.20])
    assert len(tw["cells"]) == 9
    assert len(tw["cost_matrix"]) == 3 and len(tw["cost_matrix"][0]) == 3

    # API endpoints for Tornado & Two-Way
    r_tor = client.post("/api/sensitivity/tornado", json={"perturbation_pct": 0.15})
    assert r_tor.status_code == 200
    assert len(r_tor.json()["results"]["bars"]) == 8

    r_tw = client.post(
        "/api/sensitivity/two-way",
        json={"param_x": "budget", "param_y": "storage_capacity", "levels_x": [0.8, 1.0], "levels_y": [0.6, 1.0]},
    )
    assert r_tw.status_code == 200
    assert len(r_tw.json()["results"]["cells"]) == 4
