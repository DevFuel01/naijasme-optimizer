"""Module 06: Complete 13-Calculator Mathematical Calculation Center.

Every calculator returns a uniform, auditable structure:
- formula_latex & formula_plain
- variables (symbol, name, value, unit)
- steps (substituted step-by-step calculation)
- result (primary numeric values & units)
- interpretation (plain-English mathematical meaning)
- warnings & assumptions
"""

from __future__ import annotations

import math
from typing import Any, Sequence

from naijasme.config import DAYS_PER_YEAR, DEFAULT_SERVICE_LEVEL
from naijasme.engine.eoq import calculate_eoq
from naijasme.engine.reorder_point import calculate_reorder_point
from naijasme.engine.safety_stock import calculate_safety_stock


def _num(name: str, val: Any, allow_zero: bool = True, allow_negative: bool = False) -> float:
    try:
        x = float(val)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a valid number.") from exc
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite.")
    if not allow_negative and x < 0.0:
        raise ValueError(f"{name} cannot be negative.")
    if not allow_zero and x == 0.0:
        raise ValueError(f"{name} must be strictly greater than 0.")
    return x


def calc_eoq_card(annual_demand: float, ordering_cost: float, holding_cost: float) -> dict[str, Any]:
    raw = calculate_eoq(annual_demand, ordering_cost, holding_cost)
    d, s, h = raw["inputs"]["annual_demand"], raw["inputs"]["ordering_cost"], raw["inputs"]["holding_cost"]
    num_2ds = 2.0 * d * s
    ratio = num_2ds / h
    return {
        "calculator_key": "eoq",
        "title": "Economic Order Quantity (EOQ)",
        "formula_latex": r"\text{EOQ} = \sqrt{\frac{2DS}{H}}",
        "formula_plain": "EOQ = sqrt((2 * D * S) / H)",
        "variables": [
            {"symbol": "D", "name": "Annual Demand", "value": d, "unit": "units/year"},
            {"symbol": "S", "name": "Fixed Ordering Cost", "value": s, "unit": "NGN/order"},
            {"symbol": "H", "name": "Annual Holding Cost", "value": h, "unit": "NGN/unit/year"},
        ],
        "steps": [
            f"Step 1 (Numerator): 2 × D × S = 2 × {d:,.2f} × {s:,.2f} = {num_2ds:,.2f}",
            f"Step 2 (Ratio): (2 × D × S) / H = {num_2ds:,.2f} / {h:,.2f} = {ratio:,.4f}",
            f"Step 3 (Square Root): EOQ = sqrt({ratio:,.4f}) = {raw['eoq_exact']:,.4f} units",
            f"Step 4 (Convex Integer Optimum): Q* = {raw['recommended_integer_order_quantity']:,} units (TRC = NGN {raw['integer_policy_costs']['total_relevant_annual_cost']:,.2f})",
        ],
        "result": {
            "primary_label": "Optimal Order Quantity (Exact / Integer)",
            "primary_value": raw["eoq_exact"],
            "primary_unit": "units/order",
            "recommended_integer": raw["recommended_integer_order_quantity"],
            "annual_ordering_cost_ngn": raw["annual_ordering_cost"],
            "annual_holding_cost_ngn": raw["annual_holding_cost"],
            "total_relevant_annual_cost_ngn": raw["total_relevant_annual_cost"],
            "orders_per_year": raw["orders_per_year"],
            "cycle_length_days": raw["cycle_length_days"],
            "raw": raw,
        },
        "interpretation": raw["explanation"],
        "warnings": raw["warnings"],
        "assumptions": raw["assumptions"],
    }


