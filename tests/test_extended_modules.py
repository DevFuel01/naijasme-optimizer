"""TESTS N through Q: Forecasting, Supplier Analytics, Stock Classification, Capital/Financial & 20-Module API/RBAC tests."""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from naijasme.api.app import create_app
from naijasme.engine.capital_financial import analyze_capital_allocation, analyze_financial_performance
from naijasme.engine.data_loader import (
    build_problem_from_dict,
    load_sample_dataset,
    load_sample_sales_history,
    load_sample_supplier_deliveries,
)
from naijasme.engine.forecasting import evaluate_forecast_errors, run_demand_forecast
from naijasme.engine.milp_optimizer import solve_inventory_milp
from naijasme.engine.stock_classification import classify_product_stock
from naijasme.engine.supplier_analytics import compute_supplier_analytics


# ---------------------------------------------------------------------------
# TEST N — Demand Forecasting Accuracy, Zero-Safe MAPE & Baseline Honesty
# ---------------------------------------------------------------------------


def test_n_forecast_error_metrics_and_zero_safe_mape() -> None:
    actuals = np.array([10.0, 0.0, 20.0, 30.0])
    preds = np.array([12.0, 5.0, 18.0, 27.0])
    m = evaluate_forecast_errors(actuals, preds)

    # Errors = [-2, -5, 2, 3] => abs = [2, 5, 2, 3] => MAE = 12/4 = 3.0
    # Squared = [4, 25, 4, 9] => MSE = 42/4 = 10.5 => RMSE = sqrt(10.5)
    assert math.isclose(m["mae"], 3.0, rel_tol=1e-9)
    assert math.isclose(m["mse"], 10.5, rel_tol=1e-9)
    assert math.isclose(m["rmse"], math.sqrt(10.5), rel_tol=1e-9)
    # Zero-safe MAPE over nonzero actuals [10, 20, 30]: (2/10 + 2/20 + 3/30)/3 * 100 = (0.2 + 0.1 + 0.1)/3 * 100 = 13.333%
    assert m["zero_actuals_excluded_count"] == 1
    assert m["mape_status"] == "defined_excluding_zeros"
    assert math.isclose(m["mape_pct"], (0.4 / 3.0) * 100.0, abs_tol=1e-2)

    # All-zero actuals => explicit undefined status, no crash!
    all_zero = evaluate_forecast_errors(np.array([0.0, 0.0]), np.array([1.0, 2.0]))
    assert all_zero["mape_pct"] is None
    assert all_zero["mape_status"] == "undefined_all_zero_actuals"


def test_n_forecast_walk_forward_compares_honestly_against_naive_baseline() -> None:
    hist = [r for r in load_sample_sales_history() if r["product_id"] == "SKU-001"]
    res = run_demand_forecast(
        product_id="SKU-001",
        product_name="Rice (1kg)",
        records=hist,
        granularity="weekly",
        horizon=4,
        ma_window=3,
    )
    assert len(res["models"]) == 6
    keys = {m["method_key"] for m in res["models"]}
    assert {
        "naive_baseline",
        "historical_mean_baseline",
        "moving_average",
        "weighted_moving_average",
        "exponential_smoothing",
        "linear_trend",
    } == keys
    # Confirm models are strictly sorted ascending by out-of-sample RMSE
    rmses = [m["metrics"]["rmse"] for m in res["models"]]
    assert rmses == sorted(rmses)
    assert len(res["recommended_forecast_for_milp"]) == 4
    # Confirm constant series never falsely claims a complex model beats Naive (RMSE=0)
    const_records = [
        {"record_date": f"2026-10-{d:02d}", "actual_demand": 25.0} for d in range(1, 21)
    ]
    const_res = run_demand_forecast(
        product_id="CONST",
        product_name="Constant SKU",
        records=const_records,
        granularity="daily",
        horizon=3,
    )
    naive = next(m for m in const_res["models"] if m["method_key"] == "naive_baseline")
    assert naive["metrics"]["rmse"] == 0.0
    assert not any(m["comparison_vs_naive_baseline"]["beats_naive_baseline"] for m in const_res["models"])


# ---------------------------------------------------------------------------
# TEST O — Supplier Performance Analytics & Reliability Score Invariants
# ---------------------------------------------------------------------------


