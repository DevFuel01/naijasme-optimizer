"""Interactive Sensitivity Analysis Module (Module 10).

Supports:
- One-variable-at-a-time (OAT) sweeps across all 11 parameters:
  demand, demand_variability, budget, purchase_price, holding_cost, ordering_cost,
  lead_time, shortage_penalty, service_level, storage_capacity, supplier_capacity
- Multi-parameter summary comparisons
- True Tornado impact ranking (-pct / +pct symmetric live MILP perturbation)
- True 2-Variable (Multi-Variable) sensitivity interaction grids
- Binding-constraint transitions & verified per-SKU decision-change thresholds
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np

from naijasme.config import DEFAULT_SERVICE_LEVEL
from naijasme.engine.baseline import simulate_baseline_policy
from naijasme.engine.milp_optimizer import OptimizationProblem, solve_inventory_milp
from naijasme.engine.reorder_point import calculate_reorder_point
from naijasme.engine.scenarios import clone_and_modify_problem

SUPPORTED_SENSITIVITY_PARAMETERS: dict[str, dict[str, Any]] = {
    "demand": {
        "label": "Customer Demand",
        "mode": "multiplier",
        "default_levels": [0.70, 0.80, 0.90, 1.00, 1.10, 1.20, 1.30],
        "unit_label": "x baseline demand",
        "milp_active": True,
    },
    "demand_variability": {
        "label": "Demand Variability (sigma_d)",
        "mode": "multiplier",
        "default_levels": [0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00],
        "unit_label": "x baseline sigma_d",
        "milp_active": False,
    },
    "budget": {
        "label": "Purchasing Budget (B[t])",
        "mode": "multiplier",
        "default_levels": [0.60, 0.70, 0.80, 0.90, 1.00, 1.10, 1.25],
        "unit_label": "x baseline budget",
        "milp_active": True,
    },
    "purchase_price": {
        "label": "Purchase Prices (c[i])",
        "mode": "multiplier",
        "default_levels": [0.80, 0.90, 1.00, 1.10, 1.20, 1.30, 1.45],
        "unit_label": "x baseline purchase price",
        "milp_active": True,
    },
    "holding_cost": {
        "label": "Holding Costs (h[i], H[i])",
        "mode": "multiplier",
        "default_levels": [0.50, 0.75, 1.00, 1.20, 1.50, 2.00, 3.00],
        "unit_label": "x baseline holding cost",
        "milp_active": True,
    },
    "ordering_cost": {
        "label": "Fixed Ordering Costs (K[i])",
        "mode": "multiplier",
        "default_levels": [0.50, 0.75, 1.00, 1.25, 1.50, 2.00, 3.00],
        "unit_label": "x baseline ordering cost",
        "milp_active": True,
    },
    "lead_time": {
        "label": "Supplier Lead Time (L[i])",
        "mode": "multiplier",
        "default_levels": [0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00],
        "unit_label": "x baseline lead time",
        "milp_active": False,
    },
    "shortage_penalty": {
        "label": "Shortage Penalties (p[i])",
        "mode": "multiplier",
        "default_levels": [0.60, 0.75, 0.90, 1.00, 1.15, 1.30, 1.50],
        "unit_label": "x baseline shortage penalty",
        "milp_active": True,
    },
    "service_level": {
        "label": "Cycle Service-Level Target (alpha)",
        "mode": "absolute",
        "default_levels": [0.80, 0.85, 0.90, 0.95, 0.98, 0.99],
        "unit_label": "probability (alpha)",
        "milp_active": False,
    },
    "storage_capacity": {
        "label": "Storage Capacity (W[t])",
        "mode": "multiplier",
        "default_levels": [0.40, 0.55, 0.70, 0.85, 1.00, 1.20, 1.50],
        "unit_label": "x baseline storage capacity",
        "milp_active": True,
    },
    "supplier_capacity": {
        "label": "Supplier Capacity (M[i])",
        "mode": "multiplier",
        "default_levels": [0.40, 0.55, 0.70, 0.85, 1.00, 1.20, 1.50],
        "unit_label": "x baseline supplier max qty",
        "milp_active": True,
    },
}


def _apply_param_to_kwargs(
    parameter: str,
    val: float,
    kwargs: dict[str, float],
    cur_alpha: float,
) -> float:
    if parameter == "demand":
        kwargs["demand_multiplier"] = val
    elif parameter == "demand_variability":
        kwargs["demand_std_multiplier"] = val
    elif parameter == "budget":
        kwargs["budget_multiplier"] = val
    elif parameter == "purchase_price":
        kwargs["unit_cost_multiplier"] = val
    elif parameter == "holding_cost":
        kwargs["holding_cost_multiplier"] = val
    elif parameter == "ordering_cost":
        kwargs["ordering_cost_multiplier"] = val
    elif parameter == "lead_time":
        kwargs["lead_time_multiplier"] = val
    elif parameter == "shortage_penalty":
        kwargs["shortage_penalty_multiplier"] = val
    elif parameter == "storage_capacity":
        kwargs["storage_multiplier"] = val
    elif parameter == "supplier_capacity":
        kwargs["supplier_capacity_multiplier"] = val
    elif parameter == "service_level":
        cur_alpha = val
    return cur_alpha


def _detect_verified_thresholds(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Identify verified intervals where computed decisions or binding constraints materially change."""
    thresholds: list[dict[str, Any]] = []
    for idx in range(len(points) - 1):
        prev = points[idx]
        curr = points[idx + 1]
        reasons: list[str] = []

        if prev["solver_status"] != curr["solver_status"]:
            reasons.append(
                f"Solver status transitioned from '{prev['solver_status']}' to '{curr['solver_status']}'."
            )

        q_prev = prev.get("total_purchased_units")
        q_curr = curr.get("total_purchased_units")
        if q_prev is not None and q_curr is not None:
            if q_prev > 0 and abs(q_curr - q_prev) / q_prev >= 0.05:
                pct = ((q_curr - q_prev) / q_prev) * 100.0
                reasons.append(
                    f"Total optimal purchasing quantity shifted materially by {pct:+.2f}% "
                    f"({q_prev:,.0f} -> {q_curr:,.0f} units)."
                )
            elif q_prev == 0 and q_curr > 0:
                reasons.append(f"Purchasing resumed from 0 to {q_curr:,.0f} units.")

        if prev.get("order_structure_signature") != curr.get("order_structure_signature"):
            reasons.append(
                f"Order-placement schedule structure y[i,t] changed "
                f"(orders placed: {prev.get('total_orders_placed')} -> {curr.get('total_orders_placed')})."
            )

        prev_bind = prev.get("binding_constraints") or []
        curr_bind = curr.get("binding_constraints") or []
        if prev_bind != curr_bind:
            reasons.append(
                f"Active binding constraints shifted: "
                f"[{', '.join(prev_bind) or 'None'}] -> [{', '.join(curr_bind) or 'None'}]."
            )

        fr_prev = prev.get("fill_rate_pct")
        fr_curr = curr.get("fill_rate_pct")
        if fr_prev is not None and fr_curr is not None and abs(fr_curr - fr_prev) >= 2.0:
            reasons.append(
                f"Fill rate changed by {fr_curr - fr_prev:+.2f} percentage points "
                f"({fr_prev:.2f}% -> {fr_curr:.2f}%)."
            )

        ss_prev = prev.get("total_safety_stock_units")
        ss_curr = curr.get("total_safety_stock_units")
        if (
            not reasons
            and ss_prev is not None
            and ss_curr is not None
            and ss_prev > 0
            and abs(ss_curr - ss_prev) / ss_prev >= 0.15
        ):
            pct_ss = ((ss_curr - ss_prev) / ss_prev) * 100.0
            reasons.append(
                f"Required aggregate safety stock shifted by {pct_ss:+.2f}% "
                f"({ss_prev:.1f} -> {ss_curr:.1f} units)."
            )

        # Compute exact per-SKU quantity changes across this interval
        prev_map = prev.get("per_product_purchased_units") or {}
        curr_map = curr.get("per_product_purchased_units") or {}
        sku_deltas = {}
        for pid in sorted(set(prev_map.keys()) | set(curr_map.keys())):
            dq = float(curr_map.get(pid, 0.0)) - float(prev_map.get(pid, 0.0))
            if abs(dq) > 1e-6:
                sku_deltas[pid] = round(dq, 2)

        if reasons:
            thresholds.append(
                {
                    "from_level": prev["level"],
                    "to_level": curr["level"],
                    "from_label": prev["level_label"],
                    "to_label": curr["level_label"],
                    "verified_changes": reasons,
                    "per_sku_quantity_deltas": sku_deltas,
                    "from_binding_constraints": prev_bind,
                    "to_binding_constraints": curr_bind,
                }
            )
    return thresholds