def calc_safety_stock_card(
    daily_demand_std: float,
    lead_time_days: float,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    avg_daily_demand: float | None = None,
    lead_time_std: float | None = None,
) -> dict[str, Any]:
    raw = calculate_safety_stock(
        daily_demand_std=daily_demand_std,
        lead_time_days=lead_time_days,
        service_level=service_level,
        avg_daily_demand=avg_daily_demand,
        lead_time_std=lead_time_std,
    )
    use_var = raw["formula_used"] == "variable_demand_and_variable_lead_time"
    vars_list = [
        {"symbol": "alpha", "name": "Cycle Service Level", "value": raw["inputs"]["service_level"], "unit": "probability"},
        {"symbol": "z", "name": "Standard Normal Factor Φ⁻¹(α)", "value": round(raw["z_score"], 4), "unit": "dimensionless"},
        {"symbol": "sigma_d", "name": "Daily Demand Std Dev", "value": raw["inputs"]["daily_demand_std"], "unit": "units/day"},
        {"symbol": "L", "name": "Mean Supplier Lead Time", "value": raw["inputs"]["lead_time_days"], "unit": "days"},
    ]
    if use_var:
        vars_list.extend(
            [
                {"symbol": "d", "name": "Average Daily Demand", "value": raw["inputs"]["avg_daily_demand"], "unit": "units/day"},
                {"symbol": "sigma_L", "name": "Lead-Time Std Dev", "value": raw["inputs"]["lead_time_std"], "unit": "days"},
            ]
        )
        formula_latex = r"\text{SS} = z \sqrt{L\sigma_d^2 + d^2\sigma_L^2}"
        d_val = raw["inputs"]["avg_daily_demand"]
        sl_val = raw["inputs"]["lead_time_std"]
        sd_val = raw["inputs"]["daily_demand_std"]
        l_val = raw["inputs"]["lead_time_days"]
        steps = [
            f"Step 1 (z-Factor): z = Φ⁻¹({raw['inputs']['service_level']:.4f}) = {raw['z_score']:.4f}",
            f"Step 2 (Lead-Time Demand Variance): Var(D_L) = ({l_val:.2f} × {sd_val:.3f}²) + ({d_val:.3f}² × {sl_val:.3f}²) = {l_val * sd_val**2 + d_val**2 * sl_val**2:,.4f}",
            f"Step 3 (Lead-Time Demand Std Dev): σ(D_L) = sqrt(Var(D_L)) = {raw['lead_time_demand_std']:,.4f} units",
            f"Step 4 (Safety Stock): SS = {raw['z_score']:.4f} × {raw['lead_time_demand_std']:,.4f} = {raw['safety_stock_exact']:,.4f} units (ceil: {raw['safety_stock_integer']:,} units)",
        ]
    else:
        formula_latex = r"\text{SS} = z \cdot \sigma_d \cdot \sqrt{L}"
        steps = [
            f"Step 1 (z-Factor): z = Φ⁻¹({raw['inputs']['service_level']:.4f}) = {raw['z_score']:.4f}",
            f"Step 2 (Lead-Time Demand Std Dev): σ(D_L) = {raw['inputs']['daily_demand_std']:.3f} × sqrt({raw['inputs']['lead_time_days']:.2f}) = {raw['lead_time_demand_std']:,.4f} units",
            f"Step 3 (Safety Stock): SS = {raw['z_score']:.4f} × {raw['lead_time_demand_std']:,.4f} = {raw['safety_stock_exact']:,.4f} units (ceil: {raw['safety_stock_integer']:,} units)",
        ]
    return {
        "calculator_key": "safety_stock",
        "title": "Safety Stock (SS)",
        "formula_latex": formula_latex,
        "formula_plain": raw["formula_expression"],
        "variables": vars_list,
        "steps": steps,
        "result": {
            "primary_label": "Safety Stock (Exact / Integer)",
            "primary_value": raw["safety_stock_exact"],
            "primary_unit": "units",
            "recommended_integer": raw["safety_stock_integer"],
            "z_score": raw["z_score"],
            "lead_time_demand_std": raw["lead_time_demand_std"],
            "formula_used": raw["formula_used"],
            "raw": raw,
        },
        "interpretation": raw["explanation"],
        "warnings": raw["warnings"],
        "assumptions": raw["assumptions"],
    }


def calc_rop_card(
    avg_daily_demand: float,
    lead_time_days: float,
    daily_demand_std: float = 0.0,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    lead_time_std: float | None = None,
) -> dict[str, Any]:
    raw = calculate_reorder_point(
        avg_daily_demand=avg_daily_demand,
        lead_time_days=lead_time_days,
        daily_demand_std=daily_demand_std,
        service_level=service_level,
        lead_time_std=lead_time_std,
    )
    ss = raw["safety_stock"]
    return {
        "calculator_key": "rop",
        "title": "Reorder Point (ROP)",
        "formula_latex": r"\text{ROP} = d \cdot L + \text{SS}",
        "formula_plain": "ROP = d * L + SS",
        "variables": [
            {"symbol": "d", "name": "Average Daily Demand", "value": raw["inputs"]["avg_daily_demand"], "unit": "units/day"},
            {"symbol": "L", "name": "Supplier Lead Time", "value": raw["inputs"]["lead_time_days"], "unit": "days"},
            {"symbol": "sigma_d", "name": "Daily Demand Std Dev", "value": raw["inputs"]["daily_demand_std"], "unit": "units/day"},
            {"symbol": "alpha", "name": "Cycle Service Level", "value": raw["inputs"]["service_level"], "unit": "probability"},
            {"symbol": "sigma_L", "name": "Lead-Time Std Dev", "value": raw["inputs"]["lead_time_std"] or 0.0, "unit": "days"},
        ],
        "steps": [
            f"Step 1 (Expected Lead-Time Demand): d × L = {raw['inputs']['avg_daily_demand']:,.2f} × {raw['inputs']['lead_time_days']:,.2f} = {raw['expected_lead_time_demand']:,.4f} units",
            f"Step 2 (Safety Stock via {ss['formula_used']}): SS = {raw['safety_stock_exact']:,.4f} units (z = {ss['z_score']:.4f})",
            f"Step 3 (Reorder Point): ROP = {raw['expected_lead_time_demand']:,.4f} + {raw['safety_stock_exact']:,.4f} = {raw['reorder_point_exact']:,.4f} units",
            f"Step 4 (Integer Trigger): Place replenishment order whenever stock ≤ {raw['reorder_point_integer']:,} units",
        ],
        "result": {
            "primary_label": "Reorder Point (Exact / Integer)",
            "primary_value": raw["reorder_point_exact"],
            "primary_unit": "units",
            "recommended_integer": raw["reorder_point_integer"],
            "expected_lead_time_demand": raw["expected_lead_time_demand"],
            "safety_stock_exact": raw["safety_stock_exact"],
            "safety_stock_integer": raw["safety_stock_integer"],
            "raw": raw,
        },
        "interpretation": raw["explanation"],
        "warnings": raw["warnings"],
        "assumptions": raw["assumptions"],
    }


