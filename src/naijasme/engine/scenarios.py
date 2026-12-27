"""Scenario Laboratory Engine (Section 6).

Executes all predefined and custom scenarios through the live MILP optimizer,
conventional (s, Q) baseline policy, and ROP/Safety Stock analytical modules.
Zero simulated/hardcoded results.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any, Sequence

import numpy as np

from naijasme.config import DAYS_PER_YEAR, DEFAULT_SERVICE_LEVEL
from naijasme.engine.baseline import compare_optimized_vs_baseline, simulate_baseline_policy
from naijasme.engine.metrics import compare_policy_metrics
from naijasme.engine.milp_optimizer import OptimizationProblem, ProductSpec, solve_inventory_milp
from naijasme.engine.reorder_point import calculate_reorder_point

DEFAULT_SEASONAL_WAVE: tuple[float, ...] = (1.05, 1.15, 1.30, 1.45)

PREDEFINED_SCENARIO_CATALOG: list[dict[str, Any]] = [
    {
        "key": "normal_operations",
        "number": 1,
        "name": "Scenario 1: Normal Business Operations",
        "short_name": "Normal Operations",
        "description": "Baseline customer demand, normal supplier lead times, and original purchasing budget.",
        "params": {},
    },
    {
        "key": "demand_shock",
        "number": 2,
        "name": "Scenario 2: Demand Increase (+30%)",
        "short_name": "Demand +30%",
        "description": "Increase forecast and daily customer demand by 30% while holding capital, storage, and costs fixed.",
        "params": {"demand_multiplier": 1.30},
    },
    {
        "key": "demand_decrease",
        "number": 3,
        "name": "Scenario 3: Demand Decrease (-20%)",
        "short_name": "Demand -20%",
        "description": "Evaluate slower market demand (-20%) to prevent over-ordering, excess holding costs, and capital lock-up.",
        "params": {"demand_multiplier": 0.80},
    },
    {
        "key": "supply_disruption",
        "number": 4,
        "name": "Scenario 4: Supplier Disruption (+50% Lead Time)",
        "short_name": "Lead Time +50%",
        "description": "Increase supplier lead times and lead-time variability by 50%, recalculating safety stock, ROP, and buffered plans.",
        "params": {"lead_time_multiplier": 1.50},
    },
    {
        "key": "capital_reduction",
        "number": 5,
        "name": "Scenario 5: Purchasing Budget Reduction (-10%, -20%, -30%)",
        "short_name": "Budget -10/-20/-30%",
        "description": "Reduce weekly purchasing budget by 10%, 20%, and 30% to stress-test capital scarcity and fill-rate resilience.",
        "params": {"budget_reduction_tiers": [10, 20, 30]},
    },
    {
        "key": "budget_increase",
        "number": 6,
        "name": "Scenario 6: Purchasing Budget Increase (+20%)",
        "short_name": "Budget +20%",
        "description": "Expand available working capital by 20% to measure incremental fill-rate gains and bulk order consolidation.",
        "params": {"budget_multiplier": 1.20},
    },
    {
        "key": "holding_cost_increase",
        "number": 7,
        "name": "Scenario 7: Holding-Cost Increase (+20%)",
        "short_name": "Holding +20%",
        "description": "Increase inventory carrying and storage financing costs by 20% to analyze shifts in lot sizes and order frequency.",
        "params": {"holding_cost_multiplier": 1.20},
    },
    {
        "key": "purchase_price_increase",
        "number": 8,
        "name": "Scenario 8: Purchase-Price Increase (+15%)",
        "short_name": "Unit Price +15%",
        "description": "Simulate supplier wholesale price inflation (+15%) under fixed Naira purchasing budgets.",
        "params": {"unit_cost_multiplier": 1.15},
    },
    {
        "key": "storage_reduction",
        "number": 9,
        "name": "Scenario 9: Storage Capacity Reduction (-25%)",
        "short_name": "Storage -25%",
        "description": "Shrink available warehouse storage volume by 25% to evaluate tighter replenishment spacing and volume prioritization.",
        "params": {"storage_multiplier": 0.75},
    },
    {
        "key": "supplier_capacity_reduction",
        "number": 10,
        "name": "Scenario 10: Supplier Capacity Reduction (-30%)",
        "short_name": "Supplier Cap -30%",
        "description": "Restrict maximum order quantities per vendor by 30% to simulate wholesale rationing or transport bottlenecks.",
        "params": {"supplier_capacity_multiplier": 0.70},
    },
    {
        "key": "seasonal_demand_increase",
        "number": 11,
        "name": "Scenario 11: Seasonal Demand Increase (Festive Wave)",
        "short_name": "Seasonal Surge",
        "description": "Apply progressive festive-season demand surge across periods (1.05x, 1.15x, 1.30x, 1.45x) to test pre-buying and staging.",
        "params": {"seasonal_multipliers": list(DEFAULT_SEASONAL_WAVE)},
    },
    {
        "key": "combined_economic_pressure",
        "number": 12,
        "name": "Scenario 12: Combined Economic Pressure",
        "short_name": "Combined Stress",
        "description": "Simultaneous macroeconomic shock: +20% demand, +15% wholesale price, -15% capital budget, +30% lead time, and +15% holding cost.",
        "params": {
            "demand_multiplier": 1.20,
            "unit_cost_multiplier": 1.15,
            "budget_multiplier": 0.85,
            "lead_time_multiplier": 1.30,
            "holding_cost_multiplier": 1.15,
        },
    },
]


def clone_and_modify_problem(
    base_problem: OptimizationProblem,
    *,
    demand_multiplier: float = 1.0,
    budget_multiplier: float = 1.0,
    lead_time_multiplier: float = 1.0,
    holding_cost_multiplier: float = 1.0,
    unit_cost_multiplier: float = 1.0,
    ordering_cost_multiplier: float = 1.0,
    shortage_penalty_multiplier: float = 1.0,
    storage_multiplier: float = 1.0,
    supplier_capacity_multiplier: float = 1.0,
    seasonal_multipliers: Sequence[float] | None = None,
    demand_std_multiplier: float = 1.0,
    min_ending_inventory: np.ndarray | None = None,
) -> OptimizationProblem:
    """Create a deep-copied OptimizationProblem with scaled parameters.

    Scaled period forecast demands are rounded to nonnegative integer physical units
    to maintain exact discrete inventory conservation.
    """
    base_demands = np.asarray(base_problem.demands, dtype=float)
    n_periods = base_demands.shape[1]

    period_demand_factors = np.full(n_periods, float(demand_multiplier), dtype=float)
    mean_seasonal = 1.0
    if seasonal_multipliers is not None and len(seasonal_multipliers) > 0:
        wave = [float(x) for x in seasonal_multipliers]
        if any(not np.isfinite(x) or x < 0.0 for x in wave):
            raise ValueError("seasonal_multipliers must contain finite nonnegative numbers.")
        seasonal_vec = np.array([wave[t % len(wave)] for t in range(n_periods)], dtype=float)
        period_demand_factors = period_demand_factors * seasonal_vec
        mean_seasonal = float(np.mean(seasonal_vec))

    new_products: list[ProductSpec] = []
    for p in base_problem.products:
        new_h_period = p.holding_cost_per_period * holding_cost_multiplier
        new_h_annual = (
            p.annual_holding_cost * holding_cost_multiplier
            if p.annual_holding_cost is not None
            else new_h_period * (DAYS_PER_YEAR / base_problem.period_days)
        )
        new_lt_std = None if p.lead_time_std is None else (p.lead_time_std * lead_time_multiplier)
        new_max_qty = max(0, int(round(p.max_supplier_qty * supplier_capacity_multiplier)))
        new_products.append(
            replace(
                p,
                unit_cost=p.unit_cost * unit_cost_multiplier,
                fixed_order_cost=p.fixed_order_cost * ordering_cost_multiplier,
                holding_cost_per_period=new_h_period,
                annual_holding_cost=new_h_annual,
                shortage_penalty=p.shortage_penalty * shortage_penalty_multiplier,
                avg_daily_demand=p.avg_daily_demand * demand_multiplier * mean_seasonal,
                daily_demand_std=p.daily_demand_std * demand_std_multiplier,
                lead_time_days=p.lead_time_days * lead_time_multiplier,
                lead_time_std=new_lt_std,
                max_supplier_qty=new_max_qty,
            )
        )

    scaled_demands = np.rint(base_demands * period_demand_factors[None, :])
    scaled_demands = np.maximum(0.0, scaled_demands)
    scaled_budgets = np.maximum(0.0, np.asarray(base_problem.budgets, dtype=float) * budget_multiplier)
    scaled_storage = np.maximum(0.0, np.asarray(base_problem.storage_capacities, dtype=float) * storage_multiplier)

    return OptimizationProblem(
        products=new_products,
        demands=scaled_demands,
        budgets=scaled_budgets,
        storage_capacities=scaled_storage,
        period_days=base_problem.period_days,
        min_ending_inventory=(
            None if min_ending_inventory is None else np.asarray(min_ending_inventory, dtype=float).copy()
        ),
        arrival_timing=copy.deepcopy(base_problem.arrival_timing),
    )


def _compute_rop_ss_table(
    products: list[ProductSpec],
    service_level: float,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for p in products:
        rop = calculate_reorder_point(
            avg_daily_demand=p.avg_daily_demand,
            lead_time_days=p.lead_time_days,
            daily_demand_std=p.daily_demand_std,
            service_level=service_level,
            lead_time_std=p.lead_time_std,
        )
        rows.append(
            {
                "product_id": p.product_id,
                "product_name": p.product_name,
                "lead_time_days": p.lead_time_days,
                "lead_time_std": p.lead_time_std,
                "expected_lead_time_demand": rop["expected_lead_time_demand"],
                "safety_stock_exact": rop["safety_stock_exact"],
                "safety_stock_integer": rop["safety_stock_integer"],
                "reorder_point_exact": rop["reorder_point_exact"],
                "reorder_point_integer": rop["reorder_point_integer"],
                "formula_used": rop["safety_stock"]["formula_used"],
            }
        )
    return rows


def _summarize_assumptions(problem: OptimizationProblem, service_level: float) -> dict[str, Any]:
    return {
        "total_forecast_demand_units": float(np.sum(problem.demands)),
        "total_budget_ngn": float(np.sum(problem.budgets)),
        "per_period_budget_ngn": [float(b) for b in problem.budgets.tolist()],
        "storage_capacity_m3": [float(w) for w in problem.storage_capacities.tolist()],
        "mean_lead_time_days": float(np.mean([p.lead_time_days for p in problem.products])),
        "mean_holding_cost_per_period_ngn": float(
            np.mean([p.holding_cost_per_period for p in problem.products])
        ),
        "mean_unit_cost_ngn": float(np.mean([p.unit_cost for p in problem.products])),
        "mean_max_supplier_qty": float(np.mean([p.max_supplier_qty for p in problem.products])),
        "service_level_alpha": float(service_level),
    }


def _build_priority_ranking(
    scenario_opt: dict[str, Any],
    normal_opt: dict[str, Any] | None,
    problem: OptimizationProblem,
) -> list[dict[str, Any]]:
    if not scenario_opt.get("metrics"):
        return []

    normal_by_id = {}
    if normal_opt and normal_opt.get("metrics"):
        normal_by_id = {row["product_id"]: row for row in normal_opt["metrics"]["per_product"]}

    prod_map = {p.product_id: p for p in problem.products}
    ranking: list[dict[str, Any]] = []
    for row in scenario_opt["metrics"]["per_product"]:
        pid = row["product_id"]
        spec = prod_map[pid]
        norm_row = normal_by_id.get(pid)
        norm_qty = float(norm_row["total_purchased"]) if norm_row else 0.0
        qty_delta = float(row["total_purchased"]) - norm_qty
        net_margin_per_ngn = (
            (spec.shortage_penalty - spec.unit_cost) / spec.unit_cost if spec.unit_cost > 0 else 0.0
        )
        ranking.append(
            {
                "product_id": pid,
                "product_name": row["product_name"],
                "scenario_purchased_units": float(row["total_purchased"]),
                "normal_purchased_units": norm_qty,
                "quantity_change_vs_normal": qty_delta,
                "scenario_demand_units": float(row["total_demand"]),
                "unmet_demand_units": float(row["unmet_demand"]),
                "fill_rate_pct": row["fill_rate_pct"],
                "net_shortage_saving_per_ngn": round(net_margin_per_ngn, 4),
            }
        )

    ranking.sort(
        key=lambda r: (
            -(r["fill_rate_pct"] if r["fill_rate_pct"] is not None else -1.0),
            -r["net_shortage_saving_per_ngn"],
        )
    )
    for idx, item in enumerate(ranking, start=1):
        item["priority_rank"] = idx
    return ranking


def run_single_scenario(
    base_problem: OptimizationProblem,
    *,
    scenario_id: str,
    scenario_name: str,
    description: str,
    demand_multiplier: float = 1.0,
    budget_multiplier: float = 1.0,
    lead_time_multiplier: float = 1.0,
    holding_cost_multiplier: float = 1.0,
    unit_cost_multiplier: float = 1.0,
    ordering_cost_multiplier: float = 1.0,
    shortage_penalty_multiplier: float = 1.0,
    storage_multiplier: float = 1.0,
    supplier_capacity_multiplier: float = 1.0,
    seasonal_multipliers: Sequence[float] | None = None,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    normal_reference: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one complete scenario through the MILP, baseline policy, and ROP/SS modules."""
    original_assumptions = _summarize_assumptions(base_problem, DEFAULT_SERVICE_LEVEL)
    modified_problem = clone_and_modify_problem(
        base_problem,
        demand_multiplier=demand_multiplier,
        budget_multiplier=budget_multiplier,
        lead_time_multiplier=lead_time_multiplier,
        holding_cost_multiplier=holding_cost_multiplier,
        unit_cost_multiplier=unit_cost_multiplier,
        ordering_cost_multiplier=ordering_cost_multiplier,
        shortage_penalty_multiplier=shortage_penalty_multiplier,
        storage_multiplier=storage_multiplier,
        supplier_capacity_multiplier=supplier_capacity_multiplier,
        seasonal_multipliers=seasonal_multipliers,
    )
    modified_assumptions = _summarize_assumptions(modified_problem, service_level)
    modified_assumptions["multipliers"] = {
        "demand": demand_multiplier,
        "budget": budget_multiplier,
        "lead_time": lead_time_multiplier,
        "holding_cost": holding_cost_multiplier,
        "unit_cost": unit_cost_multiplier,
        "ordering_cost": ordering_cost_multiplier,
        "shortage_penalty": shortage_penalty_multiplier,
        "storage": storage_multiplier,
        "supplier_capacity": supplier_capacity_multiplier,
        "seasonal_multipliers": [float(x) for x in seasonal_multipliers] if seasonal_multipliers else None,
    }

    opt_res = solve_inventory_milp(modified_problem)
    base_res = simulate_baseline_policy(modified_problem, service_level=service_level)
    vs_baseline = compare_optimized_vs_baseline(opt_res, base_res)

    orig_rop_ss = _compute_rop_ss_table(base_problem.products, DEFAULT_SERVICE_LEVEL)
    mod_rop_ss = _compute_rop_ss_table(modified_problem.products, service_level)

    rop_changes = []
    total_ss_delta_units = 0.0
    total_ss_capital_delta = 0.0
    for o_row, m_row, prod in zip(orig_rop_ss, mod_rop_ss, modified_problem.products):
        ss_delta = m_row["safety_stock_exact"] - o_row["safety_stock_exact"]
        rop_delta = m_row["reorder_point_exact"] - o_row["reorder_point_exact"]
        total_ss_delta_units += ss_delta
        total_ss_capital_delta += ss_delta * prod.unit_cost
        rop_changes.append(
            {
                "product_id": prod.product_id,
                "product_name": prod.product_name,
                "original_lead_time_days": o_row["lead_time_days"],
                "modified_lead_time_days": m_row["lead_time_days"],
                "original_safety_stock": round(o_row["safety_stock_exact"], 3),
                "modified_safety_stock": round(m_row["safety_stock_exact"], 3),
                "safety_stock_delta": round(ss_delta, 3),
                "original_rop_int": o_row["reorder_point_integer"],
                "modified_rop_int": m_row["reorder_point_integer"],
                "rop_delta_exact": round(rop_delta, 3),
                "formula_used": m_row["formula_used"],
            }
        )

    vs_normal = None
    if normal_reference is not None and opt_res.get("metrics") and normal_reference.get("metrics"):
        vs_normal = compare_policy_metrics(opt_res["metrics"], normal_reference["metrics"])

    priority_ranking = _build_priority_ranking(opt_res, normal_reference, modified_problem)

    # Optional lead-time safety-buffered MILP comparison for supply disruption transparency
    safety_buffered_comparison = None
    if abs(lead_time_multiplier - 1.0) > 1e-9:
        ss_targets = np.array([row["safety_stock_integer"] for row in mod_rop_ss], dtype=float)
        buffered_problem = clone_and_modify_problem(
            modified_problem,
            min_ending_inventory=ss_targets,
        )
        buffered_opt = solve_inventory_milp(buffered_problem)
        safety_buffered_comparison = {
            "description": (
                "Supplementary MILP enforcing recalculated safety stock as minimum ending inventory "
                "to show how extended lead-time buffers impact capital and purchasing schedules."
            ),
            "min_ending_inventory_targets": {
                p.product_id: int(ss_targets[i]) for i, p in enumerate(modified_problem.products)
            },
            "solver_status": buffered_opt["solver"]["status"],
            "is_optimal": buffered_opt["solver"]["is_optimal"],
            "infeasibility_reasons": buffered_opt["solver"]["infeasibility_reasons"],
            "total_inventory_cost": (
                buffered_opt["metrics"]["costs"]["total_inventory_cost"]
                if buffered_opt.get("metrics")
                else None
            ),
            "fill_rate_pct": (
                buffered_opt["metrics"]["service_and_demand"]["fill_rate_pct"]
                if buffered_opt.get("metrics")
                else None
            ),
            "budget_utilization_pct": (
                buffered_opt["metrics"]["purchasing_and_resources"]["budget_utilization_pct"]
                if buffered_opt.get("metrics")
                else None
            ),
            "per_product_purchased": (
                {r["product_id"]: r["total_purchased"] for r in buffered_opt["metrics"]["per_product"]}
                if buffered_opt.get("metrics")
                else None
            ),
        }

    # Build evidence-based interpretation
    if not opt_res["solver"]["is_feasible"] or opt_res["metrics"] is None:
        interpretation = (
            f"In '{scenario_name}', the MILP is {opt_res['solver']['status']}. "
            + " ".join(opt_res["solver"]["infeasibility_reasons"])
        )
    else:
        om = opt_res["metrics"]
        bm = base_res["metrics"]
        cost_opt = om["costs"]["total_inventory_cost"]
        cost_base = bm["costs"]["total_inventory_cost"]
        fr_opt = om["service_and_demand"]["fill_rate_pct"]
        fr_base = bm["service_and_demand"]["fill_rate_pct"]
        bu_opt = om["purchasing_and_resources"]["budget_utilization_pct"]
        unmet_opt = om["service_and_demand"]["stockout_units"]
        active_binds = (opt_res.get("binding_constraints") or {}).get("active_constraint_types", [])

        parts = [
            f"Under {scenario_name}, the MILP ({opt_res['solver']['status']}) achieves total cost "
            f"NGN {cost_opt:,.2f} vs baseline NGN {cost_base:,.2f} "
            f"(saving NGN {cost_base - cost_opt:,.2f}).",
            f"Optimized fill rate is {fr_opt:.2f}% (unmet demand: {unmet_opt:,.0f} units) vs baseline {fr_base:.2f}%, "
            f"with {bu_opt:.2f}% purchasing budget utilization"
            + (f" and active binding constraint(s): {', '.join(active_binds)}." if active_binds else "."),
        ]
        if abs(lead_time_multiplier - 1.0) > 1e-9:
            parts.append(
                f"Extending lead times by {(lead_time_multiplier - 1.0) * 100:+.0f}% increases total safety stock "
                f"requirements by {total_ss_delta_units:+.1f} units (~NGN {total_ss_capital_delta:,.0f} additional "
                f"buffer stock value) and raises baseline ROP triggers; standard v1 MILP remains unchanged unless "
                f"recalculated safety-stock floors are enforced (see supplementary buffered comparison)."
            )
        if (demand_multiplier > 1.0 or seasonal_multipliers) and priority_ranking:
            top_sku = priority_ranking[0]
            lowest_sku = priority_ranking[-1]
            parts.append(
                f"Under elevated demand, highest fulfillment priority goes to {top_sku['product_name']} "
                f"({top_sku['fill_rate_pct']:.1f}% fill rate; net penalty/NGN ratio {top_sku['net_shortage_saving_per_ngn']:.2f}), "
                f"while {lowest_sku['product_name']} absorbs the largest relative shortage ({lowest_sku['fill_rate_pct']:.1f}% fill rate)."
            )
        interpretation = " ".join(parts)

    return {
        "scenario_id": scenario_id,
        "scenario_name": scenario_name,
        "description": description,
        "original_assumptions": original_assumptions,
        "modified_assumptions": modified_assumptions,
        "optimized": opt_res,
        "baseline": base_res,
        "comparison_vs_baseline": vs_baseline,
        "comparison_vs_normal": vs_normal,
        "rop_safety_stock_analysis": {
            "total_safety_stock_delta_units": round(total_ss_delta_units, 3),
            "total_safety_stock_capital_delta_ngn": round(total_ss_capital_delta, 2),
            "per_product": rop_changes,
            "safety_buffered_milp_comparison": safety_buffered_comparison,
        },
        "purchasing_priority_analysis": priority_ranking,
        "interpretation": interpretation,
    }