def run_one_way_sensitivity(
    base_problem: OptimizationProblem,
    parameter: str,
    levels: Sequence[float] | None = None,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    include_baseline: bool = True,
) -> dict[str, Any]:
    """Execute one-variable-at-a-time sensitivity analysis using the actual MILP & analytical engines."""
    if parameter not in SUPPORTED_SENSITIVITY_PARAMETERS:
        raise ValueError(
            f"Unsupported sensitivity parameter '{parameter}'. "
            f"Choose from: {sorted(SUPPORTED_SENSITIVITY_PARAMETERS.keys())}."
        )

    meta = SUPPORTED_SENSITIVITY_PARAMETERS[parameter]
    grid = [float(x) for x in (levels if levels is not None and len(levels) > 0 else meta["default_levels"])]
    if any(not np.isfinite(x) or x <= 0.0 for x in grid):
        raise ValueError("All sensitivity levels must be finite and strictly positive.")
    if parameter == "service_level" and any(x < 0.50 or x >= 1.0 for x in grid):
        raise ValueError("service_level sensitivity values must lie in [0.50, 0.9999].")

    points: list[dict[str, Any]] = []

    for val in grid:
        kwargs: dict[str, float] = {}
        cur_alpha = _apply_param_to_kwargs(parameter, val, kwargs, service_level)

        mod_problem = clone_and_modify_problem(base_problem, **kwargs)
        opt_res = solve_inventory_milp(mod_problem)
        base_res = simulate_baseline_policy(mod_problem, service_level=cur_alpha) if include_baseline else None

        # Compute ROP & Safety Stock impact at this parameter level
        ss_total = 0.0
        rop_total = 0.0
        for p in mod_problem.products:
            rop_info = calculate_reorder_point(
                avg_daily_demand=p.avg_daily_demand,
                lead_time_days=p.lead_time_days,
                daily_demand_std=p.daily_demand_std,
                service_level=cur_alpha,
                lead_time_std=p.lead_time_std,
            )
            ss_total += float(rop_info["safety_stock_exact"])
            rop_total += float(rop_info["reorder_point_exact"])

        om = opt_res.get("metrics")
        bm = base_res.get("metrics") if base_res else None
        decs = opt_res.get("decisions")
        y_sig = str(decs["order_placed"]) if decs is not None else "infeasible"
        per_prod_qty = (
            {r["product_id"]: float(r["total_purchased"]) for r in om["per_product"]} if om else {}
        )
        bind_types = (
            opt_res.get("binding_constraints", {}).get("active_constraint_types", [])
            if opt_res.get("binding_constraints")
            else []
        )

        level_label = f"{val * 100:.1f}%" if meta["mode"] == "absolute" else f"{val:.2f}x ({(val - 1.0) * 100:+.0f}%)"

        points.append(
            {
                "level": val,
                "level_label": level_label,
                "solver_status": opt_res["solver"]["status"],
                "is_optimal": opt_res["solver"]["is_optimal"],
                "verification_passed": opt_res["verification"]["passed"],
                "total_inventory_cost": om["costs"]["total_inventory_cost"] if om else None,
                "purchase_expenditure": om["costs"]["purchase_expenditure"] if om else None,
                "remaining_budget_ngn": (
                    om["purchasing_and_resources"]["total_remaining_budget"] if om else None
                ),
                "ordering_cost": om["costs"]["ordering_cost"] if om else None,
                "holding_cost": om["costs"]["holding_cost"] if om else None,
                "shortage_cost": om["costs"]["unmet_demand_cost"] if om else None,
                "inventory_operating_cost": om["costs"]["inventory_operating_cost"] if om else None,
                "fill_rate_pct": om["service_and_demand"]["fill_rate_pct"] if om else None,
                "stockout_units": om["service_and_demand"]["stockout_units"] if om else None,
                "budget_utilization_pct": (
                    om["purchasing_and_resources"]["budget_utilization_pct"] if om else None
                ),
                "storage_utilization_pct": (
                    om["purchasing_and_resources"]["peak_storage_utilization_pct"] if om else None
                ),
                "total_purchased_units": (
                    om["purchasing_and_resources"]["total_purchased_units"] if om else None
                ),
                "total_orders_placed": (
                    om["purchasing_and_resources"]["total_orders_placed"] if om else None
                ),
                "per_product_purchased_units": per_prod_qty,
                "order_structure_signature": y_sig,
                "binding_constraints": bind_types,
                "total_safety_stock_units": round(ss_total, 3),
                "total_reorder_point_units": round(rop_total, 3),
                "baseline_total_cost": bm["costs"]["total_inventory_cost"] if bm else None,
                "baseline_fill_rate_pct": bm["service_and_demand"]["fill_rate_pct"] if bm else None,
            }
        )

    thresholds = _detect_verified_thresholds(points)

    # Note when parameter affects ROP/SS/Baseline rather than deterministic v1 MILP directly
    model_scope_note = None
    if parameter in {"demand_variability", "lead_time", "service_level"}:
        model_scope_note = (
            f"Note: Because v1 MILP uses deterministic forecast demand and same-period receipt, "
            f"varying '{meta['label']}' directly changes Safety Stock, Reorder Points, and the "
            f"(s, Q) baseline policy, while deterministic v1 MILP quantities remain invariant unless "
            f"safety-stock constraints are coupled."
        )

    return {
        "parameter": parameter,
        "parameter_label": meta["label"],
        "mode": meta["mode"],
        "unit_label": meta["unit_label"],
        "points": points,
        "verified_decision_thresholds": thresholds,
        "model_scope_note": model_scope_note,
        "explanation": (
            f"Evaluated {len(points)} levels of {meta['label']} through the live optimization and analytical engines. "
            f"Detected {len(thresholds)} verified material decision-change interval(s)."
        ),
    }