def calc_total_inventory_cost(
    purchase_cost: float,
    ordering_cost: float,
    holding_cost: float,
    stockout_cost: float,
) -> dict[str, Any]:
    cp = _num("purchase_cost", purchase_cost)
    co = _num("ordering_cost", ordering_cost)
    ch = _num("holding_cost", holding_cost)
    cs = _num("stockout_cost", stockout_cost)
    operating = co + ch + cs
    total = cp + operating
    op_share = (operating / total * 100.0) if total > 0 else None
    return {
        "calculator_key": "total_inventory_cost",
        "title": "Total Inventory Cost (Z)",
        "formula_latex": r"Z = C_{\text{purchase}} + C_{\text{ordering}} + C_{\text{holding}} + C_{\text{stockout}}",
        "formula_plain": "Z = Purchase Cost + Ordering Cost + Holding Cost + Stockout Cost",
        "variables": [
            {"symbol": "C_purchase", "name": "Purchase Expenditure", "value": cp, "unit": "NGN"},
            {"symbol": "C_ordering", "name": "Fixed Ordering Cost", "value": co, "unit": "NGN"},
            {"symbol": "C_holding", "name": "Inventory Holding Cost", "value": ch, "unit": "NGN"},
            {"symbol": "C_stockout", "name": "Unmet-Demand Penalty Cost", "value": cs, "unit": "NGN"},
        ],
        "steps": [
            f"Step 1 (Inventory Operating Cost): C_ord + C_hold + C_short = {co:,.2f} + {ch:,.2f} + {cs:,.2f} = NGN {operating:,.2f}",
            f"Step 2 (Total Inventory Cost Z): C_purchase + Operating = {cp:,.2f} + {operating:,.2f} = NGN {total:,.2f}",
            f"Step 3 (Operating Share): {f'{op_share:.2f}%' if op_share is not None else 'N/A (zero total cost)'} of Z comes from controllable inventory operating costs.",
        ],
        "result": {
            "primary_label": "Total Inventory Cost (Z)",
            "primary_value": total,
            "primary_unit": "NGN",
            "purchase_expenditure_ngn": cp,
            "inventory_operating_cost_ngn": operating,
            "operating_share_pct": op_share,
        },
        "interpretation": (
            f"Total inventory-related cost Z = NGN {total:,.2f}, clearly separated into NGN {cp:,.2f} wholesale purchase "
            f"expenditure and NGN {operating:,.2f} controllable inventory operating costs (ordering, holding, and stockout penalties)."
        ),
        "warnings": [],
        "assumptions": ["All four cost components are measured over the identical planning horizon and currency (NGN) with no double-counting."],
    }


def calc_holding_cost(
    average_inventory: float,
    holding_cost_per_unit: float,
    safety_stock: float = 0.0,
) -> dict[str, Any]:
    avg_i = _num("average_inventory", average_inventory)
    h = _num("holding_cost_per_unit", holding_cost_per_unit)
    ss = _num("safety_stock", safety_stock)
    eff_inv = avg_i + ss
    total_h = eff_inv * h
    return {
        "calculator_key": "holding_cost",
        "title": "Holding Cost",
        "formula_latex": r"C_{\text{hold}} = (I_{\text{avg}} + \text{SS}) \times H",
        "formula_plain": "C_hold = (I_avg + SS) * H",
        "variables": [
            {"symbol": "I_avg", "name": "Average Cycle Inventory", "value": avg_i, "unit": "units"},
            {"symbol": "SS", "name": "Safety Stock Buffer", "value": ss, "unit": "units"},
            {"symbol": "H", "name": "Holding Cost per Unit per Period/Year", "value": h, "unit": "NGN/unit"},
        ],
        "steps": [
            f"Step 1 (Total Average Units Held): I_avg + SS = {avg_i:,.2f} + {ss:,.2f} = {eff_inv:,.2f} units",
            f"Step 2 (Holding Expenditure): {eff_inv:,.2f} × NGN {h:,.4f} = NGN {total_h:,.2f}",
        ],
        "result": {
            "primary_label": "Total Holding Cost",
            "primary_value": total_h,
            "primary_unit": "NGN",
            "cycle_stock_holding_ngn": avg_i * h,
            "safety_stock_holding_ngn": ss * h,
            "total_average_units_held": eff_inv,
        },
        "interpretation": (
            f"Carrying {eff_inv:,.2f} average units at NGN {h:,.2f}/unit incurs NGN {total_h:,.2f} in holding costs "
            f"(cycle stock: NGN {avg_i * h:,.2f}; safety stock buffer: NGN {ss * h:,.2f})."
        ),
        "warnings": [],
        "assumptions": ["Holding cost scales linearly with average physical units held (financing, storage, insurance, and shrinkage)."],
    }


