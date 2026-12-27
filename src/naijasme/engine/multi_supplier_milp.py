"""Module 07 Advanced Extension: Multi-Supplier Selection MILP Optimizer & 8-Point Verifier.

Allows multiple suppliers per product with supplier-specific unit purchase prices c[i,s],
fixed ordering costs K[i,s], supplier-product MOQs and max quantities, and optional
aggregate supplier capacities across all SKUs supplied by vendor s.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

from naijasme.config import (
    DEFAULT_PERIOD_DAYS,
    DEFAULT_SOLVER_TIME_LIMIT_SEC,
    INTEGRALITY_TOL,
    MIP_REL_GAP,
    NUMERICAL_TOL,
    OBJECTIVE_ABS_TOL,
    OBJECTIVE_REL_TOL,
)
from naijasme.engine.metrics import compute_inventory_metrics
from naijasme.engine.milp_optimizer import ProductSpec


@dataclass
class SupplierQuote:
    supplier_id: str
    supplier_name: str
    product_id: str
    unit_cost: float
    fixed_order_cost: float
    moq: int
    max_order_qty: int


@dataclass
class MultiSupplierProblem:
    products: list[ProductSpec]
    quotes: list[SupplierQuote]
    demands: np.ndarray  # shape (N, T)
    budgets: np.ndarray  # shape (T,)
    storage_capacities: np.ndarray  # shape (T,)
    supplier_aggregate_capacities: dict[str, int] | None = None
    period_days: float = DEFAULT_PERIOD_DAYS


def build_default_multi_supplier_quotes(
    products: Sequence[dict[str, Any]],
    suppliers: Sequence[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build realistic primary + competitive secondary supplier quotes for Nigerian SME SKUs."""
    sup_names = {s["supplier_id"]: s["business_name"] for s in (suppliers or [])}
    quotes: list[dict[str, Any]] = []
    for p in products:
        pid = p["product_id"]
        primary_sid = p.get("supplier_id") or "SUP-LAG-01"
        primary_name = p.get("supplier_name") or sup_names.get(primary_sid, "Primary Wholesale Distributor")
        c0 = float(p["unit_cost"])
        k0 = float(p["fixed_order_cost"])
        moq0 = int(p["moq"])
        max0 = int(p["max_supplier_qty"])

        # Quote 1: Primary regular vendor
        quotes.append(
            {
                "supplier_id": primary_sid,
                "supplier_name": primary_name,
                "product_id": pid,
                "unit_cost": c0,
                "fixed_order_cost": k0,
                "moq": moq0,
                "max_order_qty": max0,
            }
        )
        # Quote 2: Bulk discount secondary distributor (4% cheaper unit cost, higher MOQ & slightly higher delivery fee)
        quotes.append(
            {
                "supplier_id": "SUP-BULK-ALT",
                "supplier_name": "Lagos Bulk Commodity Exchange (Secondary Quote)",
                "product_id": pid,
                "unit_cost": round(c0 * 0.96, 2),
                "fixed_order_cost": round(k0 * 1.35, 2),
                "moq": max(moq0 + 30, int(round(moq0 * 1.8))),
                "max_order_qty": int(round(max0 * 1.25)),
            }
        )
    return quotes