def _build_summary_rows(results: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    summary_table = []
    for sc in results:
        om = sc["optimized"].get("metrics")
        bm = sc["baseline"].get("metrics")
        binds = (sc["optimized"].get("binding_constraints") or {}).get("active_constraint_types", [])
        per_prod = {r["product_id"]: int(round(r["total_purchased"])) for r in om["per_product"]} if om else {}
        summary_table.append(
            {
                "scenario_id": sc["scenario_id"],
                "scenario_name": sc["scenario_name"],
                "solver_status": sc["optimized"]["solver"]["status"],
                "is_optimal": sc["optimized"]["solver"]["is_optimal"],
                "optimized_total_cost": om["costs"]["total_inventory_cost"] if om else None,
                "baseline_total_cost": bm["costs"]["total_inventory_cost"] if bm else None,
                "cost_savings_vs_baseline": (
                    bm["costs"]["total_inventory_cost"] - om["costs"]["total_inventory_cost"]
                    if (om and bm)
                    else None
                ),
                "optimized_purchase_spend": om["costs"]["purchase_expenditure"] if om else None,
                "optimized_remaining_budget": (
                    om["purchasing_and_resources"]["total_remaining_budget"] if om else None
                ),
                "optimized_fill_rate_pct": om["service_and_demand"]["fill_rate_pct"] if om else None,
                "baseline_fill_rate_pct": bm["service_and_demand"]["fill_rate_pct"] if bm else None,
                "optimized_unmet_units": om["service_and_demand"]["stockout_units"] if om else None,
                "optimized_budget_utilization_pct": (
                    om["purchasing_and_resources"]["budget_utilization_pct"] if om else None
                ),
                "optimized_storage_utilization_pct": (
                    om["purchasing_and_resources"]["peak_storage_utilization_pct"] if om else None
                ),
                "optimized_total_purchased_units": (
                    om["purchasing_and_resources"]["total_purchased_units"] if om else None
                ),
                "binding_constraints": binds,
                "per_product_purchased": per_prod,
            }
        )
    return summary_table


def build_side_by_side_scenario_comparison(
    scenarios: Sequence[dict[str, Any]],
    products: Sequence[ProductSpec],
) -> dict[str, Any]:
    """Construct a structured side-by-side comparison matrix across 2+ executed scenarios."""
    summary_rows = _build_summary_rows(scenarios)
    sku_matrix = []
    for p in products:
        row: dict[str, Any] = {"product_id": p.product_id, "product_name": p.product_name, "quantities": {}}
        for sr in summary_rows:
            row["quantities"][sr["scenario_id"]] = sr["per_product_purchased"].get(p.product_id, 0)
        sku_matrix.append(row)

    feasible = [r for r in summary_rows if r["optimized_total_cost"] is not None]
    lowest_cost = min(feasible, key=lambda r: r["optimized_total_cost"]) if feasible else None
    highest_fr = max(feasible, key=lambda r: r["optimized_fill_rate_pct"] or -1.0) if feasible else None
    return {
        "scenario_count": len(summary_rows),
        "summary_table": summary_rows,
        "sku_quantity_matrix": sku_matrix,
        "lowest_cost_scenario_id": lowest_cost["scenario_id"] if lowest_cost else None,
        "highest_fill_rate_scenario_id": highest_fr["scenario_id"] if highest_fr else None,
    }


def run_default_scenarios(
    base_problem: OptimizationProblem,
    scenario_keys: list[str] | None = None,
    service_level: float = DEFAULT_SERVICE_LEVEL,
) -> dict[str, Any]:
    """Run all 12 predefined scenarios (14 rows including -10/-20/-30% budget tiers) or a requested subset."""
    all_keys = [item["key"] for item in PREDEFINED_SCENARIO_CATALOG]
    selected = all_keys if not scenario_keys else list(scenario_keys)

    # Always compute Normal Operations first as reference anchor
    normal_res = run_single_scenario(
        base_problem,
        scenario_id="normal_operations",
        scenario_name="Scenario 1: Normal Business Operations",
        description="Baseline customer demand, normal supplier lead times, and original purchasing budget.",
        service_level=service_level,
        normal_reference=None,
    )
    normal_opt = normal_res["optimized"]

    results: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _add(sc: dict[str, Any]) -> None:
        if sc["scenario_id"] not in seen_ids:
            seen_ids.add(sc["scenario_id"])
            results.append(sc)

    for key in selected:
        if key == "normal_operations":
            _add(normal_res)
        elif key == "demand_shock":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="demand_shock",
                    scenario_name="Scenario 2: Demand Increase (+30%)",
                    description="Increase forecast and daily customer demand by 30% while holding capital, storage, and costs fixed.",
                    demand_multiplier=1.30,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "demand_decrease":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="demand_decrease",
                    scenario_name="Scenario 3: Demand Decrease (-20%)",
                    description="Reduce forecast and daily demand by 20% to evaluate lower order quantities and capital conservation.",
                    demand_multiplier=0.80,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "supply_disruption":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="supply_disruption",
                    scenario_name="Scenario 4: Supplier Disruption (+50% Lead Time)",
                    description="Increase supplier lead times (and lead-time variability) by 50%, recalculating safety stock, reorder points, and buffered plans.",
                    lead_time_multiplier=1.50,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "capital_reduction":
            for pct in (10, 20, 30):
                mult = round(1.0 - pct / 100.0, 2)
                _add(
                    run_single_scenario(
                        base_problem,
                        scenario_id=f"capital_reduction_{pct}",
                        scenario_name=f"Scenario 5 ({pct}% Cut): Purchasing Budget Reduction (-{pct}%)",
                        description=f"Reduce available weekly purchasing budget by {pct}% (multiplier = {mult:.2f}) to measure cost and fill-rate resilience.",
                        budget_multiplier=mult,
                        service_level=service_level,
                        normal_reference=normal_opt,
                    )
                )
        elif key in {"capital_reduction_10", "capital_reduction_20", "capital_reduction_30"}:
            pct = int(key.split("_")[-1])
            mult = round(1.0 - pct / 100.0, 2)
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id=key,
                    scenario_name=f"Scenario 5 ({pct}% Cut): Purchasing Budget Reduction (-{pct}%)",
                    description=f"Reduce available weekly purchasing budget by {pct}% (multiplier = {mult:.2f}).",
                    budget_multiplier=mult,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "budget_increase":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="budget_increase",
                    scenario_name="Scenario 6: Purchasing Budget Increase (+20%)",
                    description="Expand weekly purchasing capital by 20% to measure incremental fill-rate gains and bulk order consolidation.",
                    budget_multiplier=1.20,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "holding_cost_increase":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="holding_cost_increase",
                    scenario_name="Scenario 7: Holding-Cost Increase (+20%)",
                    description="Increase per-period and annual inventory holding costs by 20% to evaluate changes in optimal lot sizes.",
                    holding_cost_multiplier=1.20,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "purchase_price_increase":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="purchase_price_increase",
                    scenario_name="Scenario 8: Purchase-Price Increase (+15%)",
                    description="Increase wholesale unit purchase prices by 15% under fixed purchasing capital budgets.",
                    unit_cost_multiplier=1.15,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "storage_reduction":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="storage_reduction",
                    scenario_name="Scenario 9: Storage Capacity Reduction (-25%)",
                    description="Reduce warehouse storage capacity W[t] by 25% across all planning periods.",
                    storage_multiplier=0.75,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "supplier_capacity_reduction":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="supplier_capacity_reduction",
                    scenario_name="Scenario 10: Supplier Capacity Reduction (-30%)",
                    description="Restrict supplier maximum delivery capacities M[i] by 30% across all products.",
                    supplier_capacity_multiplier=0.70,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "seasonal_demand_increase":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="seasonal_demand_increase",
                    scenario_name="Scenario 11: Seasonal Demand Increase (Festive Wave)",
                    description="Apply progressive festive-season demand surge across periods (1.05x, 1.15x, 1.30x, 1.45x).",
                    seasonal_multipliers=DEFAULT_SEASONAL_WAVE,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )
        elif key == "combined_economic_pressure":
            _add(
                run_single_scenario(
                    base_problem,
                    scenario_id="combined_economic_pressure",
                    scenario_name="Scenario 12: Combined Economic Pressure",
                    description="Simultaneous shock: +20% demand, +15% unit price, -15% budget, +30% lead time, and +15% holding cost.",
                    demand_multiplier=1.20,
                    unit_cost_multiplier=1.15,
                    budget_multiplier=0.85,
                    lead_time_multiplier=1.30,
                    holding_cost_multiplier=1.15,
                    service_level=service_level,
                    normal_reference=normal_opt,
                )
            )

    summary_table = _build_summary_rows(results)
    comparison = build_side_by_side_scenario_comparison(results, base_problem.products)

    return {
        "predefined_catalog": PREDEFINED_SCENARIO_CATALOG,
        "scenarios": results,
        "summary_table": summary_table,
        "side_by_side_comparison": comparison,
    }