def calc_ordering_cost(
    annual_demand: float,
    order_quantity: float,
    fixed_order_cost: float,
) -> dict[str, Any]:
    d = _num("annual_demand", annual_demand)
    q = _num("order_quantity", order_quantity, allow_zero=False)
    s = _num("fixed_order_cost", fixed_order_cost)
    n_orders = d / q
    total_ord = n_orders * s
    return {
        "calculator_key": "ordering_cost",
        "title": "Ordering Cost",
        "formula_latex": r"C_{\text{order}} = \left(\frac{D}{Q}\right) \times S",
        "formula_plain": "C_order = (D / Q) * S",
        "variables": [
            {"symbol": "D", "name": "Total Horizon / Annual Demand", "value": d, "unit": "units"},
            {"symbol": "Q", "name": "Order Batch Quantity", "value": q, "unit": "units/order"},
            {"symbol": "S", "name": "Fixed Cost per Order", "value": s, "unit": "NGN/order"},
        ],
        "steps": [
            f"Step 1 (Number of Orders): N = D / Q = {d:,.2f} / {q:,.2f} = {n_orders:,.4f} orders",
            f"Step 2 (Total Ordering Cost): N × S = {n_orders:,.4f} × NGN {s:,.2f} = NGN {total_ord:,.2f}",
        ],
        "result": {
            "primary_label": "Total Ordering Cost",
            "primary_value": total_ord,
            "primary_unit": "NGN",
            "expected_orders": n_orders,
            "integer_orders_ceil": int(math.ceil(n_orders - 1e-12)) if n_orders > 0 else 0,
        },
        "interpretation": (
            f"Fulfilling {d:,.0f} units in lots of {q:,.0f} requires {n_orders:,.2f} orders, incurring NGN {total_ord:,.2f} "
            f"in fixed dispatch, transport, and administrative ordering costs."
        ),
        "warnings": [],
        "assumptions": ["Fixed cost S is incurred per order regardless of batch size Q."],
    }


def calc_stockout_cost(
    unmet_units: float,
    shortage_penalty_per_unit: float,
    unit_cost: float | None = None,
    retail_price: float | None = None,
) -> dict[str, Any]:
    u = _num("unmet_units", unmet_units)
    p = _num("shortage_penalty_per_unit", shortage_penalty_per_unit)
    total_pen = u * p
    steps = [f"Step 1 (Total Unmet-Demand Penalty): u × p = {u:,.2f} × NGN {p:,.2f} = NGN {total_pen:,.2f}"]
    vars_list = [
        {"symbol": "u", "name": "Unmet / Stockout Units", "value": u, "unit": "units"},
        {"symbol": "p", "name": "Shortage Penalty per Unit", "value": p, "unit": "NGN/unit"},
    ]
    lost_margin = None
    goodwill = None
    if unit_cost is not None and retail_price is not None:
        c = _num("unit_cost", unit_cost)
        r = _num("retail_price", retail_price)
        lost_margin = u * max(0.0, r - c)
        goodwill = u * max(0.0, p - r)
        vars_list.append({"symbol": "c", "name": "Unit Purchase Cost", "value": c, "unit": "NGN/unit"})
        vars_list.append({"symbol": "r", "name": "Retail Selling Price", "value": r, "unit": "NGN/unit"})
        steps.append(f"Step 2 (Lost Gross Margin): u × (r - c) = {u:,.2f} × NGN {max(0.0, r - c):,.2f} = NGN {lost_margin:,.2f}")
        steps.append(f"Step 3 (Implied Goodwill Penalty): u × max(0, p - r) = NGN {goodwill:,.2f}")
    return {
        "calculator_key": "stockout_cost",
        "title": "Stockout Cost (Unmet-Demand Penalty)",
        "formula_latex": r"C_{\text{stockout}} = u \times p",
        "formula_plain": "C_stockout = u * p",
        "variables": vars_list,
        "steps": steps,
        "result": {
            "primary_label": "Total Stockout Penalty",
            "primary_value": total_pen,
            "primary_unit": "NGN",
            "lost_gross_margin_ngn": lost_margin,
            "implied_goodwill_cost_ngn": goodwill,
        },
        "interpretation": f"Leaving {u:,.0f} units of customer demand unmet imposes an economic shortage cost of NGN {total_pen:,.2f}.",
        "warnings": [],
        "assumptions": ["Lost-sales retail model: unmet demand is not backordered and carries a linear per-unit economic penalty p."],
    }


