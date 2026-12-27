"""Reproducible Monte Carlo Evaluation Engine (Section 8).

Methodological Transparency:
- The MILP optimizer solves ONCE using deterministic forecast demand (d_forecast).
- Monte Carlo simulation generates S stochastic realized demand trajectories using
  a fixed random seed and Common Random Numbers (CRN) to evaluate BOTH the
  forecast-planned MILP policy and the conventional (s, Q) baseline policy under
  identical uncertain realized demand, initial stock, and resource constraints.
- This engine does NOT claim to be a two-stage stochastic optimizer; it evaluates
  out-of-sample stochastic performance of deterministic MILP vs baseline policies.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from naijasme.config import (
    DEFAULT_MONTE_CARLO_RUNS,
    DEFAULT_SEED,
    DEFAULT_SERVICE_LEVEL,
    MAX_MONTE_CARLO_RUNS,
)
from naijasme.engine.baseline import compute_baseline_policy_parameters
from naijasme.engine.milp_optimizer import OptimizationProblem, solve_inventory_milp

SUPPORTED_DISTRIBUTIONS = ("normal_truncated", "poisson", "negative_binomial")


def _summarize_series(values: np.ndarray) -> dict[str, float | None]:
    valid = values[np.isfinite(values)]
    if valid.size == 0:
        return {
            "mean": None,
            "std": None,
            "se_mean": None,
            "ci95_low": None,
            "ci95_high": None,
            "median": None,
            "q1": None,
            "q3": None,
            "iqr": None,
            "p5": None,
            "p95": None,
            "cvar95_high": None,
            "cvar05_low": None,
            "min": None,
            "max": None,
        }
    mean_v = float(np.mean(valid))
    std_v = float(np.std(valid, ddof=1)) if valid.size > 1 else 0.0
    se_v = float(std_v / math.sqrt(valid.size)) if valid.size > 0 else 0.0
    q1 = float(np.percentile(valid, 25))
    q3 = float(np.percentile(valid, 75))
    p5 = float(np.percentile(valid, 5))
    p95 = float(np.percentile(valid, 95))
    hi_tail = valid[valid >= p95]
    lo_tail = valid[valid <= p5]
    return {
        "mean": mean_v,
        "std": std_v,
        "se_mean": se_v,
        "ci95_low": float(mean_v - 1.96 * se_v),
        "ci95_high": float(mean_v + 1.96 * se_v),
        "median": float(np.median(valid)),
        "q1": q1,
        "q3": q3,
        "iqr": float(q3 - q1),
        "p5": p5,
        "p95": p95,
        "cvar95_high": float(np.mean(hi_tail)) if hi_tail.size > 0 else p95,
        "cvar05_low": float(np.mean(lo_tail)) if lo_tail.size > 0 else p5,
        "min": float(np.min(valid)),
        "max": float(np.max(valid)),
    }


def _build_ecdf(values: np.ndarray, n_points: int = 25) -> dict[str, list[float]]:
    valid = np.sort(values[np.isfinite(values)])
    if valid.size == 0:
        return {"x": [], "cdf_pct": []}
    probs = np.linspace(0.0, 100.0, n_points)
    xs = [float(np.percentile(valid, p)) for p in probs]
    return {"x": xs, "cdf_pct": [round(float(p), 2) for p in probs]}


def _build_histogram_pair(
    opt_vals: np.ndarray,
    base_vals: np.ndarray,
    n_bins: int = 20,
) -> dict[str, Any]:
    opt_valid = opt_vals[np.isfinite(opt_vals)]
    base_valid = base_vals[np.isfinite(base_vals)]
    combined = np.concatenate([opt_valid, base_valid])
    if combined.size == 0:
        return {
            "bin_edges": [],
            "bin_labels": [],
            "optimized_counts": [],
            "baseline_counts": [],
            "optimized_prob_pct": [],
            "baseline_prob_pct": [],
        }

    lo = float(np.min(combined))
    hi = float(np.max(combined))
    if abs(hi - lo) <= 1e-9:
        lo -= 1.0
        hi += 1.0
    edges = np.linspace(lo, hi, n_bins + 1)
    opt_counts, _ = np.histogram(opt_valid, bins=edges)
    base_counts, _ = np.histogram(base_valid, bins=edges)
    n_opt = max(1, int(opt_valid.size))
    n_base = max(1, int(base_valid.size))
    labels = [f"{edges[i]:,.1f} - {edges[i + 1]:,.1f}" for i in range(n_bins)]
    return {
        "bin_edges": [float(e) for e in edges.tolist()],
        "bin_labels": labels,
        "optimized_counts": [int(c) for c in opt_counts.tolist()],
        "baseline_counts": [int(c) for c in base_counts.tolist()],
        "optimized_prob_pct": [round((int(c) / n_opt) * 100.0, 2) for c in opt_counts.tolist()],
        "baseline_prob_pct": [round((int(c) / n_base) * 100.0, 2) for c in base_counts.tolist()],
    }


SCENARIO_REGIME_TABLE: list[dict[str, Any]] = [
    {"id": "normal", "label": "Normal Market", "prob": 0.55, "demand_mult": 1.00, "budget_mult": 1.00},
    {"id": "festive_surge", "label": "Festive Demand Surge (+25%)", "prob": 0.20, "demand_mult": 1.25, "budget_mult": 1.00},
    {"id": "credit_squeeze", "label": "Credit Squeeze (-15% Budget)", "prob": 0.15, "demand_mult": 1.00, "budget_mult": 0.85},
    {"id": "stagflation", "label": "Combined Stress (+15% D, -10% B)", "prob": 0.10, "demand_mult": 1.15, "budget_mult": 0.90},
]


def _generate_crn_lead_time_delay_mask(
    problem: OptimizationProblem,
    n_simulations: int,
    seed: int,
) -> np.ndarray:
    """Generate CRN boolean delay mask (S, N, T) where True means order slips arrival to period t+1."""
    rng = np.random.default_rng(int(seed) + 10007)
    n_products, n_periods = problem.demands.shape
    delayed = np.zeros((n_simulations, n_products, n_periods), dtype=bool)
    for i, p in enumerate(problem.products):
        lt_mean = float(p.lead_time_days)
        lt_sd = float(p.lead_time_std) if (p.lead_time_std is not None and p.lead_time_std > 0) else (0.25 * lt_mean)
        if lt_sd <= 1e-9:
            continue
        draws = np.maximum(0.0, rng.normal(loc=lt_mean, scale=lt_sd, size=(n_simulations, n_periods)))
        # Order slips to next planning period if realized lead time exceeds nominal SLA + 1.5 days or period length
        slip_threshold = min(float(problem.period_days), lt_mean + 1.5)
        delayed[:, i, :] = draws > slip_threshold
    return delayed


def _generate_crn_scenario_regimes(
    n_simulations: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Sample per-replication macroeconomic regimes under an independent seeded CRN stream."""
    rng = np.random.default_rng(int(seed) + 20011)
    probs = [r["prob"] for r in SCENARIO_REGIME_TABLE]
    idx = rng.choice(len(SCENARIO_REGIME_TABLE), size=n_simulations, p=probs)
    d_mults = np.array([SCENARIO_REGIME_TABLE[k]["demand_mult"] for k in idx], dtype=float)
    b_mults = np.array([SCENARIO_REGIME_TABLE[k]["budget_mult"] for k in idx], dtype=float)
    labels = [SCENARIO_REGIME_TABLE[k]["id"] for k in idx]
    return d_mults, b_mults, labels


