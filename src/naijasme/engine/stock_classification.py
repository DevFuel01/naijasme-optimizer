"""Module 03 & 13: Rule-Based Intelligent Stock Classification Engine.

Classifies inventory status strictly using mathematical thresholds computed from
Modules A (EOQ), B (ROP), C (Safety Stock), and configured min/max bounds —
never arbitrary hardcoded labels.
"""

from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any, Sequence

from naijasme.config import DAYS_PER_YEAR, DEFAULT_PERIOD_DAYS, DEFAULT_SERVICE_LEVEL
from naijasme.engine.eoq import calculate_eoq
from naijasme.engine.reorder_point import calculate_reorder_point

CLASSIFICATION_META: dict[str, dict[str, str]] = {
    "out_of_stock": {"label": "Out of Stock", "severity": "danger"},
    "critical_stock": {"label": "Critical Stock", "severity": "danger"},
    "low_stock": {"label": "Low Stock", "severity": "warning"},
    "healthy_stock": {"label": "Healthy Stock", "severity": "success"},
    "overstocked": {"label": "Overstocked", "severity": "warning"},
    "excess_inventory": {"label": "Excess Inventory", "severity": "danger"},
}


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw or not str(raw).strip():
        return None
    txt = str(raw).strip()[:10]
    try:
        return datetime.strptime(txt, "%Y-%m-%d").date()
    except ValueError:
        return None