def calc_inventory_turnover(
    cogs: float,
    average_inventory_value: float,
    period_days: float = DAYS_PER_YEAR,
) -> dict[str, Any]:
    cogs_v = _num("cogs", cogs)
    avg_val = _num("average_inventory_value", average_inventory_value)
    days = _num("period_days", period_days, allow_zero=False)
    warnings: list[str] = []
    if avg_val <= 1e-12:
        warnings.append("Average inventory value is 0; Inventory Turnover is mathematically undefined (zero denominator).")
        return {
            "calculator_key": "inventory_turnover",
            "title": "Inventory Turnover",
            "formula_latex": r"\text{Turnover} = \frac{\text{COGS}}{\text{Average Inventory Value}}, \quad \text{DIO} = \frac{T_{\text{days}}}{\text{Turnover}}",
            "formula_plain": "Turnover = COGS / Average Inventory Value",
            "variables": [
                {"symbol": "COGS", "name": "Cost of Goods Sold", "value": cogs_v, "unit": "NGN"},
                {"symbol": "AvgInv", "name": "Average Inventory Value", "value": avg_val, "unit": "NGN"},
                {"symbol": "T_days", "name": "Period Length", "value": days, "unit": "days"},
            ],
            "steps": ["Denominator Average Inventory Value = 0 → Turnover is explicitly undefined (zero-division prevented)."],
            "result": {
                "primary_label": "Inventory Turnover",
                "primary_value": None,
                "primary_unit": "turns",
                "status": "undefined_zero_average_inventory",
                "days_inventory_outstanding": None,
            },
            "interpretation": "Undefined because average inventory valuation is zero.",
            "warnings": warnings,
            "assumptions": ["COGS and Average Inventory Value must both be valued at unit purchase cost c[i]."],
        }
    turnover = cogs_v / avg_val
    annualized = turnover * (DAYS_PER_YEAR / days)
    dio = (days / turnover) if turnover > 1e-12 else None
    return {
        "calculator_key": "inventory_turnover",
        "title": "Inventory Turnover",
        "formula_latex": r"\text{Turnover} = \frac{\text{COGS}}{\text{Average Inventory Value}}, \quad \text{DIO} = \frac{T_{\text{days}}}{\text{Turnover}}",
        "formula_plain": "Turnover = COGS / Average Inventory Value",
        "variables": [
            {"symbol": "COGS", "name": "Cost of Goods Sold", "value": cogs_v, "unit": "NGN"},
            {"symbol": "AvgInv", "name": "Average Inventory Value", "value": avg_val, "unit": "NGN"},
            {"symbol": "T_days", "name": "Measurement Period", "value": days, "unit": "days"},
        ],
        "steps": [
            f"Step 1 (Period Turnover): {cogs_v:,.2f} / {avg_val:,.2f} = {turnover:,.4f}x",
            f"Step 2 (Annualized Turnover): {turnover:,.4f} × (365 / {days:,.1f}) = {annualized:,.2f}x/year",
            f"Step 3 (Days Inventory Outstanding): {f'{dio:,.2f} days' if dio is not None else 'Undefined (COGS = 0)'}",
        ],
        "result": {
            "primary_label": "Inventory Turnover",
            "primary_value": turnover,
            "primary_unit": "x (turns)",
            "annualized_turnover": annualized,
            "days_inventory_outstanding": dio,
            "status": "defined",
        },
        "interpretation": (
            f"Stock turns over {turnover:,.2f} times over {days:g} days ({annualized:,.2f}x annualized). "
            + (f"On average, capital remains tied up in inventory for {dio:,.1f} days (DIO)." if dio is not None else "")
        ),
        "warnings": warnings,
        "assumptions": ["COGS and Average Inventory Value are both measured on a consistent wholesale cost basis."],
    }


def calc_fill_rate(total_demand_units: float, unmet_demand_units: float) -> dict[str, Any]:
    d = _num("total_demand_units", total_demand_units)
    u = _num("unmet_demand_units", unmet_demand_units)
    if u > d + 1e-9:
        raise ValueError("unmet_demand_units cannot exceed total_demand_units.")
    fulfilled = max(0.0, d - u)
    if d <= 1e-12:
        return {
            "calculator_key": "fill_rate",
            "title": "Fill Rate (Type-2 Service Level)",
            "formula_latex": r"\text{Fill Rate} = \frac{D - u}{D} \times 100\%",
            "formula_plain": "Fill Rate = ((Total Demand - Unmet Demand) / Total Demand) * 100%",
            "variables": [
                {"symbol": "D", "name": "Total Units Demanded", "value": d, "unit": "units"},
                {"symbol": "u", "name": "Unmet Units", "value": u, "unit": "units"},
            ],
            "steps": ["Total demand D = 0 → Fill Rate is explicitly undefined (zero denominator)."],
            "result": {
                "primary_label": "Fill Rate",
                "primary_value": None,
                "primary_unit": "%",
                "status": "undefined_zero_demand",
                "fulfilled_units": 0.0,
            },
            "interpretation": "Fill rate is undefined when total demand is zero.",
            "warnings": ["Zero total demand denominator."],
            "assumptions": ["Fill Rate measures Type-2 unit demand fulfillment, distinct from Cycle Service Level (α)."],
        }
    fr = (fulfilled / d) * 100.0
    return {
        "calculator_key": "fill_rate",
        "title": "Fill Rate (Type-2 Service Level)",
        "formula_latex": r"\text{Fill Rate} = \frac{D - u}{D} \times 100\%",
        "formula_plain": "Fill Rate = ((Total Demand - Unmet Demand) / Total Demand) * 100%",
        "variables": [
            {"symbol": "D", "name": "Total Units Demanded", "value": d, "unit": "units"},
            {"symbol": "u", "name": "Unmet / Stockout Units", "value": u, "unit": "units"},
            {"symbol": "F", "name": "Fulfilled Units (D - u)", "value": fulfilled, "unit": "units"},
        ],
        "steps": [
            f"Step 1 (Fulfilled Units): F = D - u = {d:,.2f} - {u:,.2f} = {fulfilled:,.2f} units",
            f"Step 2 (Fill Rate %): ({fulfilled:,.2f} / {d:,.2f}) × 100% = {fr:,.2f}%",
        ],
        "result": {
            "primary_label": "Demand Fill Rate",
            "primary_value": fr,
            "primary_unit": "%",
            "fulfilled_units": fulfilled,
            "stockout_rate_pct": 100.0 - fr,
            "status": "defined",
        },
        "interpretation": (
            f"{fr:.2f}% of total customer unit demand ({fulfilled:,.0f} of {d:,.0f} units) was fulfilled immediately from stock "
            f"({100.0 - fr:.2f}% lost to stockouts). Distinct from Type-1 Cycle Service Level (α)."
        ),
        "warnings": [],
        "assumptions": ["Measures volume-weighted unit demand satisfaction (Type-2 service)."],
    }


