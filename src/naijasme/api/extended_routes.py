"""Extended FastAPI routes powering the full 20-module NaijaSME Optimizer platform.

Covers:
- Module 01: Filtered Executive Dashboard Overview
- Module 02: Business Profile, Logo Upload & Multi-Location Management
- Module 03 & 13: Bulk Product Updates, Inventory Operations Ledger, Rule-Based Classification & Monitoring
- Module 04: Supplier Management, Deliveries, Empirical Lead-Time Sync & Advanced Analytics
- Module 05: Demand Forecasting, Sales Import, Walk-Forward Baseline Evaluation & Push to MILP
- Module 08: Capital Allocation Frontier & Instant Cash Allocator
- Module 14: Cost & Financial Analysis (Profit Bridge, ABC Pareto, DIO, Cash Schedule)
- Module 18: Data Management (Templates, Full Backup/Restore, Provenance)
- Module 19: User & Access Management (RBAC, Demo Role Switcher, Local Auth)
- Module 20: System Administration (Runtime Settings, Audit Logs, DB Telemetry)
"""

from __future__ import annotations

import base64
import csv
import io
import json
import platform
import secrets
import sys
from datetime import date, timedelta
from typing import Any

import fastapi
import numpy as np
import pandas as pd
import pydantic
import scipy
from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response

from naijasme.api.rbac import (
    ALL_PERMISSIONS,
    ROLE_DEFINITIONS,
    get_permission_matrix,
    require_permission,
    resolve_actor,
    verify_password,
)
from naijasme.api.storage import WorkspaceStore
from naijasme.config import (
    APP_VERSION,
    DATA_DIR,
    DEFAULT_SEED,
    DEFAULT_SERVICE_LEVEL,
    MAX_CSV_UPLOAD_BYTES,
)
from naijasme.engine.baseline import (
    build_three_way_policy_comparison,
    compare_optimized_vs_baseline,
    simulate_baseline_policy,
    simulate_rop_order_up_to_baseline,
)
from naijasme.engine.calculators import CALCULATOR_REGISTRY, run_calculator
from naijasme.engine.capital_financial import analyze_capital_allocation, analyze_financial_performance
from naijasme.engine.data_loader import build_problem_from_dict, parse_sales_history_csv_bytes
from naijasme.engine.forecasting import aggregate_demand_series, run_demand_forecast
from naijasme.engine.milp_optimizer import solve_inventory_milp
from naijasme.engine.multi_supplier_milp import (
    MultiSupplierProblem,
    SupplierQuote,
    build_default_multi_supplier_quotes,
    solve_multi_supplier_milp,
)
from naijasme.engine.scenarios import (
    PREDEFINED_SCENARIO_CATALOG,
    build_side_by_side_scenario_comparison,
    run_default_scenarios,
    run_single_scenario,
)
from naijasme.engine.sensitivity import run_tornado_analysis, run_two_way_sensitivity
from naijasme.engine.stock_classification import classify_catalog
from naijasme.engine.supplier_analytics import compare_suppliers_overview, compute_supplier_analytics
from naijasme.models.schemas import (
    ApplyForecastRequest,
    BulkProductUpdatePayload,
    BusinessProfilePayload,
    CalculatorRunRequest,
    CapitalAllocationRequest,
    DatasetVersionPayload,
    DemandHistoryItemPayload,
    ForecastRunRequest,
    InventoryMovementRequest,
    LocationPayload,
    LocationTransferRequest,
    LoginPayload,
    MultiSupplierOptimizeRequest,
    OptimizeCompareRequest,
    PasswordResetPayload,
    ProfileUpdatePayload,
    PurchaseReceiptRequest,
    RegisterUserPayload,
    SavedScenarioPayload,
    ScenarioCompareRequest,
    StockReconciliationRequest,
    SupplierDeliveryPayload,
    SupplierPayload,
    SyntheticDatasetGenRequest,
    TornadoRequest,
    TwoWaySensitivityRequest,
    UserUpsertPayload,
)

ext_router = APIRouter(prefix="/api", tags=["NaijaSME 20-Module Platform API"])

ALLOWED_LOGO_MIME = {
    "image/png": "png",
    "image/jpeg": "jpeg",
    "image/webp": "webp",
    "image/svg+xml": "svg+xml",
}
MAX_LOGO_BYTES = 512 * 1024  # 512 KiB


def _store(request: Request) -> WorkspaceStore:
    return request.app.state.store


# ---------------------------------------------------------------------------
# MODULE 01 — FILTERED EXECUTIVE DASHBOARD OVERVIEW
# ---------------------------------------------------------------------------


@ext_router.get("/dashboard/overview")
def dashboard_overview(
    request: Request,
    timeframe: str = Query(default="30d", pattern="^(today|7d|30d|90d|custom)$"),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    category: str | None = Query(default=None),
    supplier_id: str | None = Query(default=None),
    location_id: str | None = Query(default=None),
) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    profile = store.get_business_profile()
    suppliers = store.list_suppliers()
    locations = store.list_locations()
    all_products = ws["products"]
    service_level = float(ws.get("service_level", DEFAULT_SERVICE_LEVEL))
    period_days = float(ws.get("period_days", 7.0))
    expiry_days = int(profile.get("expiry_warning_days", 30))

    # Filter product catalog by category, supplier, location
    filtered_products = list(all_products)
    if category and category != "all":
        filtered_products = [p for p in filtered_products if p.get("category") == category]
    if supplier_id and supplier_id != "all":
        filtered_products = [p for p in filtered_products if p.get("supplier_id") == supplier_id]
    if location_id and location_id != "all":
        filtered_products = [p for p in filtered_products if p.get("location_id", "LOC-MAIN") == location_id]

    active_products = [p for p in filtered_products if p.get("product_status", "active") == "active"]

    # Date window for historical demand trends & movement activity
    all_hist = store.list_demand_history()
    anchor_str = max((r["record_date"] for r in all_hist), default=date.today().isoformat())
    anchor_dt = date.fromisoformat(anchor_str)
    if timeframe == "today":
        win_start = anchor_dt.isoformat()
        win_end = anchor_dt.isoformat()
    elif timeframe == "7d":
        win_start = (anchor_dt - timedelta(days=6)).isoformat()
        win_end = anchor_dt.isoformat()
    elif timeframe == "30d":
        win_start = (anchor_dt - timedelta(days=29)).isoformat()
        win_end = anchor_dt.isoformat()
    elif timeframe == "90d":
        win_start = (anchor_dt - timedelta(days=89)).isoformat()
        win_end = anchor_dt.isoformat()
    else:
        win_start = start_date or (anchor_dt - timedelta(days=29)).isoformat()
        win_end = end_date or anchor_dt.isoformat()

    # Classify filtered products using live mathematical rules (ROP/SS/EOQ)
    classification = classify_catalog(
        filtered_products,
        service_level=service_level,
        period_days=period_days,
        expiry_warning_days=expiry_days,
        reference_date=anchor_dt,
    )

    # Optimization metrics on active filtered products (reuse cached full run if unfiltered!)
    is_unfiltered = (
        len(active_products) == len(all_products)
        and (not category or category == "all")
        and (not supplier_id or supplier_id == "all")
        and (not location_id or location_id == "all")
    )

    opt_res = None
    base_res = None
    comparison = None
    if active_products:
        if is_unfiltered:
            cached = store.get_run(run_type="optimization")
            if cached and cached["data"].get("optimization"):
                opt_res = cached["data"]["optimization"]
                base_res = cached["data"].get("baseline")
                comparison = cached["data"].get("comparison")
        if opt_res is None:
            sub_payload = {
                "products": active_products,
                "budgets": ws["budgets"],
                "storage_capacities": ws["storage_capacities"],
                "demand_matrix": {p["product_id"]: ws["demand_matrix"].get(p["product_id"], []) for p in active_products},
                "period_days": period_days,
            }
            prob = build_problem_from_dict(sub_payload)
            opt_res = solve_inventory_milp(prob)
            base_res = simulate_baseline_policy(prob, service_level=service_level)
            comparison = compare_optimized_vs_baseline(opt_res, base_res)
            if is_unfiltered:
                store.record_run("optimization", {"optimization": opt_res, "baseline": base_res, "comparison": comparison})

    # Scenario performance summary (from latest scenario run if present, else compact live Normal vs -20% Cap)
    sc_rec = store.get_run(run_type="scenarios")
    scenario_summary = sc_rec["data"].get("summary_table", []) if sc_rec else []

    # Historical demand trend across filtered products within date range
    filtered_ids = {p["product_id"] for p in filtered_products}
    hist_window = [
        r
        for r in all_hist
        if r["product_id"] in filtered_ids and win_start <= r["record_date"] <= win_end
    ]
    demand_trend = aggregate_demand_series(
        hist_window,
        granularity="daily" if timeframe in {"today", "7d", "30d"} else "weekly",
    ) if hist_window else []

    # Recent inventory movements & runs
    movements = [
        m for m in store.list_inventory_movements(limit=30) if m["product_id"] in filtered_ids
    ][:15]
    recent_runs = store.list_runs(limit=8)

    # Stock distribution by SKU & category
    stock_distribution = [
        {
            "product_id": it["product_id"],
            "product_name": it["product_name"],
            "category": it["category"],
            "current_inventory": it["current_inventory"],
            "valuation_ngn": it["stock_valuation_ngn"],
            "classification": it["classification"],
            "reorder_point": it["reorder_point_integer"],
        }
        for it in classification["items"]
    ]

    om = opt_res.get("metrics") if opt_res else None
    bm = base_res.get("metrics") if base_res else None
    csum = classification["summary"]
    total_budget = float(sum(ws["budgets"]))

    kpis = {
        "total_registered_products": len(all_products),
        "filtered_products_count": len(filtered_products),
        "total_active_products": len(active_products),
        "total_suppliers": len(suppliers),
        "current_stock_quantity": csum["total_current_units"],
        "total_inventory_valuation_ngn": csum["total_current_valuation_ngn"],
        "available_purchasing_capital_ngn": total_budget,
        "purchasing_expenditure_ngn": om["costs"]["purchase_expenditure"] if om else None,
        "estimated_holding_cost_ngn": om["costs"]["holding_cost"] if om else None,
        "estimated_ordering_cost_ngn": om["costs"]["ordering_cost"] if om else None,
        "unmet_demand_cost_ngn": om["costs"]["unmet_demand_cost"] if om else None,
        "inventory_operating_cost_ngn": om["costs"]["inventory_operating_cost"] if om else None,
        "total_inventory_cost_ngn": om["costs"]["total_inventory_cost"] if om else None,
        "baseline_total_cost_ngn": bm["costs"]["total_inventory_cost"] if bm else None,
        "inventory_turnover": om["efficiency"]["inventory_turnover"] if om else None,
        "fill_rate_pct": om["service_and_demand"]["fill_rate_pct"] if om else None,
        "baseline_fill_rate_pct": bm["service_and_demand"]["fill_rate_pct"] if bm else None,
        "stockout_units": om["service_and_demand"]["stockout_units"] if om else None,
        "stockout_frequency_pct": om["service_and_demand"]["stockout_frequency_pct"] if om else None,
        "products_below_rop": csum["below_rop_count"],
        "products_requiring_replenishment": csum["reorder_required_count"],
        "overstocked_products": csum["overstocked_or_excess_count"],
        "products_approaching_expiration": csum["approaching_expiration_count"],
        "budget_utilization_pct": om["purchasing_and_resources"]["budget_utilization_pct"] if om else None,
        "storage_utilization_peak_pct": om["purchasing_and_resources"]["peak_storage_utilization_pct"] if om else None,
    }

    return {
        "success": True,
        "endpoint": "/api/dashboard/overview",
        "results": {
            "business_profile": profile,
            "filters_applied": {
                "timeframe": timeframe,
                "start_date": win_start,
                "end_date": win_end,
                "category": category or "all",
                "supplier_id": supplier_id or "all",
                "location_id": location_id or "all",
            },
            "filter_options": {
                "categories": sorted({p.get("category", "General Staples") for p in all_products}),
                "suppliers": [{"supplier_id": s["supplier_id"], "business_name": s["business_name"]} for s in suppliers],
                "locations": [{"location_id": l["location_id"], "name": l["name"]} for l in locations],
            },
            "kpis": kpis,
            "solver_status": opt_res["solver"] if opt_res else None,
            "verification": opt_res["verification"] if opt_res else None,
            "comparison": comparison,
            "optimization_metrics": om,
            "baseline_metrics": bm,
            "classification": classification,
            "demand_trend": demand_trend,
            "recent_movements": movements,
            "recent_runs": recent_runs,
            "scenario_summary": scenario_summary,
            "stock_distribution": stock_distribution,
        },
        "warnings": [],
        "mathematical_explanation": (
            f"Dashboard synthesized across {len(filtered_products)} filtered SKUs ({len(active_products)} active) "
            f"with live MILP, baseline, ROP/SS stock classification, and {len(demand_trend)} historical demand buckets."
        ),
    }