def _generate_crn_demand_tensor(
    problem: OptimizationProblem,
    n_simulations: int,
    seed: int,
    distribution: str,
) -> np.ndarray:
    """Generate nonnegative integer realized demand tensor of shape (S, N, T) with fixed seed."""
    rng = np.random.default_rng(int(seed))
    forecast = np.asarray(problem.demands, dtype=float)
    n_products, n_periods = forecast.shape
    period_stds = np.array(
        [p.daily_demand_std * math.sqrt(problem.period_days) for p in problem.products],
        dtype=float,
    )

    realized = np.zeros((n_simulations, n_products, n_periods), dtype=int)

    for i in range(n_products):
        sigma_i = float(period_stds[i])
        for t in range(n_periods):
            mu = float(forecast[i, t])
            if mu <= 0.0:
                realized[:, i, t] = 0
                continue

            if distribution == "poisson":
                draws = rng.poisson(lam=mu, size=n_simulations)
            elif distribution == "normal_truncated":
                sd = sigma_i if sigma_i > 0.0 else math.sqrt(mu)
                draws = np.rint(rng.normal(loc=mu, scale=sd, size=n_simulations))
                draws = np.maximum(0.0, draws).astype(int)
            elif distribution == "negative_binomial":
                var = sigma_i ** 2
                if var > mu + 1e-9:
                    # Parametrize NB(r, p) with mean=mu, var=mu + mu^2/r = var => r = mu^2 / (var - mu)
                    r_param = (mu ** 2) / (var - mu)
                    p_param = r_param / (r_param + mu)
                    draws = rng.negative_binomial(n=r_param, p=p_param, size=n_simulations)
                else:
                    draws = rng.poisson(lam=mu, size=n_simulations)
            else:
                raise ValueError(
                    f"Unsupported demand distribution '{distribution}'. "
                    f"Choose from {SUPPORTED_DISTRIBUTIONS}."
                )
            realized[:, i, t] = draws

    return realized