def run_multi_parameter_sensitivity(
    base_problem: OptimizationProblem,
    parameters: Sequence[str] | None = None,
    service_level: float = DEFAULT_SERVICE_LEVEL,
) -> dict[str, Any]:
    """Run multi-level OAT sensitivity comparisons across multiple selected parameters."""
    params = list(parameters) if parameters else ["demand", "budget", "holding_cost", "shortage_penalty"]
    sweeps = {}
    summary = []
    for param in params:
        res = run_one_way_sensitivity(base_problem, parameter=param, service_level=service_level)
        sweeps[param] = res
        costs = [pt["total_inventory_cost"] for pt in res["points"] if pt["total_inventory_cost"] is not None]
        fills = [pt["fill_rate_pct"] for pt in res["points"] if pt["fill_rate_pct"] is not None]
        summary.append(
            {
                "parameter": param,
                "parameter_label": res["parameter_label"],
                "levels_tested": len(res["points"]),
                "min_total_cost": min(costs) if costs else None,
                "max_total_cost": max(costs) if costs else None,
                "cost_span_ngn": (max(costs) - min(costs)) if costs else None,
                "min_fill_rate_pct": min(fills) if fills else None,
                "max_fill_rate_pct": max(fills) if fills else None,
                "verified_thresholds_count": len(res["verified_decision_thresholds"]),
            }
        )

    return {
        "parameters_analyzed": params,
        "summary": summary,
        "sweeps": sweeps,
    }