def verify_multi_supplier_solution(
    *,
    problem: MultiSupplierProblem,
    q_edge: np.ndarray | None,
    y_edge: np.ndarray | None,
    inv: np.ndarray | None,
    u: np.ndarray | None,
    reported_objective: float | None,
    solver_status: str,
) -> dict[str, Any]:
    """Independent pure-NumPy 8-point verifier for the Multi-Supplier MILP."""
    checks = []
    status_ok = solver_status in {"optimal", "feasible_suboptimal"}
    checks.append({"name": "solver_status_check", "passed": status_ok, "max_violation": 0.0 if status_ok else 1.0, "tolerance": 0.0, "details": f"Status='{solver_status}'."})
    if q_edge is None or y_edge is None or inv is None or u is None:
        return {"passed": False, "independent_objective": None, "checks": checks}

    n_products, n_periods = problem.demands.shape
    prod_idx = {p.product_id: i for i, p in enumerate(problem.products)}
    n_edges = len(problem.quotes)

    c_e = np.array([qt.unit_cost for qt in problem.quotes], dtype=float)
    k_e = np.array([qt.fixed_order_cost for qt in problem.quotes], dtype=float)
    moq_e = np.array([qt.moq for qt in problem.quotes], dtype=float)
    max_e = np.array([qt.max_order_qty for qt in problem.quotes], dtype=float)
    h_i = np.array([p.holding_cost_per_period for p in problem.products], dtype=float)
    p_i = np.array([p.shortage_penalty for p in problem.products], dtype=float)
    v_i = np.array([p.storage_volume for p in problem.products], dtype=float)
    i0 = np.array([p.initial_inventory for p in problem.products], dtype=float)

    indep_obj = float(
        np.sum(c_e[:, None] * q_edge + k_e[:, None] * y_edge)
        + np.sum(h_i[:, None] * inv + p_i[:, None] * u)
    )
    obj_diff = abs(indep_obj - float(reported_objective)) if reported_objective is not None else 0.0
    obj_tol = max(OBJECTIVE_ABS_TOL, OBJECTIVE_REL_TOL * max(1.0, abs(indep_obj)))
    checks.append({"name": "independent_objective_recalculation", "passed": obj_diff <= obj_tol, "max_violation": obj_diff, "tolerance": obj_tol, "details": f"Independent Z={indep_obj:,.2f}, |diff|={obj_diff:.2e}."})

    # Aggregate q by product
    q_prod = np.zeros((n_products, n_periods), dtype=float)
    for e_idx, qt in enumerate(problem.quotes):
        q_prod[prod_idx[qt.product_id]] += q_edge[e_idx]

    prev_inv = np.zeros_like(inv)
    prev_inv[:, 0] = i0
    if n_periods > 1:
        prev_inv[:, 1:] = inv[:, :-1]
    bal_viol = float(np.max(np.abs(inv - (prev_inv + q_prod - problem.demands + u))))
    checks.append({"name": "inventory_balance_conservation", "passed": bal_viol <= NUMERICAL_TOL, "max_violation": bal_viol, "tolerance": NUMERICAL_TOL, "details": f"Max balance residual={bal_viol:.2e}."})

    bud_viol = float(np.max(np.maximum(0.0, np.sum(c_e[:, None] * q_edge, axis=0) - problem.budgets)))
    checks.append({"name": "purchasing_budget_constraint", "passed": bud_viol <= NUMERICAL_TOL, "max_violation": bud_viol, "tolerance": NUMERICAL_TOL, "details": f"Max budget excess={bud_viol:.2e}."})

    stor_viol = float(np.max(np.maximum(0.0, np.sum(v_i[:, None] * inv, axis=0) - problem.storage_capacities)))
    checks.append({"name": "storage_capacity_constraint", "passed": stor_viol <= NUMERICAL_TOL, "max_violation": stor_viol, "tolerance": NUMERICAL_TOL, "details": f"Max storage excess={stor_viol:.2e}."})

    sup_viol = float(
        max(
            np.max(np.maximum(0.0, q_edge - max_e[:, None] * y_edge)) if n_edges else 0.0,
            np.max(np.maximum(0.0, moq_e[:, None] * y_edge - q_edge)) if n_edges else 0.0,
        )
    )
    if problem.supplier_aggregate_capacities:
        for sid, cap in problem.supplier_aggregate_capacities.items():
            e_indices = [idx for idx, qt in enumerate(problem.quotes) if qt.supplier_id == sid]
            if e_indices:
                agg_excess = float(np.max(np.maximum(0.0, np.sum(q_edge[e_indices], axis=0) - float(cap))))
                sup_viol = max(sup_viol, agg_excess)
    checks.append({"name": "supplier_quotes_moq_and_capacity", "passed": sup_viol <= NUMERICAL_TOL, "max_violation": sup_viol, "tolerance": NUMERICAL_TOL, "details": f"Max supplier/MOQ/cap violation={sup_viol:.2e}."})

    int_viol = float(
        max(
            np.max(np.abs(q_edge - np.round(q_edge))) if n_edges else 0.0,
            np.max(np.abs(inv - np.round(inv))),
            np.max(np.minimum(np.abs(y_edge), np.abs(y_edge - 1.0))) if n_edges else 0.0,
        )
    )
    checks.append({"name": "integrality_and_binarity", "passed": int_viol <= INTEGRALITY_TOL, "max_violation": int_viol, "tolerance": INTEGRALITY_TOL, "details": f"Max integrality error={int_viol:.2e}."})

    bound_viol = float(
        max(
            np.max(np.maximum(0.0, -q_edge)) if n_edges else 0.0,
            np.max(np.maximum(0.0, -inv)),
            np.max(np.maximum(0.0, -u)),
            np.max(np.maximum(0.0, u - problem.demands)),
        )
    )
    checks.append({"name": "variable_bounds_and_unmet_limits", "passed": bound_viol <= NUMERICAL_TOL, "max_violation": bound_viol, "tolerance": NUMERICAL_TOL, "details": f"Max bound violation={bound_viol:.2e}."})

    return {
        "passed": all(c["passed"] for c in checks),
        "independent_objective": indep_obj,
        "reported_objective": reported_objective,
        "objective_discrepancy": obj_diff,
        "checks": checks,
    }