# ---------------------------------------------------------------------------
# MODULE 02 — BUSINESS PROFILE & MULTI-LOCATION SETTINGS
# ---------------------------------------------------------------------------


@ext_router.get("/business/profile")
def get_business_profile(request: Request) -> dict[str, Any]:
    store = _store(request)
    return {
        "success": True,
        "endpoint": "/api/business/profile",
        "results": {
            "profile": store.get_business_profile(),
            "locations": store.list_locations(),
        },
        "warnings": [],
        "mathematical_explanation": "Loaded business operating environment, currency/valuation preferences, and location registry.",
    }


@ext_router.put("/business/profile")
def update_business_profile(request: Request, payload: BusinessProfilePayload) -> dict[str, Any]:
    actor = require_permission(request, "manage_settings")
    store = _store(request)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    profile = store.update_business_profile(updates)
    store.log_audit(
        actor=actor["actor"],
        role=actor["role"],
        module="business_profile",
        action="update_business_profile",
        details={"updated_fields": sorted(updates.keys())},
    )
    return {
        "success": True,
        "endpoint": "/api/business/profile",
        "results": {"profile": profile},
        "warnings": [],
        "mathematical_explanation": "Updated business profile and operational defaults.",
    }


@ext_router.post("/business/logo")
async def upload_business_logo(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    actor = require_permission(request, "manage_settings")
    ctype = (file.content_type or "").lower()
    if ctype not in ALLOWED_LOGO_MIME:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported logo image type '{ctype}'. Allowed: PNG, JPEG, WEBP, SVG.",
        )
    raw = await file.read(MAX_LOGO_BYTES + 1)
    if len(raw) > MAX_LOGO_BYTES:
        raise HTTPException(status_code=413, detail="Business logo must be <= 512 KB.")
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded logo file is empty.")

    b64 = base64.b64encode(raw).decode("ascii")
    data_uri = f"data:{ctype};base64,{b64}"
    store = _store(request)
    profile = store.update_business_profile({"logo_data_uri": data_uri})
    store.log_audit(
        actor=actor["actor"],
        role=actor["role"],
        module="business_profile",
        action="upload_logo",
        details={"content_type": ctype, "bytes": len(raw)},
    )
    return {
        "success": True,
        "endpoint": "/api/business/logo",
        "results": {"profile": profile},
        "warnings": [],
        "mathematical_explanation": "Validated and stored business logo image.",
    }


@ext_router.get("/locations")
def list_locations(request: Request) -> dict[str, Any]:
    store = _store(request)
    return {"success": True, "endpoint": "/api/locations", "results": {"locations": store.list_locations()}, "warnings": []}


@ext_router.post("/locations")
def upsert_location(request: Request, payload: LocationPayload) -> dict[str, Any]:
    actor = require_permission(request, "manage_settings")
    store = _store(request)
    locs = store.upsert_location(payload.model_dump())
    store.log_audit(
        actor=actor["actor"],
        role=actor["role"],
        module="locations",
        action="upsert_location",
        details={"location_id": payload.location_id, "name": payload.name},
    )
    return {"success": True, "endpoint": "/api/locations", "results": {"locations": locs}, "warnings": []}


@ext_router.delete("/locations/{location_id}")
def delete_location(request: Request, location_id: str) -> dict[str, Any]:
    actor = require_permission(request, "manage_settings")
    store = _store(request)
    try:
        locs = store.delete_location(location_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="locations", action="delete_location", details={"location_id": location_id})
    return {"success": True, "endpoint": f"/api/locations/{location_id}", "results": {"locations": locs}, "warnings": []}


# ---------------------------------------------------------------------------
# MODULE 03 & 13 — BULK UPDATES, STOCK MOVEMENTS, CLASSIFICATION & MONITORING
# ---------------------------------------------------------------------------


@ext_router.put("/workspace/products/bulk")
def bulk_update_products(request: Request, payload: BulkProductUpdatePayload) -> dict[str, Any]:
    actor = require_permission(request, "write_products")
    store = _store(request)
    try:
        ws = store.bulk_update_products([u.model_dump() for u in payload.updates])
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(
        actor=actor["actor"],
        role=actor["role"],
        module="products",
        action="bulk_update_products",
        details={"count": len(payload.updates)},
    )
    return {"success": True, "endpoint": "/api/workspace/products/bulk", "results": {"workspace": ws}, "warnings": []}