def calc_budget_utilization(purchase_expenditure: float, available_budget: float) -> dict[str, Any]:
    spend = _num("purchase_expenditure", purchase_expenditure)
    bud = _num("available_budget", available_budget)
    rem = bud - spend
    warnings: list[str] = []
    if bud <= 1e-12:
        warnings.append("Available budget is 0; Budget Utilization % is undefined.")
        return {
            "calculator_key": "budget_utilization",
            "title": "Budget Utilization",
            "formula_latex": r"\text{Budget Utilization} = \frac{\text{Purchase Expenditure}}{B} \times 100\%",
            "formula_plain": "Budget Utilization = (Purchase Expenditure / Available Budget) * 100%",
            "variables": [
                {"symbol": "E", "name": "Purchase Expenditure", "value": spend, "unit": "NGN"},
                {"symbol": "B", "name": "Available Purchasing Budget", "value": bud, "unit": "NGN"},
            ],
            "steps": ["Available budget B = 0 → Budget Utilization % is explicitly undefined."],
            "result": {
                "primary_label": "Budget Utilization",
                "primary_value": None,
                "primary_unit": "%",
                "remaining_budget_ngn": rem,
                "status": "undefined_zero_budget",
            },
            "interpretation": "Budget utilization percentage is undefined when budget is NGN 0.",
            "warnings": warnings,
            "assumptions": ["Compares wholesale purchasing spend against allocated working-capital limit B."],
        }
    util = (spend / bud) * 100.0
    if spend > bud + 1e-6:
        warnings.append(f"Over-budget alert: Expenditure exceeds available capital by NGN {spend - bud:,.2f}.")
    return {
        "calculator_key": "budget_utilization",
        "title": "Budget Utilization",
        "formula_latex": r"\text{Budget Utilization} = \frac{\text{Purchase Expenditure}}{B} \times 100\%",
        "formula_plain": "Budget Utilization = (Purchase Expenditure / Available Budget) * 100%",
        "variables": [
            {"symbol": "E", "name": "Purchase Expenditure", "value": spend, "unit": "NGN"},
            {"symbol": "B", "name": "Available Purchasing Budget", "value": bud, "unit": "NGN"},
        ],
        "steps": [
            f"Step 1 (Utilization Ratio): ({spend:,.2f} / {bud:,.2f}) × 100% = {util:,.2f}%",
            f"Step 2 (Remaining Capital): B - E = {bud:,.2f} - {spend:,.2f} = NGN {rem:,.2f}",
        ],
        "result": {
            "primary_label": "Budget Utilization",
            "primary_value": util,
            "primary_unit": "%",
            "remaining_budget_ngn": rem,
            "is_over_budget": bool(spend > bud + 1e-6),
            "status": "defined",
        },
        "interpretation": (
            f"Purchasing consumes {util:.2f}% of the NGN {bud:,.2f} capital budget, leaving NGN {rem:,.2f} in unallocated working capital."
        ),
        "warnings": warnings,
        "assumptions": ["Evaluated against period or horizon purchasing budget B."],
    }


