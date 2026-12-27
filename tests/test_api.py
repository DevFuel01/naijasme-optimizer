"""FastAPI integration, schema validation, CSV security, and export endpoint tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from naijasme.api.app import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "test_workspace.sqlite3")
    with TestClient(app) as tc:
        yield tc


def test_health_and_sample_data(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["results"]["status"] == "healthy"
    assert "scipy" in body["results"]["runtime_versions"]

    s = client.get("/api/sample-data")
    assert s.status_code == 200
    s_body = s.json()
    assert s_body["success"] is True
    assert len(s_body["results"]["products"]) == 5
    assert "SYNTHETIC" in s_body["results"]["dataset_notice"].upper()


def test_analytical_calculators_api(client: TestClient) -> None:
    r_eoq = client.post(
        "/api/eoq/calculate",
        json={"annual_demand": 2000, "ordering_cost": 4000, "holding_cost": 400},
    )
    assert r_eoq.status_code == 200
    assert abs(r_eoq.json()["results"]["eoq_exact"] - 200.0) < 1e-9

    # Reject zero holding cost
    r_bad = client.post(
        "/api/eoq/calculate",
        json={"annual_demand": 2000, "ordering_cost": 4000, "holding_cost": 0},
    )
    assert r_bad.status_code == 422

    r_ss = client.post(
        "/api/safety-stock/calculate",
        json={"daily_demand_std": 4.5, "lead_time_days": 4.0, "service_level": 0.95},
    )
    assert r_ss.status_code == 200
    assert r_ss.json()["results"]["formula_used"] == "variable_demand_fixed_lead_time"

    r_rop = client.post(
        "/api/reorder-point/calculate",
        json={
            "avg_daily_demand": 18.0,
            "lead_time_days": 4.0,
            "daily_demand_std": 4.5,
            "service_level": 0.95,
            "lead_time_std": 1.0,
        },
    )
    assert r_rop.status_code == 200
    assert r_rop.json()["results"]["safety_stock"]["formula_used"] == "variable_demand_and_variable_lead_time"


def test_optimize_baseline_and_validation_endpoints(client: TestClient) -> None:
    r_opt = client.post("/api/optimize/run", json={"include_baseline_comparison": True})
    assert r_opt.status_code == 200
    body = r_opt.json()
    assert body["success"] is True
    assert body["solver_status"]["is_optimal"] is True
    assert body["results"]["optimization"]["verification"]["passed"] is True
    assert body["results"]["comparison"]["comparable"] is True

    r_base = client.post("/api/baseline/run", json={"service_level": 0.95})
    assert r_base.status_code == 200
    assert r_base.json()["results"]["verification"]["passed"] is True

    r_val = client.post("/api/validation/run", json={"monte_carlo_check_runs": 40})
    assert r_val.status_code == 200
    v_body = r_val.json()
    assert v_body["results"]["all_passed"] is True


def test_scenarios_sensitivity_and_monte_carlo_endpoints(client: TestClient) -> None:
    r_sc = client.post(
        "/api/scenarios/run",
        json={"scenario_keys": ["normal_operations", "demand_shock"]},
    )
    assert r_sc.status_code == 200
    assert len(r_sc.json()["results"]["scenarios"]) == 2

    r_sens = client.post(
        "/api/sensitivity/run",
        json={"parameter": "budget", "levels": [0.75, 0.90, 1.00], "include_baseline": False},
    )
    assert r_sens.status_code == 200
    assert len(r_sens.json()["results"]["points"]) == 3

    r_mc = client.post(
        "/api/monte-carlo/run",
        json={"n_simulations": 60, "seed": 42, "distribution": "poisson"},
    )
    assert r_mc.status_code == 200
    assert r_mc.json()["results"]["feasible"] is True


def test_workspace_crud_csv_security_and_exports(client: TestClient) -> None:
    # Add a custom SKU
    new_sku = {
        "product_id": "SKU-099",
        "product_name": "Beans (1kg)",
        "unit_cost": 1600.0,
        "retail_price": 1950.0,
        "avg_daily_demand": 10.0,
        "daily_demand_std": 2.5,
        "initial_inventory": 20,
        "fixed_order_cost": 4500.0,
        "annual_holding_cost": 352.0,
        "holding_cost_per_period": 6.75,
        "shortage_penalty": 2300.0,
        "lead_time_days": 4.0,
        "lead_time_std": 1.0,
        "moq": 25,
        "max_supplier_qty": 180,
        "storage_volume": 0.0017,
        "supplier_name": "Kano Grain Depot (Synthetic)",
    }
    r_add = client.post("/api/workspace/products", json=new_sku)
    assert r_add.status_code == 200
    assert len(r_add.json()["results"]["workspace"]["products"]) == 6

    # Delete SKU
    r_del = client.delete("/api/workspace/products/SKU-099")
    assert r_del.status_code == 200
    assert len(r_del.json()["results"]["workspace"]["products"]) == 5

    # Reject malicious non-CSV file extension
    r_bad_file = client.post(
        "/api/workspace/products/import-csv",
        files={"file": ("exploit.py", b"print('hi')", "text/plain")},
    )
    assert r_bad_file.status_code == 400

    # Export CSV & re-import cleanly
    r_csv = client.get("/api/workspace/products/export-csv")
    assert r_csv.status_code == 200
    assert "SKU-001" in r_csv.text

    r_reimport = client.post(
        "/api/workspace/products/import-csv",
        files={"file": ("products.csv", r_csv.content, "text/csv")},
    )
    assert r_reimport.status_code == 200
    assert len(r_reimport.json()["results"]["workspace"]["products"]) == 5

    # Also confirm the committed data/products.csv imports directly cleanly
    from naijasme.config import DATA_DIR

    sample_csv_bytes = (DATA_DIR / "products.csv").read_bytes()
    r_sample_csv = client.post(
        "/api/workspace/products/import-csv",
        files={"file": ("products.csv", sample_csv_bytes, "text/csv")},
    )
    assert r_sample_csv.status_code == 200
    assert len(r_sample_csv.json()["results"]["workspace"]["products"]) == 5

    # Inline supplier constraints update endpoint
    r_sup = client.put(
        "/api/workspace/suppliers",
        json={
            "suppliers": [
                {
                    "product_id": "SKU-001",
                    "lead_time_days": 5.0,
                    "lead_time_std": 1.2,
                    "moq": 40,
                    "max_supplier_qty": 300,
                    "fixed_order_cost": 5000.0,
                }
            ]
        },
    )
    assert r_sup.status_code == 200
    sku1 = next(p for p in r_sup.json()["results"]["workspace"]["products"] if p["product_id"] == "SKU-001")
    assert sku1["lead_time_days"] == 5.0

    # Research methodology & ALL PDF/CSV/JSON report export scopes
    r_res = client.get("/api/research/methodology")
    assert r_res.status_code == 200
    assert "mathematical_model" in r_res.json()["results"]["documents"]

    for scope in ["optimization", "scenarios", "sensitivity", "monte_carlo", "full"]:
        for fmt, ctype in [("json", "application/json"), ("csv", "text/csv"), ("pdf", "application/pdf")]:
            r_exp = client.get(f"/api/results/export?format={fmt}&scope={scope}")
            assert r_exp.status_code == 200, f"Export failed for scope={scope}, format={fmt}: {r_exp.text}"
            assert ctype in r_exp.headers["content-type"]
            if fmt == "pdf":
                assert r_exp.content.startswith(b"%PDF")
            elif fmt == "csv":
                assert len(r_exp.text.strip().splitlines()) >= 2
