"""Automated Verification Tests V–Z for Modules 11–15 Upgrades.

- TEST V (Module 11): Monte Carlo lead-time uncertainty, scenario regime uncertainty, ECDF monotonicity,
  box-plot quantile ordering, worst-case/CVaR bounds, simulation-vs-model uncertainty decomposition, and API.
- TEST W (Module 12): 3-Way Baseline Comparison (MILP vs Fixed-Qty (s, Q) vs Reorder-Point (s, S)),
  8-point verification of (s, S), inventory trajectory, and honest baseline-win disclosure.
- TEST X (Module 13): Purchase receipts, FEFO batch & expiry tracking, physical stock reconciliation variance math,
  multi-location inventory transfer, and barcode/QR lookup API.
- TEST Y (Module 14): Financial Objective-vs-Accounting-vs-Cash separation, category/supplier cost conservation,
  carrying-cost rates, price variation analytics, and scenario cost comparisons.
- TEST Z (Module 15): Competition 8-field Validation Center audit records, golden regression testing,
  and strict pass-gating.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from naijasme.api.app import create_app
from naijasme.engine.baseline import (
    build_three_way_policy_comparison,
    simulate_baseline_policy,
    simulate_rop_order_up_to_baseline,
)
from naijasme.engine.capital_financial import analyze_financial_performance
from naijasme.engine.data_loader import load_sample_supplier_deliveries
from naijasme.engine.milp_optimizer import OptimizationProblem, solve_inventory_milp
from naijasme.engine.monte_carlo import run_monte_carlo_evaluation


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "test_m11_15.sqlite3")
    with TestClient(app) as tc:
        yield tc


# ===========================================================================
# TEST V — MODULE 11: MONTE CARLO EXTENSIONS (LT, SCENARIO, ECDF, BOX, CVAR)
# ===========================================================================


def test_v_monte_carlo_lead_time_scenario_ecdf_box_and_uncertainty_split(sample_problem: OptimizationProblem) -> None:
    res = run_monte_carlo_evaluation(
        sample_problem,
        n_simulations=120,
        seed=42,
        distribution="normal_truncated",
        enable_lead_time_uncertainty=True,
        scenario_uncertainty_mode="regime_mix",
        include_scenario_comparison=True,
    )
    assert res["feasible"] is True
    assert res["configuration"]["enable_lead_time_uncertainty"] is True
    assert res["configuration"]["scenario_uncertainty_mode"] == "regime_mix"
    assert sum(res["configuration"]["regime_counts"].values()) == 120

    # Box-plot quantile ordering: min <= p5 <= q1 <= median <= q3 <= p95 <= max
    bx = res["distributions"]["box_plots"]["total_cost"]["optimized"]
    assert bx["min"] <= bx["p5"] <= bx["q1"] <= bx["median"] <= bx["q3"] <= bx["p95"] <= bx["max"]

    # ECDF monotonicity from 0% to 100%
    ec = res["distributions"]["ecdf_curves"]["total_cost"]["optimized"]
    assert ec["cdf_pct"][0] == 0.0 and ec["cdf_pct"][-1] == 100.0
    assert ec["x"] == sorted(ec["x"])

    # Worst-case & CVaR95 invariants
    wc = res["worst_case_outcomes"]["optimized"]
    assert wc["cvar95_total_cost_ngn"] >= bx["p95"] - 1e-6
    assert wc["worst_total_cost_ngn"] >= wc["cvar95_total_cost_ngn"] - 1e-6
    assert 0.0 <= wc["stockout_probability_pct"] <= 100.0

    # Budget histogram probabilities sum near 100%
    bh = res["distributions"]["budget_utilization_histogram"]
    assert abs(sum(bh["optimized_prob_pct"]) - 100.0) < 0.5

    # Scenario comparison chart data present (4 regimes)
    assert len(res["distributions"]["scenario_comparison"]) == 4

    # Uncertainty decomposition explicitly distinguishes simulation (aleatoric) vs model (epistemic)
    ud = res["uncertainty_decomposition"]
    assert ud["simulation_uncertainty_aleatoric"]["milp_cost_se_ngn"] >= 0.0
    assert len(ud["model_uncertainty_epistemic"]["structural_assumptions"]) >= 3

    # Exact reproducibility with identical seed
    res2 = run_monte_carlo_evaluation(
        sample_problem,
        n_simulations=120,
        seed=42,
        distribution="normal_truncated",
        enable_lead_time_uncertainty=True,
        scenario_uncertainty_mode="regime_mix",
    )
    assert res["optimized_summary"] == res2["optimized_summary"]


# ===========================================================================
# TEST W — MODULE 12: 3-WAY BASELINE COMPARISON & HONEST TRADE-OFF DISCLOSURE
# ===========================================================================


def test_w_three_way_baseline_and_honest_tradeoff_reporting(
    client: TestClient, sample_problem: OptimizationProblem
) -> None:
    opt = solve_inventory_milp(sample_problem)
    sq = simulate_baseline_policy(sample_problem, service_level=0.95)
    ss = simulate_rop_order_up_to_baseline(sample_problem, service_level=0.95)

    assert ss["verification"]["passed"] is True
    assert opt["metrics"]["costs"]["total_inventory_cost"] <= sq["metrics"]["costs"]["total_inventory_cost"] + 1e-4
    assert opt["metrics"]["costs"]["total_inventory_cost"] <= ss["metrics"]["costs"]["total_inventory_cost"] + 1e-4

    cmp = build_three_way_policy_comparison(sample_problem, opt, sq, ss)
    assert cmp["comparable"] is True
    assert len(cmp["inventory_level_comparison"]["optimized_units"]) == sample_problem.demands.shape[1] + 1

    # Honest audit MUST disclose metrics where a baseline incurs lower sub-cost (e.g. lower purchase cash outlay or fewer orders!)
    honest = cmp["honest_assessment"]
    assert len(honest["where_optimized_performs_better"]) >= 1
    assert len(honest["where_baseline_performs_better"]) >= 1  # Never hidden!

    # API endpoint check
    r = client.post("/api/baseline/compare-all")
    assert r.status_code == 200
    assert r.json()["results"]["rop_order_up_to_baseline"]["verification"]["passed"] is True


# ===========================================================================
# TEST X — MODULE 13: RECEIPTS, FEFO BATCHES, RECONCILIATION, TRANSFER & LOOKUP
# ===========================================================================


def test_x_monitoring_receipts_batches_reconciliation_transfer_and_lookup(client: TestClient) -> None:
    # 1. Overview includes seeded batches, locations, and historical trends
    ov = client.get("/api/monitoring/overview")
    assert ov.status_code == 200
    ov_res = ov.json()["results"]
    assert len(ov_res["batches"]) >= 5
    assert len(ov_res["location_summary"]) >= 2

    # 2. Record a purchase receipt & verify batch creation + stock increment
    ws_before = client.get("/api/workspace").json()["results"]["workspace"]
    p0 = ws_before["products"][0]
    before_qty = int(p0["current_inventory"])

    r_rec = client.post(
        "/api/monitoring/receipts",
        json={
            "product_id": p0["product_id"],
            "quantity": 40,
            "unit_cost_ngn": p0["unit_cost"],
            "location_id": "LOC-MAIN",
            "batch_number": "LOT-QA-999",
            "expiration_date": "2027-09-01",
            "po_reference": "PO-TEST-01",
        },
    )
    assert r_rec.status_code == 200
    assert r_rec.json()["results"]["movement"]["balance_after"] == before_qty + 40

    # 3. Barcode / Batch / SKU Lookup
    r_lk = client.get("/api/monitoring/lookup/LOT-QA-999")
    assert r_lk.status_code == 200
    assert r_lk.json()["results"]["product"]["product_id"] == p0["product_id"]
    if p0.get("barcode"):
        r_bc = client.get(f"/api/monitoring/lookup/{p0['barcode']}")
        assert r_bc.status_code == 200

    # 4. Multi-location transfer
    r_trf = client.post(
        "/api/monitoring/transfer",
        json={
            "product_id": p0["product_id"],
            "quantity": 10,
            "from_location_id": "LOC-MAIN",
            "to_location_id": "LOC-ANNEX",
            "reason": "QA transfer check",
        },
    )
    assert r_trf.status_code == 200
    assert r_trf.json()["results"]["transferred_qty"] == 10

    # 5. Physical stock reconciliation (exact unit & NGN variance)
    target_count = before_qty + 35  # variance of -5 units vs (before_qty + 40)
    r_recon = client.post(
        "/api/monitoring/reconcile",
        json={
            "items": [{"product_id": p0["product_id"], "counted_qty": target_count}],
            "reason": "QA cycle count",
        },
    )
    assert r_recon.status_code == 200
    rec_res = r_recon.json()["results"]
    assert rec_res["adjusted_skus_count"] == 1
    assert rec_res["net_unit_variance"] == -5
    assert math.isclose(rec_res["net_valuation_variance_ngn"], -5.0 * float(p0["unit_cost"]), abs_tol=1e-2)


# ===========================================================================
# TEST Y — MODULE 14: OBJECTIVE VS ACCOUNTING, CATEGORY/SUPPLIER COST CONSERVATION
# ===========================================================================


def test_y_financial_reconciliation_conservation_and_price_variation(
    client: TestClient, sample_problem: OptimizationProblem, sample_dataset: dict
) -> None:
    opt = solve_inventory_milp(sample_problem)
    base = simulate_baseline_policy(sample_problem)
    fin = analyze_financial_performance(
        sample_problem,
        opt,
        base,
        products_raw=sample_dataset["products"],
        suppliers=sample_dataset["suppliers"],
        deliveries=load_sample_supplier_deliveries(),
    )
    assert fin["available"] is True
    rec = fin["objective_vs_accounting_reconciliation"]
    z_star = rec["milp_inventory_objective"]["total_objective_z_ngn"]

    # Conservation invariant: sum of category totals == sum of supplier totals == Z*
    cat_sum = sum(c["total_cost_ngn"] for c in fin["cost_by_category"])
    sup_sum = sum(s["total_cost_ngn"] for s in fin["cost_by_supplier"])
    assert math.isclose(cat_sum, z_star, abs_tol=0.10)
    assert math.isclose(sup_sum, z_star, abs_tol=0.10)

    # Carrying-cost & price variation present
    assert len(fin["inventory_valuation_and_carrying"]["per_sku_carrying"]) == len(sample_problem.products)
    assert len(fin["purchase_price_variation"]) >= 1
    assert fin["monthly_expenditure_projection"]["projected_monthly_total_cost_ngn"] > 0.0

    # Live API includes scenario cost comparison too
    r_fin = client.post("/api/financial/analyze")
    assert r_fin.status_code == 200
    assert len(r_fin.json()["results"]["scenario_cost_comparison"]) >= 5


# ===========================================================================
# TEST Z — MODULE 15: 8-FIELD VALIDATION AUDIT RECORDS & REGRESSION CHECK
# ===========================================================================


def test_z_validation_center_eight_field_schema_and_regression(client: TestClient) -> None:
    r = client.post("/api/validation/run", json={"monte_carlo_check_runs": 40})
    assert r.status_code == 200
    res = r.json()["results"]
    assert res["all_passed"] is True
    assert res["total_checks"] >= 18

    required_fields = {
        "test_id",
        "test_name",
        "expected_result",
        "actual_result",
        "tolerance",
        "passed",
        "explanation",
        "timestamp",
        "model_version",
    }
    ids = set()
    for row in res["checks"]:
        assert required_fields.issubset(set(row.keys()))
        assert row["passed"] is True
        ids.add(row["test_id"])

    assert {"SOLVER", "OBJ", "BOUNDS", "REGRESSION", "TEST R & S"}.issubset(ids)