def calc_average_inventory(
    beginning_inventory: float | None = None,
    ending_inventory: float | None = None,
    order_quantity: float | None = None,
    safety_stock: float = 0.0,
    unit_cost: float | None = None,
) -> dict[str, Any]:
    if beginning_inventory is not None and ending_inventory is not None:
        ib = _num("beginning_inventory", beginning_inventory)
        ie = _num("ending_inventory", ending_inventory)
        avg_u = 0.5 * (ib + ie)
        formula_latex = r"I_{\text{avg}} = \frac{I_{\text{begin}} + I_{\text{end}}}{2}"
        formula_plain = "I_avg = (I_begin + I_end) / 2"
        vars_list = [
            {"symbol": "I_begin", "name": "Beginning Inventory", "value": ib, "unit": "units"},
            {"symbol": "I_end", "name": "Ending Inventory", "value": ie, "unit": "units"},
        ]
        steps = [f"Step 1 (Period Midpoint Average): ({ib:,.2f} + {ie:,.2f}) / 2 = {avg_u:,.2f} units"]
        mode = "beginning_ending_midpoint"
    elif order_quantity is not None:
        q = _num("order_quantity", order_quantity)
        ss = _num("safety_stock", safety_stock)
        avg_u = (q / 2.0) + ss
        formula_latex = r"I_{\text{avg}} = \frac{Q}{2} + \text{SS}"
        formula_plain = "I_avg = (Q / 2) + SS"
        vars_list = [
            {"symbol": "Q", "name": "Order Quantity", "value": q, "unit": "units"},
            {"symbol": "SS", "name": "Safety Stock", "value": ss, "unit": "units"},
        ]
        steps = [
            f"Step 1 (Average Cycle Stock): Q / 2 = {q:,.2f} / 2 = {q / 2.0:,.2f} units",
            f"Step 2 (Add Safety Stock): {q / 2.0:,.2f} + {ss:,.2f} = {avg_u:,.2f} units",
        ]
        mode = "cycle_plus_safety_stock"
    else:
        raise ValueError("Provide either (beginning_inventory & ending_inventory) or (order_quantity & optional safety_stock).")

    valuation = None
    if unit_cost is not None:
        c = _num("unit_cost", unit_cost)
        valuation = avg_u * c
        vars_list.append({"symbol": "c", "name": "Unit Purchase Cost", "value": c, "unit": "NGN/unit"})
        steps.append(f"Step {len(steps) + 1} (Average Inventory Valuation): {avg_u:,.2f} × NGN {c:,.2f} = NGN {valuation:,.2f}")

    return {
        "calculator_key": "average_inventory",
        "title": "Average Inventory Level",
        "formula_latex": formula_latex,
        "formula_plain": formula_plain,
        "variables": vars_list,
        "steps": steps,
        "result": {
            "primary_label": "Average Inventory",
            "primary_value": avg_u,
            "primary_unit": "units",
            "average_inventory_value_ngn": valuation,
            "mode": mode,
        },
        "interpretation": (
            f"Average physical stock held is {avg_u:,.2f} units"
            + (f", tying up NGN {valuation:,.2f} in working capital." if valuation is not None else ".")
        ),
        "warnings": [],
        "assumptions": ["Assumes uniform demand depletion between inventory observations or replenishment cycles."],
    }


def calc_abc_classification(items: Sequence[dict[str, Any]]) -> dict[str, Any]:
    if not items:
        raise ValueError("Provide at least one SKU item for ABC Classification.")
    computed = []
    for idx, it in enumerate(items):
        name = str(it.get("product_name") or it.get("product_id") or f"SKU-{idx + 1}")
        pid = str(it.get("product_id") or f"SKU-{idx + 1}")
        d = _num(f"annual_demand[{pid}]", it["annual_demand"])
        c = _num(f"unit_cost[{pid}]", it["unit_cost"])
        val = d * c
        computed.append({"product_id": pid, "product_name": name, "annual_demand": d, "unit_cost": c, "annual_value_ngn": val})

    computed.sort(key=lambda r: -r["annual_value_ngn"])
    total_val = sum(r["annual_value_ngn"] for r in computed)
    cum = 0.0
    counts = {"A": 0, "B": 0, "C": 0}
    steps = [f"Step 1 (Total Annual Consumption Value): Σ(D_i × c_i) = NGN {total_val:,.2f}"]
    for idx, r in enumerate(computed):
        share = (r["annual_value_ngn"] / total_val * 100.0) if total_val > 0 else 0.0
        prev_cum = cum
        cum += share
        cls = "A" if (idx == 0 or prev_cum < 80.0) else ("B" if prev_cum < 95.0 else "C")
        r["value_share_pct"] = round(share, 2)
        r["cumulative_share_pct"] = round(min(100.0, cum), 2)
        r["abc_class"] = cls
        counts[cls] += 1
        steps.append(
            f"Rank {idx + 1} ({r['product_name']}): D×c = NGN {r['annual_value_ngn']:,.0f} ({r['value_share_pct']:.2f}%, cumulative {r['cumulative_share_pct']:.2f}%) → Class {cls}"
        )

    return {
        "calculator_key": "abc_classification",
        "title": "ABC Pareto Inventory Classification",
        "formula_latex": r"V_i = D_i \cdot c_i, \qquad s_i = \frac{V_i}{\sum_j V_j} \times 100\%",
        "formula_plain": "V_i = D_i * c_i; sort descending; Class A <= 80%, Class B <= 95%, Class C > 95%",
        "variables": [
            {"symbol": "D_i", "name": "Annual Demand of SKU i", "value": len(items), "unit": "SKUs evaluated"},
            {"symbol": "c_i", "name": "Unit Cost of SKU i", "value": total_val, "unit": "Total NGN/year"},
        ],
        "steps": steps,
        "result": {
            "primary_label": "Total Annual Consumption Value",
            "primary_value": total_val,
            "primary_unit": "NGN/year",
            "class_counts": counts,
            "classified_items": computed,
        },
        "interpretation": (
            f"Classified {len(computed)} SKUs totaling NGN {total_val:,.0f}/yr: {counts['A']} Class A (tight MILP & cycle-count priority), "
            f"{counts['B']} Class B (moderate control), and {counts['C']} Class C (simple periodic control)."
        ),
        "warnings": [],
        "assumptions": ["Standard Pareto cutoffs: Class A (first ~80% of annual value), Class B (next ~15%), Class C (remaining ~5%)."],
    }


