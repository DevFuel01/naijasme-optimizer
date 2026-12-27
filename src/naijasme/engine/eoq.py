"""Module A: Classical Economic Order Quantity (EOQ) analytical calculator.

Independent of any web framework or UI layer.
"""

from __future__ import annotations

import math
from typing import Any


EOQ_ASSUMPTIONS: list[str] = [
    "Demand rate D is known, constant, and uniform throughout the year.",
    "Replenishment arrives instantaneously in a single lot (or after a constant deterministic lead time).",
    "No stockouts or backorders are permitted.",
    "Unit purchase price is constant (no quantity discounts or inflation).",
    "Fixed ordering cost S is independent of order size.",
    "Annual holding cost H per unit is linear on average cycle stock Q/2.",
    "Single-product unconstrained model (ignores shared working capital, storage capacity, and supplier MOQ/max limits).",
]


def _validate_finite(name: str, value: float) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a valid number.") from exc
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be finite (not NaN or infinity).")
    return numeric


def _relevant_annual_cost(annual_demand: float, ordering_cost: float, holding_cost: float, q: float) -> float:
    return (annual_demand / q) * ordering_cost + (q / 2.0) * holding_cost


def calculate_eoq(
    annual_demand: float,
    ordering_cost: float,
    holding_cost: float,
) -> dict[str, Any]:
    """Compute classical Economic Order Quantity (EOQ) and relevant annual costs.

    Formula:
        EOQ = sqrt((2 * D * S) / H)

    Parameters
    ----------
    annual_demand : float
        Annual demand D in units/year (must be >= 0).
    ordering_cost : float
        Fixed ordering cost S in NGN/order (must be >= 0).
    holding_cost : float
        Annual holding cost H in NGN/unit/year (must be > 0).

    Returns
    -------
    dict[str, Any]
        Structured analytical outputs, integer recommendation, cost breakdown,
        warnings, assumptions, and step-by-step mathematical explanation.
    """
    d = _validate_finite("annual_demand", annual_demand)
    s = _validate_finite("ordering_cost", ordering_cost)
    h = _validate_finite("holding_cost", holding_cost)

    if d < 0:
        raise ValueError("annual_demand (D) cannot be negative.")
    if s < 0:
        raise ValueError("ordering_cost (S) cannot be negative.")
    if h <= 0:
        raise ValueError("holding_cost (H) must be strictly positive (> 0) to prevent division by zero.")

    warnings: list[str] = []

    # Edge case 1: Zero demand
    if d == 0.0:
        warnings.append("Annual demand D is 0; optimal order quantity and relevant inventory costs are 0.")
        return {
            "inputs": {
                "annual_demand": d,
                "ordering_cost": s,
                "holding_cost": h,
            },
            "eoq_exact": 0.0,
            "recommended_integer_order_quantity": 0,
            "annual_ordering_cost": 0.0,
            "annual_holding_cost": 0.0,
            "total_relevant_annual_cost": 0.0,
            "integer_policy_costs": {
                "order_quantity": 0,
                "annual_ordering_cost": 0.0,
                "annual_holding_cost": 0.0,
                "total_relevant_annual_cost": 0.0,
                "rounding_cost_difference": 0.0,
            },
            "orders_per_year": 0.0,
            "cycle_length_days": None,
            "warnings": warnings,
            "assumptions": list(EOQ_ASSUMPTIONS),
            "explanation": (
                "Because annual demand D = 0 units/year, no replenishment orders are required: "
                "EOQ = sqrt((2 * 0 * S) / H) = 0 units, resulting in NGN 0.00 ordering and holding costs."
            ),
        }

    # Edge case 2: Positive demand with zero fixed ordering cost
    if s == 0.0:
        warnings.append(
            "Ordering cost S is 0 while D > 0; continuous EOQ degenerates to 0 (infinitesimal just-in-time lots). "
            "Recommended discrete integer order quantity is 1 unit."
        )
        int_q = 1
        int_hold = (int_q / 2.0) * h
        return {
            "inputs": {
                "annual_demand": d,
                "ordering_cost": s,
                "holding_cost": h,
            },
            "eoq_exact": 0.0,
            "recommended_integer_order_quantity": int_q,
            "annual_ordering_cost": 0.0,
            "annual_holding_cost": 0.0,
            "total_relevant_annual_cost": 0.0,
            "integer_policy_costs": {
                "order_quantity": int_q,
                "annual_ordering_cost": 0.0,
                "annual_holding_cost": int_hold,
                "total_relevant_annual_cost": int_hold,
                "rounding_cost_difference": int_hold,
            },
            "orders_per_year": d,
            "cycle_length_days": 365.0 / d,
            "warnings": warnings,
            "assumptions": list(EOQ_ASSUMPTIONS),
            "explanation": (
                f"With D = {d:,.2f} units/year, S = NGN 0.00/order, and H = NGN {h:,.2f}/unit/year, "
                "EOQ = sqrt(0) = 0 in continuous theory because zero setup cost eliminates batching economies. "
                f"For discrete units, ordering 1 unit at a time minimizes annual holding cost at NGN {int_hold:,.2f}."
            ),
        }

    # Standard interior optimum (D > 0, S > 0, H > 0)
    eoq_exact = math.sqrt((2.0 * d * s) / h)
    annual_ordering_cost = (d / eoq_exact) * s
    annual_holding_cost = (eoq_exact / 2.0) * h
    total_relevant_annual_cost = annual_ordering_cost + annual_holding_cost

    # Convex-optimal integer lot size: compare floor (>=1) vs ceil using exact TRC(Q)
    q_floor = max(1, math.floor(eoq_exact))
    q_ceil = max(1, math.ceil(eoq_exact))
    if q_floor == q_ceil:
        q_int = q_floor
    else:
        trc_floor = _relevant_annual_cost(d, s, h, float(q_floor))
        trc_ceil = _relevant_annual_cost(d, s, h, float(q_ceil))
        q_int = q_floor if trc_floor <= trc_ceil else q_ceil

    int_ordering_cost = (d / q_int) * s
    int_holding_cost = (q_int / 2.0) * h
    int_total_cost = int_ordering_cost + int_holding_cost
    orders_per_year = d / eoq_exact
    cycle_length_days = 365.0 / orders_per_year

    explanation = (
        f"EOQ = sqrt((2 * D * S) / H) = sqrt((2 * {d:,.2f} * {s:,.2f}) / {h:,.2f}) "
        f"= sqrt({(2.0 * d * s) / h:,.4f}) = {eoq_exact:,.4f} units. "
        f"At the continuous optimum, annual ordering cost (D/Q * S = NGN {annual_ordering_cost:,.2f}) equals "
        f"annual holding cost (Q/2 * H = NGN {annual_holding_cost:,.2f}), yielding minimum total relevant annual cost "
        f"TRC = NGN {total_relevant_annual_cost:,.2f}. "
        f"Evaluating adjacent integer lot sizes ({q_floor} vs {q_ceil}) via convex TRC(Q) gives recommended integer "
        f"order quantity Q* = {q_int:,} units (integer TRC = NGN {int_total_cost:,.2f})."
    )

    return {
        "inputs": {
            "annual_demand": d,
            "ordering_cost": s,
            "holding_cost": h,
        },
        "eoq_exact": eoq_exact,
        "recommended_integer_order_quantity": int(q_int),
        "annual_ordering_cost": annual_ordering_cost,
        "annual_holding_cost": annual_holding_cost,
        "total_relevant_annual_cost": total_relevant_annual_cost,
        "integer_policy_costs": {
            "order_quantity": int(q_int),
            "annual_ordering_cost": int_ordering_cost,
            "annual_holding_cost": int_holding_cost,
            "total_relevant_annual_cost": int_total_cost,
            "rounding_cost_difference": int_total_cost - total_relevant_annual_cost,
        },
        "orders_per_year": orders_per_year,
        "cycle_length_days": cycle_length_days,
        "warnings": warnings,
        "assumptions": list(EOQ_ASSUMPTIONS),
        "explanation": explanation,
    }
