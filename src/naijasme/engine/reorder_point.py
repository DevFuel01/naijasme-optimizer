"""Module B: Reorder Point (ROP) analytical calculator.

Formula:
    ROP = d * L + SS
"""

from __future__ import annotations

import math
from typing import Any

from naijasme.config import DEFAULT_SERVICE_LEVEL
from naijasme.engine.safety_stock import calculate_safety_stock


def calculate_reorder_point(
    avg_daily_demand: float,
    lead_time_days: float,
    daily_demand_std: float = 0.0,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    lead_time_std: float | None = None,
) -> dict[str, Any]:
    """Compute Reorder Point ROP = d * L + SS with configurable Cycle Service Level.

    Parameters
    ----------
    avg_daily_demand : float
        Average daily demand d in units/day (>= 0).
    lead_time_days : float
        Mean supplier lead time L in days (>= 0).
    daily_demand_std : float, optional
        Standard deviation of daily demand sigma_d in units/day (>= 0).
    service_level : float, optional
        Target Cycle Service Level alpha in [0.5, 0.9999].
    lead_time_std : float | None, optional
        Standard deviation of lead time sigma_L in days. Only triggers the
        variable-lead-time safety stock formula when explicitly provided and > 0.
    """
    try:
        d = float(avg_daily_demand)
        lead_time = float(lead_time_days)
    except (TypeError, ValueError) as exc:
        raise ValueError("avg_daily_demand and lead_time_days must be valid numbers.") from exc

    if not math.isfinite(d) or d < 0.0:
        raise ValueError("avg_daily_demand (d) must be finite and >= 0.")
    if not math.isfinite(lead_time) or lead_time < 0.0:
        raise ValueError("lead_time_days (L) must be finite and >= 0.")

    ss_result = calculate_safety_stock(
        daily_demand_std=daily_demand_std,
        lead_time_days=lead_time,
        service_level=service_level,
        avg_daily_demand=d,
        lead_time_std=lead_time_std,
    )

    expected_lt_demand = d * lead_time
    ss_exact = ss_result["safety_stock_exact"]
    rop_exact = expected_lt_demand + ss_exact
    rop_integer = 0 if rop_exact <= 1e-12 else int(math.ceil(rop_exact - 1e-12))

    explanation = (
        f"Expected lead-time demand = d * L = {d:,.3f} * {lead_time:,.2f} = {expected_lt_demand:,.4f} units. "
        f"Safety stock SS = {ss_exact:,.4f} units ({ss_result['formula_expression']}). "
        f"Reorder Point ROP = d*L + SS = {expected_lt_demand:,.4f} + {ss_exact:,.4f} = {rop_exact:,.4f} units "
        f"(recommended integer trigger: {rop_integer:,} units)."
    )

    return {
        "inputs": {
            "avg_daily_demand": d,
            "lead_time_days": lead_time,
            "daily_demand_std": ss_result["inputs"]["daily_demand_std"],
            "service_level": ss_result["inputs"]["service_level"],
            "lead_time_std": ss_result["inputs"]["lead_time_std"],
        },
        "expected_lead_time_demand": expected_lt_demand,
        "safety_stock": ss_result,
        "safety_stock_exact": ss_exact,
        "safety_stock_integer": ss_result["safety_stock_integer"],
        "reorder_point_exact": rop_exact,
        "reorder_point_integer": rop_integer,
        "warnings": list(ss_result["warnings"]),
        "assumptions": list(ss_result["assumptions"]),
        "explanation": explanation,
    }
