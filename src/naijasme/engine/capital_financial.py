"""Modules 08 & 14: Capital Allocation & Cost/Financial Decision Intelligence Engines.

Turns MILP and baseline outputs into executive Naira-level financial justification:
- Module 08 (Capital Allocation): Marginal Naira return ranking (p-c)/c, budget efficiency
  frontier across capital tiers, marginal cost reduction per incremental NGN 1,000,
  and an interactive instant single-period cash allocator.
- Module 14 (Cost & Financial Analysis): Revenue-COGS-Gross Margin-Operating Cost-Net
  Contribution bridge, ABC Pareto classification, Days Inventory Outstanding (DIO),
  and per-period working-capital cash outflow schedule.
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np

from naijasme.config import DAYS_PER_YEAR, DEFAULT_SERVICE_LEVEL
from naijasme.engine.metrics import safe_ratio
from naijasme.engine.milp_optimizer import OptimizationProblem, solve_inventory_milp
from naijasme.engine.scenarios import clone_and_modify_problem


def analyze_capital_allocation(
    problem: OptimizationProblem,
    *,
    budget_multipliers: Sequence[float] | None = None,
    instant_cash_ngn: float | None = None,
    service_level: float = DEFAULT_SERVICE_LEVEL,
) -> dict[str, Any]:
    """Compute MILP-driven product capital allocation, Capital Reduction & Increase simulator, and instant cash plan.

    Every capital allocation decision is computed strictly by the multi-product integer MILP solver
    rather than arbitrary heuristic rankings. Analytical (p-c)/c economic ratios are provided separately
    as explanatory context.
    """
    tiers = list(budget_multipliers) if budget_multipliers else [0.70, 0.80, 0.90, 1.00, 1.10, 1.20, 1.30]

    # 1. Analytical Marginal Return per Naira Context (reference only; MILP governs actual allocation)
    sku_priority = []
    for i, p in enumerate(problem.products):
        net_saving_per_unit = p.shortage_penalty - p.unit_cost
        roi_per_ngn, roi_st = safe_ratio(net_saving_per_unit, p.unit_cost, "undefined_zero_cost")
        gross_margin_unit = (p.retail_price - p.unit_cost) if p.retail_price is not None else None
        gross_margin_pct = (
            ((p.retail_price - p.unit_cost) / p.retail_price) * 100.0
            if (p.retail_price is not None and p.retail_price > 0)
            else None
        )
        total_d = float(np.sum(problem.demands[i]))
        max_capital_needed = max(0.0, (total_d - p.initial_inventory) * p.unit_cost)
        sku_priority.append(
            {
                "product_id": p.product_id,
                "product_name": p.product_name,
                "unit_cost_ngn": p.unit_cost,
                "shortage_penalty_ngn": p.shortage_penalty,
                "net_shortage_saving_per_unit": round(net_saving_per_unit, 2),
                "marginal_saving_per_ngn": round(roi_per_ngn, 4) if roi_per_ngn is not None else None,
                "marginal_saving_status": roi_st,
                "gross_margin_per_unit": round(gross_margin_unit, 2) if gross_margin_unit is not None else None,
                "gross_margin_pct": round(gross_margin_pct, 2) if gross_margin_pct is not None else None,
                "horizon_demand_units": total_d,
                "net_capital_to_cover_demand_ngn": round(max_capital_needed, 2),
            }
        )

    sku_priority.sort(
        key=lambda r: -(r["marginal_saving_per_ngn"] if r["marginal_saving_per_ngn"] is not None else -1e9)
    )
    for rank, row in enumerate(sku_priority, start=1):
        row["capital_priority_rank"] = rank

    # 2. Multi-Tier Capital Reduction (-30/-20/-10%) & Capital Increase (+10/+20/+30%) Simulator
    frontier: list[dict[str, Any]] = []
    baseline_res: dict[str, Any] | None = None
    prev_budget = None
    prev_cost = None
    for mult in tiers:
        mult_f = float(mult)
        mod_prob = clone_and_modify_problem(problem, budget_multiplier=mult_f)
        res = solve_inventory_milp(mod_prob)
        if abs(mult_f - 1.0) < 1e-9:
            baseline_res = res
        om = res.get("metrics")
        tot_bud = float(np.sum(mod_prob.budgets))
        tot_cost = om["costs"]["total_inventory_cost"] if om else None
        spend = om["costs"]["purchase_expenditure"] if om else None
        rem_bud = (tot_bud - spend) if spend is not None else None
        fulfilled = om["service_and_demand"]["fulfilled_units"] if om else None
        unmet = om["service_and_demand"]["stockout_units"] if om else None

        marginal_saving_per_1k = None
        if (
            prev_budget is not None
            and prev_cost is not None
            and tot_cost is not None
            and (tot_bud - prev_budget) > 1e-6
        ):
            marginal_saving_per_1k = ((prev_cost - tot_cost) / (tot_bud - prev_budget)) * 1000.0

        units_per_10k = None
        if fulfilled is not None and spend is not None and spend > 1e-6:
            units_per_10k = (fulfilled / spend) * 10000.0

        per_sku_alloc: dict[str, float] = {}
        per_sku_share: dict[str, float] = {}
        if om:
            for r in om["per_product"]:
                pid = r["product_id"]
                p_spend = float(r["purchase_expenditure"])
                per_sku_alloc[pid] = round(p_spend, 2)
                per_sku_share[pid] = round((p_spend / spend) * 100.0, 2) if (spend and spend > 1e-9) else 0.0

        delta_pct = round((mult_f - 1.0) * 100.0, 1)
        direction = "baseline" if abs(mult_f - 1.0) < 1e-9 else ("reduction" if mult_f < 1.0 else "increase")
        label = "Baseline (100%)" if direction == "baseline" else f"{mult_f * 100:.0f}% ({delta_pct:+.0f}%)"

        frontier.append(
            {
                "budget_multiplier": mult_f,
                "delta_pct": delta_pct,
                "direction": direction,
                "label": label,
                "total_budget_ngn": round(tot_bud, 2),
                "solver_status": res["solver"]["status"],
                "is_optimal": res["solver"]["is_optimal"],
                "verification_passed": res["verification"]["passed"],
                "total_inventory_cost": tot_cost,
                "purchase_expenditure": spend,
                "remaining_budget_ngn": round(rem_bud, 2) if rem_bud is not None else None,
                "shortage_cost": om["costs"]["unmet_demand_cost"] if om else None,
                "fill_rate_pct": om["service_and_demand"]["fill_rate_pct"] if om else None,
                "fulfilled_units": fulfilled,
                "unmet_units": unmet,
                "budget_utilization_pct": (
                    om["purchasing_and_resources"]["budget_utilization_pct"] if om else None
                ),
                "demand_fulfilled_per_10k_ngn": round(units_per_10k, 3) if units_per_10k is not None else None,
                "marginal_cost_saved_per_1000_ngn": (
                    round(marginal_saving_per_1k, 2) if marginal_saving_per_1k is not None else None
                ),
                "per_sku_allocated_ngn": per_sku_alloc,
                "per_sku_share_pct": per_sku_share,
                "binding_constraints": (
                    res.get("binding_constraints", {}).get("active_constraint_types", [])
                    if res.get("binding_constraints")
                    else []
                ),
            }
        )
        if tot_cost is not None:
            prev_budget = tot_bud
            prev_cost = tot_cost

    # Solve baseline 1.00x if it wasn't included in custom budget_multipliers
    if baseline_res is None:
        baseline_res = solve_inventory_milp(problem)

    base_om = baseline_res.get("metrics")
    base_cost_ref = base_om["costs"]["total_inventory_cost"] if base_om else None
    base_fr_ref = base_om["service_and_demand"]["fill_rate_pct"] if base_om else None

    for row in frontier:
        row["cost_delta_vs_baseline_ngn"] = (
            round(row["total_inventory_cost"] - base_cost_ref, 2)
            if (row["total_inventory_cost"] is not None and base_cost_ref is not None)
            else None
        )
        row["fill_rate_delta_vs_baseline_pp"] = (
            round(row["fill_rate_pct"] - base_fr_ref, 2)
            if (row["fill_rate_pct"] is not None and base_fr_ref is not None)
            else None
        )

    # 3. MILP-Optimal Multi-Period Product-Level Capital Allocation (Baseline 1.00x)
    milp_product_allocation: list[dict[str, Any]] = []
    milp_summary: dict[str, Any] = {
        "available": False,
        "solver_status": baseline_res["solver"]["status"],
        "is_optimal": baseline_res["solver"]["is_optimal"],
        "verification_passed": baseline_res["verification"]["passed"],
        "methodology_note": (
            "Capital allocations are strictly determined by the multi-product Mixed-Integer Linear Program "
            "(subject to budget, storage, MOQ, and supplier capacity constraints), not arbitrary heuristics."
        ),
    }
    if base_om:
        tot_avail = float(base_om["purchasing_and_resources"]["total_available_budget"])
        tot_spend = float(base_om["costs"]["purchase_expenditure"])
        rem_cap = float(base_om["purchasing_and_resources"]["total_remaining_budget"])
        for row in base_om["per_product"]:
            alloc_ngn = float(row["purchase_expenditure"])
            share_spend, _ = safe_ratio(alloc_ngn, tot_spend, "zero_spend", scale=100.0)
            share_bud, _ = safe_ratio(alloc_ngn, tot_avail, "zero_budget", scale=100.0)
            milp_product_allocation.append(
                {
                    "product_id": row["product_id"],
                    "product_name": row["product_name"],
                    "recommended_qty": int(round(row["total_purchased"])),
                    "allocated_capital_ngn": round(alloc_ngn, 2),
                    "allocation_share_of_spend_pct": round(share_spend, 2) if share_spend is not None else 0.0,
                    "allocation_share_of_budget_pct": round(share_bud, 2) if share_bud is not None else 0.0,
                    "total_demand_units": float(row["total_demand"]),
                    "fulfilled_units": float(row["fulfilled_units"]),
                    "expected_demand_coverage_pct": row["fill_rate_pct"],
                    "expected_shortage_units": float(row["unmet_demand"]),
                    "expected_shortage_exposure_ngn": round(float(row["unmet_demand_cost"]), 2),
                    "orders_placed": int(row["orders_placed"]),
                }
            )
        milp_product_allocation.sort(key=lambda r: (-r["allocated_capital_ngn"], -(r["expected_demand_coverage_pct"] or 0.0)))
        for idx, item in enumerate(milp_product_allocation, start=1):
            item["milp_priority_rank"] = idx

        milp_summary.update(
            {
                "available": True,
                "total_available_budget_ngn": round(tot_avail, 2),
                "total_allocated_capital_ngn": round(tot_spend, 2),
                "remaining_capital_ngn": round(rem_cap, 2),
                "budget_utilization_pct": base_om["purchasing_and_resources"]["budget_utilization_pct"],
                "overall_demand_coverage_pct": base_om["service_and_demand"]["fill_rate_pct"],
                "total_shortage_units": base_om["service_and_demand"]["stockout_units"],
                "total_shortage_exposure_ngn": round(float(base_om["costs"]["unmet_demand_cost"]), 2),
                "total_inventory_cost_ngn": round(float(base_om["costs"]["total_inventory_cost"]), 2),
                "per_period_budget_allocation": base_om["purchasing_and_resources"]["budget_utilization_by_period"],
                "binding_constraints": baseline_res.get("binding_constraints"),
            }
        )

    # 4. Optional Instant Single-Period Cash Allocation ("I have NGN X cash today")
    instant_plan = None
    if instant_cash_ngn is not None and instant_cash_ngn >= 0.0:
        one_period_prob = OptimizationProblem(
            products=list(problem.products),
            demands=problem.demands[:, :1].copy(),
            budgets=np.array([float(instant_cash_ngn)], dtype=float),
            storage_capacities=problem.storage_capacities[:1].copy(),
            period_days=problem.period_days,
        )
        one_res = solve_inventory_milp(one_period_prob)
        om1 = one_res.get("metrics")
        alloc_rows = []
        if om1 and one_res.get("decisions"):
            q1 = one_res["decisions"]["purchase_quantities"]
            u1 = one_res["decisions"]["unmet_demand"]
            for idx, prod in enumerate(problem.products):
                spend_i = float(q1[idx][0] * prod.unit_cost)
                share, _ = safe_ratio(spend_i, float(instant_cash_ngn), "zero_cash", scale=100.0)
                d_p1 = float(problem.demands[idx, 0])
                u_p1 = float(u1[idx][0])
                cov_pct = ((d_p1 - u_p1) / d_p1 * 100.0) if d_p1 > 0 else 100.0
                alloc_rows.append(
                    {
                        "product_id": prod.product_id,
                        "product_name": prod.product_name,
                        "recommended_qty": int(q1[idx][0]),
                        "allocated_cash_ngn": spend_i,
                        "cash_share_pct": round(share, 2) if share is not None else 0.0,
                        "period_1_demand": d_p1,
                        "expected_coverage_pct": round(cov_pct, 2),
                        "projected_unmet": u_p1,
                        "shortage_exposure_ngn": round(u_p1 * prod.shortage_penalty, 2),
                    }
                )
        instant_plan = {
            "available_cash_ngn": float(instant_cash_ngn),
            "solver_status": one_res["solver"]["status"],
            "is_optimal": one_res["solver"]["is_optimal"],
            "verification_passed": one_res["verification"]["passed"],
            "total_allocated_ngn": om1["costs"]["purchase_expenditure"] if om1 else 0.0,
            "unspent_cash_ngn": (
                float(instant_cash_ngn) - om1["costs"]["purchase_expenditure"] if om1 else float(instant_cash_ngn)
            ),
            "fill_rate_pct": om1["service_and_demand"]["fill_rate_pct"] if om1 else None,
            "binding_constraints": one_res.get("binding_constraints"),
            "allocations": alloc_rows,
        }

    return {
        "milp_allocation_summary": milp_summary,
        "milp_product_allocation": milp_product_allocation,
        "sku_capital_priority": sku_priority,
        "efficiency_frontier": frontier,
        "instant_cash_allocation": instant_plan,
        "explanation": (
            f"Computed MILP-optimal working-capital allocation across {len(problem.products)} SKUs "
            f"(allocating NGN {milp_summary.get('total_allocated_capital_ngn', 0.0):,.2f} of "
            f"NGN {milp_summary.get('total_available_budget_ngn', 0.0):,.2f}, leaving "
            f"NGN {milp_summary.get('remaining_capital_ngn', 0.0):,.2f} unspent) and evaluated "
            f"{len(frontier)} capital reduction & increase tiers via live HiGHS MILP solves."
        ),
    }


def analyze_financial_performance(
    problem: OptimizationProblem,
    opt_result: dict[str, Any],
    base_result: dict[str, Any] | None = None,
    *,
    products_raw: Sequence[dict[str, Any]] | None = None,
    suppliers: Sequence[dict[str, Any]] | None = None,
    deliveries: Sequence[dict[str, Any]] | None = None,
    scenarios_summary: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build explicit Objective-vs-Accounting-vs-Cash reconciliation, Category/Supplier/SKU costs,
    Carrying-Cost analysis, Valuation Bridge, Price Variation, Scenario Costs, ABC Pareto & DIO."""
    om = opt_result.get("metrics")
    bm = base_result.get("metrics") if base_result else None

    if not om:
        return {
            "available": False,
            "reason": "Financial analysis requires a feasible optimization solution.",
        }

    raw_by_id = {p["product_id"]: p for p in (products_raw or [])}
    sup_by_id = {s["supplier_id"]: s for s in (suppliers or [])}

    # 1. Revenue, COGS, Gross Profit, Accounting Operating Profit & MILP Objective Reconciliation
    def _profit_summary(metrics_dict: dict[str, Any]) -> dict[str, Any]:
        prod_map = {p.product_id: p for p in problem.products}
        total_rev = 0.0
        missing_retail = False
        per_sku_fin = []
        for row in metrics_dict["per_product"]:
            spec = prod_map[row["product_id"]]
            raw_p = raw_by_id.get(row["product_id"], {})
            r_price = spec.retail_price if spec.retail_price is not None else (spec.unit_cost * 1.20)
            if spec.retail_price is None:
                missing_retail = True
            rev = float(row["fulfilled_units"] * r_price)
            cogs = float(row["fulfilled_units"] * spec.unit_cost)
            gross_profit = rev - cogs
            cash_operating = float(row["ordering_cost"] + row["holding_cost"])
            economic_operating = float(row["ordering_cost"] + row["holding_cost"] + row["unmet_demand_cost"])
            accounting_op_profit = gross_profit - cash_operating
            net_contrib = gross_profit - economic_operating
            total_rev += rev
            per_sku_fin.append(
                {
                    "product_id": spec.product_id,
                    "product_name": spec.product_name,
                    "category": raw_p.get("category", "General Staples"),
                    "supplier_id": raw_p.get("supplier_id", ""),
                    "supplier_name": raw_p.get("supplier_name", "Primary Distributor"),
                    "retail_price_ngn": r_price,
                    "fulfilled_units": row["fulfilled_units"],
                    "revenue_ngn": round(rev, 2),
                    "cogs_ngn": round(cogs, 2),
                    "gross_profit_ngn": round(gross_profit, 2),
                    "purchase_expenditure_ngn": round(float(row["purchase_expenditure"]), 2),
                    "ordering_cost_ngn": round(float(row["ordering_cost"]), 2),
                    "holding_cost_ngn": round(float(row["holding_cost"]), 2),
                    "shortage_penalty_ngn": round(float(row["unmet_demand_cost"]), 2),
                    "total_milp_cost_ngn": round(float(row["total_cost"]), 2),
                    "operating_cost_ngn": round(economic_operating, 2),
                    "accounting_operating_profit_ngn": round(accounting_op_profit, 2),
                    "net_contribution_ngn": round(net_contrib, 2),
                    "holding_to_cogs_pct": round((row["holding_cost"] / cogs) * 100.0, 3) if cogs > 0 else None,
                }
            )
        tot_cogs = float(metrics_dict["efficiency"]["cogs"])
        tot_gross = total_rev - tot_cogs
        tot_ord = float(metrics_dict["costs"]["ordering_cost"])
        tot_hold = float(metrics_dict["costs"]["holding_cost"])
        tot_short = float(metrics_dict["costs"]["unmet_demand_cost"])
        tot_oper = float(metrics_dict["costs"]["inventory_operating_cost"])
        accounting_profit = tot_gross - (tot_ord + tot_hold)
        net_contrib_tot = tot_gross - tot_oper
        gross_margin_pct, _ = safe_ratio(tot_gross, total_rev, "zero_revenue", scale=100.0)
        horizon_days = float(metrics_dict["efficiency"]["horizon_days"])
        avg_inv_val = float(metrics_dict["efficiency"]["average_inventory_value"])
        dio, dio_st = safe_ratio(avg_inv_val * horizon_days, tot_cogs, "undefined_zero_cogs")
        return {
            "estimated_revenue_ngn": round(total_rev, 2),
            "cogs_ngn": round(tot_cogs, 2),
            "gross_profit_ngn": round(tot_gross, 2),
            "gross_margin_pct": round(gross_margin_pct, 2) if gross_margin_pct is not None else None,
            "cash_operating_cost_ngn": round(tot_ord + tot_hold, 2),
            "non_cash_shortage_penalty_ngn": round(tot_short, 2),
            "inventory_operating_cost_ngn": round(tot_oper, 2),
            "accounting_operating_profit_ngn": round(accounting_profit, 2),
            "net_contribution_ngn": round(net_contrib_tot, 2),
            "purchase_cash_outflow_ngn": round(float(metrics_dict["costs"]["purchase_expenditure"]), 2),
            "total_cash_outflow_ngn": round(float(metrics_dict["costs"]["purchase_expenditure"]) + tot_ord, 2),
            "milp_objective_value_ngn": round(float(metrics_dict["costs"]["total_inventory_cost"]), 2),
            "days_inventory_outstanding": round(dio, 2) if dio is not None else None,
            "dio_status": dio_st,
            "used_fallback_retail_markup": missing_retail,
            "per_sku": per_sku_fin,
        }

    opt_fin = _profit_summary(om)
    base_fin = _profit_summary(bm) if bm else None

    # 2. Explicit 3-Lens Distinction: MILP Objective vs Accounting P&L vs Cash Flow
    tot_budget = float(om["purchasing_and_resources"]["total_available_budget"])
    rem_budget = float(om["purchasing_and_resources"]["total_remaining_budget"])
    avg_inv_val = float(om["efficiency"]["average_inventory_value"])
    tot_spend = float(om["costs"]["purchase_expenditure"])
    gp_per_100_cap, _ = safe_ratio(opt_fin["gross_profit_ngn"], tot_spend, "zero_spend", scale=100.0)
    rev_per_100_cap, _ = safe_ratio(opt_fin["estimated_revenue_ngn"], tot_spend, "zero_spend", scale=100.0)
    gp_per_100_inv, _ = safe_ratio(opt_fin["gross_profit_ngn"], avg_inv_val, "zero_inv", scale=100.0)

    objective_vs_accounting = {
        "milp_inventory_objective": {
            "total_objective_z_ngn": opt_fin["milp_objective_value_ngn"],
            "purchase_cost_ngn": round(tot_spend, 2),
            "ordering_cost_ngn": round(float(om["costs"]["ordering_cost"]), 2),
            "holding_cost_ngn": round(float(om["costs"]["holding_cost"]), 2),
            "economic_shortage_penalty_ngn": round(float(om["costs"]["unmet_demand_cost"]), 2),
            "definition": (
                "Optimization objective Z* combines wholesale purchases, fixed order fees, carrying costs, "
                "and economic unmet-demand penalties (lost margin + goodwill). Shortage penalties are "
                "economic decision weights, not accounting cash expenses."
            ),
        },
        "accounting_pnl_estimate": {
            "estimated_revenue_ngn": opt_fin["estimated_revenue_ngn"],
            "cogs_ngn": opt_fin["cogs_ngn"],
            "gross_profit_ngn": opt_fin["gross_profit_ngn"],
            "gross_margin_pct": opt_fin["gross_margin_pct"],
            "direct_inventory_expenses_ngn": opt_fin["cash_operating_cost_ngn"],
            "accounting_operating_profit_ngn": opt_fin["accounting_operating_profit_ngn"],
            "definition": (
                "Accounting P&L measures realized retail revenue less COGS and direct inventory operating "
                "expenses (ordering + holding). Non-cash shortage goodwill penalties are excluded."
            ),
        },
        "working_capital_cash_flow": {
            "available_purchasing_budget_ngn": round(tot_budget, 2),
            "purchase_cash_outflow_ngn": opt_fin["purchase_cash_outflow_ngn"],
            "ordering_cash_outflow_ngn": round(float(om["costs"]["ordering_cost"]), 2),
            "total_cash_outflow_ngn": opt_fin["total_cash_outflow_ngn"],
            "budget_variance_remaining_ngn": round(rem_budget, 2),
            "budget_utilization_pct": om["purchasing_and_resources"]["budget_utilization_pct"],
            "gross_profit_per_100_ngn_spend": round(gp_per_100_cap, 2) if gp_per_100_cap is not None else None,
            "revenue_per_100_ngn_spend": round(rev_per_100_cap, 2) if rev_per_100_cap is not None else None,
            "gmroi_horizon_pct": round(gp_per_100_inv, 2) if gp_per_100_inv is not None else None,
            "definition": (
                "Cash-flow view tracks actual Naira leaving the bank for wholesale inventory purchases "
                "and supplier delivery fees against the business's working-capital ceiling."
            ),
        },
    }

    # 3. Cost per Category & Cost per Supplier Rollups (conserving exact MILP totals)
    cat_acc: dict[str, dict[str, Any]] = {}
    sup_acc: dict[str, dict[str, Any]] = {}
    for row in opt_fin["per_sku"]:
        cat = row["category"]
        c_rec = cat_acc.setdefault(
            cat,
            {
                "category": cat,
                "sku_count": 0,
                "purchase_cost_ngn": 0.0,
                "ordering_cost_ngn": 0.0,
                "holding_cost_ngn": 0.0,
                "shortage_cost_ngn": 0.0,
                "total_cost_ngn": 0.0,
                "revenue_ngn": 0.0,
            },
        )
        c_rec["sku_count"] += 1
        c_rec["purchase_cost_ngn"] = round(c_rec["purchase_cost_ngn"] + row["purchase_expenditure_ngn"], 2)
        c_rec["ordering_cost_ngn"] = round(c_rec["ordering_cost_ngn"] + row["ordering_cost_ngn"], 2)
        c_rec["holding_cost_ngn"] = round(c_rec["holding_cost_ngn"] + row["holding_cost_ngn"], 2)
        c_rec["shortage_cost_ngn"] = round(c_rec["shortage_cost_ngn"] + row["shortage_penalty_ngn"], 2)
        c_rec["total_cost_ngn"] = round(c_rec["total_cost_ngn"] + row["total_milp_cost_ngn"], 2)
        c_rec["revenue_ngn"] = round(c_rec["revenue_ngn"] + row["revenue_ngn"], 2)

        sid = row["supplier_id"] or row["supplier_name"]
        sname = sup_by_id.get(row["supplier_id"], {}).get("business_name") or row["supplier_name"]
        s_rec = sup_acc.setdefault(
            sid,
            {
                "supplier_id": row["supplier_id"] or "UNASSIGNED",
                "supplier_name": sname,
                "sku_count": 0,
                "purchase_cost_ngn": 0.0,
                "ordering_cost_ngn": 0.0,
                "holding_cost_ngn": 0.0,
                "shortage_cost_ngn": 0.0,
                "total_cost_ngn": 0.0,
            },
        )
        s_rec["sku_count"] += 1
        s_rec["purchase_cost_ngn"] = round(s_rec["purchase_cost_ngn"] + row["purchase_expenditure_ngn"], 2)
        s_rec["ordering_cost_ngn"] = round(s_rec["ordering_cost_ngn"] + row["ordering_cost_ngn"], 2)
        s_rec["holding_cost_ngn"] = round(s_rec["holding_cost_ngn"] + row["holding_cost_ngn"], 2)
        s_rec["shortage_cost_ngn"] = round(s_rec["shortage_cost_ngn"] + row["shortage_penalty_ngn"], 2)
        s_rec["total_cost_ngn"] = round(s_rec["total_cost_ngn"] + row["total_milp_cost_ngn"], 2)

    cost_by_category = sorted(cat_acc.values(), key=lambda x: -x["total_cost_ngn"])
    cost_by_supplier = sorted(sup_acc.values(), key=lambda x: -x["total_cost_ngn"])

    # 4. Inventory Valuation Bridge & Carrying-Cost Analysis
    horizon_days = float(om["efficiency"]["horizon_days"])
    init_val = float(om["efficiency"]["initial_inventory_valuation"])
    end_val = float(om["efficiency"]["ending_inventory_valuation"])
    tot_hold_c = float(om["costs"]["holding_cost"])
    carrying_per_1k = (tot_hold_c / avg_inv_val * 1000.0) if avg_inv_val > 1e-6 else None
    carrying_rows = []
    for p, row in zip(problem.products, om["per_product"]):
        ann_h = p.annual_holding_cost if p.annual_holding_cost is not None else p.holding_cost_per_period * (DAYS_PER_YEAR / problem.period_days)
        rate_pct = (ann_h / p.unit_cost * 100.0) if p.unit_cost > 0 else None
        carrying_rows.append(
            {
                "product_id": p.product_id,
                "product_name": p.product_name,
                "unit_cost_ngn": p.unit_cost,
                "annual_holding_ngn": round(ann_h, 2),
                "annual_carrying_rate_pct": round(rate_pct, 2) if rate_pct is not None else None,
                "horizon_holding_cost_ngn": round(float(row["holding_cost"]), 2),
                "opening_valuation_ngn": round(float(p.initial_inventory * p.unit_cost), 2),
                "ending_valuation_ngn": round(float(row["ending_inventory_final"] * p.unit_cost), 2),
            }
        )

    inventory_valuation_and_carrying = {
        "opening_valuation_ngn": round(init_val, 2),
        "average_inventory_valuation_ngn": round(avg_inv_val, 2),
        "ending_valuation_ngn": round(end_val, 2),
        "net_valuation_change_ngn": round(end_val - init_val, 2),
        "total_horizon_holding_cost_ngn": round(tot_hold_c, 2),
        "holding_cost_per_1000_ngn_inventory": round(carrying_per_1k, 2) if carrying_per_1k is not None else None,
        "holding_share_of_total_cost_pct": round((tot_hold_c / opt_fin["milp_objective_value_ngn"]) * 100.0, 3) if opt_fin["milp_objective_value_ngn"] > 0 else None,
        "per_sku_carrying": carrying_rows,
    }

    # 5. Purchase-Price Variation Analysis (from supplier delivery records)
    price_variation: list[dict[str, Any]] = []
    if deliveries:
        by_sku_prices: dict[str, list[float]] = {}
        for rec in deliveries:
            by_sku_prices.setdefault(rec["product_id"], []).append(float(rec["unit_price_ngn"]))
        prod_map = {p.product_id: p for p in problem.products}
        for pid, plist in sorted(by_sku_prices.items()):
            if pid not in prod_map or not plist:
                continue
            arr = np.array(plist, dtype=float)
            mean_p = float(np.mean(arr))
            std_p = float(np.std(arr, ddof=1)) if arr.size > 1 else 0.0
            cv_pct = (std_p / mean_p * 100.0) if mean_p > 0 else 0.0
            opt_qty = next((float(r["total_purchased"]) for r in om["per_product"] if r["product_id"] == pid), 0.0)
            peak_exposure = (float(np.max(arr)) - mean_p) * opt_qty
            price_variation.append(
                {
                    "product_id": pid,
                    "product_name": prod_map[pid].product_name,
                    "observations": int(arr.size),
                    "current_model_price_ngn": prod_map[pid].unit_cost,
                    "min_price_ngn": round(float(np.min(arr)), 2),
                    "mean_price_ngn": round(mean_p, 2),
                    "max_price_ngn": round(float(np.max(arr)), 2),
                    "price_spread_pct": round(((float(np.max(arr)) - float(np.min(arr))) / max(float(np.min(arr)), 1e-9)) * 100.0, 2),
                    "price_cv_pct": round(cv_pct, 2),
                    "peak_price_budget_exposure_ngn": round(peak_exposure, 2),
                }
            )

    # 6. ABC Pareto Classification by Annual Consumption Value (D_i * c_i)
    abc_items = []
    for i, p in enumerate(problem.products):
        ann_d = p.avg_daily_demand * DAYS_PER_YEAR if p.avg_daily_demand > 0 else float(np.sum(problem.demands[i])) * (DAYS_PER_YEAR / (problem.demands.shape[1] * problem.period_days))
        ann_val = float(ann_d * p.unit_cost)
        abc_items.append(
            {
                "product_id": p.product_id,
                "product_name": p.product_name,
                "annual_demand_units": round(ann_d, 1),
                "unit_cost_ngn": p.unit_cost,
                "annual_consumption_value_ngn": round(ann_val, 2),
            }
        )
    abc_items.sort(key=lambda r: -r["annual_consumption_value_ngn"])
    tot_ann_val = sum(r["annual_consumption_value_ngn"] for r in abc_items)
    cum = 0.0
    for idx, r in enumerate(abc_items):
        share = (r["annual_consumption_value_ngn"] / tot_ann_val) * 100.0 if tot_ann_val > 0 else 0.0
        prev_cum = cum
        cum += share
        if idx == 0 or prev_cum < 80.0:
            cls = "A"
        elif prev_cum < 95.0:
            cls = "B"
        else:
            cls = "C"
        r["value_share_pct"] = round(share, 2)
        r["cumulative_share_pct"] = round(min(100.0, cum), 2)
        r["abc_class"] = cls

    # 7. Period Cash Outflow, Cost Trend & Monthly Expenditure Rollup
    cash_schedule = []
    cum_total_cost = 0.0
    cum_cash_out = 0.0
    bud_rows = om["purchasing_and_resources"]["budget_utilization_by_period"]
    for b_row in bud_rows:
        t = b_row["period"]
        p_rows = [s for s in opt_result.get("schedule", []) if s["period"] == t]
        ord_c = sum(s["ordering_cost_ngn"] for s in p_rows)
        hold_c = sum(s["holding_cost_ngn"] for s in p_rows)
        short_c = sum(s["shortage_cost_ngn"] for s in p_rows)
        per_total = b_row["spend_ngn"] + ord_c + hold_c + short_c
        cash_out = b_row["spend_ngn"] + ord_c
        cum_total_cost += per_total
        cum_cash_out += cash_out
        cash_schedule.append(
            {
                "period": t,
                "budget_ngn": b_row["budget_ngn"],
                "purchase_spend_ngn": round(b_row["spend_ngn"], 2),
                "ordering_cash_ngn": round(ord_c, 2),
                "total_cash_outflow_ngn": round(cash_out, 2),
                "holding_cost_ngn": round(hold_c, 2),
                "shortage_penalty_ngn": round(short_c, 2),
                "period_total_cost_ngn": round(per_total, 2),
                "cumulative_total_cost_ngn": round(cum_total_cost, 2),
                "cumulative_cash_outflow_ngn": round(cum_cash_out, 2),
                "remaining_budget_ngn": round(b_row["remaining_ngn"], 2),
                "budget_utilization_pct": b_row["utilization_pct"],
            }
        )

    month_factor = 30.0 / max(horizon_days, 1.0)
    monthly_projection = {
        "horizon_days": horizon_days,
        "monthly_scaling_factor": round(month_factor, 4),
        "projected_monthly_purchase_spend_ngn": round(tot_spend * month_factor, 2),
        "projected_monthly_ordering_cost_ngn": round(float(om["costs"]["ordering_cost"]) * month_factor, 2),
        "projected_monthly_holding_cost_ngn": round(tot_hold_c * month_factor, 2),
        "projected_monthly_shortage_penalty_ngn": round(float(om["costs"]["unmet_demand_cost"]) * month_factor, 2),
        "projected_monthly_total_cost_ngn": round(opt_fin["milp_objective_value_ngn"] * month_factor, 2),
        "projected_monthly_revenue_ngn": round(opt_fin["estimated_revenue_ngn"] * month_factor, 2),
    }

    net_gain = (
        round(opt_fin["net_contribution_ngn"] - base_fin["net_contribution_ngn"], 2)
        if base_fin is not None
        else None
    )

    return {
        "available": True,
        "objective_vs_accounting_reconciliation": objective_vs_accounting,
        "optimized_financials": opt_fin,
        "baseline_financials": base_fin,
        "net_contribution_gain_vs_baseline_ngn": net_gain,
        "cost_by_category": cost_by_category,
        "cost_by_supplier": cost_by_supplier,
        "inventory_valuation_and_carrying": inventory_valuation_and_carrying,
        "purchase_price_variation": price_variation,
        "scenario_cost_comparison": list(scenarios_summary) if scenarios_summary else [],
        "abc_classification": abc_items,
        "cash_flow_schedule": cash_schedule,
        "monthly_expenditure_projection": monthly_projection,
        "explanation": (
            f"MILP inventory objective Z* = NGN {opt_fin['milp_objective_value_ngn']:,.2f} "
            f"(cash outflow NGN {opt_fin['total_cash_outflow_ngn']:,.2f} vs budget NGN {tot_budget:,.2f}). "
            f"Accounting P&L estimate yields NGN {opt_fin['estimated_revenue_ngn']:,.2f} revenue, "
            f"NGN {opt_fin['gross_profit_ngn']:,.2f} gross profit ({opt_fin['gross_margin_pct']}% margin), "
            f"and NGN {opt_fin['accounting_operating_profit_ngn']:,.2f} accounting operating profit."
        ),
    }
