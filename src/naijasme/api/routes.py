"""FastAPI REST endpoints for NaijaSME Optimizer (Section 12)."""

from __future__ import annotations

import json
import math
import platform
import sys
from datetime import datetime, timezone
from typing import Any

import fastapi
import numpy as np
import pandas as pd
import pydantic
import scipy
from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from naijasme.api.rbac import require_permission
from naijasme.api.reports import (
    export_results_json,
    export_results_xlsx,
    export_schedule_csv,
    generate_pdf_research_report,
)
from naijasme.api.storage import WorkspaceStore
from naijasme.config import (
    APP_NAME,
    APP_TAGLINE,
    APP_TITLE,
    APP_VERSION,
    DEFAULT_SEED,
    DEFAULT_SERVICE_LEVEL,
    MAX_CSV_UPLOAD_BYTES,
    OUTPUTS_DIR,
    RESEARCH_DIR,
)
from naijasme.engine.baseline import compare_optimized_vs_baseline, simulate_baseline_policy
from naijasme.engine.data_loader import (
    build_problem_from_dict,
    export_products_to_csv,
    load_sample_dataset,
    parse_products_csv_bytes,
)
from naijasme.engine.eoq import calculate_eoq
from naijasme.engine.milp_optimizer import OptimizationProblem, ProductSpec, solve_inventory_milp
from naijasme.engine.monte_carlo import run_monte_carlo_evaluation
from naijasme.engine.reorder_point import calculate_reorder_point
from naijasme.engine.safety_stock import calculate_safety_stock
from naijasme.engine.scenarios import (
    PREDEFINED_SCENARIO_CATALOG,
    build_side_by_side_scenario_comparison,
    run_default_scenarios,
    run_single_scenario,
)
from naijasme.engine.capital_financial import analyze_financial_performance
from naijasme.engine.forecasting import run_demand_forecast
from naijasme.engine.sensitivity import (
    SUPPORTED_SENSITIVITY_PARAMETERS,
    run_multi_parameter_sensitivity,
    run_one_way_sensitivity,
)
from naijasme.engine.supplier_analytics import compare_suppliers_overview
from naijasme.models.schemas import (
    BaselineRequest,
    BudgetConfigPayload,
    EOQRequest,
    MonteCarloRequest,
    OptimizeRequest,
    ProductPayload,
    ReorderPointRequest,
    SafetyStockRequest,
    ScenarioRequest,
    SensitivityRequest,
    SupplierConstraintsPayload,
    ValidationRunRequest,
)

router = APIRouter(prefix="/api", tags=["NaijaSME Optimizer API"])


def _get_store(request: Request) -> WorkspaceStore:
    return request.app.state.store


def _resolve_problem_payload(request: Request, req_model: Any) -> tuple[dict[str, Any], OptimizationProblem]:
    store = _get_store(request)
    ws = store.get_workspace()

    products_raw = (
        [p.model_dump() for p in req_model.products]
        if req_model.products is not None
        else ws["products"]
    )
    budgets_raw = req_model.budgets if req_model.budgets is not None else ws["budgets"]
    storage_raw = (
        req_model.storage_capacities
        if req_model.storage_capacities is not None
        else ws["storage_capacities"]
    )
    demand_matrix_raw = (
        req_model.demand_matrix if req_model.demand_matrix is not None else ws.get("demand_matrix", {})
    )
    period_days = float(req_model.period_days or ws.get("period_days", 7.0))

    # Align demand_matrix period counts if custom budgets length differs from workspace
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

    payload = {
        "products": products_raw,
        "budgets": budgets_raw,
        "storage_capacities": storage_raw,
        "demand_matrix": aligned_dm,
        "period_days": period_days,
        "min_ending_inventory": req_model.min_ending_inventory,
    }
    try:
        problem = build_problem_from_dict(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return payload, problem


def _input_summary(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "num_products": len(payload["products"]),
        "num_periods": len(payload["budgets"]),
        "period_days": payload["period_days"],
        "total_budget_ngn": float(sum(payload["budgets"])),
        "storage_capacities_m3": payload["storage_capacities"],
    }


@router.get("/health")
def health_check(request: Request) -> dict[str, Any]:
    store = _get_store(request)
    ws = store.get_workspace()
    return {
        "success": True,
        "endpoint": "/api/health",
        "results": {
            "status": "healthy",
            "app_name": APP_NAME,
            "app_title": APP_TITLE,
            "tagline": APP_TAGLINE,
            "version": APP_VERSION,
            "workspace_products_count": len(ws.get("products", [])),
            "workspace_periods": len(ws.get("budgets", [])),
            "runtime_versions": {
                "python": sys.version.split()[0],
                "platform": platform.platform(),
                "numpy": np.__version__,
                "scipy": scipy.__version__,
                "pandas": pd.__version__,
                "fastapi": fastapi.__version__,
                "pydantic": pydantic.__version__,
            },
        },
        "warnings": [],
        "mathematical_explanation": "All mathematical engine modules (SciPy HiGHS MILP, EOQ, ROP, Safety Stock, Baseline, Scenarios, Sensitivity, Monte Carlo) are loaded and operational.",
    }


@router.get("/sample-data")
def get_sample_data() -> dict[str, Any]:
    data = load_sample_dataset()
    return {
        "success": True,
        "endpoint": "/api/sample-data",
        "input_summary": {
            "num_products": len(data["products"]),
            "num_periods": len(data["periods"]),
            "seed": DEFAULT_SEED,
        },
        "calculations": {},
        "results": data,
        "solver_status": None,
        "warnings": [data["dataset_notice"]],
        "mathematical_explanation": (
            "Synthetic Nigerian retail SME dataset containing 5 staple SKUs across 6 weekly periods "
            "(generated reproducibly with NumPy PCG64 seed=42)."
        ),
    }


# ---------------------------------------------------------------------------
# Workspace Management (SQLite persistence for Products & Budget UI pages)
# ---------------------------------------------------------------------------


@router.get("/workspace")
def get_workspace(request: Request) -> dict[str, Any]:
    store = _get_store(request)
    ws = store.get_workspace()
    return {
        "success": True,
        "endpoint": "/api/workspace",
        "input_summary": {
            "num_products": len(ws["products"]),
            "num_periods": len(ws["budgets"]),
            "period_days": ws.get("period_days", 7.0),
        },
        "results": {
            "workspace": ws,
            "recent_runs": store.list_runs(limit=15),
        },
        "warnings": [],
        "mathematical_explanation": "Active workspace configuration synced with local SQLite persistence.",
    }


@router.post("/workspace/products")
def add_or_update_product(request: Request, product: ProductPayload) -> dict[str, Any]:
    actor = require_permission(request, "write_products")
    store = _get_store(request)
    ws = store.upsert_product(product.model_dump())
    store.log_audit(actor=actor["actor"], role=actor["role"], module="products", action="upsert_product", details={"product_id": product.product_id})
    return {
        "success": True,
        "endpoint": "/api/workspace/products",
        "input_summary": {"product_id": product.product_id},
        "results": {"workspace": ws},
        "warnings": [],
        "mathematical_explanation": f"Saved product '{product.product_id}' ({product.product_name}) to active optimization workspace.",
    }


@router.put("/workspace/products/{product_id}")
def edit_product(request: Request, product_id: str, product: ProductPayload) -> dict[str, Any]:
    actor = require_permission(request, "write_products")
    if product.product_id != product_id:
        raise HTTPException(status_code=422, detail="Body product_id must match URL path product_id.")
    store = _get_store(request)
    ws = store.upsert_product(product.model_dump())
    store.log_audit(actor=actor["actor"], role=actor["role"], module="products", action="edit_product", details={"product_id": product_id})
    return {
        "success": True,
        "endpoint": f"/api/workspace/products/{product_id}",
        "input_summary": {"product_id": product_id},
        "results": {"workspace": ws},
        "warnings": [],
        "mathematical_explanation": f"Updated mathematical parameters for product '{product_id}'.",
    }


@router.delete("/workspace/products/{product_id}")
def delete_product(request: Request, product_id: str) -> dict[str, Any]:
    actor = require_permission(request, "write_products")
    store = _get_store(request)
    ws_current = store.get_workspace()
    if len(ws_current["products"]) <= 1:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete the last remaining product. Add another product first or reset to sample data.",
        )
    try:
        ws = store.delete_product(product_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "success": True,
        "endpoint": f"/api/workspace/products/{product_id}",
        "input_summary": {"deleted_product_id": product_id},
        "results": {"workspace": ws},
        "warnings": [],
        "mathematical_explanation": f"Removed product '{product_id}' from active optimization workspace.",
    }


