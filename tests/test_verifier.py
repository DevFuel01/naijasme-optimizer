"""Independent 8-point solution verifier unit tests (proving violations are caught)."""

from __future__ import annotations

import numpy as np

from naijasme.engine.verifier import verify_solution


def _base_arrays() -> dict:
    return {
        "unit_costs": np.array([100.0]),
        "fixed_order_costs": np.array([50.0]),
        "holding_costs": np.array([5.0]),
        "shortage_penalties": np.array([300.0]),
        "storage_volumes": np.array([1.0]),
        "moq": np.array([5.0]),
        "max_supplier_qty": np.array([20.0]),
        "initial_inventory": np.array([0.0]),
        "demands": np.array([[10.0]]),
        "budgets": np.array([1500.0]),
        "storage_capacities": np.array([10.0]),
        "quantities": np.array([[10.0]]),
        "ending_inventory": np.array([[0.0]]),
        "unmet_demand": np.array([[0.0]]),
        "order_flags": np.array([[1.0]]),
        "reported_objective": 1050.0,
        "solver_status": "optimal",
    }


def test_verifier_passes_valid_solution() -> None:
    report = verify_solution(**_base_arrays())
    assert report.passed is True
    assert len(report.checks) == 8
    assert all(c.passed for c in report.checks)


def test_verifier_catches_objective_mismatch() -> None:
    args = _base_arrays()
    args["reported_objective"] = 999.0
    report = verify_solution(**args)
    assert report.passed is False
    failed = {c.name for c in report.checks if not c.passed}
    assert "independent_objective_recalculation" in failed


def test_verifier_catches_budget_violation() -> None:
    args = _base_arrays()
    args["budgets"] = np.array([900.0])  # Spend is 1000 > 900
    report = verify_solution(**args)
    assert report.passed is False
    failed = {c.name for c in report.checks if not c.passed}
    assert "purchasing_budget_constraint" in failed


def test_verifier_catches_integrality_violation() -> None:
    args = _base_arrays()
    args["quantities"] = np.array([[9.5]])
    args["unmet_demand"] = np.array([[0.5]])
    args["reported_objective"] = 9.5 * 100.0 + 50.0 + 0.5 * 300.0
    report = verify_solution(**args)
    assert report.passed is False
    failed = {c.name for c in report.checks if not c.passed}
    assert "integrality_and_binarity" in failed


def test_verifier_catches_moq_and_balance_violations() -> None:
    args = _base_arrays()
    args["quantities"] = np.array([[3.0]])  # < MOQ=5 while y=1, and breaks balance
    report = verify_solution(**args)
    assert report.passed is False
    failed = {c.name for c in report.checks if not c.passed}
    assert "supplier_max_and_moq_constraints" in failed
    assert "inventory_balance_conservation" in failed