def solve_multi_supplier_milp(
    problem: MultiSupplierProblem,
    time_limit_sec: float = DEFAULT_SOLVER_TIME_LIMIT_SEC,
    mip_rel_gap: float = MIP_REL_GAP,
) -> dict[str, Any]:
    """Solve the Multi-Supplier Selection MILP using scipy.optimize.milp (HiGHS)."""
    t0 = time.perf_counter()
    if not problem.products:
        raise ValueError("At least one product is required.")
    if not problem.quotes:
        raise ValueError("At least one supplier quote is required.")

    n_products, n_periods = problem.demands.shape
    prod_idx = {p.product_id: i for i, p in enumerate(problem.products)}
    for qt in problem.quotes:
        if qt.product_id not in prod_idx:
            raise ValueError(f"Quote references unknown product_id '{qt.product_id}'.")

    n_edges = len(problem.quotes)
    et = n_edges * n_periods
    nt = n_products * n_periods
    n_vars = 2 * et + 2 * nt  # [q_edge (et), y_edge (et), I (nt), u (nt)]

    def iq(e: int, t: int) -> int:
        return e * n_periods + t

    def iy(e: int, t: int) -> int:
        return et + e * n_periods + t

    def ii(i: int, t: int) -> int:
        return 2 * et + i * n_periods + t

    def iu(i: int, t: int) -> int:
        return 2 * et + nt + i * n_periods + t

    obj = np.zeros(n_vars, dtype=float)
    lb = np.zeros(n_vars, dtype=float)
    ub = np.zeros(n_vars, dtype=float)
    integrality = np.zeros(n_vars, dtype=int)

    q_up = np.zeros((n_edges, n_periods), dtype=float)
    for e, qt in enumerate(problem.quotes):
        for t in range(n_periods):
            cap_b = math.floor(problem.budgets[t] / qt.unit_cost + 1e-9) if qt.unit_cost > 0 else qt.max_order_qty
            q_up[e, t] = max(0.0, float(min(qt.max_order_qty, cap_b)))
            obj[iq(e, t)] = qt.unit_cost
            ub[iq(e, t)] = q_up[e, t]
            integrality[iq(e, t)] = 1

            obj[iy(e, t)] = qt.fixed_order_cost
            ub[iy(e, t)] = 1.0
            integrality[iy(e, t)] = 1

    # Product upper bounds
    prod_q_up = np.zeros((n_products, n_periods), dtype=float)
    for e, qt in enumerate(problem.quotes):
        prod_q_up[prod_idx[qt.product_id]] += q_up[e]
    cum_prod_q = np.cumsum(prod_q_up, axis=1)

    for i, prod in enumerate(problem.products):
        for t in range(n_periods):
            obj[ii(i, t)] = prod.holding_cost_per_period
            supply_cap = float(prod.initial_inventory + cum_prod_q[i, t])
            stor_cap = float(max(0, math.floor(problem.storage_capacities[t] / prod.storage_volume + 1e-9))) if prod.storage_volume > 0 else supply_cap
            ub[ii(i, t)] = min(supply_cap, stor_cap)
            integrality[ii(i, t)] = 1

            obj[iu(i, t)] = prod.shortage_penalty
            ub[iu(i, t)] = float(problem.demands[i, t])
            integrality[iu(i, t)] = 0

    rows: list[int] = []
    cols: list[int] = []
    vals: list[float] = []
    clb: list[float] = []
    cub: list[float] = []
    r = 0

    def add(row: int, col: int, val: float) -> None:
        if val != 0.0:
            rows.append(row)
            cols.append(col)
            vals.append(val)

    # 1. Inventory balance
    edges_by_prod: dict[int, list[int]] = {i: [] for i in range(n_products)}
    for e, qt in enumerate(problem.quotes):
        edges_by_prod[prod_idx[qt.product_id]].append(e)

    for i, prod in enumerate(problem.products):
        for t in range(n_periods):
            add(r, ii(i, t), 1.0)
            if t > 0:
                add(r, ii(i, t - 1), -1.0)
            for e in edges_by_prod[i]:
                add(r, iq(e, t), -1.0)
            add(r, iu(i, t), -1.0)
            rhs = float(prod.initial_inventory - problem.demands[i, t]) if t == 0 else float(-problem.demands[i, t])
            clb.append(rhs)
            cub.append(rhs)
            r += 1

    # 2. Purchasing budget
    for t in range(n_periods):
        for e, qt in enumerate(problem.quotes):
            add(r, iq(e, t), qt.unit_cost)
        clb.append(-np.inf)
        cub.append(float(problem.budgets[t]))
        r += 1

    # 3. Storage capacity
    for t in range(n_periods):
        for i, prod in enumerate(problem.products):
            add(r, ii(i, t), prod.storage_volume)
        clb.append(-np.inf)
        cub.append(float(problem.storage_capacities[t]))
        r += 1

    # 4 & 5. Supplier-quote max and MOQ
    for e, qt in enumerate(problem.quotes):
        for t in range(n_periods):
            add(r, iq(e, t), 1.0)
            add(r, iy(e, t), -float(q_up[e, t]))
            clb.append(-np.inf)
            cub.append(0.0)
            r += 1

            add(r, iy(e, t), float(qt.moq))
            add(r, iq(e, t), -1.0)
            clb.append(-np.inf)
            cub.append(0.0)
            r += 1

    # 6. Optional aggregate supplier capacity across all SKUs from supplier s
    if problem.supplier_aggregate_capacities:
        for sid, cap in problem.supplier_aggregate_capacities.items():
            e_list = [e for e, qt in enumerate(problem.quotes) if qt.supplier_id == sid]
            if not e_list:
                continue
            for t in range(n_periods):
                for e in e_list:
                    add(r, iq(e, t), 1.0)
                clb.append(-np.inf)
                cub.append(float(cap))
                r += 1

    a_mat = csc_matrix((vals, (rows, cols)), shape=(r, n_vars))
    res = milp(
        c=obj,
        integrality=integrality,
        bounds=Bounds(lb=lb, ub=ub),
        constraints=LinearConstraint(a_mat, lb=clb, ub=cub),
        options={"time_limit": float(time_limit_sec), "mip_rel_gap": float(mip_rel_gap)},
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    status_map = {0: "optimal", 1: "feasible_suboptimal", 2: "infeasible", 3: "unbounded"}
    solver_status = status_map.get(int(res.status), "solver_error")
    if solver_status == "feasible_suboptimal" and res.x is None:
        solver_status = "solver_error"

    q_raw = y_raw = inv_raw = u_raw = None
    if res.x is not None:
        x = np.asarray(res.x, dtype=float)
        q_raw = x[0:et].reshape((n_edges, n_periods))
        y_raw = x[et : 2 * et].reshape((n_edges, n_periods))
        inv_raw = x[2 * et : 2 * et + nt].reshape((n_products, n_periods))
        u_raw = x[2 * et + nt :].reshape((n_products, n_periods))

    ver = verify_multi_supplier_solution(
        problem=problem,
        q_edge=q_raw,
        y_edge=y_raw,
        inv=inv_raw,
        u=u_raw,
        reported_objective=float(res.fun) if res.fun is not None else None,
        solver_status=solver_status,
    )
    is_optimal = bool(solver_status == "optimal" and ver["passed"])
    is_feasible = bool(solver_status in {"optimal", "feasible_suboptimal"} and ver["passed"])

    supplier_selections: list[dict[str, Any]] = []
    supplier_summary: dict[str, dict[str, Any]] = {}
    total_purchase = total_ordering = total_holding = total_shortage = 0.0
    fill_rate = None
    budget_util = None

    if is_feasible and q_raw is not None and y_raw is not None and inv_raw is not None and u_raw is not None:
        q_c = np.rint(q_raw).astype(int)
        y_c = np.rint(y_raw).astype(int)
        inv_c = np.rint(inv_raw).astype(int)
        u_c = np.maximum(0.0, np.where(np.abs(u_raw - np.rint(u_raw)) <= 1e-7, np.rint(u_raw), u_raw))

        for e, qt in enumerate(problem.quotes):
            tot_q_e = int(np.sum(q_c[e]))
            tot_ord_e = int(np.sum(y_c[e]))
            spend_e = float(tot_q_e * qt.unit_cost)
            ord_cost_e = float(tot_ord_e * qt.fixed_order_cost)
            total_purchase += spend_e
            total_ordering += ord_cost_e
            if tot_q_e > 0:
                supplier_selections.append(
                    {
                        "product_id": qt.product_id,
                        "product_name": problem.products[prod_idx[qt.product_id]].product_name,
                        "supplier_id": qt.supplier_id,
                        "supplier_name": qt.supplier_name,
                        "unit_cost_ngn": qt.unit_cost,
                        "quantities_by_period": q_c[e].tolist(),
                        "total_purchased_units": tot_q_e,
                        "orders_placed": tot_ord_e,
                        "purchase_spend_ngn": round(spend_e, 2),
                        "ordering_cost_ngn": round(ord_cost_e, 2),
                    }
                )
                s_acc = supplier_summary.setdefault(
                    qt.supplier_id,
                    {"supplier_id": qt.supplier_id, "supplier_name": qt.supplier_name, "total_units": 0, "total_orders": 0, "total_spend_ngn": 0.0},
                )
                s_acc["total_units"] += tot_q_e
                s_acc["total_orders"] += tot_ord_e
                s_acc["total_spend_ngn"] = round(s_acc["total_spend_ngn"] + spend_e, 2)

        h_arr = np.array([p.holding_cost_per_period for p in problem.products])
        p_arr = np.array([p.shortage_penalty for p in problem.products])
        total_holding = float(np.sum(h_arr[:, None] * inv_c))
        total_shortage = float(np.sum(p_arr[:, None] * u_c))
        tot_d = float(np.sum(problem.demands))
        tot_u = float(np.sum(u_c))
        fill_rate = ((tot_d - tot_u) / tot_d * 100.0) if tot_d > 0 else None
        tot_b = float(np.sum(problem.budgets))
        budget_util = (total_purchase / tot_b * 100.0) if tot_b > 0 else None

    return {
        "solver": {
            "engine": "scipy.optimize.milp (HiGHS — Multi-Supplier Extension)",
            "status": solver_status,
            "is_optimal": is_optimal,
            "is_feasible": is_feasible,
            "objective_value": ver["independent_objective"] if is_feasible else None,
            "mip_gap_achieved": float(res.mip_gap) if hasattr(res, "mip_gap") and res.mip_gap is not None else None,
            "solve_time_ms": round(elapsed_ms, 2),
            "num_variables": n_vars,
            "num_constraints": r,
            "num_supplier_quotes": n_edges,
        },
        "costs": {
            "purchase_expenditure": round(total_purchase, 2),
            "ordering_cost": round(total_ordering, 2),
            "holding_cost": round(total_holding, 2),
            "unmet_demand_cost": round(total_shortage, 2),
            "total_inventory_cost": ver["independent_objective"] if is_feasible else None,
        },
        "kpis": {
            "fill_rate_pct": round(fill_rate, 2) if fill_rate is not None else None,
            "budget_utilization_pct": round(budget_util, 2) if budget_util is not None else None,
            "remaining_budget_ngn": round(float(np.sum(problem.budgets)) - total_purchase, 2) if is_feasible else None,
        },
        "supplier_selections": supplier_selections,
        "supplier_allocation_summary": list(supplier_summary.values()),
        "verification": ver,
        "explanation": (
            f"Multi-supplier MILP evaluated {n_edges} vendor quotes across {n_products} SKUs and {n_periods} periods "
            f"in {elapsed_ms:.1f} ms (status={solver_status}, verified={ver['passed']}). "
            + (
                f"Optimal total cost Z* = NGN {ver['independent_objective']:,.2f} across {len(supplier_summary)} active vendor(s)."
                if is_feasible
                else "No feasible multi-supplier schedule exists under current constraints."
            )
        ),
    }