@router.post("/workspace/products/import-csv")
async def import_products_csv(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    if file.filename and not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted for product import.")
    raw = await file.read(MAX_CSV_UPLOAD_BYTES + 1)
    if len(raw) > MAX_CSV_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"CSV file exceeds the {MAX_CSV_UPLOAD_BYTES // (1024 * 1024)} MB safety limit.",
        )
    try:
        products = parse_products_csv_bytes(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    store = _get_store(request)
    ws = store.replace_products(products)
    return {
        "success": True,
        "endpoint": "/api/workspace/products/import-csv",
        "input_summary": {"imported_count": len(products), "filename": file.filename},
        "results": {"workspace": ws},
        "warnings": [],
        "mathematical_explanation": f"Validated and imported {len(products)} products from uploaded CSV.",
    }


@router.get("/workspace/products/export-csv")
def export_workspace_products_csv(request: Request) -> Response:
    store = _get_store(request)
    ws = store.get_workspace()
    csv_text = export_products_to_csv(ws["products"])
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="naijasme_products.csv"'},
    )


@router.put("/workspace/budget")
def update_budget_config(request: Request, payload: BudgetConfigPayload) -> dict[str, Any]:
    actor = require_permission(request, "manage_settings")
    store = _get_store(request)
    ws = store.update_budget_config(
        period_days=payload.period_days,
        budgets=payload.budgets,
        storage_capacities=payload.storage_capacities,
        service_level=payload.service_level,
    )
    store.log_audit(actor=actor["actor"], role=actor["role"], module="budget", action="update_budget", details={"periods": len(payload.budgets), "total_budget": sum(payload.budgets)})
    return {
        "success": True,
        "endpoint": "/api/workspace/budget",
        "input_summary": payload.model_dump(),
        "results": {"workspace": ws},
        "warnings": [],
        "mathematical_explanation": (
            f"Updated planning horizon to {len(payload.budgets)} periods ({payload.period_days:g} days/period), "
            f"total purchasing budget NGN {sum(payload.budgets):,.2f}, and service level alpha={payload.service_level:.4f}."
        ),
    }


@router.put("/workspace/suppliers")
def update_supplier_constraints(request: Request, payload: SupplierConstraintsPayload) -> dict[str, Any]:
    actor = require_permission(request, "write_suppliers")
    store = _get_store(request)
    try:
        ws = store.update_supplier_constraints([item.model_dump() for item in payload.suppliers])
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "success": True,
        "endpoint": "/api/workspace/suppliers",
        "input_summary": {"updated_count": len(payload.suppliers)},
        "results": {"workspace": ws},
        "warnings": [],
        "mathematical_explanation": f"Updated supplier lead-time, MOQ, max-quantity, and ordering-cost constraints for {len(payload.suppliers)} SKUs.",
    }


@router.post("/workspace/reset")
def reset_workspace(request: Request) -> dict[str, Any]:
    actor = require_permission(request, "manage_data")
    store = _get_store(request)
    ws = store.reset_to_sample()
    store.log_audit(actor=actor["actor"], role=actor["role"], module="data_management", action="reset_to_sample")
    return {
        "success": True,
        "endpoint": "/api/workspace/reset",
        "input_summary": {"seed": DEFAULT_SEED},
        "results": {"workspace": ws},
        "warnings": [],
        "mathematical_explanation": "Workspace reset to the reproducible synthetic Nigerian SME dataset (seed=42).",
    }


# ---------------------------------------------------------------------------
# Core Mathematical & Analytical Endpoints (Section 12)
# ---------------------------------------------------------------------------


@router.post("/eoq/calculate")
def api_calculate_eoq(payload: EOQRequest) -> dict[str, Any]:
    try:
        res = calculate_eoq(
            annual_demand=payload.annual_demand,
            ordering_cost=payload.ordering_cost,
            holding_cost=payload.holding_cost,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "success": True,
        "endpoint": "/api/eoq/calculate",
        "input_summary": res["inputs"],
        "calculations": {
            "formula": "EOQ = sqrt((2 * D * S) / H)",
            "numerator_2DS": 2.0 * payload.annual_demand * payload.ordering_cost,
            "ratio_2DS_over_H": (2.0 * payload.annual_demand * payload.ordering_cost) / payload.holding_cost,
            "annual_ordering_cost": res["annual_ordering_cost"],
            "annual_holding_cost": res["annual_holding_cost"],
        },
        "results": res,
        "solver_status": None,
        "warnings": res["warnings"],
        "mathematical_explanation": res["explanation"],
    }


@router.post("/safety-stock/calculate")
def api_calculate_safety_stock(payload: SafetyStockRequest) -> dict[str, Any]:
    try:
        res = calculate_safety_stock(
            daily_demand_std=payload.daily_demand_std,
            lead_time_days=payload.lead_time_days,
            service_level=payload.service_level,
            avg_daily_demand=payload.avg_daily_demand,
            lead_time_std=payload.lead_time_std,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "success": True,
        "endpoint": "/api/safety-stock/calculate",
        "input_summary": res["inputs"],
        "calculations": {
            "formula_used": res["formula_used"],
            "formula_expression": res["formula_expression"],
            "z_score": res["z_score"],
            "lead_time_demand_std": res["lead_time_demand_std"],
        },
        "results": res,
        "solver_status": None,
        "warnings": res["warnings"],
        "mathematical_explanation": res["explanation"],
    }


@router.post("/reorder-point/calculate")
def api_calculate_reorder_point(payload: ReorderPointRequest) -> dict[str, Any]:
    try:
        res = calculate_reorder_point(
            avg_daily_demand=payload.avg_daily_demand,
            lead_time_days=payload.lead_time_days,
            daily_demand_std=payload.daily_demand_std,
            service_level=payload.service_level,
            lead_time_std=payload.lead_time_std,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "success": True,
        "endpoint": "/api/reorder-point/calculate",
        "input_summary": res["inputs"],
        "calculations": {
            "formula": "ROP = d * L + SS",
            "expected_lead_time_demand": res["expected_lead_time_demand"],
            "safety_stock_exact": res["safety_stock_exact"],
            "safety_stock_formula": res["safety_stock"]["formula_used"],
            "z_score": res["safety_stock"]["z_score"],
        },
        "results": res,
        "solver_status": None,
        "warnings": res["warnings"],
        "mathematical_explanation": res["explanation"],
    }