def test_o_supplier_analytics_exact_calculations_and_empty_safety() -> None:
    sup = {"supplier_id": "S1", "business_name": "Test Supplier", "capacity_units": 200, "is_preferred": True}
    # Empty history must return explicit insufficient_history without crashing
    empty = compute_supplier_analytics(sup, [])
    assert empty["analytics_status"] == "insufficient_delivery_history"
    assert empty["reliability_score"] is None

    deliveries = [
        # On-time (4d LT, 0d delay), 100/100 qty, price 1000
        {"supplier_id": "S1", "product_id": "P1", "ordered_date": "2026-11-01", "promised_date": "2026-11-05", "delivered_date": "2026-11-05", "qty_ordered": 100, "qty_delivered": 100, "unit_price_ngn": 1000.0},
        # 2 days late (6d LT, 2d delay), 80/100 qty, price 1000
        {"supplier_id": "S1", "product_id": "P1", "ordered_date": "2026-11-10", "promised_date": "2026-11-14", "delivered_date": "2026-11-16", "qty_ordered": 100, "qty_delivered": 80, "unit_price_ngn": 1000.0},
    ]
    res = compute_supplier_analytics(sup, deliveries, current_period_ordered_units=100)
    assert math.isclose(res["empirical_lead_time_mean_days"], 5.0, abs_tol=1e-6)
    assert math.isclose(res["avg_delivery_delay_days"], 1.0, abs_tol=1e-6)
    assert math.isclose(res["on_time_delivery_rate_pct"], 50.0, abs_tol=1e-6)
    assert math.isclose(res["quantity_fill_accuracy_pct"], 90.0, abs_tol=1e-6)
    assert math.isclose(res["price_variation_cv_pct"], 0.0, abs_tol=1e-6)
    assert math.isclose(res["capacity_utilization_pct"], 50.0, abs_tol=1e-6)
    # Expected reliability = 0.45*50 + 0.30*90 + 0.15*(100-10*1) + 0.10*100 = 22.5 + 27 + 13.5 + 10 = 73.0
    assert math.isclose(res["reliability_score"], 73.0, abs_tol=1e-4)


# ---------------------------------------------------------------------------
# TEST P — Rule-Based Intelligent Stock Classification Boundaries
# ---------------------------------------------------------------------------


def test_p_rule_based_stock_classification_boundaries() -> None:
    base_sku = {
        "product_id": "SKU-TEST",
        "product_name": "Test Rice",
        "unit_cost": 1000.0,
        "avg_daily_demand": 10.0,
        "daily_demand_std": 2.0,
        "lead_time_days": 4.0,
        "fixed_order_cost": 4000.0,
        "annual_holding_cost": 220.0,
        "min_inventory": 10,
        "max_inventory": 100,
        "moq": 20,
        "expiration_date": "2027-01-10",
    }
    ref = date(2026, 12, 27)
    # Expected SS = ceil(1.64485 * 2 * sqrt(4)) = ceil(6.58) = 7; critical = max(7, 10) = 10
    # Expected ROP = ceil(40 + 6.58) = 47; max = 100; excess > 125
    cases = [
        (0, "out_of_stock", True),
        (8, "critical_stock", True),
        (35, "low_stock", True),
        (70, "healthy_stock", False),
        (115, "overstocked", False),
        (140, "excess_inventory", False),
    ]
    for qty, expected_cls, expected_reorder in cases:
        res = classify_product_stock({**base_sku, "current_inventory": qty}, reference_date=ref)
        assert res["classification"] == expected_cls, f"qty={qty}: got {res['classification']}"
        assert res["reorder_required"] is expected_reorder
        assert res["approaching_expiration"] is True  # 14 days from ref <= 30


# ---------------------------------------------------------------------------
# TEST Q — Capital Allocation Frontier, ABC Pareto & 20-Module API + RBAC
# ---------------------------------------------------------------------------


def test_q_capital_allocation_and_financial_abc_invariants() -> None:
    prob = build_problem_from_dict(load_sample_dataset())
    cap = analyze_capital_allocation(prob, budget_multipliers=[0.60, 0.80, 1.00], instant_cash_ngn=500000.0)
    assert len(cap["sku_capital_priority"]) == 5
    # Priority strictly descending by marginal saving per NGN
    ratios = [r["marginal_saving_per_ngn"] for r in cap["sku_capital_priority"]]
    assert ratios == sorted(ratios, reverse=True)
    # Instant cash allocation respects budget cap
    inst = cap["instant_cash_allocation"]
    assert inst["is_optimal"] is True
    assert inst["total_allocated_ngn"] <= 500000.0 + 1e-6

    opt = solve_inventory_milp(prob)
    fin = analyze_financial_performance(prob, opt)
    assert fin["available"] is True
    total_share = sum(r["value_share_pct"] for r in fin["abc_classification"])
    assert math.isclose(total_share, 100.0, abs_tol=0.1)


@pytest.fixture()
def full_client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "full_20mod.sqlite3")
    with TestClient(app) as tc:
        yield tc


