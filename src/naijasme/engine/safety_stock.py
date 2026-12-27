"""Module C: Safety Stock (SS) analytical module.

Supports:
1. Variable daily demand, fixed lead time:
   SS = z * sigma_d * sqrt(L)
2. Independent variable daily demand and variable lead time (strictly when sigma_L is provided and > 0):
   SS = z * sqrt(L * sigma_d^2 + d^2 * sigma_L^2)
"""

from __future__ import annotations

import math
from typing import Any

from scipy.stats import norm

from naijasme.config import DEFAULT_SERVICE_LEVEL, MAX_SERVICE_LEVEL, MIN_SERVICE_LEVEL


SAFETY_STOCK_ASSUMPTIONS_FIXED_LT: list[str] = [
    "Daily customer demands are independent and identically distributed (i.i.d.) with standard deviation sigma_d.",
    "Lead-time demand is approximately normally distributed around its mean.",
    "Supplier lead time L is fixed and deterministic (sigma_L = 0).",
    "Service level alpha is the Cycle Service Level (Type-1 probability of no stockout during a replenishment cycle), not Fill Rate.",
]

SAFETY_STOCK_ASSUMPTIONS_VARIABLE_LT: list[str] = [
    "Daily customer demands are i.i.d. with mean d and standard deviation sigma_d.",
    "Supplier lead time is a random variable with mean L and standard deviation sigma_L > 0.",
    "Daily demand and supplier lead time are statistically independent.",
    "Lead-time demand is approximated as normal with variance L * sigma_d^2 + d^2 * sigma_L^2 (Law of Total Variance).",
    "Service level alpha is the Cycle Service Level (Type-1 no-stockout probability per cycle), not Fill Rate.",
]


def _validate_nonneg(name: str, value: float) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a valid number.") from exc
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be finite.")
    if numeric < 0.0:
        raise ValueError(f"{name} cannot be negative.")
    return numeric


def calculate_safety_stock(
    daily_demand_std: float,
    lead_time_days: float,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    avg_daily_demand: float | None = None,
    lead_time_std: float | None = None,
) -> dict[str, Any]:
    """Compute Safety Stock under fixed lead time or variable demand & lead time.

    The variable lead-time formulation is NEVER invoked unless ``lead_time_std``
    is explicitly provided and strictly positive (and ``avg_daily_demand`` is supplied).
    """
    sigma_d = _validate_nonneg("daily_demand_std", daily_demand_std)
    lead_time = _validate_nonneg("lead_time_days", lead_time_days)

    try:
        alpha = float(service_level)
    except (TypeError, ValueError) as exc:
        raise ValueError("service_level must be a valid number.") from exc
    if not math.isfinite(alpha) or alpha < MIN_SERVICE_LEVEL or alpha > MAX_SERVICE_LEVEL:
        raise ValueError(
            f"service_level (alpha) must satisfy {MIN_SERVICE_LEVEL} <= alpha <= {MAX_SERVICE_LEVEL}."
        )

    z = float(norm.ppf(alpha))
    warnings: list[str] = []

    use_variable_lt = False
    sigma_l: float | None = None
    d_mean: float | None = None

    if lead_time_std is not None:
        sigma_l = _validate_nonneg("lead_time_std", lead_time_std)
        if sigma_l > 0.0:
            if avg_daily_demand is None:
                raise ValueError(
                    "avg_daily_demand (d) is required when lead_time_std (sigma_L) > 0 "
                    "for the variable lead-time safety stock formula."
                )
            d_mean = _validate_nonneg("avg_daily_demand", avg_daily_demand)
            use_variable_lt = True
        elif avg_daily_demand is not None:
            d_mean = _validate_nonneg("avg_daily_demand", avg_daily_demand)
    elif avg_daily_demand is not None:
        d_mean = _validate_nonneg("avg_daily_demand", avg_daily_demand)

    if alpha == 0.5:
        warnings.append("Service level alpha = 0.50 yields z = 0.0, providing zero safety stock buffer.")

    if use_variable_lt:
        assert d_mean is not None and sigma_l is not None
        variance_lt_demand = (lead_time * (sigma_d ** 2)) + ((d_mean ** 2) * (sigma_l ** 2))
        lt_demand_std = math.sqrt(variance_lt_demand)
        ss_exact = z * lt_demand_std
        formula_used = "variable_demand_and_variable_lead_time"
        formula_latex = "SS = z * sqrt(L * sigma_d^2 + d^2 * sigma_L^2)"
        assumptions = list(SAFETY_STOCK_ASSUMPTIONS_VARIABLE_LT)
        explanation = (
            f"Using variable demand & variable lead-time formula (sigma_L = {sigma_l:.3f} days supplied): "
            f"z = Phi^-1({alpha:.4f}) = {z:.4f}. "
            f"Var(D_L) = L * sigma_d^2 + d^2 * sigma_L^2 = ({lead_time:.2f} * {sigma_d:.3f}^2) + "
            f"({d_mean:.3f}^2 * {sigma_l:.3f}^2) = {variance_lt_demand:,.4f}, so sigma(D_L) = {lt_demand_std:,.4f}. "
            f"SS = {z:.4f} * {lt_demand_std:,.4f} = {ss_exact:,.4f} units."
        )
    else:
        lt_demand_std = sigma_d * math.sqrt(lead_time)
        ss_exact = z * lt_demand_std
        formula_used = "variable_demand_fixed_lead_time"
        formula_latex = "SS = z * sigma_d * sqrt(L)"
        assumptions = list(SAFETY_STOCK_ASSUMPTIONS_FIXED_LT)
        explanation = (
            f"Using variable demand & fixed lead-time formula (lead_time_std not positive/not supplied): "
            f"z = Phi^-1({alpha:.4f}) = {z:.4f}. "
            f"sigma(D_L) = sigma_d * sqrt(L) = {sigma_d:.3f} * sqrt({lead_time:.2f}) = {lt_demand_std:,.4f}. "
            f"SS = {z:.4f} * {lt_demand_std:,.4f} = {ss_exact:,.4f} units."
        )

    ss_integer = 0 if ss_exact <= 1e-12 else int(math.ceil(ss_exact - 1e-12))

    return {
        "inputs": {
            "daily_demand_std": sigma_d,
            "lead_time_days": lead_time,
            "service_level": alpha,
            "avg_daily_demand": d_mean,
            "lead_time_std": sigma_l,
        },
        "formula_used": formula_used,
        "formula_expression": formula_latex,
        "service_level_type": "cycle_service_level_type_1",
        "z_score": z,
        "lead_time_demand_std": lt_demand_std,
        "safety_stock_exact": ss_exact,
        "safety_stock_integer": ss_integer,
        "warnings": warnings,
        "assumptions": assumptions,
        "explanation": explanation,
    }