def classify_product_stock(
    product: dict[str, Any],
    *,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    period_days: float = DEFAULT_PERIOD_DAYS,
    expiry_warning_days: int = 30,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Evaluate a single product against mathematical ROP, Safety Stock, EOQ, and min/max rules."""
    ref_day = reference_date or date.today()

    curr_inv = int(
        round(
            float(
                product.get(
                    "current_inventory",
                    product.get("initial_inventory", 0),
                )
            )
        )
    )
    avg_daily = max(0.0, float(product.get("avg_daily_demand", 0.0)))
    daily_std = max(0.0, float(product.get("daily_demand_std", 0.0)))
    lead_time = max(0.0, float(product.get("lead_time_days", 0.0)))
    lt_std_raw = product.get("lead_time_std")
    lt_std = None if lt_std_raw is None or lt_std_raw == "" else max(0.0, float(lt_std_raw))
    unit_cost = max(0.0, float(product.get("unit_cost", 0.0)))
    fixed_order = max(0.0, float(product.get("fixed_order_cost", 0.0)))
    annual_h = product.get("annual_holding_cost")
    if annual_h is None or float(annual_h) <= 0:
        period_h = float(product.get("holding_cost_per_period", 1.0))
        annual_h = max(0.01, period_h * (DAYS_PER_YEAR / max(period_days, 1.0)))
    else:
        annual_h = float(annual_h)

    annual_demand = float(product.get("annual_demand") or (avg_daily * DAYS_PER_YEAR))

    # Live Module B & C calculation
    rop_res = calculate_reorder_point(
        avg_daily_demand=avg_daily,
        lead_time_days=lead_time,
        daily_demand_std=daily_std,
        service_level=service_level,
        lead_time_std=lt_std,
    )
    ss_int = int(rop_res["safety_stock_integer"])
    rop_int = int(rop_res["reorder_point_integer"])

    # Live Module A EOQ benchmark
    eoq_res = calculate_eoq(
        annual_demand=annual_demand,
        ordering_cost=fixed_order,
        holding_cost=annual_h,
    )
    eoq_int = int(eoq_res["recommended_integer_order_quantity"])

    # Configured or mathematically derived min/max bounds
    min_inv_cfg = product.get("min_inventory")
    min_threshold = int(min_inv_cfg) if (min_inv_cfg is not None and str(min_inv_cfg) != "") else ss_int
    critical_threshold = max(ss_int, min_threshold)

    max_inv_cfg = product.get("max_inventory")
    if max_inv_cfg is not None and str(max_inv_cfg) != "" and int(max_inv_cfg) > 0:
        max_threshold = int(max_inv_cfg)
    else:
        max_threshold = max(rop_int + max(eoq_int, int(math.ceil(avg_daily * period_days * 2))), rop_int + 1)
    excess_threshold = int(math.ceil(max_threshold * 1.25))

    # Deterministic rule hierarchy
    if curr_inv <= 0:
        status = "out_of_stock"
        rule = f"Current inventory ({curr_inv}) == 0 units."
    elif curr_inv <= critical_threshold:
        status = "critical_stock"
        rule = f"Current inventory ({curr_inv}) <= critical floor max(SS={ss_int}, min_inv={min_threshold}) = {critical_threshold}."
    elif curr_inv <= rop_int:
        status = "low_stock"
        rule = f"Critical floor ({critical_threshold}) < current inventory ({curr_inv}) <= Reorder Point (ROP={rop_int})."
    elif curr_inv > excess_threshold:
        status = "excess_inventory"
        rule = f"Current inventory ({curr_inv}) > 1.25 * max_inventory ({excess_threshold})."
    elif curr_inv > max_threshold:
        status = "overstocked"
        rule = f"Max inventory ({max_threshold}) < current inventory ({curr_inv}) <= excess cutoff ({excess_threshold})."
    else:
        status = "healthy_stock"
        rule = f"ROP ({rop_int}) < current inventory ({curr_inv}) <= max_inventory ({max_threshold})."

    reorder_required = bool(curr_inv <= rop_int)
    below_rop = bool(curr_inv < rop_int)
    days_of_cover = (curr_inv / avg_daily) if avg_daily > 1e-9 else None
    stock_valuation = float(curr_inv * unit_cost)
    recommended_replenish_qty = (
        max(0, int(max(rop_int + int(math.ceil(avg_daily * period_days)) - curr_inv, int(product.get("moq", 0)))))
        if reorder_required
        else 0
    )

    exp_date = _parse_iso_date(product.get("expiration_date"))
    days_to_expiry: int | None = None
    approaching_expiration = False
    is_expired = False
    if exp_date is not None:
        days_to_expiry = (exp_date - ref_day).days
        is_expired = days_to_expiry < 0
        approaching_expiration = 0 <= days_to_expiry <= expiry_warning_days

    meta = CLASSIFICATION_META[status]

    return {
        "product_id": product["product_id"],
        "product_name": product["product_name"],
        "category": product.get("category", "General Staples"),
        "location_id": product.get("location_id", "LOC-MAIN"),
        "supplier_id": product.get("supplier_id", ""),
        "supplier_name": product.get("supplier_name", ""),
        "product_status": product.get("product_status", "active"),
        "current_inventory": curr_inv,
        "stock_valuation_ngn": stock_valuation,
        "avg_daily_demand": avg_daily,
        "days_of_cover": round(days_of_cover, 2) if days_of_cover is not None else None,
        "days_of_cover_status": "defined" if days_of_cover is not None else "undefined_zero_demand",
        "safety_stock_integer": ss_int,
        "reorder_point_integer": rop_int,
        "eoq_integer": eoq_int,
        "min_threshold": min_threshold,
        "critical_threshold": critical_threshold,
        "max_threshold": max_threshold,
        "excess_threshold": excess_threshold,
        "classification": status,
        "classification_label": meta["label"],
        "severity": meta["severity"],
        "reorder_required": reorder_required,
        "below_rop": below_rop,
        "recommended_replenish_qty": recommended_replenish_qty,
        "expiration_date": product.get("expiration_date"),
        "days_to_expiry": days_to_expiry,
        "approaching_expiration": approaching_expiration,
        "is_expired": is_expired,
        "rule_explanation": rule,
    }


def classify_catalog(
    products: Sequence[dict[str, Any]],
    *,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    period_days: float = DEFAULT_PERIOD_DAYS,
    expiry_warning_days: int = 30,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Classify every product in a catalog and return aggregate monitoring counts."""
    items = [
        classify_product_stock(
            p,
            service_level=service_level,
            period_days=period_days,
            expiry_warning_days=expiry_warning_days,
            reference_date=reference_date,
        )
        for p in products
    ]

    counts = {key: 0 for key in CLASSIFICATION_META}
    for it in items:
        counts[it["classification"]] += 1

    return {
        "items": items,
        "summary": {
            "total_evaluated": len(items),
            "counts_by_classification": counts,
            "below_rop_count": sum(1 for it in items if it["below_rop"]),
            "reorder_required_count": sum(1 for it in items if it["reorder_required"]),
            "overstocked_or_excess_count": counts["overstocked"] + counts["excess_inventory"],
            "approaching_expiration_count": sum(1 for it in items if it["approaching_expiration"]),
            "expired_count": sum(1 for it in items if it["is_expired"]),
            "total_current_units": sum(it["current_inventory"] for it in items),
            "total_current_valuation_ngn": float(sum(it["stock_valuation_ngn"] for it in items)),
        },
        "classification_rules": {
            "out_of_stock": "current_inventory == 0",
            "critical_stock": "0 < current_inventory <= max(SafetyStock, min_inventory)",
            "low_stock": "critical_threshold < current_inventory <= ReorderPoint (ROP)",
            "reorder_required": "current_inventory <= ReorderPoint (ROP)",
            "healthy_stock": "ROP < current_inventory <= max_inventory",
            "overstocked": "max_inventory < current_inventory <= 1.25 * max_inventory",
            "excess_inventory": "current_inventory > 1.25 * max_inventory",
        },
    }