def test_q_full_20_module_endpoints_movements_rbac_and_exports(full_client: TestClient) -> None:
    # Module 01: Filtered Dashboard Overview
    r_dash = full_client.get("/api/dashboard/overview?timeframe=30d&category=all")
    assert r_dash.status_code == 200
    kpis = r_dash.json()["results"]["kpis"]
    assert kpis["total_registered_products"] == 5
    assert kpis["total_suppliers"] == 4
    assert kpis["products_approaching_expiration"] >= 1  # SKU-004 Milk near expiry

    # Module 02: Business Profile & Multi-Location
    r_prof = full_client.put(
        "/api/business/profile",
        json={"business_name": "Lagos Mathematical Stores", "currency": "NGN"},
    )
    assert r_prof.status_code == 200
    assert r_prof.json()["results"]["profile"]["business_name"] == "Lagos Mathematical Stores"

    r_loc = full_client.post(
        "/api/locations",
        json={
            "location_id": "LOC-VI",
            "name": "Victoria Island Outlet",
            "state": "Lagos",
            "address": "Adeola Odeku St",
            "storage_capacity_m3": 1.5,
            "default_budget_ngn": 900000.0,
        },
    )
    assert r_loc.status_code == 200
    assert any(l["location_id"] == "LOC-VI" for l in r_loc.json()["results"]["locations"])

    # Module 03 & 13: Inventory Movement Conservation & Monitoring
    r_mov_add = full_client.post(
        "/api/inventory/movements",
        json={"product_id": "SKU-001", "movement_type": "add", "quantity": 15, "reason": "Receipt test"},
    )
    assert r_mov_add.status_code == 200
    assert r_mov_add.json()["results"]["movement"]["balance_after"] == 60

    r_mov_dmg = full_client.post(
        "/api/inventory/movements",
        json={"product_id": "SKU-001", "movement_type": "damage", "quantity": 5, "reason": "Torn bags"},
    )
    assert r_mov_dmg.status_code == 200
    assert r_mov_dmg.json()["results"]["movement"]["balance_after"] == 55

    r_mon = full_client.get("/api/monitoring/overview")
    assert r_mon.status_code == 200
    assert "classification" in r_mon.json()["results"]

    # Module 04: Supplier Analytics & Empirical Lead-Time Sync
    r_sup = full_client.get("/api/suppliers")
    assert r_sup.status_code == 200
    assert len(r_sup.json()["results"]["suppliers"]) == 4

    r_sync = full_client.post("/api/suppliers/SUP-LAG-01/sync-lead-time")
    assert r_sync.status_code == 200
    assert "SKU-001" in r_sync.json()["results"]["updated_product_ids"]

    # Module 05: Demand Forecasting & Apply to Workspace
    r_fc = full_client.post(
        "/api/forecasting/run",
        json={"product_id": "SKU-001", "granularity": "weekly", "horizon": 4},
    )
    assert r_fc.status_code == 200
    fc_data = r_fc.json()["results"]
    assert len(fc_data["models"]) == 6

    r_apply = full_client.post(
        "/api/forecasting/apply-to-workspace",
        json={
            "product_id": "SKU-001",
            "forecast_demands": fc_data["recommended_forecast_for_milp"],
            "avg_daily_demand": fc_data["daily_empirical_moments"]["avg_daily_demand"],
        },
    )
    assert r_apply.status_code == 200

    # Module 18: Data Backup & Templates
    r_tpl = full_client.get("/api/data/template/sales_history")
    assert r_tpl.status_code == 200
    assert "record_date" in r_tpl.text

    r_bak = full_client.get("/api/data/export-backup")
    assert r_bak.status_code == 200
    assert "business_profile" in r_bak.text

    # Module 19: RBAC Enforcement (Viewer blocked with HTTP 403 on write!)
    r_denied = full_client.post(
        "/api/inventory/movements",
        headers={"X-Demo-Role": "viewer"},
        json={"product_id": "SKU-001", "movement_type": "add", "quantity": 5, "reason": "Unauthorized"},
    )
    assert r_denied.status_code == 403

    # Local PBKDF2 login succeeds for seeded admin
    r_login = full_client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "DemoPassword2026!"},
    )
    assert r_login.status_code == 200
    assert r_login.json()["results"]["token"]

    # Module 20: System Admin & Audit Logs populated by prior mutations
    r_adm = full_client.get("/api/admin/overview")
    assert r_adm.status_code == 200
    assert len(r_adm.json()["results"]["audit_logs"]) >= 4

    # New Report Export Scopes (forecasting, suppliers, financial) in PDF & CSV
    for scope in ["forecasting", "suppliers", "financial"]:
        r_pdf = full_client.get(f"/api/results/export?format=pdf&scope={scope}")
        assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF")
        r_csv = full_client.get(f"/api/results/export?format=csv&scope={scope}")
        assert r_csv.status_code == 200 and len(r_csv.text.strip().splitlines()) >= 2