def calc_reorder_frequency(
    annual_demand: float,
    order_quantity: float,
    operating_days_per_year: float = DAYS_PER_YEAR,
) -> dict[str, Any]:
    d = _num("annual_demand", annual_demand)
    q = _num("order_quantity", order_quantity, allow_zero=False)
    days_yr = _num("operating_days_per_year", operating_days_per_year, allow_zero=False)
    freq = d / q
    cycle_days = (days_yr / freq) if freq > 1e-12 else None
    monthly = freq / 12.0
    return {
        "calculator_key": "reorder_frequency",
        "title": "Reorder Frequency & Ordering Cycle",
        "formula_latex": r"N = \frac{D}{Q}, \qquad T_{\text{cycle}} = \frac{\text{Days}_{\text{year}}}{N}",
        "formula_plain": "N = D / Q orders/year; T_cycle = Operating Days / N days",
        "variables": [
            {"symbol": "D", "name": "Annual Demand", "value": d, "unit": "units/year"},
            {"symbol": "Q", "name": "Order Quantity", "value": q, "unit": "units/order"},
            {"symbol": "Days", "name": "Operating Days per Year", "value": days_yr, "unit": "days/year"},
        ],
        "steps": [
            f"Step 1 (Orders per Year): N = D / Q = {d:,.2f} / {q:,.2f} = {freq:,.4f} orders/year ({monthly:,.2f}/month)",
            f"Step 2 (Days Between Orders): T_cycle = {days_yr:,.0f} / {freq:,.4f} = {f'{cycle_days:,.2f} days' if cycle_days is not None else 'Undefined (D = 0)'}",
        ],
        "result": {
            "primary_label": "Expected Reorder Frequency",
            "primary_value": freq,
            "primary_unit": "orders/year",
            "orders_per_month": monthly,
            "cycle_length_days": cycle_days,
        },
        "interpretation": (
            f"Ordering {q:,.0f} units per replenishment results in {freq:,.2f} orders/year (~{monthly:,.2f}/month), "
            + (f"placing an order every {cycle_days:,.1f} operating days." if cycle_days is not None else "with zero orders required because D = 0.")
        ),
        "warnings": [],
        "assumptions": ["Assumes steady demand rate D across the operating year."],
    }


CALCULATOR_REGISTRY: dict[str, dict[str, Any]] = {
    "eoq": {"fn": calc_eoq_card, "title": "Economic Order Quantity (EOQ)", "category": "Replenishment"},
    "rop": {"fn": calc_rop_card, "title": "Reorder Point (ROP)", "category": "Replenishment"},
    "safety_stock": {"fn": calc_safety_stock_card, "title": "Safety Stock (SS)", "category": "Risk & Buffer"},
    "total_inventory_cost": {"fn": calc_total_inventory_cost, "title": "Total Inventory Cost", "category": "Cost"},
    "holding_cost": {"fn": calc_holding_cost, "title": "Holding Cost", "category": "Cost"},
    "ordering_cost": {"fn": calc_ordering_cost, "title": "Ordering Cost", "category": "Cost"},
    "stockout_cost": {"fn": calc_stockout_cost, "title": "Stockout Cost", "category": "Cost"},
    "inventory_turnover": {"fn": calc_inventory_turnover, "title": "Inventory Turnover", "category": "Efficiency"},
    "fill_rate": {"fn": calc_fill_rate, "title": "Fill Rate", "category": "Service"},
    "budget_utilization": {"fn": calc_budget_utilization, "title": "Budget Utilization", "category": "Capital"},
    "average_inventory": {"fn": calc_average_inventory, "title": "Average Inventory", "category": "Stock Level"},
    "abc_classification": {"fn": calc_abc_classification, "title": "ABC Classification", "category": "Prioritization"},
    "reorder_frequency": {"fn": calc_reorder_frequency, "title": "Reorder Frequency", "category": "Replenishment"},
}


def run_calculator(calculator_key: str, inputs: dict[str, Any]) -> dict[str, Any]:
    """Dispatch any of the 13 mathematical calculators by key with input validation."""
    if calculator_key not in CALCULATOR_REGISTRY:
        raise ValueError(
            f"Unknown calculator '{calculator_key}'. Supported calculators: {sorted(CALCULATOR_REGISTRY.keys())}."
        )
    fn = CALCULATOR_REGISTRY[calculator_key]["fn"]
    try:
        return fn(**inputs)
    except TypeError as exc:
        raise ValueError(f"Invalid parameter set for calculator '{calculator_key}': {exc}") from exc