@ext_router.post("/inventory/movements")
def record_inventory_movement(request: Request, payload: InventoryMovementRequest) -> dict[str, Any]:
    actor = require_permission(request, "stock_operations")
    store = _store(request)
    try:
        mov = store.record_inventory_movement(
            product_id=payload.product_id,
            movement_type=payload.movement_type,
            quantity=payload.quantity,
            reason=payload.reason,
            actor=actor["actor"],
            to_location_id=payload.to_location_id,
            sync_initial_inventory=payload.sync_initial_inventory,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    store.log_audit(
        actor=actor["actor"],
        role=actor["role"],
        module="inventory_operations",
        action=f"movement_{payload.movement_type}",
        details={"product_id": payload.product_id, "delta": mov["quantity_delta"], "after": mov["balance_after"]},
    )
    return {
        "success": True,
        "endpoint": "/api/inventory/movements",
        "results": {"movement": mov, "workspace": store.get_workspace()},
        "warnings": [],
        "mathematical_explanation": (
            f"Recorded '{payload.movement_type}' movement for {payload.product_id}: "
            f"{mov['balance_before']} -> {mov['balance_after']} units (valuation delta NGN {mov['valuation_delta_ngn']:+,.2f})."
        ),
    }


@ext_router.get("/inventory/movements")
def list_inventory_movements(
    request: Request,
    product_id: str | None = Query(default=None),
    movement_type: str | None = Query(default=None),
    location_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    store = _store(request)
    rows = store.list_inventory_movements(
        product_id=product_id, movement_type=movement_type, location_id=location_id, limit=limit
    )
    return {
        "success": True,
        "endpoint": "/api/inventory/movements",
        "results": {"movements": rows, "count": len(rows)},
        "warnings": [],
    }


@ext_router.get("/inventory/classification")
def get_inventory_classification(request: Request) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    profile = store.get_business_profile()
    classified = classify_catalog(
        ws["products"],
        service_level=float(ws.get("service_level", DEFAULT_SERVICE_LEVEL)),
        period_days=float(ws.get("period_days", 7.0)),
        expiry_warning_days=int(profile.get("expiry_warning_days", 30)),
    )
    return {
        "success": True,
        "endpoint": "/api/inventory/classification",
        "results": classified,
        "warnings": [],
        "mathematical_explanation": "Computed intelligent stock classifications using live EOQ, Safety Stock, Reorder Point, and configured min/max rules.",
    }


@ext_router.get("/monitoring/overview")
def get_monitoring_overview(request: Request) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    profile = store.get_business_profile()
    classified = classify_catalog(
        ws["products"],
        service_level=float(ws.get("service_level", DEFAULT_SERVICE_LEVEL)),
        period_days=float(ws.get("period_days", 7.0)),
        expiry_warning_days=int(profile.get("expiry_warning_days", 30)),
    )
    alerts = []
    for it in classified["items"]:
        if it["classification"] in {"out_of_stock", "critical_stock"}:
            alerts.append({"severity": "danger", "type": it["classification_label"], "product_id": it["product_id"], "product_name": it["product_name"], "message": it["rule_explanation"], "recommended_qty": it["recommended_replenish_qty"]})
        elif it["reorder_required"]:
            alerts.append({"severity": "warning", "type": "Reorder Required", "product_id": it["product_id"], "product_name": it["product_name"], "message": it["rule_explanation"], "recommended_qty": it["recommended_replenish_qty"]})
        elif it["classification"] in {"overstocked", "excess_inventory"}:
            alerts.append({"severity": "warning", "type": it["classification_label"], "product_id": it["product_id"], "product_name": it["product_name"], "message": it["rule_explanation"], "recommended_qty": 0})
        if it["is_expired"] or it["approaching_expiration"]:
            alerts.append({"severity": "danger" if it["is_expired"] else "warning", "type": "Expired" if it["is_expired"] else "Approaching Expiration", "product_id": it["product_id"], "product_name": it["product_name"], "message": f"Expiration date {it['expiration_date']} ({it['days_to_expiry']} days remaining).", "recommended_qty": 0})

    movements = store.list_inventory_movements(limit=80)
    batches = store.list_batches()
    locations = store.list_locations()
    prod_map = {p["product_id"]: p for p in ws["products"]}

    # Location stock summary from batches
    loc_summary = []
    for loc in locations:
        lid = loc["location_id"]
        l_bats = [b for b in batches if b["location_id"] == lid and int(b["qty_remaining"]) > 0]
        loc_summary.append(
            {
                "location_id": lid,
                "name": loc["name"],
                "total_units": sum(int(b["qty_remaining"]) for b in l_bats),
                "valuation_ngn": round(sum(int(b["qty_remaining"]) * float(b["unit_cost_ngn"]) for b in l_bats), 2),
                "active_batches": len(l_bats),
            }
        )

    # Reconstruct historical inventory trend from movements (chronological cumulative units & value)
    ordered_movs = list(reversed(movements))
    running_units: dict[str, int] = {}
    trend_points: list[dict[str, Any]] = []
    for m in ordered_movs:
        running_units[m["product_id"]] = int(m["balance_after"])
        tot_u = sum(running_units.values())
        tot_val = sum(running_units[pid] * float(prod_map.get(pid, {}).get("unit_cost", 0.0)) for pid in running_units)
        trend_points.append(
            {
                "timestamp": m["created_at"][:16].replace("T", " "),
                "movement_type": m["movement_type"],
                "product_id": m["product_id"],
                "total_units": tot_u,
                "total_valuation_ngn": round(tot_val, 2),
            }
        )

    return {
        "success": True,
        "endpoint": "/api/monitoring/overview",
        "results": {
            "classification": classified,
            "alerts": alerts,
            "movements": movements,
            "batches": batches,
            "locations": locations,
            "location_summary": loc_summary,
            "historical_trends": trend_points[-25:],
        },
        "warnings": [],
        "mathematical_explanation": f"Generated {len(alerts)} rule-verified replenishment, overstock, and expiry alerts across {len(ws['products'])} SKUs and {len(batches)} tracked batches.",
    }


@ext_router.get("/monitoring/batches")
def api_list_batches(
    request: Request,
    product_id: str | None = Query(default=None),
    location_id: str | None = Query(default=None),
) -> dict[str, Any]:
    store = _store(request)
    batches = store.list_batches(product_id=product_id, location_id=location_id)
    return {"success": True, "endpoint": "/api/monitoring/batches", "results": {"batches": batches, "count": len(batches)}, "warnings": []}


@ext_router.post("/monitoring/receipts")
def api_record_purchase_receipt(request: Request, payload: PurchaseReceiptRequest) -> dict[str, Any]:
    actor = require_permission(request, "stock_operations")
    store = _store(request)
    try:
        res = store.record_purchase_receipt(**payload.model_dump(), actor=actor["actor"])
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="monitoring", action="purchase_receipt", details={"product_id": payload.product_id, "qty": payload.quantity, "batch": res["batch"]["batch_number"]})
    return {
        "success": True,
        "endpoint": "/api/monitoring/receipts",
        "results": {**res, "workspace": store.get_workspace()},
        "warnings": [],
        "mathematical_explanation": f"Logged purchase receipt of {payload.quantity} units for {payload.product_id} (Batch {res['batch']['batch_number']}).",
    }


@ext_router.post("/monitoring/reconcile")
def api_reconcile_stock(request: Request, payload: StockReconciliationRequest) -> dict[str, Any]:
    actor = require_permission(request, "stock_operations")
    store = _store(request)
    try:
        res = store.reconcile_stock(
            items=[it.model_dump() for it in payload.items],
            reason=payload.reason,
            actor=actor["actor"],
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="monitoring", action="stock_reconciliation", details={"adjusted_skus": res["adjusted_skus_count"], "net_valuation_variance_ngn": res["net_valuation_variance_ngn"]})
    return {
        "success": True,
        "endpoint": "/api/monitoring/reconcile",
        "results": {**res, "workspace": store.get_workspace()},
        "warnings": [],
        "mathematical_explanation": f"Reconciled {len(payload.items)} SKU(s): {res['adjusted_skus_count']} adjusted, net variance {res['net_unit_variance']:+d} units (NGN {res['net_valuation_variance_ngn']:+,.2f}).",
    }


@ext_router.post("/monitoring/transfer")
def api_transfer_stock(request: Request, payload: LocationTransferRequest) -> dict[str, Any]:
    actor = require_permission(request, "stock_operations")
    store = _store(request)
    try:
        res = store.transfer_stock_between_locations(**payload.model_dump(), actor=actor["actor"])
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="monitoring", action="location_transfer", details=payload.model_dump())
    return {
        "success": True,
        "endpoint": "/api/monitoring/transfer",
        "results": res,
        "warnings": [],
        "mathematical_explanation": f"Transferred {payload.quantity} units of {payload.product_id} from {payload.from_location_id} to {payload.to_location_id}.",
    }


@ext_router.get("/monitoring/lookup/{code}")
def api_lookup_barcode_or_qr(request: Request, code: str) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    found = store.lookup_product_by_code(code)
    if found is None:
        raise HTTPException(status_code=404, detail=f"No product, barcode, or batch matched '{code}'.")
    profile = store.get_business_profile()
    from naijasme.engine.stock_classification import classify_product_stock
    cls = classify_product_stock(
        found["product"],
        service_level=float(ws.get("service_level", DEFAULT_SERVICE_LEVEL)),
        period_days=float(ws.get("period_days", 7.0)),
        expiry_warning_days=int(profile.get("expiry_warning_days", 30)),
    )
    return {
        "success": True,
        "endpoint": f"/api/monitoring/lookup/{code}",
        "results": {**found, "classification": cls},
        "warnings": [],
    }


@ext_router.post("/baseline/compare-all")
def api_baseline_compare_all(request: Request) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    alpha = float(ws.get("service_level", DEFAULT_SERVICE_LEVEL))
    problem = build_problem_from_dict(ws)
    opt = solve_inventory_milp(problem)
    fixed_q = simulate_baseline_policy(problem, service_level=alpha)
    rop_s = simulate_rop_order_up_to_baseline(problem, service_level=alpha)
    three_way = build_three_way_policy_comparison(problem, opt, fixed_q, rop_s)
    return {
        "success": True,
        "endpoint": "/api/baseline/compare-all",
        "results": {
            "optimization": opt,
            "fixed_quantity_baseline": fixed_q,
            "rop_order_up_to_baseline": rop_s,
            "comparison": three_way,
        },
        "solver_status": opt["solver"],
        "warnings": [],
        "mathematical_explanation": (
            "Evaluated MILP Optimized Policy, Fixed-Quantity (s, Q) Baseline, and Reorder-Point (s, S) Order-Up-To Baseline "
            "under identical demand paths, initial stock, budgets, and storage constraints, with full honest trade-off audit."
        ),
    }


# ---------------------------------------------------------------------------
# MODULE 04 — SUPPLIER MANAGEMENT & ADVANCED SUPPLIER ANALYTICS
# ---------------------------------------------------------------------------


@ext_router.get("/suppliers")
def get_suppliers_analytics(request: Request) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    suppliers = store.list_suppliers()
    deliveries = store.list_supplier_deliveries(limit=500)
    overview = compare_suppliers_overview(suppliers, deliveries, ws["products"])
    by_id = {r["supplier_id"]: r for r in overview["suppliers"]}
    enriched = [{**s, "analytics": by_id.get(s["supplier_id"])} for s in suppliers]
    return {
        "success": True,
        "endpoint": "/api/suppliers",
        "results": {
            "suppliers": enriched,
            "comparison": overview["suppliers"],
            "price_history": overview["price_history"],
            "deliveries": deliveries,
            "summary": overview["summary"],
        },
        "warnings": [],
        "mathematical_explanation": "Computed empirical lead-time mean/std, average delay, on-time delivery rate, price variation CV%, capacity utilization, and weighted reliability scores across all suppliers.",
    }


@ext_router.post("/suppliers")
def create_or_update_supplier(request: Request, payload: SupplierPayload) -> dict[str, Any]:
    actor = require_permission(request, "write_suppliers")
    store = _store(request)
    saved = store.upsert_supplier(payload.model_dump())
    store.log_audit(actor=actor["actor"], role=actor["role"], module="suppliers", action="upsert_supplier", details={"supplier_id": payload.supplier_id})
    return {"success": True, "endpoint": "/api/suppliers", "results": {"supplier": saved}, "warnings": []}


@ext_router.put("/suppliers/{supplier_id}")
def edit_supplier(request: Request, supplier_id: str, payload: SupplierPayload) -> dict[str, Any]:
    actor = require_permission(request, "write_suppliers")
    if payload.supplier_id != supplier_id:
        raise HTTPException(status_code=422, detail="supplier_id in body must match URL path.")
    store = _store(request)
    saved = store.upsert_supplier(payload.model_dump())
    store.log_audit(actor=actor["actor"], role=actor["role"], module="suppliers", action="update_supplier", details={"supplier_id": supplier_id})
    return {"success": True, "endpoint": f"/api/suppliers/{supplier_id}", "results": {"supplier": saved}, "warnings": []}