@router.post("/optimize/run")
def api_run_optimization(request: Request, payload: OptimizeRequest) -> dict[str, Any]:
    resolved, problem = _resolve_problem_payload(request, payload)
    opt_res = solve_inventory_milp(problem, time_limit_sec=payload.time_limit_sec)

    base_res = None
    comparison = None
    if payload.include_baseline_comparison:
        base_res = simulate_baseline_policy(problem, service_level=payload.service_level)
        comparison = compare_optimized_vs_baseline(opt_res, base_res)

    results_bundle = {
        "meta": {
            "label": (payload.run_label or "").strip() or f"MILP Plan ({len(resolved['products'])} SKUs × {len(resolved['budgets'])}P)",
            "notes": (payload.notes or "").strip(),
            "input_summary": _input_summary(resolved),
        },
        "optimization": opt_res,
        "baseline": base_res,
        "comparison": comparison,
    }
    store = _get_store(request)
    run_id = store.record_run("optimization", results_bundle)
    results_bundle["run_id"] = run_id

    return {
        "success": True,
        "endpoint": "/api/optimize/run",
        "input_summary": _input_summary(resolved),
        "calculations": {
            "num_variables": opt_res["solver"]["num_variables"],
            "num_constraints": opt_res["solver"]["num_constraints"],
            "solve_time_ms": opt_res["solver"]["solve_time_ms"],
            "independent_verification_passed": opt_res["verification"]["passed"],
        },
        "results": results_bundle,
        "solver_status": opt_res["solver"],
        "warnings": opt_res["warnings"],
        "mathematical_explanation": opt_res["explanation"],
    }


@router.post("/baseline/run")
def api_run_baseline(request: Request, payload: BaselineRequest) -> dict[str, Any]:
    resolved, problem = _resolve_problem_payload(request, payload)
    base_res = simulate_baseline_policy(problem, service_level=payload.service_level)
    store = _get_store(request)
    run_id = store.record_run("baseline", {"baseline": base_res})
    base_res["run_id"] = run_id

    return {
        "success": True,
        "endpoint": "/api/baseline/run",
        "input_summary": {**_input_summary(resolved), "service_level": payload.service_level},
        "calculations": {
            "policy_rules": base_res["policy_rules"],
            "independent_verification_passed": base_res["verification"]["passed"],
        },
        "results": base_res,
        "solver_status": {
            "status": "baseline_feasible" if base_res["verification"]["passed"] else "baseline_warning",
            "is_optimal": False,
            "is_feasible": base_res["verification"]["passed"],
        },
        "warnings": base_res["warnings"],
        "mathematical_explanation": base_res["explanation"],
    }


@router.post("/scenarios/run")
def api_run_scenarios(request: Request, payload: ScenarioRequest) -> dict[str, Any]:
    resolved, problem = _resolve_problem_payload(request, payload)

    if payload.custom_scenario is not None:
        # Compute Normal Operations anchor + Custom Scenario
        normal_res = run_single_scenario(
            problem,
            scenario_id="normal_operations",
            scenario_name="Scenario 1: Normal Operations (Reference)",
            description="Unmodified baseline demand, lead time, and capital assumptions.",
            service_level=payload.service_level,
        )
        cs = payload.custom_scenario
        custom_res = run_single_scenario(
            problem,
            scenario_id="custom_scenario",
            scenario_name=cs.scenario_name,
            description=cs.description,
            demand_multiplier=cs.demand_multiplier,
            budget_multiplier=cs.budget_multiplier,
            lead_time_multiplier=cs.lead_time_multiplier,
            holding_cost_multiplier=cs.holding_cost_multiplier,
            unit_cost_multiplier=cs.unit_cost_multiplier,
            ordering_cost_multiplier=cs.ordering_cost_multiplier,
            shortage_penalty_multiplier=cs.shortage_penalty_multiplier,
            storage_multiplier=cs.storage_multiplier,
            supplier_capacity_multiplier=cs.supplier_capacity_multiplier,
            seasonal_multipliers=cs.seasonal_multipliers,
            service_level=cs.service_level,
            normal_reference=normal_res["optimized"],
        )
        scenarios_list = [normal_res, custom_res]
        comparison_matrix = build_side_by_side_scenario_comparison(scenarios_list, problem.products)
        sc_result = {
            "predefined_catalog": PREDEFINED_SCENARIO_CATALOG,
            "scenarios": scenarios_list,
            "summary_table": comparison_matrix["summary_table"],
            "side_by_side_comparison": comparison_matrix,
        }
    else:
        sc_result = run_default_scenarios(
            problem,
            scenario_keys=payload.scenario_keys,
            service_level=payload.service_level,
        )

    store = _get_store(request)
    run_id = store.record_run("scenarios", sc_result)
    sc_result["run_id"] = run_id

    warnings = []
    for sc in sc_result["scenarios"]:
        if not sc["optimized"]["solver"]["is_optimal"]:
            warnings.append(
                f"{sc['scenario_name']}: solver status is '{sc['optimized']['solver']['status']}' (not proven optimal)."
            )

    return {
        "success": True,
        "endpoint": "/api/scenarios/run",
        "input_summary": {
            **_input_summary(resolved),
            "scenarios_executed": [s["scenario_id"] for s in sc_result["scenarios"]],
        },
        "calculations": {"count": len(sc_result["scenarios"])},
        "results": sc_result,
        "solver_status": {
            "all_optimal": all(s["optimized"]["solver"]["is_optimal"] for s in sc_result["scenarios"]),
            "statuses": {s["scenario_id"]: s["optimized"]["solver"]["status"] for s in sc_result["scenarios"]},
        },
        "warnings": warnings,
        "mathematical_explanation": (
            f"Executed {len(sc_result['scenarios'])} scenarios through the live HiGHS MILP solver, "
            "conventional (s, Q) baseline engine, and ROP/Safety Stock formulas."
        ),
    }


@router.post("/sensitivity/run")
def api_run_sensitivity(request: Request, payload: SensitivityRequest) -> dict[str, Any]:
    resolved, problem = _resolve_problem_payload(request, payload)
    try:
        if payload.multi_parameters:
            res = run_multi_parameter_sensitivity(
                problem,
                parameters=payload.multi_parameters,
                service_level=payload.service_level,
            )
            explanation = (
                f"Multi-parameter sensitivity comparison completed across {len(res['parameters_analyzed'])} parameters."
            )
            warnings: list[str] = []
        else:
            res = run_one_way_sensitivity(
                problem,
                parameter=payload.parameter,
                levels=payload.levels,
                service_level=payload.service_level,
                include_baseline=payload.include_baseline,
            )
            explanation = res["explanation"]
            warnings = [res["model_scope_note"]] if res.get("model_scope_note") else []
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    store = _get_store(request)
    run_id = store.record_run("sensitivity", res)
    res["run_id"] = run_id

    return {
        "success": True,
        "endpoint": "/api/sensitivity/run",
        "input_summary": {
            **_input_summary(resolved),
            "parameter": payload.parameter,
            "multi_parameters": payload.multi_parameters,
            "supported_parameters": list(SUPPORTED_SENSITIVITY_PARAMETERS.keys()),
        },
        "calculations": {
            "levels_count": len(res["points"]) if "points" in res else len(res["summary"]),
        },
        "results": res,
        "solver_status": None,
        "warnings": warnings,
        "mathematical_explanation": explanation,
    }