def run_tornado_analysis(
    base_problem: OptimizationProblem,
    perturbation_pct: float = 0.20,
    service_level: float = DEFAULT_SERVICE_LEVEL,
) -> dict[str, Any]:
    """Compute symmetric (-pct / +pct) Tornado sensitivity ranking across all MILP & risk assumptions."""
    pct = float(perturbation_pct)
    if not np.isfinite(pct) or pct <= 0.0 or pct >= 0.90:
        raise ValueError("perturbation_pct must lie strictly within (0.0, 0.90).")

    low_mult = round(1.0 - pct, 4)
    high_mult = round(1.0 + pct, 4)

    base_opt = solve_inventory_milp(base_problem)
    base_om = base_opt.get("metrics")
    base_cost = float(base_om["costs"]["total_inventory_cost"]) if base_om else None
    base_fr = float(base_om["service_and_demand"]["fill_rate_pct"]) if base_om else None

    milp_params = [k for k, v in SUPPORTED_SENSITIVITY_PARAMETERS.items() if v.get("milp_active")]
    bars: list[dict[str, Any]] = []

    for param in milp_params:
        meta = SUPPORTED_SENSITIVITY_PARAMETERS[param]
        kw_low: dict[str, float] = {}
        kw_high: dict[str, float] = {}
        _apply_param_to_kwargs(param, low_mult, kw_low, service_level)
        _apply_param_to_kwargs(param, high_mult, kw_high, service_level)

        opt_low = solve_inventory_milp(clone_and_modify_problem(base_problem, **kw_low))
        opt_high = solve_inventory_milp(clone_and_modify_problem(base_problem, **kw_high))

        om_l = opt_low.get("metrics")
        om_h = opt_high.get("metrics")
        c_low = float(om_l["costs"]["total_inventory_cost"]) if om_l else None
        c_high = float(om_h["costs"]["total_inventory_cost"]) if om_h else None
        fr_low = float(om_l["service_and_demand"]["fill_rate_pct"]) if om_l else None
        fr_high = float(om_h["service_and_demand"]["fill_rate_pct"]) if om_h else None

        delta_low = (c_low - base_cost) if (c_low is not None and base_cost is not None) else None
        delta_high = (c_high - base_cost) if (c_high is not None and base_cost is not None) else None

        valid_costs = [x for x in (c_low, c_high, base_cost) if x is not None]
        cost_swing = (max(valid_costs) - min(valid_costs)) if len(valid_costs) >= 2 else 0.0
        valid_fr = [x for x in (fr_low, fr_high, base_fr) if x is not None]
        fr_swing = (max(valid_fr) - min(valid_fr)) if len(valid_fr) >= 2 else 0.0

        bars.append(
            {
                "parameter": param,
                "parameter_label": meta["label"],
                "low_multiplier": low_mult,
                "high_multiplier": high_mult,
                "low_label": f"{-pct * 100:.0f}%",
                "high_label": f"+{pct * 100:.0f}%",
                "low_cost_ngn": round(c_low, 2) if c_low is not None else None,
                "high_cost_ngn": round(c_high, 2) if c_high is not None else None,
                "delta_low_ngn": round(delta_low, 2) if delta_low is not None else None,
                "delta_high_ngn": round(delta_high, 2) if delta_high is not None else None,
                "cost_swing_ngn": round(cost_swing, 2),
                "low_fill_rate_pct": round(fr_low, 2) if fr_low is not None else None,
                "high_fill_rate_pct": round(fr_high, 2) if fr_high is not None else None,
                "fill_rate_swing_pp": round(fr_swing, 2),
                "low_status": opt_low["solver"]["status"],
                "high_status": opt_high["solver"]["status"],
                "low_binding": (
                    opt_low.get("binding_constraints", {}).get("active_constraint_types", [])
                    if opt_low.get("binding_constraints")
                    else []
                ),
                "high_binding": (
                    opt_high.get("binding_constraints", {}).get("active_constraint_types", [])
                    if opt_high.get("binding_constraints")
                    else []
                ),
            }
        )

    bars.sort(key=lambda b: (-b["cost_swing_ngn"], -b["fill_rate_swing_pp"]))
    for rank, b in enumerate(bars, start=1):
        b["impact_rank"] = rank

    # Separate analytical safety-stock & baseline impact for non-MILP risk parameters
    def _ss_sum(prob: OptimizationProblem, alpha: float) -> float:
        return sum(
            float(
                calculate_reorder_point(
                    avg_daily_demand=p.avg_daily_demand,
                    lead_time_days=p.lead_time_days,
                    daily_demand_std=p.daily_demand_std,
                    service_level=alpha,
                    lead_time_std=p.lead_time_std,
                )["safety_stock_exact"]
            )
            for p in prob.products
        )

    base_ss = _ss_sum(base_problem, service_level)
    analytical_bars: list[dict[str, Any]] = []
    for param, lo, hi, lo_lbl, hi_lbl in [
        ("lead_time", low_mult, high_mult, f"{-pct * 100:.0f}%", f"+{pct * 100:.0f}%"),
        ("demand_variability", low_mult, high_mult, f"{-pct * 100:.0f}%", f"+{pct * 100:.0f}%"),
        ("service_level", 0.85, 0.99, "85% alpha", "99% alpha"),
    ]:
        kw_l: dict[str, float] = {}
        kw_h: dict[str, float] = {}
        al_l = _apply_param_to_kwargs(param, lo, kw_l, service_level)
        al_h = _apply_param_to_kwargs(param, hi, kw_h, service_level)
        p_l = clone_and_modify_problem(base_problem, **kw_l)
        p_h = clone_and_modify_problem(base_problem, **kw_h)
        ss_l = _ss_sum(p_l, al_l)
        ss_h = _ss_sum(p_h, al_h)
        b_l = simulate_baseline_policy(p_l, service_level=al_l)["metrics"]
        b_h = simulate_baseline_policy(p_h, service_level=al_h)["metrics"]
        analytical_bars.append(
            {
                "parameter": param,
                "parameter_label": SUPPORTED_SENSITIVITY_PARAMETERS[param]["label"],
                "low_label": lo_lbl,
                "high_label": hi_lbl,
                "base_safety_stock_units": round(base_ss, 2),
                "low_safety_stock_units": round(ss_l, 2),
                "high_safety_stock_units": round(ss_h, 2),
                "safety_stock_swing_units": round(abs(ss_h - ss_l), 2),
                "baseline_low_cost_ngn": round(b_l["costs"]["total_inventory_cost"], 2),
                "baseline_high_cost_ngn": round(b_h["costs"]["total_inventory_cost"], 2),
            }
        )
    analytical_bars.sort(key=lambda r: -r["safety_stock_swing_units"])

    top = bars[0] if bars else None
    top_msg = (
        f"Highest-impact MILP assumption under ±{pct * 100:.0f}% perturbation is {top['parameter_label']}, "
        f"driving a NGN {top['cost_swing_ngn']:,.2f} total-cost swing and {top['fill_rate_swing_pp']:.2f} pp fill-rate swing."
        if top
        else "No feasible Tornado baseline."
    )

    return {
        "perturbation_pct": pct,
        "base_total_cost_ngn": round(base_cost, 2) if base_cost is not None else None,
        "base_fill_rate_pct": round(base_fr, 2) if base_fr is not None else None,
        "bars": bars,
        "analytical_risk_bars": analytical_bars,
        "highest_impact_assumption": top["parameter"] if top else None,
        "explanation": top_msg,
    }


