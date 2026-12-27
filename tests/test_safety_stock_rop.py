"""TEST B & TEST C: Safety Stock (fixed vs variable LT) and Reorder Point correctness."""

from __future__ import annotations

import math

import pytest
from scipy.stats import norm

from naijasme.engine.reorder_point import calculate_reorder_point
from naijasme.engine.safety_stock import calculate_safety_stock


def test_safety_stock_fixed_lead_time_formula() -> None:
    """TEST B1: Fixed LT formula SS = z * sigma_d * sqrt(L)."""
    alpha = 0.95
    sigma_d = 4.5
    lead_time = 4.0
    res = calculate_safety_stock(daily_demand_std=sigma_d, lead_time_days=lead_time, service_level=alpha)

    expected_z = float(norm.ppf(alpha))
    expected_ss = expected_z * sigma_d * math.sqrt(lead_time)
    assert res["formula_used"] == "variable_demand_fixed_lead_time"
    assert math.isclose(res["z_score"], expected_z, rel_tol=1e-12)
    assert math.isclose(res["safety_stock_exact"], expected_ss, rel_tol=1e-12)
    assert res["safety_stock_integer"] == math.ceil(expected_ss)
    assert res["service_level_type"] == "cycle_service_level_type_1"


def test_safety_stock_variable_demand_and_lead_time_formula() -> None:
    """TEST B2: Variable demand & LT formula SS = z * sqrt(L*sigma_d^2 + d^2*sigma_L^2)."""
    alpha = 0.95
    d = 18.0
    sigma_d = 4.5
    lead_time = 4.0
    sigma_l = 1.0
    res = calculate_safety_stock(
        daily_demand_std=sigma_d,
        lead_time_days=lead_time,
        service_level=alpha,
        avg_daily_demand=d,
        lead_time_std=sigma_l,
    )

    expected_z = float(norm.ppf(alpha))
    expected_ss = expected_z * math.sqrt(lead_time * (sigma_d ** 2) + (d ** 2) * (sigma_l ** 2))
    assert res["formula_used"] == "variable_demand_and_variable_lead_time"
    assert math.isclose(res["safety_stock_exact"], expected_ss, rel_tol=1e-12)
    assert res["safety_stock_integer"] == math.ceil(expected_ss)


def test_safety_stock_does_not_use_variable_formula_without_required_data() -> None:
    """Strict enforcement: Formula 2 must NOT run when sigma_L=0/None, and errors if sigma_L>0 without d."""
    res_zero_std = calculate_safety_stock(
        daily_demand_std=3.0, lead_time_days=5.0, service_level=0.90, avg_daily_demand=10.0, lead_time_std=0.0
    )
    assert res_zero_std["formula_used"] == "variable_demand_fixed_lead_time"

    with pytest.raises(ValueError, match="avg_daily_demand"):
        calculate_safety_stock(
            daily_demand_std=3.0, lead_time_days=5.0, service_level=0.95, lead_time_std=1.2
        )


def test_reorder_point_correctness_fixed_and_variable_lt() -> None:
    """TEST C: ROP = d * L + SS under both fixed and variable lead times."""
    rop_fixed = calculate_reorder_point(
        avg_daily_demand=18.0,
        lead_time_days=4.0,
        daily_demand_std=4.5,
        service_level=0.95,
    )
    z95 = float(norm.ppf(0.95))
    expected_ss_fixed = z95 * 4.5 * math.sqrt(4.0)
    expected_rop_fixed = 18.0 * 4.0 + expected_ss_fixed
    assert math.isclose(rop_fixed["expected_lead_time_demand"], 72.0, rel_tol=1e-12)
    assert math.isclose(rop_fixed["reorder_point_exact"], expected_rop_fixed, rel_tol=1e-12)
    assert rop_fixed["reorder_point_integer"] == math.ceil(expected_rop_fixed)

    rop_var = calculate_reorder_point(
        avg_daily_demand=18.0,
        lead_time_days=4.0,
        daily_demand_std=4.5,
        service_level=0.95,
        lead_time_std=1.0,
    )
    expected_ss_var = z95 * math.sqrt(4.0 * (4.5 ** 2) + (18.0 ** 2) * (1.0 ** 2))
    expected_rop_var = 72.0 + expected_ss_var
    assert rop_var["safety_stock"]["formula_used"] == "variable_demand_and_variable_lead_time"
    assert math.isclose(rop_var["reorder_point_exact"], expected_rop_var, rel_tol=1e-12)
    assert rop_var["reorder_point_exact"] > rop_fixed["reorder_point_exact"]


@pytest.mark.parametrize("alpha", [0.0, 0.49, 1.0, 1.2, -0.5])
def test_safety_stock_invalid_service_levels(alpha: float) -> None:
    with pytest.raises(ValueError):
        calculate_safety_stock(daily_demand_std=2.0, lead_time_days=3.0, service_level=alpha)
