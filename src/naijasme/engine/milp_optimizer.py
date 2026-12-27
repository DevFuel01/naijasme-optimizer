"""Module D: Multi-Product Multi-Period Inventory Optimizer (MILP via scipy.optimize.milp).

Formulation:
    Minimize Z = sum_{i,t} (c[i]*q[i,t] + K[i]*y[i,t] + h[i]*I[i,t] + p[i]*u[i,t])

Subject to:
    1. Inventory balance:      I[i,t] = I[i,t-1] + q[i,t] - d[i,t] + u[i,t]
    2. Purchasing budget:      sum_i c[i]*q[i,t] <= B[t]
    3. Storage capacity:       sum_i v[i]*I[i,t] <= W[t]
    4. Supplier maximum:       q[i,t] <= M[i]*y[i,t]
    5. Minimum order qty:      q[i,t] >= MOQ[i]*y[i,t]
    6. Variable domains:       q[i,t], I[i,t] in Z>=0; u[i,t] in [0, d[i,t]]; y[i,t] in {0,1}

Version 1 Order-Arrival Convention:
    q[i,t] represents replenishment received within planning period t.
    Supplier lead times are modeled operationally via Modules B (ROP) and C (Safety Stock).
    ArrivalTimingConfig provides a future-compatible interface for multi-period pipeline lags.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

from naijasme.config import (
    DEFAULT_PERIOD_DAYS,
    DEFAULT_SOLVER_TIME_LIMIT_SEC,
    MIP_REL_GAP,
    NUMERICAL_TOL,
)
from naijasme.engine.metrics import compute_inventory_metrics
from naijasme.engine.verifier import VerificationReport, verify_solution


@dataclass
class ProductSpec:
    product_id: str
    product_name: str
    unit_cost: float
    fixed_order_cost: float
    holding_cost_per_period: float
    shortage_penalty: float
    storage_volume: float
    moq: int
    max_supplier_qty: int
    initial_inventory: int
    avg_daily_demand: float = 0.0
    daily_demand_std: float = 0.0
    lead_time_days: float = 0.0
    lead_time_std: float | None = None
    annual_holding_cost: float | None = None
    retail_price: float | None = None


@dataclass
class ArrivalTimingConfig:
    """Future-compatible extension interface for multi-period order-arrival timing.

    In version 1, mode='same_period_receipt_v1' enforces arrival_lag_periods = 0
    for every SKU, while documenting the exact hook for future lead-time pipeline scheduling.
    """

    mode: str = "same_period_receipt_v1"
    arrival_lag_periods: list[int] | None = None
    scheduled_pipeline_receipts: np.ndarray | None = None


@dataclass
class OptimizationProblem:
    products: list[ProductSpec]
    demands: np.ndarray  # shape (N, T)
    budgets: np.ndarray  # shape (T,)
    storage_capacities: np.ndarray  # shape (T,)
    period_days: float = DEFAULT_PERIOD_DAYS
    min_ending_inventory: np.ndarray | None = None  # optional shape (N,) floor
    arrival_timing: ArrivalTimingConfig = field(default_factory=ArrivalTimingConfig)


def _validate_problem(problem: OptimizationProblem) -> list[str]:
    """Validate problem inputs and return non-fatal economic/modeling warnings."""
    warnings: list[str] = []

    if not problem.products:
        raise ValueError("At least one product is required for optimization.")

    n_products = len(problem.products)
    demands = np.asarray(problem.demands, dtype=float)
    budgets = np.asarray(problem.budgets, dtype=float)
    storage = np.asarray(problem.storage_capacities, dtype=float)

    if demands.ndim != 2 or demands.shape[0] != n_products or demands.shape[1] < 1:
        raise ValueError(
            f"demands must be a 2D array of shape ({n_products}, T) with T >= 1; got {demands.shape}."
        )
    n_periods = demands.shape[1]

    if budgets.shape != (n_periods,):
        raise ValueError(f"budgets must have length {n_periods}; got shape {budgets.shape}.")
    if storage.shape != (n_periods,):
        raise ValueError(f"storage_capacities must have length {n_periods}; got shape {storage.shape}.")

    if not (np.all(np.isfinite(demands)) and np.all(demands >= 0.0)):
        raise ValueError("All forecast demands d[i,t] must be finite and >= 0.")
    if not (np.all(np.isfinite(budgets)) and np.all(budgets >= 0.0)):
        raise ValueError("All period budgets B[t] must be finite and >= 0.")
    if not (np.all(np.isfinite(storage)) and np.all(storage >= 0.0)):
        raise ValueError("All storage capacities W[t] must be finite and >= 0.")
    if problem.period_days <= 0:
        raise ValueError("period_days must be > 0.")

    if problem.arrival_timing.mode != "same_period_receipt_v1":
        raise ValueError(
            f"Unsupported arrival timing mode '{problem.arrival_timing.mode}'. "
            "Version 1 supports 'same_period_receipt_v1'; lead time is modeled via ROP and Safety Stock."
        )

    if problem.min_ending_inventory is not None:
        min_inv = np.asarray(problem.min_ending_inventory, dtype=float)
        if min_inv.shape != (n_products,) or not np.all(np.isfinite(min_inv)) or np.any(min_inv < 0):
            raise ValueError(f"min_ending_inventory must be a nonnegative 1D array of length {n_products}.")

    seen_ids: set[str] = set()
    for p in problem.products:
        if p.product_id in seen_ids:
            raise ValueError(f"Duplicate product_id '{p.product_id}'.")
        seen_ids.add(p.product_id)

        for field_name, val in [
            ("unit_cost", p.unit_cost),
            ("fixed_order_cost", p.fixed_order_cost),
            ("holding_cost_per_period", p.holding_cost_per_period),
            ("shortage_penalty", p.shortage_penalty),
            ("storage_volume", p.storage_volume),
        ]:
            if not math.isfinite(float(val)) or float(val) < 0.0:
                raise ValueError(f"Product '{p.product_id}': {field_name} must be finite and >= 0.")

        for int_name, ival in [
            ("moq", p.moq),
            ("max_supplier_qty", p.max_supplier_qty),
            ("initial_inventory", p.initial_inventory),
        ]:
            if int(ival) < 0 or abs(float(ival) - round(float(ival))) > 1e-9:
                raise ValueError(f"Product '{p.product_id}': {int_name} must be a nonnegative integer.")

        if p.shortage_penalty <= p.unit_cost:
            warnings.append(
                f"Economic warning for {p.product_id} ({p.product_name}): unmet-demand penalty "
                f"p={p.shortage_penalty:,.2f} <= unit cost c={p.unit_cost:,.2f}. "
                "Under pure cost minimization, incurring stockout penalty is cheaper than purchasing this item."
            )
        if p.moq > p.max_supplier_qty:
            warnings.append(
                f"Supplier constraint warning for {p.product_id} ({p.product_name}): "
                f"MOQ ({p.moq}) > max_supplier_qty ({p.max_supplier_qty}); this SKU cannot be ordered (y[i,t]=0 forced)."
            )

    if np.any(np.abs(demands - np.round(demands)) > 1e-9):
        warnings.append(
            "Non-integer forecast demands detected: because q[i,t] and I[i,t] are integer-valued, "
            "continuous u[i,t] will absorb fractional demand remainders."
        )

    return warnings


def _diagnose_infeasibility(
    products: Sequence[ProductSpec],
    demands: np.ndarray,
    budgets: np.ndarray,
    storage: np.ndarray,
    q_upper: np.ndarray,
    min_ending_inventory: np.ndarray | None,
) -> list[str]:
    """Provide mathematically grounded diagnostics explaining why a MILP instance is infeasible."""
    reasons: list[str] = []
    n_products, n_periods = demands.shape
    v = np.array([p.storage_volume for p in products], dtype=float)
    i0 = np.array([p.initial_inventory for p in products], dtype=float)

    # Check 1: Unavoidable initial inventory storage overflow even with q=0, u=0
    cum_demand = np.cumsum(demands, axis=1)
    for t in range(n_periods):
        min_forced_inv = np.maximum(0.0, i0 - cum_demand[:, t])
        min_vol = float(np.sum(v * min_forced_inv))
        if min_vol > float(storage[t]) + NUMERICAL_TOL:
            reasons.append(
                f"Period {t + 1}: Initial inventory minus cumulative demand forces at least "
                f"{min_vol:.4f} m^3 of ending stock, exceeding storage capacity W[{t + 1}] = {storage[t]:.4f} m^3."
            )

    # Check 2: Optional minimum ending inventory floor infeasible against storage or max supply
    if min_ending_inventory is not None:
        min_inv = np.asarray(min_ending_inventory, dtype=float)
        floor_vol = float(np.sum(v * min_inv))
        for t in range(n_periods):
            if floor_vol > float(storage[t]) + NUMERICAL_TOL:
                reasons.append(
                    f"Period {t + 1}: Required minimum ending inventory volume ({floor_vol:.4f} m^3) "
                    f"exceeds storage capacity W[{t + 1}] = {storage[t]:.4f} m^3."
                )
        cum_q_max = np.cumsum(q_upper, axis=1)
        for i, prod in enumerate(products):
            for t in range(n_periods):
                max_reachable = float(i0[i] + cum_q_max[i, t])
                if max_reachable + NUMERICAL_TOL < float(min_inv[i]):
                    reasons.append(
                        f"Product {prod.product_id} in Period {t + 1}: Maximum reachable stock ({max_reachable:.0f}) "
                        f"cannot achieve required minimum ending inventory ({min_inv[i]:.0f}) within budget/supplier limits."
                    )

    if not reasons:
        reasons.append(
            "Primal infeasibility proved by HiGHS: no integer assignment satisfies inventory balance, "
            "budget, storage, MOQ, and supplier upper-bound constraints simultaneously."
        )
    return reasons


def analyze_binding_constraints(
    *,
    products: Sequence[ProductSpec],
    budgets: np.ndarray,
    storage: np.ndarray,
    quantities: np.ndarray,
    ending_inventory: np.ndarray,
    order_flags: np.ndarray,
) -> dict[str, Any]:
    """Identify actively binding / tight constraints across periods and SKUs after MILP solve."""
    c = np.array([p.unit_cost for p in products], dtype=float)
    v = np.array([p.storage_volume for p in products], dtype=float)
    moq = np.array([p.moq for p in products], dtype=int)
    m_max = np.array([p.max_supplier_qty for p in products], dtype=int)

    n_products, n_periods = quantities.shape
    min_unit_cost = float(np.min(c[c > 0])) if np.any(c > 0) else 1.0
    min_unit_vol = float(np.min(v[v > 0])) if np.any(v > 0) else 1e-6

    budget_binding: list[dict[str, Any]] = []
    storage_binding: list[dict[str, Any]] = []
    supplier_max_binding: list[dict[str, Any]] = []
    moq_binding: list[dict[str, Any]] = []
    explanations: list[str] = []

    for t in range(n_periods):
        spend = float(np.sum(c * quantities[:, t]))
        rem_b = float(budgets[t] - spend)
        util_b = (spend / budgets[t] * 100.0) if budgets[t] > 0 else 0.0
        if budgets[t] > 0 and (rem_b < min_unit_cost or util_b >= 99.0):
            budget_binding.append({"period": t + 1, "spend_ngn": spend, "budget_ngn": float(budgets[t]), "slack_ngn": rem_b, "utilization_pct": round(util_b, 2)})

        vol = float(np.sum(v * ending_inventory[:, t]))
        rem_w = float(storage[t] - vol)
        util_w = (vol / storage[t] * 100.0) if storage[t] > 0 else 0.0
        if storage[t] > 0 and (rem_w < min_unit_vol or util_w >= 98.0):
            storage_binding.append({"period": t + 1, "used_m3": round(vol, 4), "capacity_m3": float(storage[t]), "slack_m3": round(rem_w, 4), "utilization_pct": round(util_w, 2)})

    for i, prod in enumerate(products):
        for t in range(n_periods):
            if int(order_flags[i, t]) == 1:
                qty = int(quantities[i, t])
                if qty == int(m_max[i]) and m_max[i] > 0:
                    supplier_max_binding.append({"product_id": prod.product_id, "product_name": prod.product_name, "period": t + 1, "quantity": qty, "max_qty": int(m_max[i])})
                if qty == int(moq[i]) and moq[i] > 0:
                    moq_binding.append({"product_id": prod.product_id, "product_name": prod.product_name, "period": t + 1, "quantity": qty, "moq": int(moq[i])})

    if budget_binding:
        explanations.append(
            f"Purchasing budget binds in Period(s) {[b['period'] for b in budget_binding]} "
            f"(slack too small to fund another unit of the lowest-priced SKU; expanding B[t] here would reduce shortages or setup fees)."
        )
    else:
        explanations.append("Purchasing budget has slack across all periods (working capital is not the bottleneck).")

    if storage_binding:
        explanations.append(
            f"Warehouse storage capacity binds in Period(s) {[s['period'] for s in storage_binding]} "
            f"(limiting pre-buying / bulk lot consolidation)."
        )
    else:
        explanations.append("Shared warehouse storage capacity has available headroom across all periods.")

    if supplier_max_binding:
        explanations.append(
            f"Supplier maximum delivery limits bind on {len(supplier_max_binding)} SKU-period order(s): "
            + ", ".join(f"{x['product_name']} P{x['period']}" for x in supplier_max_binding[:5])
            + "."
        )
    if moq_binding:
        explanations.append(
            f"Supplier minimum order quantities (MOQ) are tight on {len(moq_binding)} order(s): "
            + ", ".join(f"{x['product_name']} P{x['period']}" for x in moq_binding[:5])
            + "."
        )

    active_types = []
    if budget_binding:
        active_types.append("Budget")
    if storage_binding:
        active_types.append("Storage")
    if supplier_max_binding:
        active_types.append("Supplier Max")
    if moq_binding:
        active_types.append("MOQ")

    return {
        "active_constraint_types": active_types,
        "budget_binding_periods": budget_binding,
        "storage_binding_periods": storage_binding,
        "supplier_max_binding": supplier_max_binding,
        "moq_binding": moq_binding,
        "explanations": explanations,
    }


def solve_inventory_milp(
    problem: OptimizationProblem,
    time_limit_sec: float = DEFAULT_SOLVER_TIME_LIMIT_SEC,
    mip_rel_gap: float = MIP_REL_GAP,
) -> dict[str, Any]:
    """Solve the multi-product multi-period inventory optimization MILP using scipy.optimize.milp.

    Returns a fully auditable dictionary containing solver status, optimality certification,
    primal decision matrices, performance metrics, constraint utilization, independent 8-point
    verification results, warnings, and mathematical explanation.
    """
    t_start = time.perf_counter()
    warnings = _validate_problem(problem)

    products = problem.products
    n_products = len(products)
    demands = np.asarray(problem.demands, dtype=float)
    n_periods = demands.shape[1]
    budgets = np.asarray(problem.budgets, dtype=float)
    storage = np.asarray(problem.storage_capacities, dtype=float)

    c = np.array([p.unit_cost for p in products], dtype=float)
    k = np.array([p.fixed_order_cost for p in products], dtype=float)
    h = np.array([p.holding_cost_per_period for p in products], dtype=float)
    p_pen = np.array([p.shortage_penalty for p in products], dtype=float)
    v = np.array([p.storage_volume for p in products], dtype=float)
    moq = np.array([p.moq for p in products], dtype=float)
    m_max = np.array([p.max_supplier_qty for p in products], dtype=float)
    i0 = np.array([p.initial_inventory for p in products], dtype=float)

    nt = n_products * n_periods
    n_vars = 4 * nt

    def idx_q(i: int, t: int) -> int:
        return i * n_periods + t

    def idx_inv(i: int, t: int) -> int:
        return nt + i * n_periods + t

    def idx_u(i: int, t: int) -> int:
        return 2 * nt + i * n_periods + t

    def idx_y(i: int, t: int) -> int:
        return 3 * nt + i * n_periods + t

    # Objective vector (4 * N * T)
    obj = np.zeros(n_vars, dtype=float)
    lb = np.zeros(n_vars, dtype=float)
    ub = np.zeros(n_vars, dtype=float)
    integrality = np.zeros(n_vars, dtype=int)

    # Compute mathematically tight, physically derived finite upper bounds (no arbitrary big-M)
    q_upper = np.zeros((n_products, n_periods), dtype=float)
    for i in range(n_products):
        for t in range(n_periods):
            if c[i] > 0.0:
                bud_cap = math.floor((budgets[t] / c[i]) + 1e-9)
                q_cap = min(m_max[i], float(max(0, bud_cap)))
            else:
                q_cap = m_max[i]
            q_upper[i, t] = max(0.0, q_cap)

    cum_q_upper = np.cumsum(q_upper, axis=1)

    for i in range(n_products):
        min_inv_i = float(problem.min_ending_inventory[i]) if problem.min_ending_inventory is not None else 0.0
        for t in range(n_periods):
            iq = idx_q(i, t)
            ii = idx_inv(i, t)
            iu = idx_u(i, t)
            iy = idx_y(i, t)

            obj[iq] = c[i]
            obj[ii] = h[i]
            obj[iu] = p_pen[i]
            obj[iy] = k[i]

            lb[iq] = 0.0
            ub[iq] = q_upper[i, t]
            integrality[iq] = 1  # integer purchasing quantity

            supply_cap = float(i0[i] + cum_q_upper[i, t])
            if v[i] > 0.0:
                stor_cap = float(max(0, math.floor((storage[t] / v[i]) + 1e-9)))
                inv_cap = min(stor_cap, supply_cap)
            else:
                inv_cap = supply_cap
            lb[ii] = min_inv_i
            ub[ii] = inv_cap
            integrality[ii] = 1  # integer physical ending inventory

            lb[iu] = 0.0
            ub[iu] = float(demands[i, t])
            integrality[iu] = 0  # continuous in [0, d[i,t]], auto-integer when d[i,t], I_0 are integers

            lb[iy] = 0.0
            ub[iy] = 1.0
            integrality[iy] = 1  # binary order-placement indicator

    # Pre-check if any lower bound exceeds upper bound (guaranteed primal infeasibility)
    bounds_infeasible = bool(np.any(lb > ub + NUMERICAL_TOL))

    # Build sparse linear constraints: 3*N*T + 2*T rows
    rows: list[int] = []
    cols: list[int] = []
    vals: list[float] = []
    con_lb: list[float] = []
    con_ub: list[float] = []
    row_idx = 0

    def add_term(r: int, col: int, val: float) -> None:
        if val != 0.0:
            rows.append(r)
            cols.append(col)
            vals.append(val)

    # Constraint 1: Inventory balance: I[i,t] - I[i,t-1] - q[i,t] - u[i,t] = -d[i,t] (for t=0, RHS = I_initial[i] - d[i,0])
    for i in range(n_products):
        for t in range(n_periods):
            add_term(row_idx, idx_inv(i, t), 1.0)
            if t > 0:
                add_term(row_idx, idx_inv(i, t - 1), -1.0)
            add_term(row_idx, idx_q(i, t), -1.0)
            add_term(row_idx, idx_u(i, t), -1.0)
            rhs = float(i0[i] - demands[i, t]) if t == 0 else float(-demands[i, t])
            con_lb.append(rhs)
            con_ub.append(rhs)
            row_idx += 1

    # Constraint 2: Purchasing budget: sum_i c[i] * q[i,t] <= B[t]
    for t in range(n_periods):
        for i in range(n_products):
            add_term(row_idx, idx_q(i, t), float(c[i]))
        con_lb.append(-np.inf)
        con_ub.append(float(budgets[t]))
        row_idx += 1

    # Constraint 3: Storage capacity: sum_i v[i] * I[i,t] <= W[t]
    for t in range(n_periods):
        for i in range(n_products):
            add_term(row_idx, idx_inv(i, t), float(v[i]))
        con_lb.append(-np.inf)
        con_ub.append(float(storage[t]))
        row_idx += 1

    # Constraint 4: Tightened supplier maximum & budget-valid linking: q[i,t] - q_upper[i,t] * y[i,t] <= 0
    # (Algebraically equivalent to q[i,t] <= M[i]*y[i,t] under budget constraint, with tighter LP relaxation)
    for i in range(n_products):
        for t in range(n_periods):
            add_term(row_idx, idx_q(i, t), 1.0)
            add_term(row_idx, idx_y(i, t), -float(q_upper[i, t]))
            con_lb.append(-np.inf)
            con_ub.append(0.0)
            row_idx += 1

    # Constraint 5: Minimum order quantity: MOQ[i] * y[i,t] - q[i,t] <= 0
    for i in range(n_products):
        for t in range(n_periods):
            add_term(row_idx, idx_y(i, t), float(moq[i]))
            add_term(row_idx, idx_q(i, t), -1.0)
            con_lb.append(-np.inf)
            con_ub.append(0.0)
            row_idx += 1

    n_constraints = row_idx
    a_matrix = csc_matrix((vals, (rows, cols)), shape=(n_constraints, n_vars))

    solver_status = "solver_error"
    solver_message = ""
    raw_status_code: int | None = None
    reported_obj: float | None = None
    mip_gap_reported: float | None = None
    q_raw: np.ndarray | None = None
    inv_raw: np.ndarray | None = None
    u_raw: np.ndarray | None = None
    y_raw: np.ndarray | None = None
    infeasibility_reasons: list[str] = []

    if bounds_infeasible:
        solver_status = "infeasible"
        solver_message = "Variable lower bounds exceed physical upper bounds (primal infeasible)."
        infeasibility_reasons = _diagnose_infeasibility(
            products, demands, budgets, storage, q_upper, problem.min_ending_inventory
        )
    else:
        try:
            res = milp(
                c=obj,
                integrality=integrality,
                bounds=Bounds(lb=lb, ub=ub),
                constraints=LinearConstraint(a_matrix, lb=con_lb, ub=con_ub),
                options={
                    "time_limit": float(time_limit_sec),
                    "mip_rel_gap": float(mip_rel_gap),
                },
            )
            raw_status_code = int(res.status)
            solver_message = str(res.message)

            if res.status == 0 and res.x is not None:
                solver_status = "optimal"
            elif res.status == 1 and res.x is not None:
                solver_status = "feasible_suboptimal"
                warnings.append(
                    "Solver hit iteration/time limit before proving optimality. "
                    "Solution is feasible ONLY and MUST NOT be treated as proven optimal."
                )
            elif res.status == 2:
                solver_status = "infeasible"
                infeasibility_reasons = _diagnose_infeasibility(
                    products, demands, budgets, storage, q_upper, problem.min_ending_inventory
                )
            elif res.status == 3:
                solver_status = "unbounded"
            else:
                solver_status = "solver_error"

            if res.x is not None:
                x = np.asarray(res.x, dtype=float)
                q_raw = x[0:nt].reshape((n_products, n_periods))
                inv_raw = x[nt : 2 * nt].reshape((n_products, n_periods))
                u_raw = x[2 * nt : 3 * nt].reshape((n_products, n_periods))
                y_raw = x[3 * nt : 4 * nt].reshape((n_products, n_periods))
                reported_obj = float(res.fun) if res.fun is not None else None
                if hasattr(res, "mip_gap") and res.mip_gap is not None:
                    mip_gap_reported = float(res.mip_gap)
        except Exception as exc:  # pragma: no cover - defensive solver guard
            solver_status = "solver_error"
            solver_message = f"Unexpected solver exception: {exc}"

    solve_time_ms = (time.perf_counter() - t_start) * 1000.0

    # Independently verify RAW solver output BEFORE snapping near-integers!
    verification: VerificationReport = verify_solution(
        unit_costs=c,
        fixed_order_costs=k,
        holding_costs=h,
        shortage_penalties=p_pen,
        storage_volumes=v,
        moq=moq,
        max_supplier_qty=m_max,
        initial_inventory=i0,
        demands=demands,
        budgets=budgets,
        storage_capacities=storage,
        quantities=q_raw,
        ending_inventory=inv_raw,
        unmet_demand=u_raw,
        order_flags=y_raw,
        reported_objective=reported_obj,
        solver_status=solver_status,
        require_optimal_status=False,
        min_ending_inventory=problem.min_ending_inventory,
    )
    warnings.extend(verification.warnings)

    # Strictly certify optimality ONLY if solver proved optimality AND independent verifier passed!
    is_optimal = bool(solver_status == "optimal" and verification.passed)
    is_feasible = bool(solver_status in {"optimal", "feasible_suboptimal"} and verification.passed)

    if solver_status == "optimal" and not verification.passed:
        warnings.append(
            "CRITICAL: Solver reported optimal status, but independent verification failed; "
            "solution is NOT certified optimal."
        )

    product_ids = [p.product_id for p in products]
    product_names = [p.product_name for p in products]

    decisions: dict[str, Any] | None = None
    metrics: dict[str, Any] | None = None
    binding_constraints: dict[str, Any] | None = None
    schedule_rows: list[dict[str, Any]] = []

    if is_feasible and q_raw is not None and inv_raw is not None and u_raw is not None and y_raw is not None:
        # Clean integers only after raw values passed exact integrality check
        q_clean = np.rint(q_raw).astype(int)
        inv_clean = np.rint(inv_raw).astype(int)
        y_clean = np.rint(y_raw).astype(int)
        u_clean = np.where(np.abs(u_raw - np.rint(u_raw)) <= 1e-7, np.rint(u_raw), u_raw)
        u_clean = np.maximum(0.0, u_clean)

        binding_constraints = analyze_binding_constraints(
            products=products,
            budgets=budgets,
            storage=storage,
            quantities=q_clean,
            ending_inventory=inv_clean,
            order_flags=y_clean,
        )

        metrics = compute_inventory_metrics(
            product_ids=product_ids,
            product_names=product_names,
            unit_costs=c,
            fixed_order_costs=k,
            holding_costs=h,
            shortage_penalties=p_pen,
            storage_volumes=v,
            initial_inventory=i0,
            demands=demands,
            quantities=q_clean.astype(float),
            ending_inventory=inv_clean.astype(float),
            unmet_demand=u_clean.astype(float),
            order_flags=y_clean.astype(float),
            budgets=budgets,
            storage_capacities=storage,
            period_days=problem.period_days,
        )

        decisions = {
            "product_ids": product_ids,
            "product_names": product_names,
            "periods": list(range(1, n_periods + 1)),
            "purchase_quantities": q_clean.tolist(),
            "ending_inventory": inv_clean.tolist(),
            "unmet_demand": [[float(val) for val in row] for row in u_clean.tolist()],
            "order_placed": y_clean.tolist(),
        }

        for i, prod in enumerate(products):
            for t in range(n_periods):
                begin_inv = int(i0[i]) if t == 0 else int(inv_clean[i, t - 1])
                schedule_rows.append(
                    {
                        "product_id": prod.product_id,
                        "product_name": prod.product_name,
                        "period": t + 1,
                        "beginning_inventory": begin_inv,
                        "purchase_quantity": int(q_clean[i, t]),
                        "order_placed": bool(y_clean[i, t] == 1),
                        "forecast_demand": float(demands[i, t]),
                        "fulfilled_demand": float(demands[i, t] - u_clean[i, t]),
                        "unmet_demand": float(u_clean[i, t]),
                        "ending_inventory": int(inv_clean[i, t]),
                        "purchase_cost_ngn": float(c[i] * q_clean[i, t]),
                        "ordering_cost_ngn": float(k[i] * y_clean[i, t]),
                        "holding_cost_ngn": float(h[i] * inv_clean[i, t]),
                        "shortage_cost_ngn": float(p_pen[i] * u_clean[i, t]),
                    }
                )

    if is_optimal and metrics is not None:
        fr_str = (
            f"{metrics['service_and_demand']['fill_rate_pct']:.2f}%"
            if metrics["service_and_demand"]["fill_rate_pct"] is not None
            else "N/A"
        )
        bu_str = (
            f"{metrics['purchasing_and_resources']['budget_utilization_pct']:.2f}%"
            if metrics["purchasing_and_resources"]["budget_utilization_pct"] is not None
            else "N/A"
        )
        explanation = (
            f"HiGHS proved MILP optimality in {solve_time_ms:.2f} ms across {n_products} products and "
            f"{n_periods} periods ({n_vars} variables, {n_constraints} linear constraints), and all 8 independent "
            f"verification checks passed. Minimum total inventory cost Z* = NGN {metrics['costs']['total_inventory_cost']:,.2f} "
            f"(purchase expenditure NGN {metrics['costs']['purchase_expenditure']:,.2f} + inventory operating costs "
            f"NGN {metrics['costs']['inventory_operating_cost']:,.2f}). Achieved fill rate = {fr_str}, "
            f"budget utilization = {bu_str}. Replenishment q[i,t] is modeled as received within period t; "
            f"supplier lead-time exposure is captured separately via ROP and Safety Stock."
        )
    elif solver_status == "infeasible":
        explanation = (
            "The optimization model is mathematically INFEASIBLE: no integer plan satisfies all constraints. "
            + " ".join(infeasibility_reasons)
        )
    elif solver_status == "feasible_suboptimal":
        explanation = (
            f"The solver returned a FEASIBLE (NOT proven optimal) incumbent after {solve_time_ms:.2f} ms. "
            "Increase solver time_limit_sec to establish proven optimality."
        )
    else:
        explanation = f"Optimization did not produce a verified feasible solution (status='{solver_status}': {solver_message})."

    return {
        "solver": {
            "engine": "scipy.optimize.milp (HiGHS)",
            "status": solver_status,
            "raw_status_code": raw_status_code,
            "message": solver_message,
            "is_optimal": is_optimal,
            "is_feasible": is_feasible,
            "objective_value": verification.independent_objective if is_feasible else None,
            "solver_reported_objective": reported_obj,
            "mip_rel_gap_target": float(mip_rel_gap),
            "mip_gap_achieved": mip_gap_reported,
            "solve_time_ms": round(solve_time_ms, 3),
            "num_variables": n_vars,
            "num_constraints": n_constraints,
            "arrival_timing_mode": problem.arrival_timing.mode,
            "infeasibility_reasons": infeasibility_reasons,
        },
        "decisions": decisions,
        "schedule": schedule_rows,
        "metrics": metrics,
        "binding_constraints": binding_constraints,
        "verification": verification.to_dict(),
        "warnings": warnings,
        "explanation": explanation,
    }
