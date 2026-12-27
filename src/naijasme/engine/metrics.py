"""Mathematically rigorous performance metrics with explicit zero-denominator handling.

Strictly distinguishes:
- Purchase expenditure: sum(c[i] * q[i,t])
- Inventory-related operating costs: ordering + holding + unmet-demand penalty
- Total inventory cost (objective value Z): purchase + ordering + holding + unmet-demand penalty
- Fill Rate (Type-2 demand fulfillment %) vs Cycle Service Level (Type-1 probability)
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np

from naijasme.config import DAYS_PER_YEAR, DEFAULT_PERIOD_DAYS


def safe_ratio(
    numerator: float,
    denominator: float,
    zero_status: str,
    scale: float = 1.0,
    tol: float = 1e-12,
) -> tuple[float | None, str]:
    """Compute (numerator / denominator) * scale safely without zero-division errors."""
    if abs(denominator) <= tol:
        return None, zero_status
    return float((numerator / denominator) * scale), "defined"


def safe_policy_diff(
    optimized_value: float | None,
    baseline_value: float | None,
) -> dict[str, Any]:
    """Compute absolute and percentage difference (optimized - baseline) safely."""
    if optimized_value is None or baseline_value is None:
        return {
            "optimized": optimized_value,
            "baseline": baseline_value,
            "absolute_diff": None,
            "percentage_diff": None,
            "status": "not_applicable_undefined_operand",
        }

    abs_diff = float(optimized_value - baseline_value)
    if abs(baseline_value) <= 1e-9:
        return {
            "optimized": float(optimized_value),
            "baseline": float(baseline_value),
            "absolute_diff": abs_diff,
            "percentage_diff": None,
            "status": "not_applicable_zero_baseline",
        }

    pct_diff = float((abs_diff / baseline_value) * 100.0)
    return {
        "optimized": float(optimized_value),
        "baseline": float(baseline_value),
        "absolute_diff": abs_diff,
        "percentage_diff": pct_diff,
        "status": "defined",
    }


def compute_inventory_metrics(
    product_ids: Sequence[str],
    product_names: Sequence[str],
    unit_costs: np.ndarray,
    fixed_order_costs: np.ndarray,
    holding_costs: np.ndarray,
    shortage_penalties: np.ndarray,
    storage_volumes: np.ndarray,
    initial_inventory: np.ndarray,
    demands: np.ndarray,
    quantities: np.ndarray,
    ending_inventory: np.ndarray,
    unmet_demand: np.ndarray,
    order_flags: np.ndarray,
    budgets: np.ndarray,
    storage_capacities: np.ndarray,
    period_days: float = DEFAULT_PERIOD_DAYS,
) -> dict[str, Any]:
    """Compute complete cost decomposition, operational KPIs, and per-SKU/per-period metrics."""
    c = np.asarray(unit_costs, dtype=float)
    k = np.asarray(fixed_order_costs, dtype=float)
    h = np.asarray(holding_costs, dtype=float)
    p = np.asarray(shortage_penalties, dtype=float)
    v = np.asarray(storage_volumes, dtype=float)
    i0 = np.asarray(initial_inventory, dtype=float)

    d = np.asarray(demands, dtype=float)
    q = np.asarray(quantities, dtype=float)
    inv = np.asarray(ending_inventory, dtype=float)
    u = np.asarray(unmet_demand, dtype=float)
    y = np.asarray(order_flags, dtype=float)
    b = np.asarray(budgets, dtype=float)
    w = np.asarray(storage_capacities, dtype=float)

    n_products, n_periods = d.shape

    # Cost components (no double-counting)
    purchase_cost_matrix = c[:, None] * q
    ordering_cost_matrix = k[:, None] * y
    holding_cost_matrix = h[:, None] * inv
    shortage_cost_matrix = p[:, None] * u

    purchase_expenditure = float(np.sum(purchase_cost_matrix))
    ordering_cost = float(np.sum(ordering_cost_matrix))
    holding_cost = float(np.sum(holding_cost_matrix))
    unmet_demand_cost = float(np.sum(shortage_cost_matrix))

    inventory_operating_cost = ordering_cost + holding_cost + unmet_demand_cost
    total_inventory_cost = purchase_expenditure + inventory_operating_cost

    # Demand fulfillment & Fill Rate (Type-2)
    fulfilled_matrix = d - u
    total_demand_units = float(np.sum(d))
    fulfilled_units = float(np.sum(fulfilled_matrix))
    stockout_units = float(np.sum(u))
    total_purchased_units = float(np.sum(q))
    total_orders_placed = int(np.sum(np.round(y)))

    fill_rate_pct, fill_rate_status = safe_ratio(
        fulfilled_units, total_demand_units, "undefined_zero_demand", scale=100.0
    )

    stockout_events = int(np.sum(u > 1e-6))
    total_sku_periods = int(n_products * n_periods)
    stockout_frequency_pct, _ = safe_ratio(
        float(stockout_events), float(total_sku_periods), "undefined_zero_periods", scale=100.0
    )

    # Budget utilization (overall and per period)
    total_budget = float(np.sum(b))
    budget_utilization_pct, budget_utilization_status = safe_ratio(
        purchase_expenditure, total_budget, "undefined_zero_budget", scale=100.0
    )

    period_spend = np.sum(purchase_cost_matrix, axis=0)
    period_storage_used = np.sum(v[:, None] * inv, axis=0)

    budget_utilization_by_period: list[dict[str, Any]] = []
    storage_utilization_by_period: list[dict[str, Any]] = []
    valid_storage_pcts: list[float] = []

    for t in range(n_periods):
        b_pct, b_st = safe_ratio(float(period_spend[t]), float(b[t]), "undefined_zero_budget", scale=100.0)
        budget_utilization_by_period.append(
            {
                "period": t + 1,
                "spend_ngn": float(period_spend[t]),
                "budget_ngn": float(b[t]),
                "remaining_ngn": float(b[t] - period_spend[t]),
                "utilization_pct": b_pct,
                "status": b_st,
            }
        )
        s_pct, s_st = safe_ratio(
            float(period_storage_used[t]), float(w[t]), "undefined_zero_storage_capacity", scale=100.0
        )
        if s_pct is not None:
            valid_storage_pcts.append(s_pct)
        storage_utilization_by_period.append(
            {
                "period": t + 1,
                "used_m3": float(period_storage_used[t]),
                "capacity_m3": float(w[t]),
                "remaining_m3": float(w[t] - period_storage_used[t]),
                "utilization_pct": s_pct,
                "status": s_st,
            }
        )

    peak_storage_utilization_pct = float(max(valid_storage_pcts)) if valid_storage_pcts else None
    mean_storage_utilization_pct = float(np.mean(valid_storage_pcts)) if valid_storage_pcts else None

    # Inventory Turnover: COGS / Average Inventory Value
    cogs = float(np.sum(c[:, None] * fulfilled_matrix))
    beginning_inv_by_period = np.zeros_like(inv)
    beginning_inv_by_period[:, 0] = i0
    if n_periods > 1:
        beginning_inv_by_period[:, 1:] = inv[:, :-1]

    avg_inv_units_per_period = 0.5 * (beginning_inv_by_period + inv)
    period_avg_inv_values = np.sum(c[:, None] * avg_inv_units_per_period, axis=0)
    average_inventory_value = float(np.mean(period_avg_inv_values)) if n_periods > 0 else 0.0

    inventory_turnover, turnover_status = safe_ratio(
        cogs, average_inventory_value, "undefined_zero_average_inventory", scale=1.0
    )
    horizon_days = float(n_periods * period_days)
    annualized_turnover = (
        float(inventory_turnover * (DAYS_PER_YEAR / horizon_days))
        if (inventory_turnover is not None and horizon_days > 0)
        else None
    )

    initial_inventory_valuation = float(np.sum(c * i0))
    ending_inventory_valuation = float(np.sum(c * inv[:, -1])) if n_periods > 0 else initial_inventory_valuation

    # Per-product breakdown
    per_product: list[dict[str, Any]] = []
    for i in range(n_products):
        d_i = float(np.sum(d[i]))
        f_i = float(np.sum(fulfilled_matrix[i]))
        u_i = float(np.sum(u[i]))
        fr_i, fr_i_st = safe_ratio(f_i, d_i, "undefined_zero_demand", scale=100.0)
        per_product.append(
            {
                "product_id": product_ids[i],
                "product_name": product_names[i],
                "total_demand": d_i,
                "total_purchased": float(np.sum(q[i])),
                "orders_placed": int(np.sum(np.round(y[i]))),
                "fulfilled_units": f_i,
                "unmet_demand": u_i,
                "ending_inventory_final": float(inv[i, -1]) if n_periods > 0 else float(i0[i]),
                "fill_rate_pct": fr_i,
                "fill_rate_status": fr_i_st,
                "purchase_expenditure": float(np.sum(purchase_cost_matrix[i])),
                "ordering_cost": float(np.sum(ordering_cost_matrix[i])),
                "holding_cost": float(np.sum(holding_cost_matrix[i])),
                "unmet_demand_cost": float(np.sum(shortage_cost_matrix[i])),
                "total_cost": float(
                    np.sum(
                        purchase_cost_matrix[i]
                        + ordering_cost_matrix[i]
                        + holding_cost_matrix[i]
                        + shortage_cost_matrix[i]
                    )
                ),
            }
        )

    return {
        "costs": {
            "purchase_expenditure": purchase_expenditure,
            "ordering_cost": ordering_cost,
            "holding_cost": holding_cost,
            "unmet_demand_cost": unmet_demand_cost,
            "inventory_operating_cost": inventory_operating_cost,
            "total_inventory_cost": total_inventory_cost,
            "objective_function_value": total_inventory_cost,
        },
        "service_and_demand": {
            "total_demand_units": total_demand_units,
            "fulfilled_units": fulfilled_units,
            "stockout_units": stockout_units,
            "fill_rate_pct": fill_rate_pct,
            "fill_rate_status": fill_rate_status,
            "metric_note": "Fill Rate is Type-2 unit demand fulfillment (%), distinct from Cycle Service Level (alpha).",
            "stockout_events": stockout_events,
            "total_sku_periods": total_sku_periods,
            "stockout_frequency_pct": stockout_frequency_pct,
        },
        "purchasing_and_resources": {
            "total_purchased_units": total_purchased_units,
            "total_orders_placed": total_orders_placed,
            "total_available_budget": total_budget,
            "total_remaining_budget": float(total_budget - purchase_expenditure),
            "budget_utilization_pct": budget_utilization_pct,
            "budget_utilization_status": budget_utilization_status,
            "budget_utilization_by_period": budget_utilization_by_period,
            "peak_storage_utilization_pct": peak_storage_utilization_pct,
            "mean_storage_utilization_pct": mean_storage_utilization_pct,
            "storage_utilization_by_period": storage_utilization_by_period,
        },
        "efficiency": {
            "cogs": cogs,
            "initial_inventory_valuation": initial_inventory_valuation,
            "ending_inventory_valuation": ending_inventory_valuation,
            "average_inventory_value": average_inventory_value,
            "inventory_turnover": inventory_turnover,
            "inventory_turnover_annualized": annualized_turnover,
            "inventory_turnover_status": turnover_status,
            "horizon_days": horizon_days,
        },
        "per_product": per_product,
    }


def compare_policy_metrics(
    optimized_metrics: dict[str, Any],
    baseline_metrics: dict[str, Any],
) -> dict[str, Any]:
    """Build a complete, zero-safe comparison table between Optimized and Baseline metrics."""
    opt_c = optimized_metrics["costs"]
    base_c = baseline_metrics["costs"]
    opt_s = optimized_metrics["service_and_demand"]
    base_s = baseline_metrics["service_and_demand"]
    opt_r = optimized_metrics["purchasing_and_resources"]
    base_r = baseline_metrics["purchasing_and_resources"]
    opt_e = optimized_metrics["efficiency"]
    base_e = baseline_metrics["efficiency"]

    return {
        "total_inventory_cost": safe_policy_diff(opt_c["total_inventory_cost"], base_c["total_inventory_cost"]),
        "inventory_operating_cost": safe_policy_diff(
            opt_c["inventory_operating_cost"], base_c["inventory_operating_cost"]
        ),
        "purchase_expenditure": safe_policy_diff(opt_c["purchase_expenditure"], base_c["purchase_expenditure"]),
        "holding_cost": safe_policy_diff(opt_c["holding_cost"], base_c["holding_cost"]),
        "ordering_cost": safe_policy_diff(opt_c["ordering_cost"], base_c["ordering_cost"]),
        "unmet_demand_cost": safe_policy_diff(opt_c["unmet_demand_cost"], base_c["unmet_demand_cost"]),
        "fill_rate_pct": safe_policy_diff(opt_s["fill_rate_pct"], base_s["fill_rate_pct"]),
        "stockout_units": safe_policy_diff(opt_s["stockout_units"], base_s["stockout_units"]),
        "inventory_turnover": safe_policy_diff(opt_e["inventory_turnover"], base_e["inventory_turnover"]),
        "budget_utilization_pct": safe_policy_diff(
            opt_r["budget_utilization_pct"], base_r["budget_utilization_pct"]
        ),
    }
