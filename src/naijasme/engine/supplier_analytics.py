"""Module 04: Advanced Supplier Performance & Empirical Reliability Analytics Engine.

Computes auditable mathematical supplier metrics from historical delivery logs:
- Empirical mean lead time & lead-time standard deviation (feeds Modules B & C)
- Average delivery delay (late days & signed days)
- On-time delivery rate (OTD %)
- Quantity fill accuracy (%)
- Unit price variation (CV %) and price trend (%)
- Capacity utilization (%)
- Transparent weighted Reliability Score (0-100)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Sequence

import numpy as np

from naijasme.engine.metrics import safe_ratio

RELIABILITY_WEIGHTS = {
    "on_time_delivery_rate": 0.45,
    "quantity_fill_accuracy": 0.30,
    "delay_penalty_component": 0.15,
    "price_stability_component": 0.10,
}


def _parse_date(val: str) -> datetime:
    return datetime.strptime(str(val).strip()[:10], "%Y-%m-%d")


def compute_supplier_analytics(
    supplier: dict[str, Any],
    deliveries: Sequence[dict[str, Any]],
    supplied_products: Sequence[dict[str, Any]] | None = None,
    current_period_ordered_units: float | None = None,
) -> dict[str, Any]:
    """Compute empirical performance metrics and reliability score for one supplier."""
    sup_id = supplier["supplier_id"]
    sup_deliveries = [d for d in deliveries if d.get("supplier_id") == sup_id]
    sup_products = list(supplied_products or [])
    capacity = float(supplier.get("capacity_units", 0.0) or 0.0)

    n_deliv = len(sup_deliveries)
    if n_deliv == 0:
        cap_util, cap_st = safe_ratio(
            float(current_period_ordered_units or 0.0),
            capacity,
            "undefined_zero_capacity",
            scale=100.0,
        )
        return {
            "supplier_id": sup_id,
            "business_name": supplier["business_name"],
            "is_preferred": bool(supplier.get("is_preferred", False)),
            "delivery_count": 0,
            "products_supplied_count": len(sup_products),
            "empirical_lead_time_mean_days": None,
            "empirical_lead_time_std_days": None,
            "avg_delivery_delay_days": None,
            "avg_signed_delay_days": None,
            "on_time_delivery_rate_pct": None,
            "quantity_fill_accuracy_pct": None,
            "price_mean_ngn": None,
            "price_variation_cv_pct": None,
            "price_trend_pct": None,
            "capacity_units": capacity,
            "capacity_utilization_pct": cap_util,
            "capacity_utilization_status": cap_st,
            "reliability_score": None,
            "analytics_status": "insufficient_delivery_history",
            "formula_weights": dict(RELIABILITY_WEIGHTS),
            "explanation": "No historical deliveries recorded yet for this supplier; record deliveries to compute empirical reliability metrics.",
        }

    # Sort chronologically by delivered_date
    sorted_delivs = sorted(sup_deliveries, key=lambda x: str(x.get("delivered_date", "")))

    lead_times: list[float] = []
    late_delays: list[float] = []
    signed_delays: list[float] = []
    on_time_count = 0
    total_ordered = 0.0
    total_filled = 0.0
    prices_by_sku: dict[str, list[float]] = {}
    all_prices: list[float] = []

    for rec in sorted_delivs:
        d_ord = _parse_date(rec["ordered_date"])
        d_prom = _parse_date(rec["promised_date"])
        d_del = _parse_date(rec["delivered_date"])

        lt = max(0.0, float((d_del - d_ord).days))
        signed = float((d_del - d_prom).days)
        late = max(0.0, signed)

        lead_times.append(lt)
        signed_delays.append(signed)
        late_delays.append(late)
        if signed <= 0.0:
            on_time_count += 1

        q_ord = max(0.0, float(rec.get("qty_ordered", 0.0)))
        q_del = max(0.0, float(rec.get("qty_delivered", 0.0)))
        total_ordered += q_ord
        total_filled += min(q_ord, q_del)

        price = float(rec.get("unit_price_ngn", 0.0))
        if price > 0:
            all_prices.append(price)
            prices_by_sku.setdefault(str(rec.get("product_id", "ALL")), []).append(price)

    lt_arr = np.array(lead_times, dtype=float)
    emp_lt_mean = float(np.mean(lt_arr))
    emp_lt_std = float(np.std(lt_arr, ddof=1)) if lt_arr.size > 1 else 0.0

    avg_delay = float(np.mean(late_delays))
    avg_signed = float(np.mean(signed_delays))
    otd_pct = (on_time_count / n_deliv) * 100.0
    qty_acc_pct, _ = safe_ratio(total_filled, total_ordered, "undefined_zero_ordered", scale=100.0)
    qty_acc_val = qty_acc_pct if qty_acc_pct is not None else 100.0

    # Price CV computed per SKU then averaged so multi-SKU price levels don't distort variation!
    sku_cvs: list[float] = []
    sku_trends: list[float] = []
    for sku_prices in prices_by_sku.values():
        arr = np.array(sku_prices, dtype=float)
        mu = float(np.mean(arr))
        if arr.size > 1 and mu > 0:
            sku_cvs.append(float((np.std(arr, ddof=1) / mu) * 100.0))
            sku_trends.append(float(((arr[-1] - arr[0]) / arr[0]) * 100.0) if arr[0] > 0 else 0.0)
        elif arr.size == 1:
            sku_cvs.append(0.0)
            sku_trends.append(0.0)

    price_cv_pct = float(np.mean(sku_cvs)) if sku_cvs else 0.0
    price_trend_pct = float(np.mean(sku_trends)) if sku_trends else 0.0
    price_mean = float(np.mean(all_prices)) if all_prices else None

    # Average order load vs capacity (or explicit current period volume)
    avg_load = (
        float(current_period_ordered_units)
        if current_period_ordered_units is not None
        else float(total_ordered / max(1, n_deliv))
    )
    cap_util, cap_st = safe_ratio(avg_load, capacity, "undefined_zero_capacity", scale=100.0)

    delay_score = max(0.0, 100.0 - 10.0 * avg_delay)
    price_score = max(0.0, 100.0 - 2.0 * price_cv_pct)
    reliability = (
        RELIABILITY_WEIGHTS["on_time_delivery_rate"] * otd_pct
        + RELIABILITY_WEIGHTS["quantity_fill_accuracy"] * qty_acc_val
        + RELIABILITY_WEIGHTS["delay_penalty_component"] * delay_score
        + RELIABILITY_WEIGHTS["price_stability_component"] * price_score
    )
    reliability = max(0.0, min(100.0, reliability))

    explanation = (
        f"Across {n_deliv} recorded deliveries: empirical lead time = {emp_lt_mean:.2f} ± {emp_lt_std:.2f} days, "
        f"on-time delivery rate = {otd_pct:.1f}%, avg late delay = {avg_delay:.2f} days, "
        f"quantity accuracy = {qty_acc_val:.1f}%, intra-SKU price CV = {price_cv_pct:.2f}%. "
        f"Weighted reliability score = {reliability:.1f}/100."
    )

    return {
        "supplier_id": sup_id,
        "business_name": supplier["business_name"],
        "is_preferred": bool(supplier.get("is_preferred", False)),
        "delivery_count": n_deliv,
        "products_supplied_count": len(sup_products),
        "empirical_lead_time_mean_days": round(emp_lt_mean, 3),
        "empirical_lead_time_std_days": round(emp_lt_std, 3),
        "avg_delivery_delay_days": round(avg_delay, 3),
        "avg_signed_delay_days": round(avg_signed, 3),
        "on_time_delivery_rate_pct": round(otd_pct, 2),
        "quantity_fill_accuracy_pct": round(qty_acc_val, 2),
        "price_mean_ngn": round(price_mean, 2) if price_mean is not None else None,
        "price_variation_cv_pct": round(price_cv_pct, 2),
        "price_trend_pct": round(price_trend_pct, 2),
        "capacity_units": capacity,
        "capacity_utilization_pct": round(cap_util, 2) if cap_util is not None else None,
        "capacity_utilization_status": cap_st,
        "reliability_score": round(reliability, 2),
        "analytics_status": "defined",
        "formula_weights": dict(RELIABILITY_WEIGHTS),
        "explanation": explanation,
    }


def compare_suppliers_overview(
    suppliers: Sequence[dict[str, Any]],
    deliveries: Sequence[dict[str, Any]],
    products: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Compute ranked supplier comparison and per-SKU price history series."""
    analytics_rows = []
    for sup in suppliers:
        sid = sup["supplier_id"]
        supplied = [p for p in products if p.get("supplier_id") == sid]
        analytics_rows.append(compute_supplier_analytics(sup, deliveries, supplied))

    analytics_rows.sort(
        key=lambda r: (
            -(r["reliability_score"] if r["reliability_score"] is not None else -1.0),
            r["business_name"],
        )
    )
    for rank, row in enumerate(analytics_rows, start=1):
        row["reliability_rank"] = rank

    # Price history timeline grouped by supplier & SKU
    price_history = [
        {
            "delivered_date": d["delivered_date"],
            "supplier_id": d["supplier_id"],
            "product_id": d["product_id"],
            "unit_price_ngn": float(d["unit_price_ngn"]),
            "qty_delivered": int(d["qty_delivered"]),
        }
        for d in sorted(deliveries, key=lambda x: str(x.get("delivered_date", "")))
    ]

    valid_scores = [r["reliability_score"] for r in analytics_rows if r["reliability_score"] is not None]
    valid_otd = [r["on_time_delivery_rate_pct"] for r in analytics_rows if r["on_time_delivery_rate_pct"] is not None]

    return {
        "suppliers": analytics_rows,
        "price_history": price_history,
        "summary": {
            "total_suppliers": len(suppliers),
            "preferred_suppliers_count": sum(1 for s in suppliers if s.get("is_preferred")),
            "total_deliveries_recorded": len(deliveries),
            "mean_reliability_score": round(float(np.mean(valid_scores)), 2) if valid_scores else None,
            "mean_otd_rate_pct": round(float(np.mean(valid_otd)), 2) if valid_otd else None,
        },
    }
