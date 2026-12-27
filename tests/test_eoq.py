"""TEST A: Analytical EOQ correctness, edge-case handling, and convex integer optimality."""

from __future__ import annotations

import math

import pytest

from naijasme.engine.eoq import calculate_eoq


def test_eoq_analytical_exact_integer_reference() -> None:
    """Reference Case 1A: D=2000, S=4000, H=400 => EOQ=200 exactly, C_order=C_hold=40000."""
    res = calculate_eoq(annual_demand=2000.0, ordering_cost=4000.0, holding_cost=400.0)
    assert math.isclose(res["eoq_exact"], 200.0, rel_tol=1e-12)
    assert res["recommended_integer_order_quantity"] == 200
    assert math.isclose(res["annual_ordering_cost"], 40000.0, rel_tol=1e-12)
    assert math.isclose(res["annual_holding_cost"], 40000.0, rel_tol=1e-12)
    assert math.isclose(res["total_relevant_annual_cost"], 80000.0, rel_tol=1e-12)
    assert math.isclose(res["annual_ordering_cost"], res["annual_holding_cost"], rel_tol=1e-12)
    assert "EOQ =" in res["explanation"]
    assert len(res["assumptions"]) >= 5


def test_eoq_analytical_fractional_convex_integer_rounding() -> None:
    """Reference Case 1B: D=10000, S=5000, H=250 => EOQ=sqrt(400000)=632.455532..., Q*_int=632."""
    res = calculate_eoq(annual_demand=10000.0, ordering_cost=5000.0, holding_cost=250.0)
    expected_eoq = math.sqrt(400000.0)
    assert math.isclose(res["eoq_exact"], expected_eoq, rel_tol=1e-12)
    # 632 * 633 = 400056 > 400000 => 632 strictly beats 633
    assert res["recommended_integer_order_quantity"] == 632
    assert math.isclose(res["annual_ordering_cost"], res["annual_holding_cost"], rel_tol=1e-12)
    assert math.isclose(res["total_relevant_annual_cost"], math.sqrt(2 * 10000 * 5000 * 250), rel_tol=1e-12)
    assert res["integer_policy_costs"]["total_relevant_annual_cost"] >= res["total_relevant_annual_cost"]


def test_eoq_convex_ceiling_beats_floor_when_applicable() -> None:
    """When EOQ^2 > floor*ceil, ceiling must be chosen over floor."""
    # D=100, S=5, H=1 => EOQ = sqrt(1000) = 31.6227766; 31*32 = 992 < 1000 => 32 strictly beats 31
    res = calculate_eoq(annual_demand=100.0, ordering_cost=5.0, holding_cost=1.0)
    assert res["recommended_integer_order_quantity"] == 32


def test_eoq_zero_demand_handling() -> None:
    res = calculate_eoq(annual_demand=0.0, ordering_cost=5000.0, holding_cost=250.0)
    assert res["eoq_exact"] == 0.0
    assert res["recommended_integer_order_quantity"] == 0
    assert res["total_relevant_annual_cost"] == 0.0
    assert res["cycle_length_days"] is None
    assert len(res["warnings"]) >= 1


def test_eoq_zero_ordering_cost_boundary() -> None:
    res = calculate_eoq(annual_demand=1000.0, ordering_cost=0.0, holding_cost=200.0)
    assert res["eoq_exact"] == 0.0
    assert res["recommended_integer_order_quantity"] == 1
    assert len(res["warnings"]) >= 1


@pytest.mark.parametrize(
    "d,s,h",
    [
        (-10.0, 1000.0, 100.0),
        (1000.0, -50.0, 100.0),
        (1000.0, 500.0, 0.0),
        (1000.0, 500.0, -10.0),
        (float("nan"), 500.0, 100.0),
        (1000.0, float("inf"), 100.0),
    ],
)
def test_eoq_rejects_invalid_inputs(d: float, s: float, h: float) -> None:
    with pytest.raises(ValueError):
        calculate_eoq(annual_demand=d, ordering_cost=s, holding_cost=h)
