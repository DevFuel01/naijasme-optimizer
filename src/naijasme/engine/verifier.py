"""Independent 8-point post-solve mathematical verification routine.

Uses pure NumPy arithmetic completely decoupled from SciPy's MILP matrix builder
to independently audit every optimization or baseline solution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from naijasme.config import INTEGRALITY_TOL, NUMERICAL_TOL, OBJECTIVE_ABS_TOL, OBJECTIVE_REL_TOL


@dataclass
class VerificationCheck:
    name: str
    passed: bool
    max_violation: float
    tolerance: float
    details: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "passed": bool(self.passed),
            "max_violation": float(self.max_violation),
            "tolerance": float(self.tolerance),
            "details": self.details,
        }


@dataclass
class VerificationReport:
    passed: bool
    solver_status_valid: bool
    independent_objective: float | None
    reported_objective: float | None
    objective_discrepancy: float | None
    checks: list[VerificationCheck] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": bool(self.passed),
            "solver_status_valid": bool(self.solver_status_valid),
            "independent_objective": self.independent_objective,
            "reported_objective": self.reported_objective,
            "objective_discrepancy": self.objective_discrepancy,
            "checks": [c.to_dict() for c in self.checks],
            "warnings": list(self.warnings),
        }


def verify_solution(
    *,
    unit_costs: np.ndarray,
    fixed_order_costs: np.ndarray,
    holding_costs: np.ndarray,
    shortage_penalties: np.ndarray,
    storage_volumes: np.ndarray,
    moq: np.ndarray,
    max_supplier_qty: np.ndarray,
    initial_inventory: np.ndarray,
    demands: np.ndarray,
    budgets: np.ndarray,
    storage_capacities: np.ndarray,
    quantities: np.ndarray | None,
    ending_inventory: np.ndarray | None,
    unmet_demand: np.ndarray | None,
    order_flags: np.ndarray | None,
    reported_objective: float | None,
    solver_status: str,
    require_optimal_status: bool = False,
    min_ending_inventory: np.ndarray | None = None,
    tol: float = NUMERICAL_TOL,
    integrality_tol: float = INTEGRALITY_TOL,
) -> VerificationReport:
    """Independently verify all 8 mathematical requirements for an inventory solution.

    Checks:
    1. Solver status audit (optimal / feasible_suboptimal / baseline_feasible vs failed/infeasible).
    2. Independent objective recalculation vs solver-reported objective.
    3. Period-by-period and global inventory balance conservation.
    4. Per-period purchasing budget enforcement.
    5. Per-period shared storage capacity enforcement.
    6. Supplier max quantity and MOQ binary-linked restrictions.
    7. Integrality of q[i,t], I[i,t] and binarity of y[i,t].
    8. Non-negativity, unmet-demand bounds (0 <= u[i,t] <= d[i,t]), and optional min ending inventory.
    """
    checks: list[VerificationCheck] = []
    warnings: list[str] = []

    acceptable_statuses = {"optimal"} if require_optimal_status else {"optimal", "feasible_suboptimal", "baseline_feasible"}
    status_ok = solver_status in acceptable_statuses

    checks.append(
        VerificationCheck(
            name="solver_status_check",
            passed=status_ok,
            max_violation=0.0 if status_ok else 1.0,
            tolerance=0.0,
            details=f"Solver/policy status is '{solver_status}' (acceptable: {sorted(acceptable_statuses)}).",
        )
    )

    if quantities is None or ending_inventory is None or unmet_demand is None or order_flags is None:
        return VerificationReport(
            passed=False,
            solver_status_valid=status_ok,
            independent_objective=None,
            reported_objective=reported_objective,
            objective_discrepancy=None,
            checks=checks,
            warnings=["No primal decision arrays available for mathematical verification."],
        )

    c = np.asarray(unit_costs, dtype=float)
    k = np.asarray(fixed_order_costs, dtype=float)
    h = np.asarray(holding_costs, dtype=float)
    p = np.asarray(shortage_penalties, dtype=float)
    v = np.asarray(storage_volumes, dtype=float)
    moq_arr = np.asarray(moq, dtype=float)
    m_arr = np.asarray(max_supplier_qty, dtype=float)
    i0 = np.asarray(initial_inventory, dtype=float)
    d = np.asarray(demands, dtype=float)
    b = np.asarray(budgets, dtype=float)
    w = np.asarray(storage_capacities, dtype=float)

    q = np.asarray(quantities, dtype=float)
    inv = np.asarray(ending_inventory, dtype=float)
    u = np.asarray(unmet_demand, dtype=float)
    y = np.asarray(order_flags, dtype=float)

    n_products, n_periods = d.shape

    # 2. Independent Objective Recalculation
    indep_obj = float(
        np.sum(c[:, None] * q + k[:, None] * y + h[:, None] * inv + p[:, None] * u)
    )
    if reported_objective is None:
        obj_diff = 0.0
        obj_tol = OBJECTIVE_ABS_TOL
        obj_ok = True
        obj_detail = f"Independent objective computed as NGN {indep_obj:,.4f} (no separate reported value)."
    else:
        obj_diff = abs(indep_obj - float(reported_objective))
        obj_tol = max(OBJECTIVE_ABS_TOL, OBJECTIVE_REL_TOL * max(1.0, abs(indep_obj)))
        obj_ok = obj_diff <= obj_tol
        obj_detail = (
            f"Independent Z = {indep_obj:,.4f}, reported Z = {float(reported_objective):,.4f}, "
            f"|diff| = {obj_diff:.2e} (tol {obj_tol:.2e})."
        )
    checks.append(
        VerificationCheck(
            name="independent_objective_recalculation",
            passed=obj_ok,
            max_violation=float(obj_diff),
            tolerance=float(obj_tol),
            details=obj_detail,
        )
    )

    # 3. Inventory Balance Conservation (period-by-period + global horizon)
    prev_inv = np.zeros_like(inv)
    prev_inv[:, 0] = i0
    if n_periods > 1:
        prev_inv[:, 1:] = inv[:, :-1]
    residuals = np.abs(inv - (prev_inv + q - d + u))
    max_bal_viol = float(np.max(residuals)) if residuals.size else 0.0

    # Global horizon check: I_0 + sum(q) + sum(u) == I_T + sum(d)
    lhs_global = i0 + np.sum(q, axis=1) + np.sum(u, axis=1)
    rhs_global = (inv[:, -1] if n_periods > 0 else i0) + np.sum(d, axis=1)
    max_global_viol = float(np.max(np.abs(lhs_global - rhs_global))) if n_products > 0 else 0.0
    bal_viol = max(max_bal_viol, max_global_viol)
    bal_ok = bal_viol <= tol
    checks.append(
        VerificationCheck(
            name="inventory_balance_conservation",
            passed=bal_ok,
            max_violation=bal_viol,
            tolerance=tol,
            details=(
                f"Max period balance residual = {max_bal_viol:.2e}; "
                f"max horizon flow conservation residual = {max_global_viol:.2e}."
            ),
        )
    )

    # 4. Purchasing Budget Enforcement
    period_spend = np.sum(c[:, None] * q, axis=0)
    bud_excess = np.maximum(0.0, period_spend - b)
    max_bud_viol = float(np.max(bud_excess)) if bud_excess.size else 0.0
    bud_ok = max_bud_viol <= tol
    checks.append(
        VerificationCheck(
            name="purchasing_budget_constraint",
            passed=bud_ok,
            max_violation=max_bud_viol,
            tolerance=tol,
            details=f"Max budget overshoot across {n_periods} periods = NGN {max_bud_viol:.2e}.",
        )
    )

    # 5. Storage Capacity Enforcement
    period_vol = np.sum(v[:, None] * inv, axis=0)
    stor_excess = np.maximum(0.0, period_vol - w)
    max_stor_viol = float(np.max(stor_excess)) if stor_excess.size else 0.0
    stor_ok = max_stor_viol <= tol
    checks.append(
        VerificationCheck(
            name="storage_capacity_constraint",
            passed=stor_ok,
            max_violation=max_stor_viol,
            tolerance=tol,
            details=f"Max storage capacity overshoot across {n_periods} periods = {max_stor_viol:.2e} m^3.",
        )
    )

    # 6. Supplier Maximum & MOQ Restrictions
    max_qty_excess = np.maximum(0.0, q - m_arr[:, None] * y)
    moq_shortfall = np.maximum(0.0, moq_arr[:, None] * y - q)
    max_sup_viol = float(max(np.max(max_qty_excess) if max_qty_excess.size else 0.0,
                             np.max(moq_shortfall) if moq_shortfall.size else 0.0))
    sup_ok = max_sup_viol <= tol
    checks.append(
        VerificationCheck(
            name="supplier_max_and_moq_constraints",
            passed=sup_ok,
            max_violation=max_sup_viol,
            tolerance=tol,
            details=(
                f"Max supplier upper-bound violation = {float(np.max(max_qty_excess)) if max_qty_excess.size else 0.0:.2e}; "
                f"max MOQ violation = {float(np.max(moq_shortfall)) if moq_shortfall.size else 0.0:.2e}."
            ),
        )
    )

    # 7. Integrality & Binarity Verification
    q_int_viol = float(np.max(np.abs(q - np.round(q)))) if q.size else 0.0
    inv_int_viol = float(np.max(np.abs(inv - np.round(inv)))) if inv.size else 0.0
    y_bin_viol = float(np.max(np.minimum(np.abs(y), np.abs(y - 1.0)))) if y.size else 0.0
    max_int_viol = max(q_int_viol, inv_int_viol, y_bin_viol)
    int_ok = max_int_viol <= integrality_tol
    checks.append(
        VerificationCheck(
            name="integrality_and_binarity",
            passed=int_ok,
            max_violation=max_int_viol,
            tolerance=integrality_tol,
            details=(
                f"Max integrality error: q={q_int_viol:.2e}, I={inv_int_viol:.2e}, "
                f"y binary error={y_bin_viol:.2e}."
            ),
        )
    )

    # 8. Variable Bounds (Non-negativity & 0 <= u[i,t] <= d[i,t] & optional min ending inventory)
    neg_q = float(np.max(np.maximum(0.0, -q))) if q.size else 0.0
    neg_inv = float(np.max(np.maximum(0.0, -inv))) if inv.size else 0.0
    neg_u = float(np.max(np.maximum(0.0, -u))) if u.size else 0.0
    u_over_d = float(np.max(np.maximum(0.0, u - d))) if u.size else 0.0
    min_inv_viol = 0.0
    if min_ending_inventory is not None:
        min_inv_arr = np.asarray(min_ending_inventory, dtype=float)
        min_inv_viol = float(np.max(np.maximum(0.0, min_inv_arr[:, None] - inv))) if inv.size else 0.0

    max_bound_viol = max(neg_q, neg_inv, neg_u, u_over_d, min_inv_viol)
    bounds_ok = max_bound_viol <= tol
    checks.append(
        VerificationCheck(
            name="variable_bounds_and_unmet_demand_limits",
            passed=bounds_ok,
            max_violation=max_bound_viol,
            tolerance=tol,
            details=(
                f"Max bound violations: q<0 ({neg_q:.2e}), I<0 ({neg_inv:.2e}), "
                f"u<0 ({neg_u:.2e}), u>d ({u_over_d:.2e}), I<I_min ({min_inv_viol:.2e})."
            ),
        )
    )

    # Diagnostic warning: simultaneous positive ending inventory and positive unmet demand
    simultaneous_mask = (inv > tol) & (u > tol)
    if np.any(simultaneous_mask):
        count = int(np.sum(simultaneous_mask))
        warnings.append(
            f"Detected {count} SKU-period(s) with simultaneous I[i,t] > 0 and u[i,t] > 0 "
            "(can occur under zero holding cost ties or binding minimum ending stock floors)."
        )

    all_passed = all(chk.passed for chk in checks)
    return VerificationReport(
        passed=all_passed,
        solver_status_valid=status_ok,
        independent_objective=indep_obj,
        reported_objective=reported_objective,
        objective_discrepancy=obj_diff,
        checks=checks,
        warnings=warnings,
    )