def _evaluate_schedule_on_realized_paths(
    *,
    problem: OptimizationProblem,
    realized_tensor: np.ndarray,
    planned_q: np.ndarray | None,
    mode: str,
    service_level: float,
    delay_mask: np.ndarray | None = None,
    budget_multipliers: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """Execute either the forecast-planned MILP policy or the (s, Q) baseline over S CRN paths.

    Respects budget B[t], supplier [MOQ, M], optional stochastic lead-time shipment delays
    (in-transit carry to t+1), optional scenario budget shocks, and non-anticipative storage guards.
    """
    n_sims, n_products, n_periods = realized_tensor.shape
    products = problem.products
    forecast = np.asarray(problem.demands, dtype=float)
    budgets = np.asarray(problem.budgets, dtype=float)
    storage = np.asarray(problem.storage_capacities, dtype=float)

    c = np.array([p.unit_cost for p in products], dtype=float)
    k = np.array([p.fixed_order_cost for p in products], dtype=float)
    h = np.array([p.holding_cost_per_period for p in products], dtype=float)
    p_pen = np.array([p.shortage_penalty for p in products], dtype=float)
    v = np.array([p.storage_volume for p in products], dtype=float)
    moq = np.array([p.moq for p in products], dtype=int)
    m_max = np.array([p.max_supplier_qty for p in products], dtype=int)
    i0 = np.array([p.initial_inventory for p in products], dtype=int)
    base_total_budget = float(np.sum(budgets))

    if mode == "baseline":
        b_params = compute_baseline_policy_parameters(
            products=products,
            demands=forecast,
            period_days=problem.period_days,
            service_level=service_level,
        )
        fixed_q = np.array([row["fixed_order_quantity_Q"] for row in b_params], dtype=int)
        trigger_s = np.array([row["reorder_trigger_s"] for row in b_params], dtype=int)
        avg_daily = np.array([row["avg_daily_demand"] for row in b_params], dtype=float)
        sku_ids = [p.product_id for p in products]
    else:
        assert planned_q is not None
        trim_order = sorted(
            range(n_products),
            key=lambda i: (-((p_pen[i] - c[i]) / max(c[i], 1e-9)), products[i].product_id),
        )

    total_costs = np.zeros(n_sims, dtype=float)
    purchase_costs = np.zeros(n_sims, dtype=float)
    holding_costs = np.zeros(n_sims, dtype=float)
    ordering_costs = np.zeros(n_sims, dtype=float)
    shortage_costs = np.zeros(n_sims, dtype=float)
    unmet_units_arr = np.zeros(n_sims, dtype=float)
    fill_rates = np.full(n_sims, np.nan, dtype=float)
    stockout_freq_pcts = np.zeros(n_sims, dtype=float)
    any_stockout = np.zeros(n_sims, dtype=float)
    budget_utils = np.full(n_sims, np.nan, dtype=float)

    total_sku_periods = float(n_products * n_periods)

    for s in range(n_sims):
        inv_prev = i0.copy().astype(float)
        in_transit = np.zeros(n_products, dtype=float)
        b_scale = float(budget_multipliers[s]) if budget_multipliers is not None else 1.0
        total_budget = base_total_budget * b_scale

        run_purch = 0.0
        run_order = 0.0
        run_hold = 0.0
        run_short = 0.0
        run_unmet = 0.0
        run_demand = 0.0
        run_stockout_events = 0

        for t in range(n_periods):
            d_plan = forecast[:, t]
            d_real = realized_tensor[s, :, t]
            rem_budget = float(budgets[t]) * b_scale

            # Arrive any prior period delayed shipments at start of period t
            inv_start = inv_prev + in_transit
            in_transit = np.zeros(n_products, dtype=float)

            proj_end = np.maximum(0.0, inv_start - d_plan)
            cur_vol = float(np.sum(v * proj_end))

            q_t = np.zeros(n_products, dtype=int)
            y_t = np.zeros(n_products, dtype=int)

            if mode == "baseline":
                triggered = [
                    i for i in range(n_products)
                    if inv_start[i] <= trigger_s[i] and fixed_q[i] > 0 and moq[i] <= m_max[i]
                ]
                triggered.sort(key=lambda i: (inv_start[i] / max(avg_daily[i], 1e-9), sku_ids[i]))
                for i in triggered:
                    des = int(fixed_q[i])
                    bud_cap = int(math.floor((rem_budget / c[i]) + 1e-9)) if c[i] > 0 else int(m_max[i])
                    if v[i] > 0:
                        rem_vol = float(storage[t] - cur_vol)
                        stor_cap = max(
                            0, int(math.floor((d_plan[i] - inv_start[i] + proj_end[i]) + (rem_vol / v[i]) + 1e-9))
                        )
                    else:
                        stor_cap = int(m_max[i])
                    feas = min(des, int(m_max[i]), max(0, bud_cap), max(0, stor_cap))
                    if feas >= int(moq[i]) and feas > 0:
                        q_t[i] = feas
                        y_t[i] = 1
                        rem_budget = max(0.0, rem_budget - c[i] * feas)
                        new_pe = max(0.0, inv_start[i] + feas - d_plan[i])
                        cur_vol += float(v[i] * (new_pe - proj_end[i]))
                        proj_end[i] = new_pe
            else:
                assert planned_q is not None
                for i in trim_order:
                    des = int(planned_q[i, t])
                    if des <= 0:
                        continue
                    bud_cap = int(math.floor((rem_budget / c[i]) + 1e-9)) if c[i] > 0 else int(m_max[i])
                    if v[i] > 0:
                        rem_vol = float(storage[t] - cur_vol)
                        stor_cap = max(
                            0, int(math.floor((d_plan[i] - inv_start[i] + proj_end[i]) + (rem_vol / v[i]) + 1e-9))
                        )
                    else:
                        stor_cap = int(m_max[i])
                    feas = min(des, int(m_max[i]), max(0, bud_cap), max(0, stor_cap))
                    if feas >= int(moq[i]) and feas > 0:
                        q_t[i] = feas
                        y_t[i] = 1
                        rem_budget = max(0.0, rem_budget - c[i] * feas)
                        new_pe = max(0.0, inv_start[i] + feas - d_plan[i])
                        cur_vol += float(v[i] * (new_pe - proj_end[i]))
                        proj_end[i] = new_pe

            # Apply stochastic lead-time arrival slippage if enabled
            if delay_mask is not None:
                is_del = delay_mask[s, :, t]
                q_arrived = np.where(is_del, 0.0, q_t.astype(float))
                in_transit = np.where(is_del, q_t.astype(float), 0.0)
            else:
                q_arrived = q_t.astype(float)

            avail = inv_start + q_arrived
            fulfilled = np.minimum(avail, d_real)
            unmet = d_real - fulfilled
            ending = avail - fulfilled

            run_purch += float(np.sum(c * q_t))
            run_order += float(np.sum(k * y_t))
            run_hold += float(np.sum(h * ending))
            run_short += float(np.sum(p_pen * unmet))
            run_unmet += float(np.sum(unmet))
            run_demand += float(np.sum(d_real))
            run_stockout_events += int(np.sum(unmet > 0))
            inv_prev = ending

        purchase_costs[s] = run_purch
        ordering_costs[s] = run_order
        holding_costs[s] = run_hold
        shortage_costs[s] = run_short
        total_costs[s] = run_purch + run_order + run_hold + run_short
        unmet_units_arr[s] = run_unmet
        if run_demand > 0.0:
            fill_rates[s] = ((run_demand - run_unmet) / run_demand) * 100.0
        stockout_freq_pcts[s] = (run_stockout_events / total_sku_periods) * 100.0 if total_sku_periods > 0 else 0.0
        any_stockout[s] = 1.0 if run_stockout_events > 0 else 0.0
        if total_budget > 0.0:
            budget_utils[s] = (run_purch / total_budget) * 100.0

    return {
        "total_inventory_cost": total_costs,
        "purchase_expenditure": purchase_costs,
        "holding_cost": holding_costs,
        "ordering_cost": ordering_costs,
        "unmet_demand_cost": shortage_costs,
        "unmet_demand_units": unmet_units_arr,
        "fill_rate_pct": fill_rates,
        "stockout_frequency_pct": stockout_freq_pcts,
        "any_stockout_indicator": any_stockout,
        "budget_utilization_pct": budget_utils,
    }


def run_monte_carlo_evaluation(
    problem: OptimizationProblem,
    *,
    n_simulations: int = DEFAULT_MONTE_CARLO_RUNS,
    seed: int = DEFAULT_SEED,
    distribution: str = "normal_truncated",
    service_level: float = DEFAULT_SERVICE_LEVEL,
    enable_lead_time_uncertainty: bool = False,
    scenario_uncertainty_mode: str = "none",
    include_scenario_comparison: bool = False,
) -> dict[str, Any]:
    """Run reproducible Common-Random-Numbers Monte Carlo evaluation of MILP vs Baseline."""
    if not isinstance(n_simulations, int) or n_simulations < 1 or n_simulations > MAX_MONTE_CARLO_RUNS:
        raise ValueError(f"n_simulations must be an integer between 1 and {MAX_MONTE_CARLO_RUNS}.")
    if distribution not in SUPPORTED_DISTRIBUTIONS:
        raise ValueError(f"distribution must be one of {SUPPORTED_DISTRIBUTIONS}; got '{distribution}'.")
    if scenario_uncertainty_mode not in {"none", "regime_mix"}:
        raise ValueError("scenario_uncertainty_mode must be 'none' or 'regime_mix'.")

    # Step 1: Solve deterministic MILP ONCE using forecast demand only
    milp_plan = solve_inventory_milp(problem)
    if not milp_plan["solver"]["is_feasible"] or milp_plan["decisions"] is None:
        return {
            "feasible": False,
            "solver_status": milp_plan["solver"]["status"],
            "infeasibility_reasons": milp_plan["solver"]["infeasibility_reasons"],
            "explanation": (
                "Monte Carlo evaluation aborted because the underlying forecast MILP is not feasible."
            ),
        }

    planned_q = np.array(milp_plan["decisions"]["purchase_quantities"], dtype=int)

    # Step 2: Generate reproducible Common Random Numbers realized demand tensor (S, N, T)
    realized_tensor = _generate_crn_demand_tensor(
        problem=problem,
        n_simulations=n_simulations,
        seed=seed,
        distribution=distribution,
    )

    # Optional CRN Scenario Regime Uncertainty (independent RNG stream so base demand stays untouched when off)
    budget_mults = None
    regime_counts: dict[str, int] | None = None
    if scenario_uncertainty_mode == "regime_mix":
        d_mults, budget_mults, reg_labels = _generate_crn_scenario_regimes(n_simulations, seed)
        realized_tensor = np.maximum(0, np.rint(realized_tensor * d_mults[:, None, None])).astype(int)
        regime_counts = {r["id"]: reg_labels.count(r["id"]) for r in SCENARIO_REGIME_TABLE}

    # Optional CRN Supplier Lead-Time Delivery Delay Uncertainty
    delay_mask = (
        _generate_crn_lead_time_delay_mask(problem, n_simulations, seed)
        if enable_lead_time_uncertainty
        else None
    )

    # Step 3: Evaluate both policies on the EXACT SAME realized trajectories
    opt_runs = _evaluate_schedule_on_realized_paths(
        problem=problem,
        realized_tensor=realized_tensor,
        planned_q=planned_q,
        mode="optimized",
        service_level=service_level,
        delay_mask=delay_mask,
        budget_multipliers=budget_mults,
    )
    base_runs = _evaluate_schedule_on_realized_paths(
        problem=problem,
        realized_tensor=realized_tensor,
        planned_q=None,
        mode="baseline",
        service_level=service_level,
        delay_mask=delay_mask,
        budget_multipliers=budget_mults,
    )

    metric_keys = [
        "total_inventory_cost",
        "purchase_expenditure",
        "holding_cost",
        "ordering_cost",
        "unmet_demand_cost",
        "unmet_demand_units",
        "fill_rate_pct",
        "stockout_frequency_pct",
        "budget_utilization_pct",
    ]

    opt_summary = {k: _summarize_series(opt_runs[k]) for k in metric_keys}
    base_summary = {k: _summarize_series(base_runs[k]) for k in metric_keys}

    opt_summary["runs_with_any_stockout_pct"] = float(np.mean(opt_runs["any_stockout_indicator"]) * 100.0)
    base_summary["runs_with_any_stockout_pct"] = float(np.mean(base_runs["any_stockout_indicator"]) * 100.0)

    paired_savings = base_runs["total_inventory_cost"] - opt_runs["total_inventory_cost"]
    paired_fill_diff = opt_runs["fill_rate_pct"] - base_runs["fill_rate_pct"]
    win_rate_pct = float(np.mean(paired_savings > 0.0) * 100.0)

    cost_histogram = _build_histogram_pair(opt_runs["total_inventory_cost"], base_runs["total_inventory_cost"], n_bins=20)
    fill_histogram = _build_histogram_pair(opt_runs["fill_rate_pct"], base_runs["fill_rate_pct"], n_bins=20)
    budget_histogram = _build_histogram_pair(opt_runs["budget_utilization_pct"], base_runs["budget_utilization_pct"], n_bins=15)

    # Empirical Cumulative Distribution Functions (ECDF) & Box-Plot Summaries
    ecdf_curves = {
        "total_cost": {
            "optimized": _build_ecdf(opt_runs["total_inventory_cost"]),
            "baseline": _build_ecdf(base_runs["total_inventory_cost"]),
        },
        "fill_rate": {
            "optimized": _build_ecdf(opt_runs["fill_rate_pct"]),
            "baseline": _build_ecdf(base_runs["fill_rate_pct"]),
        },
    }

    def _box(s_dict: dict[str, Any]) -> dict[str, float | None]:
        return {k: s_dict[k] for k in ("min", "p5", "q1", "median", "q3", "p95", "max", "mean")}

    box_plots = {
        "total_cost": {"optimized": _box(opt_summary["total_inventory_cost"]), "baseline": _box(base_summary["total_inventory_cost"])},
        "fill_rate": {"optimized": _box(opt_summary["fill_rate_pct"]), "baseline": _box(base_summary["fill_rate_pct"])},
        "budget_utilization": {"optimized": _box(opt_summary["budget_utilization_pct"]), "baseline": _box(base_summary["budget_utilization_pct"])},
    }

    worst_case_outcomes = {
        "optimized": {
            "worst_total_cost_ngn": opt_summary["total_inventory_cost"]["max"],
            "cvar95_total_cost_ngn": opt_summary["total_inventory_cost"]["cvar95_high"],
            "lowest_fill_rate_pct": opt_summary["fill_rate_pct"]["min"],
            "worst_unmet_units": opt_summary["unmet_demand_units"]["max"],
            "stockout_probability_pct": opt_summary["runs_with_any_stockout_pct"],
        },
        "baseline": {
            "worst_total_cost_ngn": base_summary["total_inventory_cost"]["max"],
            "cvar95_total_cost_ngn": base_summary["total_inventory_cost"]["cvar95_high"],
            "lowest_fill_rate_pct": base_summary["fill_rate_pct"]["min"],
            "worst_unmet_units": base_summary["unmet_demand_units"]["max"],
            "stockout_probability_pct": base_summary["runs_with_any_stockout_pct"],
        },
    }

    # Optional lightweight CRN Scenario Uncertainty Comparison across 4 uncertainty regimes
    scenario_comparison_bars = []
    if include_scenario_comparison:
        sub_n = min(n_simulations, 200)
        sub_d = realized_tensor[:sub_n]
        sub_lt = _generate_crn_lead_time_delay_mask(problem, sub_n, seed)
        regimes_eval = [
            ("Normal Demand Uncertainty", sub_d, None, None),
            ("Demand Surge (+25% Realized)", np.rint(sub_d * 1.25).astype(int), None, None),
            ("Budget Squeeze (-20% Realized)", sub_d, None, np.full(sub_n, 0.80)),
            ("Supplier Lead-Time Slippage", sub_d, sub_lt, None),
        ]
        for label, d_ten, d_mask, b_arr in regimes_eval:
            o_r = _evaluate_schedule_on_realized_paths(
                problem=problem, realized_tensor=d_ten, planned_q=planned_q,
                mode="optimized", service_level=service_level, delay_mask=d_mask, budget_multipliers=b_arr,
            )
            b_r = _evaluate_schedule_on_realized_paths(
                problem=problem, realized_tensor=d_ten, planned_q=None,
                mode="baseline", service_level=service_level, delay_mask=d_mask, budget_multipliers=b_arr,
            )
            scenario_comparison_bars.append(
                {
                    "regime": label,
                    "replications": sub_n,
                    "opt_mean_cost": round(float(np.mean(o_r["total_inventory_cost"])), 2),
                    "base_mean_cost": round(float(np.mean(b_r["total_inventory_cost"])), 2),
                    "opt_p95_cost": round(float(np.percentile(o_r["total_inventory_cost"], 95)), 2),
                    "opt_mean_fill_rate": round(float(np.nanmean(o_r["fill_rate_pct"])), 2),
                    "base_mean_fill_rate": round(float(np.nanmean(b_r["fill_rate_pct"])), 2),
                    "opt_stockout_prob_pct": round(float(np.mean(o_r["any_stockout_indicator"]) * 100.0), 2),
                }
            )

    uncertainty_decomposition = {
        "simulation_uncertainty_aleatoric": {
            "description": (
                "Randomness from finite Monte Carlo sampling and stochastic demand/lead-time/regime realizations. "
                "Monte Carlo sampling error shrinks at rate O(1 / sqrt(S)) as simulation count S grows."
            ),
            "replications_S": n_simulations,
            "milp_cost_se_ngn": round(opt_summary["total_inventory_cost"]["se_mean"] or 0.0, 2),
            "milp_cost_95_ci_ngn": [
                round(opt_summary["total_inventory_cost"]["ci95_low"] or 0.0, 2),
                round(opt_summary["total_inventory_cost"]["ci95_high"] or 0.0, 2),
            ],
            "baseline_cost_se_ngn": round(base_summary["total_inventory_cost"]["se_mean"] or 0.0, 2),
            "sources_active": [
                f"Demand uncertainty ({distribution})",
                *(["Supplier lead-time delivery slippage"] if enable_lead_time_uncertainty else []),
                *(["Macroeconomic scenario regime mix"] if scenario_uncertainty_mode == "regime_mix" else []),
            ],
        },
        "model_uncertainty_epistemic": {
            "description": (
                "Structural uncertainty in the mathematical formulation itself—NOT reduced by increasing Monte Carlo runs S."
            ),
            "structural_assumptions": [
                "MILP optimizes deterministic forecast demand rather than two-stage recourse stochastic programming.",
                "Choice of parametric demand distribution (Truncated Normal vs Poisson vs Negative Binomial) assumes stationary independence across periods.",
                "Constant linear unit shortage penalties p[i] approximate customer goodwill loss.",
                "Real-world cross-SKU substitution and supplier price renegotiation are outside v1 model scope.",
            ],
        },
    }

    mean_opt_cost = opt_summary["total_inventory_cost"]["mean"]
    mean_base_cost = base_summary["total_inventory_cost"]["mean"]
    mean_saving = float(np.mean(paired_savings))
    mean_opt_fr = opt_summary["fill_rate_pct"]["mean"]
    mean_base_fr = base_summary["fill_rate_pct"]["mean"]

    explanation = (
        f"Across {n_simulations:,} reproducible Common Random Numbers replications (seed={seed}, "
        f"distribution='{distribution}', lead_time_uncertainty={enable_lead_time_uncertainty}, "
        f"scenario_uncertainty='{scenario_uncertainty_mode}'), the forecast-planned MILP schedule achieved mean total cost "
        f"NGN {mean_opt_cost:,.2f} (SE ±NGN {opt_summary['total_inventory_cost']['se_mean']:,.2f}; 5th–95th pct: "
        f"NGN {opt_summary['total_inventory_cost']['p5']:,.2f}–NGN {opt_summary['total_inventory_cost']['p95']:,.2f}) "
        f"compared to NGN {mean_base_cost:,.2f} for the conventional (s, Q) baseline (mean paired cost saving: "
        f"NGN {mean_saving:,.2f}; MILP outperformed baseline in {win_rate_pct:.1f}% of runs). "
        f"Stockout probability was {opt_summary['runs_with_any_stockout_pct']:.1f}% (MILP) vs "
        f"{base_summary['runs_with_any_stockout_pct']:.1f}% (baseline); mean realized fill rate was "
        f"{mean_opt_fr:.2f}% vs {mean_base_fr:.2f}%."
    )

    return {
        "feasible": True,
        "configuration": {
            "n_simulations": n_simulations,
            "seed": seed,
            "rng_algorithm": "numpy.random.Generator(PCG64)",
            "distribution": distribution,
            "enable_lead_time_uncertainty": enable_lead_time_uncertainty,
            "scenario_uncertainty_mode": scenario_uncertainty_mode,
            "regime_counts": regime_counts,
            "common_random_numbers": True,
            "service_level_alpha": service_level,
            "methodology_disclosure": (
                "Deterministic forecast-based MILP evaluated out-of-sample under uncertain realized demand "
                "using Common Random Numbers (CRN). Not a two-stage stochastic optimization formulation."
            ),
        },
        "deterministic_forecast_reference": {
            "solver_status": milp_plan["solver"]["status"],
            "is_optimal": milp_plan["solver"]["is_optimal"],
            "forecast_total_cost": milp_plan["metrics"]["costs"]["total_inventory_cost"],
            "forecast_fill_rate_pct": milp_plan["metrics"]["service_and_demand"]["fill_rate_pct"],
        },
        "optimized_summary": opt_summary,
        "baseline_summary": base_summary,
        "worst_case_outcomes": worst_case_outcomes,
        "uncertainty_decomposition": uncertainty_decomposition,
        "paired_comparison": {
            "cost_savings_ngn": _summarize_series(paired_savings),
            "fill_rate_diff_pp": _summarize_series(paired_fill_diff),
            "optimized_beats_baseline_cost_pct": win_rate_pct,
        },
        "distributions": {
            "total_cost_histogram": cost_histogram,
            "fill_rate_histogram": fill_histogram,
            "budget_utilization_histogram": budget_histogram,
            "ecdf_curves": ecdf_curves,
            "box_plots": box_plots,
            "scenario_comparison": scenario_comparison_bars,
        },
        "explanation": explanation,
    }