@ext_router.delete("/suppliers/{supplier_id}")
def remove_supplier(request: Request, supplier_id: str) -> dict[str, Any]:
    actor = require_permission(request, "write_suppliers")
    store = _store(request)
    try:
        store.delete_supplier(supplier_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="suppliers", action="delete_supplier", details={"supplier_id": supplier_id})
    return {"success": True, "endpoint": f"/api/suppliers/{supplier_id}", "results": {"deleted": supplier_id}, "warnings": []}


@ext_router.post("/suppliers/deliveries")
def add_supplier_delivery(request: Request, payload: SupplierDeliveryPayload) -> dict[str, Any]:
    actor = require_permission(request, "stock_operations")
    store = _store(request)
    saved = store.add_supplier_delivery(payload.model_dump())
    store.log_audit(
        actor=actor["actor"],
        role=actor["role"],
        module="suppliers",
        action="record_delivery",
        details={"supplier_id": payload.supplier_id, "product_id": payload.product_id, "qty": payload.qty_delivered},
    )
    return {"success": True, "endpoint": "/api/suppliers/deliveries", "results": {"delivery": saved}, "warnings": []}


@ext_router.post("/suppliers/{supplier_id}/sync-lead-time")
def sync_empirical_lead_time(request: Request, supplier_id: str) -> dict[str, Any]:
    """Push empirical mean lead time & lead-time std from delivery history into linked SKUs."""
    actor = require_permission(request, "write_suppliers")
    store = _store(request)
    suppliers = store.list_suppliers()
    sup = next((s for s in suppliers if s["supplier_id"] == supplier_id), None)
    if sup is None:
        raise HTTPException(status_code=404, detail=f"Supplier '{supplier_id}' not found.")
    deliveries = store.list_supplier_deliveries(supplier_id=supplier_id)
    ws = store.get_workspace()
    linked = [p for p in ws["products"] if p.get("supplier_id") == supplier_id]
    analytics = compute_supplier_analytics(sup, deliveries, linked)
    if analytics["empirical_lead_time_mean_days"] is None:
        raise HTTPException(status_code=400, detail="Supplier has no delivery history to compute empirical lead time.")
    updated_ids = []
    for p in ws["products"]:
        if p.get("supplier_id") == supplier_id:
            p["lead_time_days"] = round(float(analytics["empirical_lead_time_mean_days"]), 2)
            p["lead_time_std"] = round(float(analytics["empirical_lead_time_std_days"]), 2)
            updated_ids.append(p["product_id"])
    store.save_workspace(ws)
    store.log_audit(
        actor=actor["actor"],
        role=actor["role"],
        module="suppliers",
        action="sync_empirical_lead_time",
        details={"supplier_id": supplier_id, "updated_skus": updated_ids, "L": analytics["empirical_lead_time_mean_days"], "sigma_L": analytics["empirical_lead_time_std_days"]},
    )
    return {
        "success": True,
        "endpoint": f"/api/suppliers/{supplier_id}/sync-lead-time",
        "results": {"updated_product_ids": updated_ids, "analytics": analytics, "workspace": ws},
        "warnings": [],
        "mathematical_explanation": (
            f"Synced empirical lead time L={analytics['empirical_lead_time_mean_days']:.2f}d, "
            f"sigma_L={analytics['empirical_lead_time_std_days']:.2f}d to {len(updated_ids)} linked SKU(s)."
        ),
    }


# ---------------------------------------------------------------------------
# MODULE 05 — DEMAND FORECASTING & BASELINE ACCURACY EVALUATION
# ---------------------------------------------------------------------------