def run_two_way_sensitivity(
    base_problem: OptimizationProblem,
    param_x: str,
    param_y: str,
    levels_x: Sequence[float] | None = None,
    levels_y: Sequence[float] | None = None,
    service_level: float = DEFAULT_SERVICE_LEVEL,
) -> dict[str, Any]:
    """Evaluate a true 2-variable interaction grid (Param X × Param Y) via live MILP solves."""
    if param_x not in SUPPORTED_SENSITIVITY_PARAMETERS or param_y not in SUPPORTED_SENSITIVITY_PARAMETERS:
        raise ValueError("Both param_x and param_y must be supported sensitivity parameters.")
    if param_x == param_y:
        raise ValueError("param_x and param_y must be distinct parameters for 2-variable sensitivity analysis.")

    meta_x = SUPPORTED_SENSITIVITY_PARAMETERS[param_x]
    meta_y = SUPPORTED_SENSITIVITY_PARAMETERS[param_y]

    default_compact_mult = [0.80, 0.90, 1.00, 1.10, 1.20]
    default_compact_sl = [0.85, 0.90, 0.95, 0.98, 0.99]

    gx = [float(v) for v in (levels_x if levels_x else (default_compact_sl if meta_x["mode"] == "absolute" else default_compact_mult))]
    gy = [float(v) for v in (levels_y if levels_y else (default_compact_sl if meta_y["mode"] == "absolute" else default_compact_mult))]

    if len(gx) > 6 or len(gy) > 6:
        raise ValueError("2-variable sensitivity grids are capped at 6 × 6 (36 live MILP solves) to maintain fast response times.")
    if any(not np.isfinite(v) or v <= 0.0 for v in gx + gy):
        raise ValueError("All grid levels must be finite and strictly positive.")
    if (param_x == "service_level" and any(v < 0.5 or v >= 1.0 for v in gx)) or (
        param_y == "service_level" and any(v < 0.5 or v >= 1.0 for v in gy)
    ):
        raise ValueError("service_level grid levels must lie in [0.50, 0.9999].")

    labels_x = [f"{v * 100:.0f}%" if meta_x["mode"] == "absolute" else f"{v:.2f}x" for v in gx]
    labels_y = [f"{v * 100:.0f}%" if meta_y["mode"] == "absolute" else f"{v:.2f}x" for v in gy]

    cost_matrix: list[list[float | None]] = []
    fill_rate_matrix: list[list[float | None]] = []
    budget_util_matrix: list[list[float | None]] = []
    binding_matrix: list[list[list[str]]] = []
    status_matrix: list[list[str]] = []
    cells: list[dict[str, Any]] = []

    for r_idx, vy in enumerate(gy):
        c_row: list[float | None] = []
        fr_row: list[float | None] = []
        bu_row: list[float | None] = []
        b_row: list[list[str]] = []
        s_row: list[str] = []
        for c_idx, vx in enumerate(gx):
            kwargs: dict[str, float] = {}
            cur_alpha = service_level
            cur_alpha = _apply_param_to_kwargs(param_x, vx, kwargs, cur_alpha)
            cur_alpha = _apply_param_to_kwargs(param_y, vy, kwargs, cur_alpha)
            mod_p = clone_and_modify_problem(base_problem, **kwargs)
            res = solve_inventory_milp(mod_p)
            om = res.get("metrics")
            cost_v = round(float(om["costs"]["total_inventory_cost"]), 2) if om else None
            fr_v = round(float(om["service_and_demand"]["fill_rate_pct"]), 2) if om else None
            bu_v = round(float(om["purchasing_and_resources"]["budget_utilization_pct"]), 2) if om else None
            bind_v = (
                res.get("binding_constraints", {}).get("active_constraint_types", [])
                if res.get("binding_constraints")
                else []
            )
            st_v = res["solver"]["status"]

            c_row.append(cost_v)
            fr_row.append(fr_v)
            bu_row.append(bu_v)
            b_row.append(bind_v)
            s_row.append(st_v)
            cells.append(
                {
                    "x_level": vx,
                    "y_level": vy,
                    "x_label": labels_x[c_idx],
                    "y_label": labels_y[r_idx],
                    "total_inventory_cost": cost_v,
                    "fill_rate_pct": fr_v,
                    "budget_utilization_pct": bu_v,
                    "binding_constraints": bind_v,
                    "solver_status": st_v,
                    "is_optimal": res["solver"]["is_optimal"],
                }
            )
        cost_matrix.append(c_row)
        fill_rate_matrix.append(fr_row)
        budget_util_matrix.append(bu_row)
        binding_matrix.append(b_row)
        status_matrix.append(s_row)

    feasible_cells = [c for c in cells if c["total_inventory_cost"] is not None]
    min_cell = min(feasible_cells, key=lambda c: c["total_inventory_cost"]) if feasible_cells else None
    max_cell = max(feasible_cells, key=lambda c: c["total_inventory_cost"]) if feasible_cells else None

    return {
        "param_x": param_x,
        "param_x_label": meta_x["label"],
        "param_y": param_y,
        "param_y_label": meta_y["label"],
        "levels_x": gx,
        "levels_y": gy,
        "labels_x": labels_x,
        "labels_y": labels_y,
        "cost_matrix": cost_matrix,
        "fill_rate_matrix": fill_rate_matrix,
        "budget_util_matrix": budget_util_matrix,
        "binding_matrix": binding_matrix,
        "status_matrix": status_matrix,
        "cells": cells,
        "best_cost_cell": min_cell,
        "worst_cost_cell": max_cell,
        "explanation": (
            f"Evaluated {len(cells)} joint combinations of {meta_x['label']} ({len(gx)} levels) × "
            f"{meta_y['label']} ({len(gy)} levels) via live MILP solves. "
            + (
                f"Lowest cost: NGN {min_cell['total_inventory_cost']:,.2f} at ({min_cell['x_label']}, {min_cell['y_label']}); "
                f"highest cost: NGN {max_cell['total_inventory_cost']:,.2f} at ({max_cell['x_label']}, {max_cell['y_label']})."
                if (min_cell and max_cell)
                else "No feasible cell in grid."
            )
        ),
    }