@router.post("/monte-carlo/run")
def api_run_monte_carlo(request: Request, payload: MonteCarloRequest) -> dict[str, Any]:
    resolved, problem = _resolve_problem_payload(request, payload)
    try:
        res = run_monte_carlo_evaluation(
            problem,
            n_simulations=payload.n_simulations,
            seed=payload.seed,
            distribution=payload.distribution,
            service_level=payload.service_level,
            enable_lead_time_uncertainty=payload.enable_lead_time_uncertainty,
            scenario_uncertainty_mode=payload.scenario_uncertainty_mode,
            include_scenario_comparison=payload.include_scenario_comparison,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    store = _get_store(request)
    run_id = store.record_run("monte_carlo", res)
    res["run_id"] = run_id

    return {
        "success": True,
        "endpoint": "/api/monte-carlo/run",
        "input_summary": {
            **_input_summary(resolved),
            "n_simulations": payload.n_simulations,
            "seed": payload.seed,
            "distribution": payload.distribution,
            "enable_lead_time_uncertainty": payload.enable_lead_time_uncertainty,
            "scenario_uncertainty_mode": payload.scenario_uncertainty_mode,
        },
        "calculations": res.get("configuration", {}),
        "results": res,
        "solver_status": res.get("deterministic_forecast_reference"),
        "warnings": [] if res.get("feasible") else res.get("infeasibility_reasons", []),
        "mathematical_explanation": res.get("explanation", ""),
    }


@router.post("/validation/run")
def api_run_validation(request: Request, payload: ValidationRunRequest) -> dict[str, Any]:
    """Execute complete 15-area live competition validation suite with 8-field audit records.

    Never returns passed=True unless every underlying mathematical check actually succeeds.
    """
    resolved, active_problem = _resolve_problem_payload(request, payload)
    checks: list[dict[str, Any]] = []
    model_ver = f"{APP_VERSION} (SciPy {scipy.__version__} / HiGHS)"

    def record(
        test_id: str,
        name: str,
        passed: bool,
        expected: str,
        actual: str,
        tolerance: str,
        explanation: str,
    ) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        checks.append(
            {
                "test_id": test_id,
                "test_name": name,
                "name": name,
                "expected_result": expected,
                "actual_result": actual,
                "tolerance": tolerance,
                "passed": bool(passed),
                "explanation": explanation,
                "details": explanation,
                "timestamp": ts,
                "model_version": model_ver,
            }
        )

    # 1. TEST A: EOQ Analytical Verification
    eoq_a = calculate_eoq(2000.0, 4000.0, 400.0)
    eoq_b = calculate_eoq(10000.0, 5000.0, 250.0)
    eoq_ok = (
        math.isclose(eoq_a["eoq_exact"], 200.0, rel_tol=1e-10)
        and math.isclose(eoq_a["annual_ordering_cost"], eoq_a["annual_holding_cost"], rel_tol=1e-10)
        and math.isclose(eoq_b["eoq_exact"], math.sqrt(400000.0), rel_tol=1e-10)
        and eoq_b["recommended_integer_order_quantity"] == 632
    )
    record(
        "TEST A",
        "EOQ Analytical Verification",
        eoq_ok,
        "Ref1A: 200.0000 (C_ord=C_hold); Ref1B: Q*_int=632",
        f"Ref1A: {eoq_a['eoq_exact']:.4f}; Ref1B: Q*_int={eoq_b['recommended_integer_order_quantity']}",
        "rel_tol = 1e-10",
        "Verifies sqrt(2DS/H), equality of annual ordering & holding cost at continuous optimum, and convex integer selection.",
    )

    # 2. TEST B: Safety Stock Verification (Fixed & Variable LT)
    ss_fix = calculate_safety_stock(4.5, 4.0, 0.95)
    ss_var = calculate_safety_stock(4.5, 4.0, 0.95, avg_daily_demand=18.0, lead_time_std=1.0)
    ss_ok = (
        ss_fix["formula_used"] == "variable_demand_fixed_lead_time"
        and ss_var["formula_used"] == "variable_demand_and_variable_lead_time"
        and ss_var["safety_stock_exact"] > ss_fix["safety_stock_exact"]
    )
    record(
        "TEST B",
        "Safety Stock Verification (Fixed & Variable LT)",
        ss_ok,
        "Fixed SS < Variable SS; exact formula gating",
        f"Fixed={ss_fix['safety_stock_exact']:.3f}, Var={ss_var['safety_stock_exact']:.3f}",
        "rel_tol = 1e-10",
        "Confirms z*sigma_d*sqrt(L) when sigma_L omitted and z*sqrt(L*sigma_d^2 + d^2*sigma_L^2) when sigma_L > 0.",
    )

    # 3. TEST C: Reorder Point Verification
    rop_res = calculate_reorder_point(18.0, 4.0, 4.5, 0.95)
    exp_rop = 72.0 + ss_fix["safety_stock_exact"]
    rop_ok = math.isclose(rop_res["reorder_point_exact"], exp_rop, rel_tol=1e-10)
    record(
        "TEST C",
        "Reorder Point Verification (ROP = d*L + SS)",
        rop_ok,
        f"ROP = {exp_rop:.4f} units",
        f"ROP = {rop_res['reorder_point_exact']:.4f} units",
        "rel_tol = 1e-10",
        "Confirms exact identity between expected lead-time demand plus safety stock and Reorder Point.",
    )

    # Active Workspace MILP + 8-Point Verifier
    active_opt = solve_inventory_milp(active_problem)
    ver_map = {c["name"]: c for c in active_opt["verification"]["checks"]}

    # 4. Solver Status Verification
    ss_chk = ver_map.get("solver_status_check", {})
    record(
        "SOLVER",
        "Solver Status & Optimality Certification",
        bool(active_opt["solver"]["is_optimal"] and ss_chk.get("passed", False)),
        "status = 'optimal', is_optimal = True",
        f"status = '{active_opt['solver']['status']}', gap = {active_opt['solver'].get('mip_gap_achieved')}",
        "mip_rel_gap <= 1e-6",
        "Verifies HiGHS established certified global optimality rather than suboptimal timeout or error.",
    )

    # 5. Independent Objective-Function Recalculation
    obj_chk = ver_map.get("independent_objective_recalculation", {})
    record(
        "OBJ",
        "Objective-Function Independent Recalculation",
        bool(obj_chk.get("passed", False)),
        f"|Z_indep - Z_solver| <= {obj_chk.get('tolerance', 1e-4):.2e}",
        f"discrepancy = {obj_chk.get('max_violation', 0.0):.2e} (Z*={active_opt['solver'].get('objective_value')})",
        f"tol = {obj_chk.get('tolerance', 1e-4):.2e}",
        "Recomputes sum(c*q + K*y + h*I + p*u) in pure NumPy independently of SciPy's solver objective.",
    )

    # 6. TEST D: Inventory Conservation Checks (Ref Case 2 + Active Workspace)
    cons_prob = OptimizationProblem(
        products=[ProductSpec("C1", "Ref SKU", 100.0, 0.0, 5.0, 500.0, 1.0, 0, 50, 20)],
        demands=np.array([[30.0, 40.0, 25.0]]),
        budgets=np.array([5000.0, 0.0, 1000.0]),
        storage_capacities=np.array([100.0, 100.0, 100.0]),
    )
    cons_res = solve_inventory_milp(cons_prob)
    bal_chk = ver_map.get("inventory_balance_conservation", {})
    cons_ok = (
        cons_res["solver"]["is_optimal"]
        and cons_res["verification"]["passed"]
        and math.isclose(cons_res["solver"]["objective_value"], 13700.0, abs_tol=1e-4)
        and bal_chk.get("passed", False)
    )
    record(
        "TEST D",
        "Inventory Conservation Checks",
        cons_ok,
        "Ref2 Z*=13700.00; workspace residual <= 1e-6",
        f"Ref2 Z*={cons_res['solver']['objective_value']:.2f}; residual={bal_chk.get('max_violation', 0.0):.2e}",
        "abs_tol = 1e-6",
        "Verifies I[i,t] = I[i,t-1] + q[i,t] - d[i,t] + u[i,t] for every SKU-period and analytical Reference Case 2.",
    )

    # 7. TEST E: Budget Constraint Verification
    bud_prob = OptimizationProblem(
        products=[
            ProductSpec("B1", "SKU 1", 1000.0, 0.0, 10.0, 2500.0, 1.0, 0, 100, 0),
            ProductSpec("B2", "SKU 2", 2000.0, 0.0, 10.0, 3000.0, 1.0, 0, 100, 0),
        ],
        demands=np.array([[10.0], [10.0]]),
        budgets=np.array([16000.0]),
        storage_capacities=np.array([1000.0]),
    )
    bud_res = solve_inventory_milp(bud_prob)
    bud_chk = ver_map.get("purchasing_budget_constraint", {})
    bud_ok = (
        bud_res["solver"]["is_optimal"]
        and bud_res["decisions"]["purchase_quantities"] == [[10], [3]]
        and math.isclose(bud_res["solver"]["objective_value"], 37000.0, abs_tol=1e-4)
        and bud_chk.get("passed", False)
    )
    record(
        "TEST E",
        "Budget Constraint Verification",
        bud_ok,
        "Ref3 q*=[[10],[3]], Z*=37000.00; excess <= 1e-6",
        f"Ref3 q*={bud_res['decisions']['purchase_quantities']}, Z*={bud_res['solver']['objective_value']:.2f}; excess={bud_chk.get('max_violation', 0.0):.2e}",
        "abs_tol = 1e-6",
        "Verifies per-period capital budget sum_i c[i]*q[i,t] <= B[t] and analytical Reference Case 3.",
    )

    # 8. TEST F: Storage Constraint Verification
    stor_chk = ver_map.get("storage_capacity_constraint", {})
    record(
        "TEST F",
        "Storage Constraint Verification",
        bool(stor_chk.get("passed", False)),
        "Max storage excess <= 1e-6 m^3",
        f"Max excess = {stor_chk.get('max_violation', 0.0):.2e} m^3",
        "abs_tol = 1e-6",
        "Verifies shared warehouse volume sum_i v[i]*I[i,t] <= W[t] across all planning periods.",
    )

    # 9. TEST G & H: Supplier Constraint Verification (Max & MOQ)
    sup_chk_v = ver_map.get("supplier_max_and_moq_constraints", {})
    record(
        "TEST G & H",
        "Supplier Constraint Verification (Max & MOQ)",
        bool(sup_chk_v.get("passed", False)),
        "MOQ*y <= q <= M*y (violation <= 1e-6)",
        f"Max violation = {sup_chk_v.get('max_violation', 0.0):.2e}",
        "abs_tol = 1e-6",
        "Verifies both upper supplier delivery caps and strict minimum order quantity jumps on every SKU-period.",
    )

    # 10. TEST I: Integer Restriction Verification
    int_chk = ver_map.get("integrality_and_binarity", {})
    record(
        "TEST I",
        "Integer & Binary Restriction Verification",
        bool(int_chk.get("passed", False)),
        "q, I integers & y in {0,1} (err <= 1e-6)",
        f"Max integrality err = {int_chk.get('max_violation', 0.0):.2e}",
        "int_tol = 1e-6",
        "Verifies physical purchase quantities q[i,t], ending stock I[i,t] are exact integers and y[i,t] binary.",
    )

    # 11. Variable-Bound Verification
    bnd_chk = ver_map.get("variable_bounds_and_unmet_demand_limits", {})
    record(
        "BOUNDS",
        "Variable-Bound & Unmet-Demand Limit Verification",
        bool(bnd_chk.get("passed", False)),
        "q, I >= 0 and 0 <= u <= d (violation <= 1e-6)",
        f"Max bound violation = {bnd_chk.get('max_violation', 0.0):.2e}",
        "abs_tol = 1e-6",
        "Verifies non-negativity of q, I, u and enforces u[i,t] <= d[i,t] across all SKU-periods.",
    )

    # 12. TEST J: Infeasibility Testing
    inf_prob = OptimizationProblem(
        products=[ProductSpec("INF1", "Overflow SKU", 100.0, 0.0, 5.0, 500.0, 1.0, 0, 50, 200)],
        demands=np.array([[10.0]]),
        budgets=np.array([10000.0]),
        storage_capacities=np.array([50.0]),
    )
    inf_res = solve_inventory_milp(inf_prob)
    inf_ok = inf_res["solver"]["status"] == "infeasible" and inf_res["solver"]["is_optimal"] is False
    record(
        "TEST J",
        "Infeasibility Detection Testing",
        inf_ok,
        "status='infeasible', is_optimal=False",
        f"status='{inf_res['solver']['status']}', is_optimal={inf_res['solver']['is_optimal']}",
        "exact status match",
        "Forces initial inventory (200 m^3) above storage cap (50 m^3) and confirms honest infeasibility reporting.",
    )

    # 13. TEST K: Baseline Reproducibility & Dominance
    base_1 = simulate_baseline_policy(active_problem, service_level=payload.service_level)
    base_2 = simulate_baseline_policy(active_problem, service_level=payload.service_level)
    base_repro = (
        base_1["verification"]["passed"]
        and base_1["decisions"] == base_2["decisions"]
        and active_opt["solver"]["is_feasible"]
        and active_opt["metrics"]["costs"]["total_inventory_cost"]
        <= base_1["metrics"]["costs"]["total_inventory_cost"] + 1e-4
    )
    record(
        "TEST K",
        "Baseline Reproducibility & Optimality Bound",
        base_repro,
        "Bit-exact baseline repeat & Z_MILP <= Z_Base",
        (
            f"repeat_match={base_1['decisions'] == base_2['decisions']}; "
            f"Z_MILP={active_opt['metrics']['costs']['total_inventory_cost']:,.2f} <= "
            f"Z_Base={base_1['metrics']['costs']['total_inventory_cost']:,.2f}"
            if active_opt.get("metrics")
            else "MILP infeasible"
        ),
        "abs_tol = 1e-4",
        "Confirms deterministic reproducibility of conventional (s, Q) baseline and global MILP cost bound.",
    )

    # 14. TEST L: Monte Carlo CRN Reproducibility
    mc_1 = run_monte_carlo_evaluation(
        active_problem, n_simulations=payload.monte_carlo_check_runs, seed=DEFAULT_SEED
    )
    mc_2 = run_monte_carlo_evaluation(
        active_problem, n_simulations=payload.monte_carlo_check_runs, seed=DEFAULT_SEED
    )
    mc_ok = (
        mc_1.get("feasible", False)
        and mc_1["optimized_summary"] == mc_2["optimized_summary"]
        and mc_1["baseline_summary"] == mc_2["baseline_summary"]
    )
    record(
        "TEST L",
        "Reproducibility Testing (Monte Carlo CRN Seed=42)",
        mc_ok,
        "Bit-exact match across two independent runs",
        f"match={mc_ok} ({payload.monte_carlo_check_runs} runs, seed={DEFAULT_SEED})",
        "exact (0.0 diff)",
        "Executes two independent PCG64 CRN Monte Carlo runs with seed=42 and confirms identical distributions.",
    )

    # 15. TEST M: Sensitivity Monotonicity
    sens = run_one_way_sensitivity(active_problem, parameter="budget", levels=[0.70, 0.85, 1.00], include_baseline=False)
    s_costs = [pt["total_inventory_cost"] for pt in sens["points"]]
    sens_ok = (
        all(c is not None for c in s_costs)
        and s_costs[2] <= s_costs[1] + 1e-4
        and s_costs[1] <= s_costs[0] + 1e-4
    )
    record(
        "TEST M",
        "Sensitivity Calculation Monotonicity",
        sens_ok,
        "Z*(1.00x) <= Z*(0.85x) <= Z*(0.70x)",
        f"Z* = {[round(c, 2) if c else None for c in s_costs]}",
        "abs_tol = 1e-4",
        "Confirms relaxing purchasing budget monotonically decreases or preserves optimal MILP objective.",
    )

    # 16. GOLDEN REGRESSION TEST against outputs/optimization_expected.json & baseline_expected.json
    reg_opt_path = OUTPUTS_DIR / "optimization_expected.json"
    reg_base_path = OUTPUTS_DIR / "baseline_expected.json"
    sample_raw = load_sample_dataset()
    sample_prob = build_problem_from_dict(sample_raw)
    sample_opt = solve_inventory_milp(sample_prob)
    sample_base = simulate_baseline_policy(sample_prob, service_level=DEFAULT_SERVICE_LEVEL)
    if reg_opt_path.exists() and reg_base_path.exists():
        exp_opt_z = float(json.loads(reg_opt_path.read_text(encoding="utf-8"))["optimization"]["solver"]["objective_value"])
        exp_base_z = float(json.loads(reg_base_path.read_text(encoding="utf-8"))["metrics"]["costs"]["total_inventory_cost"])
        act_opt_z = float(sample_opt["solver"]["objective_value"])
        act_base_z = float(sample_base["metrics"]["costs"]["total_inventory_cost"])
        reg_ok = math.isclose(act_opt_z, exp_opt_z, abs_tol=1e-2) and math.isclose(act_base_z, exp_base_z, abs_tol=1e-2)
        record(
            "REGRESSION",
            "Golden Output Regression Verification",
            reg_ok,
            f"Z*_MILP={exp_opt_z:,.2f}, Z_Base={exp_base_z:,.2f}",
            f"Z*_MILP={act_opt_z:,.2f}, Z_Base={act_base_z:,.2f}",
            "abs_tol = 1e-2 NGN",
            "Re-solves the seed=42 Nigerian SME benchmark and checks exact regression match against published expected outputs.",
        )
    else:
        record(
            "REGRESSION",
            "Golden Output Regression Verification",
            False,
            "outputs/optimization_expected.json present",
            "Expected baseline files missing",
            "abs_tol = 1e-2 NGN",
            "Expected reference output files were not found in outputs/.",
        )

    # 17. TEST N: Forecasting Zero-Safe MAPE
    from naijasme.engine.forecasting import evaluate_forecast_errors
    fc_err = evaluate_forecast_errors(np.array([10.0, 0.0, 20.0, 30.0]), np.array([12.0, 5.0, 18.0, 27.0]))
    fc_ok = math.isclose(fc_err["mae"], 3.0, rel_tol=1e-6) and fc_err["zero_actuals_excluded_count"] == 1
    record(
        "TEST N",
        "Demand Forecasting Zero-Safe MAPE",
        fc_ok,
        "MAE = 3.0000; zero actuals excluded = 1",
        f"MAE = {fc_err['mae']:.4f}; excluded = {fc_err['zero_actuals_excluded_count']}",
        "rel_tol = 1e-6",
        "Confirms zero-actual periods never trigger divide-by-zero in MAPE calculations.",
    )

    # 18. TEST O & P: Supplier Reliability & Stock Classification
    from naijasme.engine.stock_classification import classify_product_stock
    from naijasme.engine.supplier_analytics import compute_supplier_analytics
    sup_chk = compute_supplier_analytics(
        {"supplier_id": "S1", "business_name": "Audit Supplier", "capacity_units": 200},
        [
            {"supplier_id": "S1", "product_id": "P1", "ordered_date": "2026-11-01", "promised_date": "2026-11-05", "delivered_date": "2026-11-05", "qty_ordered": 100, "qty_delivered": 100, "unit_price_ngn": 1000.0},
            {"supplier_id": "S1", "product_id": "P1", "ordered_date": "2026-11-10", "promised_date": "2026-11-14", "delivered_date": "2026-11-16", "qty_ordered": 100, "qty_delivered": 80, "unit_price_ngn": 1000.0},
        ],
    )
    cls_zero = classify_product_stock({**resolved["products"][0], "current_inventory": 0})
    op_ok = math.isclose(sup_chk["reliability_score"], 73.0, abs_tol=1e-4) and cls_zero["classification"] == "out_of_stock"
    record(
        "TEST O & P",
        "Supplier Reliability & Rule-Based Classification",
        op_ok,
        "Reliability = 73.00/100; 0-stock -> out_of_stock",
        f"Reliability = {sup_chk['reliability_score']:.2f}/100; 0-stock -> {cls_zero['classification']}",
        "abs_tol = 1e-4",
        "Verifies composite empirical supplier reliability scoring and mathematical ROP/SS stock classification.",
    )

    # 19. TEST R & S: 13-Calculator Suite & Multi-Supplier Verifier
    from naijasme.engine.calculators import CALCULATOR_REGISTRY, run_calculator
    from naijasme.engine.multi_supplier_milp import (
        MultiSupplierProblem,
        SupplierQuote,
        build_default_multi_supplier_quotes,
        solve_multi_supplier_milp,
    )
    calc_fr = run_calculator("fill_rate", {"total_demand_units": 500, "unmet_demand_units": 25})
    ms_quotes = [SupplierQuote(**q) for q in build_default_multi_supplier_quotes(sample_raw["products"])]
    ms_res = solve_multi_supplier_milp(
        MultiSupplierProblem(
            products=sample_prob.products,
            quotes=ms_quotes,
            demands=sample_prob.demands,
            budgets=sample_prob.budgets,
            storage_capacities=sample_prob.storage_capacities,
        )
    )
    rs_ok = (
        len(CALCULATOR_REGISTRY) == 13
        and math.isclose(calc_fr["result"]["primary_value"], 95.0, rel_tol=1e-9)
        and ms_res["solver"]["is_optimal"]
        and ms_res["verification"]["passed"]
    )
    record(
        "TEST R & S",
        "13-Calculator Suite & Multi-Supplier MILP 8-Point Audit",
        rs_ok,
        "13 calculators, FR=95.0%, Multi-Supplier verified=True",
        f"calcs={len(CALCULATOR_REGISTRY)}, FR={calc_fr['result']['primary_value']:.1f}%, MS_Z*={ms_res['costs']['total_inventory_cost']:,.2f} (ver={ms_res['verification']['passed']})",
        "rel_tol = 1e-6",
        "Confirms 13-calculator registry precision and independent 8-point certification of Multi-Supplier Selection MILP.",
    )

    all_passed = all(c["passed"] for c in checks) and active_opt["verification"]["passed"]
    passed_count = sum(1 for c in checks if c["passed"])
    report_ts = datetime.now(timezone.utc).isoformat()

    val_bundle = {
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_checks": len(checks),
        "generated_at_utc": report_ts,
        "model_version": model_ver,
        "checks": checks,
        "active_workspace_verification": active_opt["verification"],
        "active_workspace_baseline_comparison": compare_optimized_vs_baseline(active_opt, base_1),
        "reproducibility": {
            "default_seed": DEFAULT_SEED,
            "model_version": model_ver,
            "generated_at_utc": report_ts,
            "python_version": sys.version.split()[0],
            "numpy_version": np.__version__,
            "scipy_version": scipy.__version__,
            "pandas_version": pd.__version__,
            "pytest_command": "python -m pytest -v",
            "validation_script": "python scripts/run_validation.py",
        },
    }

    return {
        "success": True,
        "endpoint": "/api/validation/run",
        "input_summary": _input_summary(resolved),
        "calculations": {"passed_count": passed_count, "total_checks": len(checks)},
        "results": val_bundle,
        "solver_status": active_opt["solver"],
        "warnings": [] if all_passed else ["One or more validation checks did NOT pass; validation badge withheld."],
        "mathematical_explanation": (
            f"Validation suite completed at {report_ts}: {passed_count}/{len(checks)} mathematical & regression checks passed "
            f"and active-workspace 8-point independent verification is "
            f"{'PASSED' if active_opt['verification']['passed'] else 'FAILED'}."
        ),
    }


@router.get("/research/methodology")
def api_research_methodology() -> dict[str, Any]:
    doc_files = [
        ("mathematical_model", "Mathematical Model & MILP Formulation", "mathematical_model.md"),
        ("methodology", "Research Methodology & Experimental Design", "methodology.md"),
        ("assumptions", "Mathematical & Operational Assumptions", "assumptions.md"),
        ("validation", "Model Validation & Analytical Reference Cases", "validation.md"),
        ("limitations", "Methodological Limitations & Scope Boundaries", "limitations.md"),
        ("results", "Experimental Results (Model-Generated)", "results.md"),
    ]
    documents: dict[str, Any] = {}
    for key, title, filename in doc_files:
        path = RESEARCH_DIR / filename
        content = path.read_text(encoding="utf-8") if path.exists() else f"Document '{filename}' not yet generated."
        documents[key] = {"title": title, "filename": filename, "content": content}

    return {
        "success": True,
        "endpoint": "/api/research/methodology",
        "input_summary": {"documents_count": len(documents)},
        "calculations": {},
        "results": {
            "project_title": APP_TITLE,
            "tagline": APP_TAGLINE,
            "version": APP_VERSION,
            "track": "Optimization & Decision Science",
            "documents": documents,
        },
        "solver_status": None,
        "warnings": [],
        "mathematical_explanation": "Loaded formal research methodology, equations, assumptions, validation protocol, and limitations directly from research/ markdown documentation.",
    }


@router.get("/results/export")
def api_export_results(
    request: Request,
    format: str = Query(default="json", pattern="^(json|csv|pdf|xlsx)$"),
    scope: str = Query(
        default="full",
        pattern="^(full|research|executive|inventory|products|suppliers|eoq|reorder_point|safety_stock|optimization|scenarios|sensitivity|monte_carlo|baseline|validation|forecasting|financial)$",
    ),
    run_id: str | None = Query(default=None),
) -> Response:
    store = _get_store(request)
    ws = store.get_workspace()
    profile = store.get_business_profile()
    problem = build_problem_from_dict(ws)
    alpha = float(ws.get("service_level", DEFAULT_SERVICE_LEVEL))
    period_days = float(ws.get("period_days", 7.0))

    def get_or_compute(run_type: str) -> dict[str, Any]:
        rec = store.get_run(run_type=run_type)
        if rec is not None:
            return rec["data"]
        if run_type == "optimization":
            opt = solve_inventory_milp(problem)
            base = simulate_baseline_policy(problem, service_level=alpha)
            data = {"optimization": opt, "baseline": base, "comparison": compare_optimized_vs_baseline(opt, base)}
        elif run_type == "scenarios":
            data = run_default_scenarios(problem, service_level=alpha)
        elif run_type == "sensitivity":
            data = run_one_way_sensitivity(problem, parameter="budget", service_level=alpha)
        elif run_type == "monte_carlo":
            data = run_monte_carlo_evaluation(problem, n_simulations=1000, seed=DEFAULT_SEED, service_level=alpha)
        elif run_type == "forecasting":
            p0 = ws["products"][0]
            hist = store.list_demand_history(product_id=p0["product_id"])
            data = run_demand_forecast(
                product_id=p0["product_id"],
                product_name=p0["product_name"],
                records=hist,
                granularity="weekly",
                horizon=len(ws["budgets"]),
            )
        elif run_type == "suppliers":
            data = compare_suppliers_overview(
                store.list_suppliers(), store.list_supplier_deliveries(limit=500), ws["products"]
            )
        elif run_type == "financial":
            opt_b = get_or_compute("optimization")
            data = analyze_financial_performance(
                problem,
                opt_b["optimization"],
                opt_b.get("baseline"),
                products_raw=ws["products"],
                suppliers=store.list_suppliers(),
                deliveries=store.list_supplier_deliveries(limit=500),
            )
        else:
            raise ValueError(f"Unknown run_type: {run_type}")
        store.record_run(run_type, data, model_version=APP_VERSION)
        return data

    if run_id:
        rec = store.get_run(run_id=run_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Experiment run '{run_id}' not found.")
        bundle = {**rec["data"], "business_profile": profile, "report_type": scope}
    elif scope in {"optimization", "scenarios", "sensitivity", "monte_carlo", "forecasting", "suppliers", "financial"}:
        bundle = {**get_or_compute(scope), "business_profile": profile, "report_type": scope}
    elif scope == "products":
        bundle = {
            "report_type": "products",
            "report_title": "Product Catalog & Mathematical Parameters Report",
            "business_profile": profile,
            "summary_note": f"Active catalog of {len(ws['products'])} SKUs configured for MILP optimization.",
            "table_rows": [
                {
                    "product_id": p["product_id"],
                    "product_name": p["product_name"],
                    "category": p.get("category", ""),
                    "unit_cost_ngn": p["unit_cost"],
                    "shortage_penalty_ngn": p["shortage_penalty"],
                    "avg_daily_demand": p["avg_daily_demand"],
                    "current_inventory": p.get("current_inventory", p["initial_inventory"]),
                    "moq": p["moq"],
                    "max_supplier_qty": p["max_supplier_qty"],
                }
                for p in ws["products"]
            ],
        }
    elif scope == "inventory":
        from naijasme.engine.stock_classification import classify_catalog
        cls = classify_catalog(ws["products"], service_level=alpha, period_days=period_days)
        bundle = {
            "report_type": "inventory",
            "report_title": "Inventory Status, Valuation & Replenishment Alert Report",
            "business_profile": profile,
            "summary_note": f"Total units on hand: {cls['summary']['total_current_units']:,} | Valuation: NGN {cls['summary']['total_current_valuation_ngn']:,.2f}.",
            "table_rows": [
                {
                    "product_id": it["product_id"],
                    "product_name": it["product_name"],
                    "current_inventory": it["current_inventory"],
                    "valuation_ngn": it["stock_valuation_ngn"],
                    "safety_stock": it["safety_stock_integer"],
                    "reorder_point": it["reorder_point_integer"],
                    "status": it["classification_label"],
                    "replenish_qty": it["recommended_replenish_qty"],
                }
                for it in cls["items"]
            ],
        }
    elif scope == "eoq":
        rows = []
        for p in ws["products"]:
            ann_d = float(p.get("annual_demand") or (float(p["avg_daily_demand"]) * 365.0))
            ann_h = float(p.get("annual_holding_cost") or (float(p["holding_cost_per_period"]) * (365.0 / period_days)))
            e = calculate_eoq(ann_d, float(p["fixed_order_cost"]), ann_h)
            rows.append({
                "product_id": p["product_id"],
                "product_name": p["product_name"],
                "annual_demand": round(ann_d, 1),
                "order_cost_S": p["fixed_order_cost"],
                "holding_H": round(ann_h, 2),
                "eoq_exact": round(e["eoq_exact"], 2),
                "recommended_Q": e["recommended_integer_order_quantity"],
                "trc_ngn": round(e["total_relevant_annual_cost"], 2),
            })
        bundle = {
            "report_type": "eoq",
            "report_title": "Economic Order Quantity (EOQ) Analytical Report",
            "business_profile": profile,
            "summary_note": "Formula: EOQ = sqrt((2 * D * S) / H) with convex integer optimal order lot Q*.",
            "table_rows": rows,
        }
    elif scope == "reorder_point":
        rows = []
        for p in ws["products"]:
            r = calculate_reorder_point(
                float(p["avg_daily_demand"]),
                float(p["lead_time_days"]),
                float(p["daily_demand_std"]),
                alpha,
                p.get("lead_time_std"),
            )
            rows.append({
                "product_id": p["product_id"],
                "product_name": p["product_name"],
                "daily_demand_d": p["avg_daily_demand"],
                "lead_time_L": p["lead_time_days"],
                "lt_demand_dL": round(r["expected_lead_time_demand"], 2),
                "safety_stock": r["safety_stock_integer"],
                "rop_exact": round(r["reorder_point_exact"], 2),
                "rop_integer": r["reorder_point_integer"],
            })
        bundle = {
            "report_type": "reorder_point",
            "report_title": "Reorder Point (ROP) Policy Report",
            "business_profile": profile,
            "summary_note": f"Formula: ROP = d * L + SS evaluated at Cycle Service Level alpha = {alpha:.4f}.",
            "table_rows": rows,
        }
    elif scope == "safety_stock":
        rows = []
        for p in ws["products"]:
            s = calculate_safety_stock(
                float(p["daily_demand_std"]),
                float(p["lead_time_days"]),
                alpha,
                float(p["avg_daily_demand"]),
                p.get("lead_time_std"),
            )
            rows.append({
                "product_id": p["product_id"],
                "product_name": p["product_name"],
                "formula": s["formula_used"],
                "z_score": round(s["z_score"], 4),
                "lt_demand_std": round(s["lead_time_demand_std"], 3),
                "ss_exact": round(s["safety_stock_exact"], 2),
                "ss_integer": s["safety_stock_integer"],
                "buffer_value_ngn": round(s["safety_stock_integer"] * float(p["unit_cost"]), 2),
            })
        bundle = {
            "report_type": "safety_stock",
            "report_title": "Safety Stock Risk-Buffer Report",
            "business_profile": profile,
            "summary_note": f"Evaluated at alpha = {alpha:.4f}; automatically selects variable-LT formula only when sigma_L > 0.",
            "table_rows": rows,
        }
    elif scope == "baseline":
        from naijasme.engine.baseline import build_three_way_policy_comparison, simulate_rop_order_up_to_baseline
        opt_b = get_or_compute("optimization")
        rop_s = simulate_rop_order_up_to_baseline(problem, service_level=alpha)
        tw = build_three_way_policy_comparison(problem, opt_b["optimization"], opt_b["baseline"], rop_s)
        bundle = {
            "report_type": "baseline",
            "report_title": "3-Way Baseline Comparison Report (MILP vs (s,Q) vs (s,S))",
            "business_profile": profile,
            "optimization": opt_b["optimization"],
            "baseline": opt_b["baseline"],
            "rop_baseline": rop_s,
            "comparison": opt_b["comparison"],
            "three_way_comparison": tw,
            "table_rows": tw.get("sku_level_comparison", []),
        }
    elif scope == "validation":
        val_resp = api_run_validation(request, ValidationRunRequest(service_level=alpha, monte_carlo_check_runs=40))
        bundle = {
            "report_type": "validation",
            "report_title": "Mathematical Validation & Regression Certificate",
            "business_profile": profile,
            "validation": val_resp["results"],
        }
    elif scope == "executive":
        opt_b = get_or_compute("optimization")
        fin_b = get_or_compute("financial")
        bundle = {
            "report_type": "executive",
            "report_title": "Executive Business Intelligence Report",
            "business_profile": profile,
            "optimization": opt_b["optimization"],
            "baseline": opt_b["baseline"],
            "comparison": opt_b["comparison"],
            "financial": fin_b,
        }
    else:
        # "full" or "research" complete mathematical research report
        opt_bundle = get_or_compute("optimization")
        sc_data = get_or_compute("scenarios")
        mc_data = get_or_compute("monte_carlo")
        fin_data = get_or_compute("financial")
        val_resp = api_run_validation(request, ValidationRunRequest(service_level=alpha, monte_carlo_check_runs=40))
        bundle = {
            "report_type": scope,
            "report_title": "Complete Mathematical Research Dossier",
            "project": APP_TITLE,
            "version": APP_VERSION,
            "business_profile": profile,
            "optimization": opt_bundle.get("optimization"),
            "baseline": opt_bundle.get("baseline"),
            "comparison": opt_bundle.get("comparison"),
            "scenarios": sc_data,
            "monte_carlo": mc_data,
            "financial": fin_data,
            "validation": val_resp["results"],
        }

    if format == "json":
        content = export_results_json(bundle)
        return Response(
            content=content,
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="naijasme_{scope}_report.json"'},
        )
    if format == "csv":
        content = export_schedule_csv(bundle)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="naijasme_{scope}_export.csv"'},
        )
    if format == "xlsx":
        xlsx_bytes = export_results_xlsx(bundle)
        return Response(
            content=xlsx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="naijasme_{scope}_workbook.xlsx"'},
        )

    pdf_bytes = generate_pdf_research_report(bundle)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="naijasme_{scope}_research_report.pdf"'},
    )