@ext_router.get("/forecasting/history")
def get_forecasting_history(
    request: Request,
    product_id: str | None = Query(default=None),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict[str, Any]:
    store = _store(request)
    rows = store.list_demand_history(product_id=product_id, start_date=start_date, end_date=end_date)
    return {"success": True, "endpoint": "/api/forecasting/history", "results": {"records": rows, "count": len(rows)}, "warnings": []}


@ext_router.post("/forecasting/history")
def add_demand_history_entry(request: Request, payload: DemandHistoryItemPayload) -> dict[str, Any]:
    actor = require_permission(request, "write_forecast")
    store = _store(request)
    count = store.add_demand_history_rows([payload.model_dump()])
    store.log_audit(actor=actor["actor"], role=actor["role"], module="forecasting", action="add_demand_record", details=payload.model_dump())
    return {"success": True, "endpoint": "/api/forecasting/history", "results": {"inserted": count}, "warnings": []}


@ext_router.post("/forecasting/import-csv")
async def import_sales_history_csv(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    actor = require_permission(request, "write_forecast")
    if file.filename and not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted for historical sales import.")
    raw = await file.read(MAX_CSV_UPLOAD_BYTES + 1)
    if len(raw) > MAX_CSV_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded CSV exceeds 2 MB limit.")
    try:
        rows = parse_sales_history_csv_bytes(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    store = _store(request)
    inserted = store.add_demand_history_rows(rows)
    store.log_audit(actor=actor["actor"], role=actor["role"], module="forecasting", action="import_sales_csv", details={"rows": inserted, "filename": file.filename})
    return {"success": True, "endpoint": "/api/forecasting/import-csv", "results": {"inserted": inserted}, "warnings": []}


@ext_router.post("/forecasting/run")
def run_forecasting_analysis(request: Request, payload: ForecastRunRequest) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    prod = next((p for p in ws["products"] if p["product_id"] == payload.product_id), None)
    if prod is None:
        raise HTTPException(status_code=404, detail=f"Product '{payload.product_id}' not found.")
    records = store.list_demand_history(product_id=payload.product_id)
    try:
        res = run_demand_forecast(
            product_id=payload.product_id,
            product_name=prod["product_name"],
            records=records,
            granularity=payload.granularity,
            horizon=payload.horizon,
            ma_window=payload.ma_window,
            ses_alpha=payload.ses_alpha,
            holdout_ratio=payload.holdout_ratio,
            confidence_level=payload.confidence_level,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    run_id = store.record_run("forecasting", res)
    res["run_id"] = run_id
    return {
        "success": True,
        "endpoint": "/api/forecasting/run",
        "input_summary": payload.model_dump(),
        "calculations": res["configuration"],
        "results": res,
        "warnings": [],
        "mathematical_explanation": res["explanation"],
    }


@ext_router.post("/forecasting/apply-to-workspace")
def apply_forecast_to_workspace(request: Request, payload: ApplyForecastRequest) -> dict[str, Any]:
    actor = require_permission(request, "write_forecast")
    store = _store(request)
    try:
        ws = store.apply_forecast_to_workspace(
            product_id=payload.product_id,
            forecast_demands=payload.forecast_demands,
            avg_daily_demand=payload.avg_daily_demand,
            daily_demand_std=payload.daily_demand_std,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="forecasting", action="apply_forecast_to_milp", details=payload.model_dump())
    return {
        "success": True,
        "endpoint": "/api/forecasting/apply-to-workspace",
        "results": {"workspace": ws},
        "warnings": [],
        "mathematical_explanation": f"Applied verified forecast demands {payload.forecast_demands} for {payload.product_id} into the active MILP optimization workspace.",
    }


# ---------------------------------------------------------------------------
# MODULE 08 & 14 — CAPITAL ALLOCATION & FINANCIAL ANALYSIS
# ---------------------------------------------------------------------------


@ext_router.post("/capital-allocation/analyze")
def api_capital_allocation(request: Request, payload: CapitalAllocationRequest) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    prob_dict = {
        "products": [p.model_dump() for p in payload.products] if payload.products else ws["products"],
        "budgets": payload.budgets if payload.budgets else ws["budgets"],
        "storage_capacities": payload.storage_capacities if payload.storage_capacities else ws["storage_capacities"],
        "demand_matrix": payload.demand_matrix if payload.demand_matrix else ws.get("demand_matrix", {}),
        "period_days": payload.period_days or ws.get("period_days", 7.0),
    }
    problem = build_problem_from_dict(prob_dict)
    res = analyze_capital_allocation(
        problem,
        budget_multipliers=payload.budget_multipliers,
        instant_cash_ngn=payload.instant_cash_ngn,
        service_level=payload.service_level,
    )
    return {
        "success": True,
        "endpoint": "/api/capital-allocation/analyze",
        "results": res,
        "warnings": [],
        "mathematical_explanation": res["explanation"],
    }


@ext_router.post("/financial/analyze")
def api_financial_analysis(request: Request) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    alpha = float(ws.get("service_level", DEFAULT_SERVICE_LEVEL))
    problem = build_problem_from_dict(ws)
    opt = solve_inventory_milp(problem)
    base = simulate_baseline_policy(problem, service_level=alpha)

    # Pull latest scenario summary if cached, else compute compact 5-scenario cost benchmark
    sc_rec = store.get_run(run_type="scenarios")
    if sc_rec and sc_rec["data"].get("summary_table"):
        sc_summary = sc_rec["data"]["summary_table"]
    else:
        sc_run = run_default_scenarios(
            problem,
            scenario_keys=["normal_operations", "demand_shock", "capital_reduction_20", "holding_cost_increase", "purchase_price_increase"],
            service_level=alpha,
        )
        sc_summary = sc_run["summary_table"]

    fin = analyze_financial_performance(
        problem,
        opt,
        base,
        products_raw=ws["products"],
        suppliers=store.list_suppliers(),
        deliveries=store.list_supplier_deliveries(limit=500),
        scenarios_summary=sc_summary,
    )
    store.record_run("financial", fin)
    return {
        "success": True,
        "endpoint": "/api/financial/analyze",
        "results": fin,
        "solver_status": opt["solver"],
        "warnings": [],
        "mathematical_explanation": fin.get("explanation", ""),
    }


# ---------------------------------------------------------------------------
# MODULE 18 — DATA MANAGEMENT (BACKUPS, TEMPLATES, PROVENANCE)
# ---------------------------------------------------------------------------


@ext_router.get("/data/provenance")
def api_data_provenance(request: Request) -> dict[str, Any]:
    store = _store(request)
    csv_files = []
    for fname in ["products.csv", "suppliers.csv", "demand.csv", "sales_history.csv", "supplier_deliveries.csv"]:
        p = DATA_DIR / fname
        if p.exists():
            lines = p.read_text(encoding="utf-8").splitlines()
            csv_files.append({"filename": fname, "rows": max(0, len(lines) - 1), "size_bytes": p.stat().st_size})
    return {
        "success": True,
        "endpoint": "/api/data/provenance",
        "results": {
            "primary_seed": DEFAULT_SEED,
            "sales_history_seed": 4201,
            "deliveries_seed": 4202,
            "synthetic_notice": "All default datasets are clearly labeled synthetic illustrative Nigerian SME parameters, not empirical survey records.",
            "dataset_files": csv_files,
            "database_telemetry": store.get_db_telemetry(),
        },
        "warnings": [],
    }


@ext_router.get("/data/export-backup")
def api_export_backup(request: Request) -> Response:
    store = _store(request)
    bundle = store.export_full_backup()
    return Response(
        content=json.dumps(bundle, indent=2),
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="naijasme_full_workspace_backup.json"'},
    )


@ext_router.post("/data/restore-backup")
async def api_restore_backup(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    raw = await file.read(MAX_CSV_UPLOAD_BYTES * 2 + 1)
    if len(raw) > MAX_CSV_UPLOAD_BYTES * 2:
        raise HTTPException(status_code=413, detail="Backup file exceeds 4 MB safety limit.")
    try:
        parsed = json.loads(raw.decode("utf-8"))
        store = _store(request)
        store.restore_full_backup(parsed)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid backup JSON: {exc}") from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="data_management", action="restore_backup", details={"filename": file.filename})
    return {"success": True, "endpoint": "/api/data/restore-backup", "results": {"workspace": store.get_workspace()}, "warnings": []}


@ext_router.get("/data/template/{kind}")
def api_download_template(kind: str) -> Response:
    templates = {
        "products": [
            "product_id", "product_name", "barcode", "description", "category", "brand", "unit_of_measurement",
            "unit_cost_ngn", "illustrative_retail_price_ngn", "avg_daily_demand", "daily_demand_std",
            "initial_inventory", "current_inventory", "min_inventory", "max_inventory",
            "fixed_order_cost_ngn", "annual_holding_cost_ngn", "holding_cost_per_period_ngn",
            "shortage_penalty_ngn", "lead_time_days", "lead_time_std_days", "moq", "max_supplier_qty",
            "storage_volume_m3", "product_status", "expiration_date", "location_id", "supplier_id", "supplier_name",
        ],
        "sales_history": ["record_date", "product_id", "location_id", "actual_demand", "source"],
        "supplier_deliveries": [
            "delivery_id", "supplier_id", "product_id", "ordered_date", "promised_date",
            "delivered_date", "qty_ordered", "qty_delivered", "unit_price_ngn", "notes",
        ],
    }
    if kind not in templates:
        raise HTTPException(status_code=404, detail=f"Unknown template '{kind}'. Use: {sorted(templates.keys())}.")
    buf = io.StringIO()
    csv.writer(buf).writerow(templates[kind])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="naijasme_{kind}_template.csv"'},
    )


# ---------------------------------------------------------------------------
# MODULE 19 — USER & ACCESS MANAGEMENT (RBAC & COMPETITION DEMO MODE)
# ---------------------------------------------------------------------------


@ext_router.get("/rbac/me")
def api_rbac_me(request: Request) -> dict[str, Any]:
    ctx = resolve_actor(request)
    store = _store(request)
    profile = store.get_business_profile()
    role_meta = ROLE_DEFINITIONS[ctx["role"]]
    return {
        "success": True,
        "endpoint": "/api/rbac/me",
        "results": {
            "actor": ctx["actor"],
            "role": ctx["role"],
            "role_label": role_meta["label"],
            "auth_mode": ctx["mode"],
            "demo_mode_rbac": bool(profile.get("demo_mode_rbac", True)),
            "permissions": sorted(role_meta["permissions"]),
        },
        "warnings": [],
    }


@ext_router.get("/rbac/roles")
def api_rbac_roles() -> dict[str, Any]:
    return {
        "success": True,
        "endpoint": "/api/rbac/roles",
        "results": {"all_permissions": ALL_PERMISSIONS, "matrix": get_permission_matrix()},
        "warnings": [],
    }


@ext_router.get("/users")
def api_list_users(request: Request) -> dict[str, Any]:
    store = _store(request)
    return {
        "success": True,
        "endpoint": "/api/users",
        "results": {
            "users": store.list_users(),
            "roles": get_permission_matrix(),
            "demo_mode_rbac": bool(store.get_business_profile().get("demo_mode_rbac", True)),
        },
        "warnings": [],
    }


@ext_router.post("/users")
def api_upsert_user(request: Request, payload: UserUpsertPayload) -> dict[str, Any]:
    actor = require_permission(request, "manage_users")
    store = _store(request)
    try:
        user = store.upsert_user(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="users", action="upsert_user", details={"username": user["username"], "role": user["role"]})
    return {"success": True, "endpoint": "/api/users", "results": {"user": user, "users": store.list_users()}, "warnings": []}


@ext_router.delete("/users/{user_id}")
def api_delete_user(request: Request, user_id: str) -> dict[str, Any]:
    actor = require_permission(request, "manage_users")
    store = _store(request)
    try:
        store.delete_user(user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="users", action="delete_user", details={"user_id": user_id})
    return {"success": True, "endpoint": f"/api/users/{user_id}", "results": {"users": store.list_users()}, "warnings": []}


@ext_router.post("/auth/login")
def api_login(request: Request, payload: LoginPayload) -> dict[str, Any]:
    store = _store(request)
    user = store.get_user_by_username(payload.username.strip().lower())
    if not user or user.get("status") != "active" or not verify_password(payload.password, user["password_hash"]):
        store.log_audit(
            actor=payload.username.strip().lower() or "anonymous",
            role="viewer",
            module="security",
            action="login_failed",
            status="error",
            details={"reason": "invalid_credentials"},
        )
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = secrets.token_urlsafe(32)
    request.app.state.sessions[token] = {"username": user["username"], "role": user["role"]}
    store.log_audit(actor=user["username"], role=user["role"], module="security", action="login_success")
    return {
        "success": True,
        "endpoint": "/api/auth/login",
        "results": {
            "token": token,
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
        },
        "warnings": [],
    }


# ---------------------------------------------------------------------------
# MODULE 20 — SYSTEM ADMINISTRATION (CONFIG, AUDIT LOGS, TELEMETRY)
# ---------------------------------------------------------------------------


@ext_router.get("/admin/overview")
def api_admin_overview(request: Request) -> dict[str, Any]:
    store = _store(request)
    profile = store.get_business_profile()
    return {
        "success": True,
        "endpoint": "/api/admin/overview",
        "results": {
            "config": {
                "demo_mode_rbac": bool(profile.get("demo_mode_rbac", True)),
                "solver_time_limit_sec": float(profile.get("solver_time_limit_sec", 30.0)),
                "mip_rel_gap": float(profile.get("mip_rel_gap", 1e-6)),
                "default_monte_carlo_runs": int(profile.get("default_monte_carlo_runs", 1000)),
                "max_monte_carlo_runs": int(profile.get("max_monte_carlo_runs", 10000)),
                "expiry_warning_days": int(profile.get("expiry_warning_days", 30)),
                "maintenance_mode": bool(profile.get("maintenance_mode", False)),
                "maintenance_banner": str(profile.get("maintenance_banner", "")),
            },
            "telemetry": store.get_db_telemetry(),
            "solver_monitoring": store.get_solver_execution_metrics(),
            "active_sessions_count": len(getattr(request.app.state, "sessions", {})),
            "runtime_versions": {
                "app_version": APP_VERSION,
                "python": sys.version.split()[0],
                "platform": platform.platform(),
                "numpy": np.__version__,
                "scipy": scipy.__version__,
                "pandas": pd.__version__,
                "fastapi": fastapi.__version__,
                "pydantic": pydantic.__version__,
            },
            "audit_logs": store.list_audit_logs_filtered(limit=100),
            "security_events": store.list_audit_logs_filtered(module="security", limit=50),
            "error_logs": store.list_audit_logs_filtered(status="error", limit=50),
        },
        "warnings": [],
    }


@ext_router.put("/admin/config")
def api_admin_update_config(request: Request, payload: BusinessProfilePayload) -> dict[str, Any]:
    actor = require_permission(request, "manage_system")
    store = _store(request)
    allowed_keys = {
        "demo_mode_rbac",
        "solver_time_limit_sec",
        "mip_rel_gap",
        "default_monte_carlo_runs",
        "max_monte_carlo_runs",
        "expiry_warning_days",
        "maintenance_mode",
        "maintenance_banner",
    }
    updates = {k: v for k, v in payload.model_dump().items() if k in allowed_keys and v is not None}
    profile = store.update_business_profile(updates)
    store.log_audit(actor=actor["actor"], role=actor["role"], module="system_admin", action="update_system_config", details=updates)
    return {"success": True, "endpoint": "/api/admin/config", "results": {"profile": profile}, "warnings": []}


@ext_router.get("/admin/logs")
def api_admin_logs(
    request: Request,
    module: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    store = _store(request)
    logs = store.list_audit_logs(module=module, limit=limit)
    return {"success": True, "endpoint": "/api/admin/logs", "results": {"logs": logs, "count": len(logs)}, "warnings": []}


# ---------------------------------------------------------------------------
# MODULE 06 — COMPLETE 13-CALCULATOR MATHEMATICAL CALCULATION CENTER
# ---------------------------------------------------------------------------


@ext_router.get("/calculators")
def api_list_calculators() -> dict[str, Any]:
    items = [
        {"key": k, "title": v["title"], "category": v["category"]}
        for k, v in CALCULATOR_REGISTRY.items()
    ]
    return {
        "success": True,
        "endpoint": "/api/calculators",
        "results": {"count": len(items), "calculators": items},
        "warnings": [],
    }


@ext_router.post("/calculators/{calculator_key}")
def api_run_calculator(calculator_key: str, payload: CalculatorRunRequest) -> dict[str, Any]:
    try:
        res = run_calculator(calculator_key, payload.inputs)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "success": True,
        "endpoint": f"/api/calculators/{calculator_key}",
        "input_summary": payload.inputs,
        "calculations": {"formula_plain": res["formula_plain"], "steps": res["steps"]},
        "results": res,
        "warnings": res.get("warnings", []),
        "mathematical_explanation": res.get("interpretation", ""),
    }


# ---------------------------------------------------------------------------
# MODULE 07 — MULTI-SUPPLIER MILP, OPTIMIZATION HISTORY & RUN COMPARISON
# ---------------------------------------------------------------------------


def _resolve_ext_problem(request: Request, req_model: Any) -> tuple[dict[str, Any], Any]:
    store = _store(request)
    ws = store.get_workspace()
    products_raw = [p.model_dump() for p in req_model.products] if req_model.products is not None else ws["products"]
    budgets_raw = req_model.budgets if req_model.budgets is not None else ws["budgets"]
    storage_raw = req_model.storage_capacities if req_model.storage_capacities is not None else ws["storage_capacities"]
    demand_matrix_raw = req_model.demand_matrix if req_model.demand_matrix is not None else ws.get("demand_matrix", {})
    period_days = float(req_model.period_days or ws.get("period_days", 7.0))
    n_periods = len(budgets_raw)
    aligned_dm: dict[str, list[float]] = {}
    for p in products_raw:
        pid = p["product_id"]
        if p.get("forecast_demands") is not None and len(p["forecast_demands"]) == n_periods:
            aligned_dm[pid] = [float(x) for x in p["forecast_demands"]]
        elif isinstance(demand_matrix_raw, dict) and pid in demand_matrix_raw:
            existing = [float(x) for x in demand_matrix_raw[pid]]
            if len(existing) == n_periods:
                aligned_dm[pid] = existing
            elif len(existing) > n_periods:
                aligned_dm[pid] = existing[:n_periods]
            else:
                fill_val = float(round(float(p.get("avg_daily_demand", 0.0)) * period_days))
                aligned_dm[pid] = existing + [fill_val for _ in range(n_periods - len(existing))]
        else:
            fill_val = float(round(float(p.get("avg_daily_demand", 0.0)) * period_days))
            aligned_dm[pid] = [fill_val for _ in range(n_periods)]
    payload_dict = {
        "products": products_raw,
        "budgets": budgets_raw,
        "storage_capacities": storage_raw,
        "demand_matrix": aligned_dm,
        "period_days": period_days,
        "min_ending_inventory": req_model.min_ending_inventory,
    }
    try:
        problem = build_problem_from_dict(payload_dict)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return payload_dict, problem


@ext_router.get("/optimize/quotes/default")
def api_default_multi_supplier_quotes(request: Request) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    suppliers = store.list_suppliers()
    quotes = build_default_multi_supplier_quotes(ws["products"], suppliers)
    return {
        "success": True,
        "endpoint": "/api/optimize/quotes/default",
        "results": {
            "quotes": quotes,
            "default_aggregate_capacities": {"SUP-BULK-ALT": 1200},
        },
        "warnings": [],
    }


@ext_router.post("/optimize/multi-supplier")
def api_run_multi_supplier_optimize(request: Request, payload: MultiSupplierOptimizeRequest) -> dict[str, Any]:
    store = _store(request)
    resolved, base_prob = _resolve_ext_problem(request, payload)
    if payload.quotes is not None and len(payload.quotes) > 0:
        quotes_raw = [q.model_dump() for q in payload.quotes]
    else:
        quotes_raw = build_default_multi_supplier_quotes(resolved["products"], store.list_suppliers())

    valid_pids = {p.product_id for p in base_prob.products}
    quote_objs = [SupplierQuote(**q) for q in quotes_raw if q["product_id"] in valid_pids]
    if not quote_objs:
        raise HTTPException(status_code=422, detail="At least one supplier quote matching the selected products is required.")

    ms_prob = MultiSupplierProblem(
        products=base_prob.products,
        quotes=quote_objs,
        demands=base_prob.demands,
        budgets=base_prob.budgets,
        storage_capacities=base_prob.storage_capacities,
        supplier_aggregate_capacities=payload.supplier_aggregate_capacities,
        period_days=base_prob.period_days,
    )
    try:
        ms_res = solve_multi_supplier_milp(ms_prob, time_limit_sec=payload.time_limit_sec)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Also compute single-supplier benchmark for direct savings comparison
    single_res = solve_inventory_milp(base_prob, time_limit_sec=payload.time_limit_sec)
    single_cost = (
        single_res["metrics"]["costs"]["total_inventory_cost"]
        if single_res.get("metrics")
        else None
    )
    ms_cost = ms_res["costs"]["total_inventory_cost"]
    savings = round(single_cost - ms_cost, 2) if (single_cost is not None and ms_cost is not None) else None

    run_id = store.record_run("multi_supplier_optimization", {"multi_supplier": ms_res, "single_supplier_cost": single_cost})
    return {
        "success": True,
        "endpoint": "/api/optimize/multi-supplier",
        "results": {
            "run_id": run_id,
            "multi_supplier": ms_res,
            "single_supplier_benchmark_cost_ngn": single_cost,
            "multi_supplier_savings_ngn": savings,
            "quotes_used": quotes_raw,
        },
        "solver_status": ms_res["solver"],
        "warnings": [],
        "mathematical_explanation": ms_res["explanation"],
    }


@ext_router.get("/optimize/history")
def api_optimize_history(
    request: Request,
    limit: int = Query(default=25, ge=1, le=50),
) -> dict[str, Any]:
    store = _store(request)
    runs = store.list_optimization_runs(limit=limit)
    return {
        "success": True,
        "endpoint": "/api/optimize/history",
        "results": {"runs": runs, "count": len(runs)},
        "warnings": [],
    }


@ext_router.post("/optimize/compare")
def api_compare_optimization_runs(request: Request, payload: OptimizeCompareRequest) -> dict[str, Any]:
    store = _store(request)
    rec_a = store.get_run(run_id=payload.run_id_a)
    rec_b = store.get_run(run_id=payload.run_id_b)
    if not rec_a or rec_a["run_type"] != "optimization":
        raise HTTPException(status_code=404, detail=f"Optimization run '{payload.run_id_a}' not found.")
    if not rec_b or rec_b["run_type"] != "optimization":
        raise HTTPException(status_code=404, detail=f"Optimization run '{payload.run_id_b}' not found.")

    def _extract(rec: dict[str, Any]) -> dict[str, Any]:
        d = rec["data"]
        opt = d.get("optimization") or {}
        om = opt.get("metrics") or {}
        meta = d.get("meta") or {}
        per_sku = {r["product_id"]: r for r in (om.get("per_product") or [])}
        return {
            "run_id": rec["run_id"],
            "created_at": rec["created_at"],
            "label": meta.get("label") or rec["run_id"],
            "notes": meta.get("notes") or "",
            "solver_status": (opt.get("solver") or {}).get("status"),
            "is_optimal": bool((opt.get("solver") or {}).get("is_optimal", False)),
            "total_cost": (om.get("costs") or {}).get("total_inventory_cost"),
            "purchase_spend": (om.get("costs") or {}).get("purchase_expenditure"),
            "ordering_cost": (om.get("costs") or {}).get("ordering_cost"),
            "holding_cost": (om.get("costs") or {}).get("holding_cost"),
            "shortage_cost": (om.get("costs") or {}).get("unmet_demand_cost"),
            "remaining_budget": (om.get("purchasing_and_resources") or {}).get("total_remaining_budget"),
            "budget_utilization_pct": (om.get("purchasing_and_resources") or {}).get("budget_utilization_pct"),
            "fill_rate_pct": (om.get("service_and_demand") or {}).get("fill_rate_pct"),
            "unmet_units": (om.get("service_and_demand") or {}).get("stockout_units"),
            "binding_constraints": (opt.get("binding_constraints") or {}).get("active_constraint_types", []),
            "per_sku": per_sku,
        }

    a = _extract(rec_a)
    b = _extract(rec_b)

    def _diff(va: float | None, vb: float | None) -> float | None:
        return round(vb - va, 2) if (va is not None and vb is not None) else None

    all_pids = sorted(set(a["per_sku"].keys()) | set(b["per_sku"].keys()))
    sku_diffs = []
    for pid in all_pids:
        ra = a["per_sku"].get(pid)
        rb = b["per_sku"].get(pid)
        qa = float(ra["total_purchased"]) if ra else 0.0
        qb = float(rb["total_purchased"]) if rb else 0.0
        sa = float(ra["purchase_expenditure"]) if ra else 0.0
        sb = float(rb["purchase_expenditure"]) if rb else 0.0
        sku_diffs.append(
            {
                "product_id": pid,
                "product_name": (rb or ra or {}).get("product_name", pid),
                "qty_a": qa,
                "qty_b": qb,
                "qty_delta": round(qb - qa, 2),
                "spend_a_ngn": round(sa, 2),
                "spend_b_ngn": round(sb, 2),
                "spend_delta_ngn": round(sb - sa, 2),
            }
        )

    return {
        "success": True,
        "endpoint": "/api/optimize/compare",
        "results": {
            "run_a": {k: v for k, v in a.items() if k != "per_sku"},
            "run_b": {k: v for k, v in b.items() if k != "per_sku"},
            "deltas_b_minus_a": {
                "total_cost_ngn": _diff(a["total_cost"], b["total_cost"]),
                "purchase_spend_ngn": _diff(a["purchase_spend"], b["purchase_spend"]),
                "ordering_cost_ngn": _diff(a["ordering_cost"], b["ordering_cost"]),
                "holding_cost_ngn": _diff(a["holding_cost"], b["holding_cost"]),
                "shortage_cost_ngn": _diff(a["shortage_cost"], b["shortage_cost"]),
                "remaining_budget_ngn": _diff(a["remaining_budget"], b["remaining_budget"]),
                "fill_rate_pp": _diff(a["fill_rate_pct"], b["fill_rate_pct"]),
                "unmet_units": _diff(a["unmet_units"], b["unmet_units"]),
            },
            "sku_comparison": sku_diffs,
        },
        "warnings": [],
        "mathematical_explanation": f"Compared optimization run '{a['label']}' against '{b['label']}' across cost, service, budget, and SKU-level purchasing decisions.",
    }


# ---------------------------------------------------------------------------
# MODULE 09 — 12 PREDEFINED CATALOG, SAVED SCENARIOS CRUD & SIDE-BY-SIDE COMPARE
# ---------------------------------------------------------------------------


@ext_router.get("/scenarios/catalog")
def api_scenarios_catalog(request: Request) -> dict[str, Any]:
    store = _store(request)
    return {
        "success": True,
        "endpoint": "/api/scenarios/catalog",
        "results": {
            "predefined": PREDEFINED_SCENARIO_CATALOG,
            "saved_custom": store.list_saved_scenarios(),
        },
        "warnings": [],
    }


@ext_router.get("/scenarios/saved")
def api_list_saved_scenarios(request: Request) -> dict[str, Any]:
    store = _store(request)
    return {
        "success": True,
        "endpoint": "/api/scenarios/saved",
        "results": {"saved_scenarios": store.list_saved_scenarios()},
        "warnings": [],
    }


@ext_router.post("/scenarios/saved")
def api_save_custom_scenario(request: Request, payload: SavedScenarioPayload) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    store = _store(request)
    saved = store.save_scenario(payload.model_dump())
    store.log_audit(actor=actor["actor"], role=actor["role"], module="scenarios", action="save_scenario", details={"scenario_id": saved["scenario_id"], "name": saved["name"]})
    return {
        "success": True,
        "endpoint": "/api/scenarios/saved",
        "results": {"scenario": saved, "saved_scenarios": store.list_saved_scenarios()},
        "warnings": [],
    }


@ext_router.post("/scenarios/saved/{scenario_id}/duplicate")
def api_duplicate_saved_scenario(request: Request, scenario_id: str) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    store = _store(request)
    try:
        dup = store.duplicate_scenario(scenario_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="scenarios", action="duplicate_scenario", details={"source_id": scenario_id, "new_id": dup["scenario_id"]})
    return {
        "success": True,
        "endpoint": f"/api/scenarios/saved/{scenario_id}/duplicate",
        "results": {"scenario": dup, "saved_scenarios": store.list_saved_scenarios()},
        "warnings": [],
    }


@ext_router.delete("/scenarios/saved/{scenario_id}")
def api_delete_saved_scenario(request: Request, scenario_id: str) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    store = _store(request)
    try:
        store.delete_scenario(scenario_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="scenarios", action="delete_scenario", details={"scenario_id": scenario_id})
    return {
        "success": True,
        "endpoint": f"/api/scenarios/saved/{scenario_id}",
        "results": {"saved_scenarios": store.list_saved_scenarios()},
        "warnings": [],
    }


@ext_router.post("/scenarios/compare")
def api_compare_scenarios(request: Request, payload: ScenarioCompareRequest) -> dict[str, Any]:
    store = _store(request)
    _, problem = _resolve_ext_problem(request, payload)
    if not payload.predefined_keys and not payload.saved_scenario_ids:
        raise HTTPException(status_code=422, detail="Select at least one predefined or saved scenario to compare.")

    executed: list[dict[str, Any]] = []
    normal_opt = None
    if payload.predefined_keys:
        pre_res = run_default_scenarios(
            problem,
            scenario_keys=payload.predefined_keys,
            service_level=payload.service_level,
        )
        executed.extend(pre_res["scenarios"])
        for sc in pre_res["scenarios"]:
            if sc["scenario_id"] == "normal_operations":
                normal_opt = sc["optimized"]
                break

    if normal_opt is None and payload.saved_scenario_ids:
        normal_opt = solve_inventory_milp(problem)

    for sid in payload.saved_scenario_ids:
        saved = store.get_saved_scenario(sid)
        if not saved:
            raise HTTPException(status_code=404, detail=f"Saved scenario '{sid}' not found.")
        pr = saved["params"]
        executed.append(
            run_single_scenario(
                problem,
                scenario_id=saved["scenario_id"],
                scenario_name=saved["name"],
                description=saved["description"] or "Saved custom business scenario.",
                demand_multiplier=float(pr.get("demand_multiplier", 1.0)),
                budget_multiplier=float(pr.get("budget_multiplier", 1.0)),
                lead_time_multiplier=float(pr.get("lead_time_multiplier", 1.0)),
                holding_cost_multiplier=float(pr.get("holding_cost_multiplier", 1.0)),
                unit_cost_multiplier=float(pr.get("unit_cost_multiplier", 1.0)),
                ordering_cost_multiplier=float(pr.get("ordering_cost_multiplier", 1.0)),
                shortage_penalty_multiplier=float(pr.get("shortage_penalty_multiplier", 1.0)),
                storage_multiplier=float(pr.get("storage_multiplier", 1.0)),
                supplier_capacity_multiplier=float(pr.get("supplier_capacity_multiplier", 1.0)),
                seasonal_multipliers=pr.get("seasonal_multipliers"),
                service_level=float(pr.get("service_level", payload.service_level)),
                normal_reference=normal_opt,
            )
        )

    matrix = build_side_by_side_scenario_comparison(executed, problem.products)
    bundle = {
        "scenarios": executed,
        "summary_table": matrix["summary_table"],
        "side_by_side_comparison": matrix,
    }
    run_id = store.record_run("scenarios", bundle)
    bundle["run_id"] = run_id

    return {
        "success": True,
        "endpoint": "/api/scenarios/compare",
        "results": bundle,
        "warnings": [],
        "mathematical_explanation": f"Compared {len(executed)} selected scenarios side-by-side through the live HiGHS MILP engine.",
    }


# ---------------------------------------------------------------------------
# MODULE 10 — TORNADO IMPACT ANALYSIS & 2-VARIABLE SENSITIVITY GRID
# ---------------------------------------------------------------------------


@ext_router.post("/sensitivity/tornado")
def api_sensitivity_tornado(request: Request, payload: TornadoRequest) -> dict[str, Any]:
    _, problem = _resolve_ext_problem(request, payload)
    try:
        res = run_tornado_analysis(
            problem,
            perturbation_pct=payload.perturbation_pct,
            service_level=payload.service_level,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "success": True,
        "endpoint": "/api/sensitivity/tornado",
        "results": res,
        "warnings": [],
        "mathematical_explanation": res["explanation"],
    }


@ext_router.post("/sensitivity/two-way")
def api_sensitivity_two_way(request: Request, payload: TwoWaySensitivityRequest) -> dict[str, Any]:
    _, problem = _resolve_ext_problem(request, payload)
    try:
        res = run_two_way_sensitivity(
            problem,
            param_x=payload.param_x,
            param_y=payload.param_y,
            levels_x=payload.levels_x,
            levels_y=payload.levels_y,
            service_level=payload.service_level,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "success": True,
        "endpoint": "/api/sensitivity/two-way",
        "results": res,
        "warnings": [],
        "mathematical_explanation": res["explanation"],
    }


# ---------------------------------------------------------------------------
# MODULE 18 — DATA QUALITY AUDIT, CLEANING, VERSIONING, SNAPSHOTS & SYNTHETIC GEN
# ---------------------------------------------------------------------------


@ext_router.post("/data/audit-quality")
def api_data_quality_audit(request: Request) -> dict[str, Any]:
    store = _store(request)
    ws = store.get_workspace()
    products = ws.get("products", [])
    dm = ws.get("demand_matrix", {})
    n_periods = len(ws.get("budgets", []))

    seen_ids: set[str] = set()
    seen_barcodes: set[str] = set()
    duplicates: list[dict[str, Any]] = []
    missing_fields: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []

    for p in products:
        pid = p.get("product_id", "")
        if pid in seen_ids:
            duplicates.append({"type": "duplicate_product_id", "value": pid})
        seen_ids.add(pid)
        bc = str(p.get("barcode") or "").strip()
        if bc:
            if bc in seen_barcodes:
                duplicates.append({"type": "duplicate_barcode", "product_id": pid, "value": bc})
            seen_barcodes.add(bc)
        else:
            missing_fields.append({"product_id": pid, "field": "barcode", "severity": "info"})
        if p.get("retail_price") is None:
            missing_fields.append({"product_id": pid, "field": "retail_price", "severity": "warning"})
        if p.get("expiration_date") is None:
            missing_fields.append({"product_id": pid, "field": "expiration_date", "severity": "info"})
        if int(p.get("moq", 0)) > int(p.get("max_supplier_qty", 0)):
            anomalies.append({"product_id": pid, "issue": f"MOQ ({p['moq']}) > max_supplier_qty ({p['max_supplier_qty']})", "severity": "danger"})
        if float(p.get("shortage_penalty", 0)) <= float(p.get("unit_cost", 0)):
            anomalies.append({"product_id": pid, "issue": f"shortage_penalty ({p['shortage_penalty']}) <= unit_cost ({p['unit_cost']})", "severity": "warning"})
        if pid not in dm or len(dm.get(pid, [])) != n_periods:
            anomalies.append({"product_id": pid, "issue": f"demand_matrix length mismatch (expected {n_periods})", "severity": "danger"})

    score = max(0, 100 - len(duplicates) * 15 - len(anomalies) * 10 - len([m for m in missing_fields if m["severity"] == "warning"]) * 5)
    return {
        "success": True,
        "endpoint": "/api/data/audit-quality",
        "results": {
            "quality_score": score,
            "total_products_checked": len(products),
            "duplicates": duplicates,
            "missing_fields": missing_fields,
            "anomalies": anomalies,
            "is_clean": len(duplicates) == 0 and len(anomalies) == 0,
        },
        "warnings": [],
    }


@ext_router.post("/data/clean")
def api_data_clean(request: Request) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    store = _store(request)
    ws = store.get_workspace()
    period_days = float(ws.get("period_days", 7.0))
    n_periods = len(ws.get("budgets", []))
    seen: set[str] = set()
    cleaned_products = []
    actions_taken: list[str] = []

    for idx, p in enumerate(ws.get("products", [])):
        pid = p["product_id"].strip()
        if pid in seen:
            actions_taken.append(f"Removed duplicate SKU '{pid}'.")
            continue
        seen.add(pid)
        if not p.get("barcode"):
            p["barcode"] = f"6151100{idx + 1:06d}"
            actions_taken.append(f"Assigned synthetic EAN barcode to {pid}.")
        if p.get("retail_price") is None:
            p["retail_price"] = round(float(p["unit_cost"]) * 1.25, 2)
            actions_taken.append(f"Filled missing retail_price for {pid} (+25% markup).")
        if p.get("annual_holding_cost") is None:
            p["annual_holding_cost"] = round(float(p["holding_cost_per_period"]) * (365.0 / period_days), 2)
        p["annual_demand"] = round(float(p.get("avg_daily_demand", 0.0)) * 365.0, 1)
        if p.get("current_inventory") is None:
            p["current_inventory"] = int(p.get("initial_inventory", 0))
        dm = ws.setdefault("demand_matrix", {})
        if pid not in dm or len(dm[pid]) != n_periods:
            d_def = max(1, int(round(float(p.get("avg_daily_demand", 0.0)) * period_days)))
            dm[pid] = [d_def] * n_periods
            actions_taken.append(f"Aligned demand_matrix horizon for {pid} to {n_periods} periods.")
        cleaned_products.append(p)

    ws["products"] = cleaned_products
    store.save_workspace(ws)
    store.log_audit(actor=actor["actor"], role=actor["role"], module="data_management", action="clean_dataset", details={"actions": len(actions_taken)})
    return {
        "success": True,
        "endpoint": "/api/data/clean",
        "results": {"actions_taken": actions_taken, "cleaned_products_count": len(cleaned_products), "workspace": ws},
        "warnings": [],
    }


@ext_router.get("/data/versions")
def api_list_dataset_versions(request: Request) -> dict[str, Any]:
    store = _store(request)
    return {
        "success": True,
        "endpoint": "/api/data/versions",
        "results": {
            "versions": store.list_dataset_versions(),
            "experiment_snapshots": store.list_experiment_snapshots(limit=25),
        },
        "warnings": [],
    }


@ext_router.post("/data/versions")
def api_create_dataset_version(request: Request, payload: DatasetVersionPayload) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    store = _store(request)
    ver = store.save_dataset_version(label=payload.label, seed=payload.seed, notes=payload.notes)
    store.log_audit(actor=actor["actor"], role=actor["role"], module="data_management", action="save_dataset_version", details={"version_id": ver["version_id"]})
    return {"success": True, "endpoint": "/api/data/versions", "results": {"version": ver, "versions": store.list_dataset_versions()}, "warnings": []}


@ext_router.post("/data/versions/{version_id}/restore")
def api_restore_dataset_version(request: Request, version_id: str) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    store = _store(request)
    try:
        ws = store.restore_dataset_version(version_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="data_management", action="restore_dataset_version", details={"version_id": version_id})
    return {"success": True, "endpoint": f"/api/data/versions/{version_id}/restore", "results": {"workspace": ws}, "warnings": []}


@ext_router.get("/data/snapshots/{run_id}")
def api_get_experiment_snapshot(request: Request, run_id: str) -> dict[str, Any]:
    store = _store(request)
    rec = store.get_run(run_id=run_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Experiment run '{run_id}' not found.")
    return {
        "success": True,
        "endpoint": f"/api/data/snapshots/{run_id}",
        "results": {
            "run_id": rec["run_id"],
            "run_type": rec["run_type"],
            "created_at": rec["created_at"],
            "experiment_snapshot": rec["data"].get("experiment_snapshot", {}),
        },
        "warnings": [],
    }


@ext_router.post("/data/generate-synthetic")
def api_generate_synthetic_dataset(request: Request, payload: SyntheticDatasetGenRequest) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    store = _store(request)
    base_ws = store.get_workspace()
    rng = np.random.default_rng(int(payload.seed))
    period_days = float(base_ws.get("period_days", 7.0))
    n_p = int(payload.num_periods)

    new_dm: dict[str, list[int]] = {}
    new_products = []
    for p in base_ws["products"]:
        p_copy = dict(p)
        d_day = max(1.0, round(float(p["avg_daily_demand"]) * payload.demand_scale, 2))
        d_std = max(0.5, round(float(p["daily_demand_std"]) * payload.demand_scale, 2))
        p_copy["avg_daily_demand"] = d_day
        p_copy["daily_demand_std"] = d_std
        p_copy["annual_demand"] = round(d_day * 365.0, 1)
        mu_p = d_day * period_days
        sd_p = d_std * np.sqrt(period_days)
        draws = [max(1, int(round(float(x)))) for x in rng.normal(mu_p, sd_p, size=n_p)]
        new_dm[p_copy["product_id"]] = draws
        new_products.append(p_copy)

    new_ws = {
        **base_ws,
        "products": new_products,
        "periods": list(range(1, n_p + 1)),
        "budgets": [float(payload.budget_per_period_ngn)] * n_p,
        "storage_capacities": [float(base_ws["storage_capacities"][0] if base_ws.get("storage_capacities") else 1.2)] * n_p,
        "demand_matrix": new_dm,
        "seed": int(payload.seed),
    }

    if payload.apply_to_workspace:
        store.save_dataset_version(label=f"Auto-Backup before Seed {payload.seed}", seed=int(base_ws.get("seed", 42)), notes="Automatic version snapshot before synthetic regeneration.")
        store.save_workspace(new_ws)
    store.log_audit(actor=actor["actor"], role=actor["role"], module="data_management", action="generate_synthetic", details=payload.model_dump())
    return {
        "success": True,
        "endpoint": "/api/data/generate-synthetic",
        "results": {"seed": payload.seed, "applied": payload.apply_to_workspace, "workspace": new_ws},
        "warnings": [],
        "mathematical_explanation": f"Generated reproducible synthetic dataset with PCG64 seed={payload.seed} ({len(new_products)} SKUs × {n_p} periods).",
    }


# ---------------------------------------------------------------------------
# MODULE 19 — REGISTRATION, LOGOUT, PASSWORD RESET, PROFILE & SESSIONS
# ---------------------------------------------------------------------------


@ext_router.post("/auth/register")
def api_register_user(request: Request, payload: RegisterUserPayload) -> dict[str, Any]:
    store = _store(request)
    if store.get_user_by_username(payload.username.strip().lower()) is not None:
        raise HTTPException(status_code=409, detail=f"Username '{payload.username}' already exists.")
    user = store.upsert_user({**payload.model_dump(), "status": "active"})
    store.log_audit(actor=user["username"], role=user["role"], module="security", action="user_registered", details={"email": user["email"]})
    return {"success": True, "endpoint": "/api/auth/register", "results": {"user": user}, "warnings": []}


@ext_router.post("/auth/logout")
def api_logout(request: Request) -> dict[str, Any]:
    auth = request.headers.get("Authorization", "")
    revoked = False
    actor_name = "guest"
    role_name = "viewer"
    if auth.startswith("Bearer "):
        tok = auth[7:].strip()
        sess = getattr(request.app.state, "sessions", {}).pop(tok, None)
        if sess:
            revoked = True
            actor_name = sess.get("username", "user")
            role_name = sess.get("role", "viewer")
    _store(request).log_audit(actor=actor_name, role=role_name, module="security", action="logout", details={"session_revoked": revoked})
    return {"success": True, "endpoint": "/api/auth/logout", "results": {"logged_out": True, "session_revoked": revoked}, "warnings": []}


@ext_router.post("/auth/reset-password")
def api_reset_password(request: Request, payload: PasswordResetPayload) -> dict[str, Any]:
    actor = resolve_actor(request)
    store = _store(request)
    target = store.get_user_by_username(payload.username.strip().lower())
    if not target:
        raise HTTPException(status_code=404, detail=f"User '{payload.username}' not found.")
    is_privileged = actor["role"] in {"admin", "business_owner"}
    if not is_privileged:
        if not payload.current_password or not verify_password(payload.current_password, target["password_hash"]):
            store.log_audit(actor=actor["actor"], role=actor["role"], module="security", action="password_reset_failed", status="error", details={"target": payload.username})
            raise HTTPException(status_code=403, detail="Current password verification failed.")
    store.update_user_password(payload.username, payload.new_password)
    store.log_audit(actor=actor["actor"], role=actor["role"], module="security", action="password_reset", details={"target": payload.username})
    return {"success": True, "endpoint": "/api/auth/reset-password", "results": {"username": payload.username, "password_updated": True}, "warnings": []}


@ext_router.put("/auth/profile")
def api_update_profile(request: Request, payload: ProfileUpdatePayload) -> dict[str, Any]:
    actor = resolve_actor(request)
    store = _store(request)
    try:
        updated = store.update_user_profile(payload.username, payload.full_name, payload.email)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.log_audit(actor=actor["actor"], role=actor["role"], module="security", action="profile_updated", details={"username": payload.username})
    return {"success": True, "endpoint": "/api/auth/profile", "results": {"user": updated}, "warnings": []}


@ext_router.get("/auth/sessions")
def api_list_sessions(request: Request) -> dict[str, Any]:
    sessions = getattr(request.app.state, "sessions", {})
    out = [
        {"token_prefix": tok[:10], "username": meta["username"], "role": meta["role"]}
        for tok, meta in sessions.items()
    ]
    return {"success": True, "endpoint": "/api/auth/sessions", "results": {"active_sessions": out, "count": len(out)}, "warnings": []}


@ext_router.delete("/auth/sessions/{token_prefix}")
def api_revoke_session(request: Request, token_prefix: str) -> dict[str, Any]:
    actor = require_permission(request, "manage_users")
    sessions = getattr(request.app.state, "sessions", {})
    to_remove = [t for t in sessions if t.startswith(token_prefix)]
    for t in to_remove:
        sessions.pop(t, None)
    _store(request).log_audit(actor=actor["actor"], role=actor["role"], module="security", action="revoke_session", details={"revoked_count": len(to_remove)})
    return {"success": True, "endpoint": f"/api/auth/sessions/{token_prefix}", "results": {"revoked": len(to_remove)}, "warnings": []}
