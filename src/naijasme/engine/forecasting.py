"""Module 05: Demand Forecasting, Uncertainty Modeling & Baseline Accuracy Evaluation.

Pure Python/NumPy/SciPy module completely independent of FastAPI/UI.
Implements:
- Daily, weekly, and monthly demand aggregation
- Descriptive statistics (mean, std dev, variance, OLS trend, seasonal indices)
- Mandatory simple baselines (Naive Last-Value & Historical Mean)
- Moving Average (MA), Weighted Moving Average (WMA), Simple Exponential Smoothing (SES),
  and Simple Linear Trend (OLS)
- Walk-forward out-of-sample evaluation: MAE, MSE, RMSE, zero-safe MAPE, and WAPE
- Honest baseline skill comparison (never assumes complex models outperform simple baselines)
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime
from typing import Any, Sequence

import numpy as np
from scipy.stats import norm


def aggregate_demand_series(
    records: Sequence[dict[str, Any]],
    granularity: str = "weekly",
) -> list[dict[str, Any]]:
    """Aggregate dated demand observations into daily, weekly, or monthly buckets."""
    if granularity not in {"daily", "weekly", "monthly"}:
        raise ValueError("granularity must be 'daily', 'weekly', or 'monthly'.")

    buckets: dict[str, float] = defaultdict(float)
    day_counts: dict[str, int] = defaultdict(int)

    for rec in records:
        raw_dt = str(rec["record_date"]).strip()[:10]
        dt = datetime.strptime(raw_dt, "%Y-%m-%d").date()
        qty = float(rec["actual_demand"])
        if not math.isfinite(qty) or qty < 0:
            raise ValueError(f"Invalid demand value '{qty}' on {raw_dt}; demand must be finite and >= 0.")

        if granularity == "daily":
            key = dt.isoformat()
        elif granularity == "weekly":
            iso_year, iso_week, _ = dt.isocalendar()
            key = f"{iso_year}-W{iso_week:02d}"
        else:
            key = f"{dt.year}-{dt.month:02d}"

        buckets[key] += qty
        day_counts[key] += 1

    keys = sorted(buckets.keys())
    return [
        {
            "period_key": k,
            "demand": float(buckets[k]),
            "days_in_bucket": int(day_counts[k]),
        }
        for k in keys
    ]


def compute_descriptive_stats(
    series: Sequence[dict[str, Any]],
    granularity: str = "weekly",
) -> dict[str, Any]:
    """Compute mean, std dev, variance, linear trend slope/R^2, and seasonal indices."""
    vals = np.array([float(x["demand"]) for x in series], dtype=float)
    n = int(vals.size)
    if n == 0:
        return {
            "observations": 0,
            "mean": None,
            "std": None,
            "variance": None,
            "min": None,
            "max": None,
            "cv_pct": None,
            "trend_slope": None,
            "trend_intercept": None,
            "trend_r2": None,
            "trend_direction": "insufficient_data",
            "seasonality_indices": [],
        }

    mean_v = float(np.mean(vals))
    var_v = float(np.var(vals, ddof=1)) if n > 1 else 0.0
    std_v = float(math.sqrt(var_v))
    cv_pct = float((std_v / mean_v) * 100.0) if mean_v > 1e-12 else None

    if n >= 2:
        t_idx = np.arange(n, dtype=float)
        t_mean = float(np.mean(t_idx))
        denom = float(np.sum((t_idx - t_mean) ** 2))
        slope = float(np.sum((t_idx - t_mean) * (vals - mean_v)) / denom) if denom > 0 else 0.0
        intercept = float(mean_v - slope * t_mean)
        fitted = intercept + slope * t_idx
        ss_res = float(np.sum((vals - fitted) ** 2))
        ss_tot = float(np.sum((vals - mean_v) ** 2))
        r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 1e-12 else 0.0
        rel_slope = abs(slope) / max(mean_v, 1e-9)
        if rel_slope < 0.005:
            direction = "stable"
        elif slope > 0:
            direction = "upward_trend"
        else:
            direction = "downward_trend"
    else:
        slope, intercept, r2, direction = 0.0, mean_v, 0.0, "insufficient_data"

    # Seasonal indices: day-of-week for daily; 4-week month-cycle for weekly; month-of-year for monthly
    seasonality: list[dict[str, Any]] = []
    if mean_v > 1e-12 and n >= 4:
        groups: dict[str, list[float]] = defaultdict(list)
        if granularity == "daily":
            day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
            for row in series:
                dt = datetime.strptime(row["period_key"], "%Y-%m-%d").date()
                groups[day_names[dt.weekday()]].append(float(row["demand"]))
            order = day_names
        elif granularity == "weekly":
            order = ["Week-of-Cycle 1", "Week-of-Cycle 2", "Week-of-Cycle 3", "Week-of-Cycle 4"]
            for idx, row in enumerate(series):
                groups[order[idx % 4]].append(float(row["demand"]))
        else:
            order = sorted({row["period_key"][-2:] for row in series})
            for row in series:
                groups[row["period_key"][-2:]].append(float(row["demand"]))

        for label in order:
            if groups.get(label):
                g_mean = float(np.mean(groups[label]))
                seasonality.append(
                    {
                        "bucket": label,
                        "mean_demand": round(g_mean, 2),
                        "seasonal_index": round(g_mean / mean_v, 4),
                    }
                )

    return {
        "observations": n,
        "mean": round(mean_v, 4),
        "std": round(std_v, 4),
        "variance": round(var_v, 4),
        "min": round(float(np.min(vals)), 4),
        "max": round(float(np.max(vals)), 4),
        "cv_pct": round(cv_pct, 2) if cv_pct is not None else None,
        "trend_slope": round(slope, 4),
        "trend_intercept": round(intercept, 4),
        "trend_r2": round(r2, 4),
        "trend_direction": direction,
        "seasonality_indices": seasonality,
    }


def evaluate_forecast_errors(
    actuals: np.ndarray,
    predicted: np.ndarray,
) -> dict[str, Any]:
    """Compute MAE, MSE, RMSE, zero-safe MAPE, and WAPE."""
    y = np.asarray(actuals, dtype=float)
    yhat = np.asarray(predicted, dtype=float)
    if y.shape != yhat.shape or y.size == 0:
        raise ValueError("actuals and predicted must be non-empty arrays of identical length.")

    errors = y - yhat
    abs_err = np.abs(errors)
    mae = float(np.mean(abs_err))
    mse = float(np.mean(errors ** 2))
    rmse = float(math.sqrt(mse))

    # Zero-safe MAPE: exclude zero-actual points explicitly rather than dividing by zero
    nonzero_mask = y > 1e-12
    zero_count = int(np.sum(~nonzero_mask))
    if np.any(nonzero_mask):
        mape_pct: float | None = float(np.mean(abs_err[nonzero_mask] / y[nonzero_mask]) * 100.0)
        mape_status = "defined_excluding_zeros" if zero_count > 0 else "defined"
    else:
        mape_pct = None
        mape_status = "undefined_all_zero_actuals"

    total_actual = float(np.sum(y))
    wape_pct: float | None = float((np.sum(abs_err) / total_actual) * 100.0) if total_actual > 1e-12 else None

    return {
        "eval_points": int(y.size),
        "mae": mae,
        "mse": mse,
        "rmse": rmse,
        "mape_pct": mape_pct,
        "mape_status": mape_status,
        "zero_actuals_excluded_count": zero_count,
        "wape_pct": wape_pct,
    }


def _one_step_predict(method: str, history: np.ndarray, ma_window: int, alpha: float) -> float:
    n = history.size
    if n == 0:
        return 0.0
    if method == "naive_baseline":
        return float(history[-1])
    if method == "historical_mean_baseline":
        return float(np.mean(history))
    if method == "moving_average":
        k = min(max(1, ma_window), n)
        return float(np.mean(history[-k:]))
    if method == "weighted_moving_average":
        k = min(max(1, ma_window), n)
        weights = np.arange(1, k + 1, dtype=float)
        return float(np.sum(history[-k:] * weights) / np.sum(weights))
    if method == "exponential_smoothing":
        level = float(history[0])
        for v in history[1:]:
            level = alpha * float(v) + (1.0 - alpha) * level
        return max(0.0, level)
    if method == "linear_trend":
        if n < 2:
            return float(history[-1])
        t = np.arange(n, dtype=float)
        tm = float(np.mean(t))
        ym = float(np.mean(history))
        denom = float(np.sum((t - tm) ** 2))
        slope = float(np.sum((t - tm) * (history - ym)) / denom) if denom > 0 else 0.0
        intercept = ym - slope * tm
        return max(0.0, float(intercept + slope * float(n)))
    raise ValueError(f"Unknown forecasting method '{method}'.")


def _multi_step_forecast(
    method: str,
    full_series: np.ndarray,
    horizon: int,
    ma_window: int,
    alpha: float,
) -> list[float]:
    n = full_series.size
    if method == "linear_trend" and n >= 2:
        t = np.arange(n, dtype=float)
        tm = float(np.mean(t))
        ym = float(np.mean(full_series))
        denom = float(np.sum((t - tm) ** 2))
        slope = float(np.sum((t - tm) * (full_series - ym)) / denom) if denom > 0 else 0.0
        intercept = ym - slope * tm
        return [max(0.0, float(intercept + slope * float(n + h))) for h in range(horizon)]

    # Flat level forecast for stationary level models (Naive, Mean, SES) and iterative roll for MA/WMA
    if method in {"naive_baseline", "historical_mean_baseline", "exponential_smoothing"}:
        level = _one_step_predict(method, full_series, ma_window=ma_window, alpha=alpha)
        return [max(0.0, level) for _ in range(horizon)]

    work = full_series.copy()
    preds: list[float] = []
    for _ in range(horizon):
        nxt = max(0.0, _one_step_predict(method, work, ma_window=ma_window, alpha=alpha))
        preds.append(nxt)
        work = np.append(work, nxt)
    return preds


def run_demand_forecast(
    *,
    product_id: str,
    product_name: str,
    records: Sequence[dict[str, Any]],
    granularity: str = "weekly",
    horizon: int = 4,
    ma_window: int = 3,
    ses_alpha: float | None = None,
    holdout_ratio: float = 0.30,
    confidence_level: float = 0.95,
) -> dict[str, Any]:
    """Run all forecasting methods, evaluate against Naive Baseline via walk-forward holdout, and project future horizon."""
    if horizon < 1 or horizon > 52:
        raise ValueError("horizon must be between 1 and 52 periods.")
    if ma_window < 1 or ma_window > 30:
        raise ValueError("ma_window must be between 1 and 30.")
    if ses_alpha is not None and not (0.01 <= ses_alpha <= 0.99):
        raise ValueError("ses_alpha must be between 0.01 and 0.99.")
    if not (0.50 <= confidence_level <= 0.995):
        raise ValueError("confidence_level must be between 0.50 and 0.995.")

    series = aggregate_demand_series(records, granularity=granularity)
    if len(series) < 4:
        raise ValueError(
            f"At least 4 aggregated '{granularity}' observations are required for walk-forward evaluation "
            f"(found {len(series)})."
        )

    vals = np.array([row["demand"] for row in series], dtype=float)
    labels = [row["period_key"] for row in series]
    n = vals.size
    desc = compute_descriptive_stats(series, granularity=granularity)

    # Walk-forward holdout split (strictly causal: predict t using 0..t-1 only)
    n_holdout = max(2, min(n - 2, int(round(n * holdout_ratio))))
    split_idx = n - n_holdout
    actual_holdout = vals[split_idx:]
    holdout_labels = labels[split_idx:]

    # Tune SES alpha strictly on the training portion if not user-specified
    chosen_alpha = float(ses_alpha) if ses_alpha is not None else 0.30
    if ses_alpha is None and split_idx >= 3:
        best_a = 0.30
        best_err = float("inf")
        train_vals = vals[:split_idx]
        for cand in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
            tr_preds = [
                _one_step_predict("exponential_smoothing", train_vals[:idx], ma_window, cand)
                for idx in range(1, train_vals.size)
            ]
            mse_c = float(np.mean((train_vals[1:] - np.array(tr_preds)) ** 2))
            if mse_c < best_err:
                best_err = mse_c
                best_a = cand
        chosen_alpha = best_a

    methods = [
        ("naive_baseline", "Naive Baseline (Last Period)", True),
        ("historical_mean_baseline", "Historical Mean Baseline", True),
        ("moving_average", f"Moving Average (MA-{ma_window})", False),
        ("weighted_moving_average", f"Weighted Moving Average (WMA-{ma_window})", False),
        ("exponential_smoothing", f"Exponential Smoothing (SES, α={chosen_alpha:.2f})", False),
        ("linear_trend", "Simple Linear Trend (OLS)", False),
    ]

    z_conf = float(norm.ppf(0.5 + confidence_level / 2.0))
    model_results: list[dict[str, Any]] = []
    naive_rmse: float | None = None
    naive_mae: float | None = None

    for key, label, is_baseline in methods:
        wf_preds = np.array(
            [
                _one_step_predict(key, vals[:t], ma_window=ma_window, alpha=chosen_alpha)
                for t in range(split_idx, n)
            ],
            dtype=float,
        )
        metrics = evaluate_forecast_errors(actual_holdout, wf_preds)
        if key == "naive_baseline":
            naive_rmse = metrics["rmse"]
            naive_mae = metrics["mae"]

        future_point = _multi_step_forecast(key, vals, horizon=horizon, ma_window=ma_window, alpha=chosen_alpha)
        residual_sigma = metrics["rmse"]
        future_intervals = []
        for h_step, pt in enumerate(future_point, start=1):
            half_width = z_conf * residual_sigma * math.sqrt(float(h_step))
            future_intervals.append(
                {
                    "horizon_step": h_step,
                    "point_forecast": round(pt, 2),
                    "recommended_integer_forecast": int(max(0, round(pt))),
                    "lower_bound": round(max(0.0, pt - half_width), 2),
                    "upper_bound": round(pt + half_width, 2),
                }
            )

        model_results.append(
            {
                "method_key": key,
                "method_label": label,
                "is_simple_baseline": is_baseline,
                "metrics": metrics,
                "holdout_predictions": [round(float(x), 2) for x in wf_preds.tolist()],
                "future_forecast": future_intervals,
            }
        )

    # Compare every method honestly against the Naive Baseline
    assert naive_rmse is not None and naive_mae is not None
    for mr in model_results:
        rmse = mr["metrics"]["rmse"]
        mae = mr["metrics"]["mae"]
        skill_rmse = (1.0 - rmse / naive_rmse) if naive_rmse > 1e-12 else 0.0
        skill_mae = (1.0 - mae / naive_mae) if naive_mae > 1e-12 else 0.0
        mr["comparison_vs_naive_baseline"] = {
            "rmse_diff": round(rmse - naive_rmse, 4),
            "rmse_skill_pct": round(skill_rmse * 100.0, 2),
            "mae_skill_pct": round(skill_mae * 100.0, 2),
            "beats_naive_baseline": bool(rmse < naive_rmse - 1e-9),
        }

    # Rank strictly by out-of-sample walk-forward RMSE (tie-break by MAE, then simplicity)
    ranked = sorted(
        model_results,
        key=lambda m: (m["metrics"]["rmse"], m["metrics"]["mae"], 0 if m["is_simple_baseline"] else 1),
    )
    for idx, mr in enumerate(ranked, start=1):
        mr["accuracy_rank"] = idx

    best = ranked[0]
    days_per_bucket = 1.0 if granularity == "daily" else (7.0 if granularity == "weekly" else 30.0)
    daily_series = aggregate_demand_series(records, granularity="daily")
    daily_stats = compute_descriptive_stats(daily_series, granularity="daily")

    # Honest interpretation
    if best["is_simple_baseline"]:
        verdict = (
            f"On {n_holdout} out-of-sample '{granularity}' holdout periods for {product_name}, the simple baseline "
            f"'{best['method_label']}' achieved the lowest RMSE ({best['metrics']['rmse']:.2f}, MAE={best['metrics']['mae']:.2f}). "
            f"More complex models did NOT outperform the simple baseline on this historical series."
        )
    else:
        verdict = (
            f"On {n_holdout} out-of-sample '{granularity}' holdout periods for {product_name}, "
            f"'{best['method_label']}' outperformed the Naive Baseline by "
            f"{best['comparison_vs_naive_baseline']['rmse_skill_pct']:.1f}% RMSE "
            f"(RMSE {best['metrics']['rmse']:.2f} vs Naive {naive_rmse:.2f}; MAE {best['metrics']['mae']:.2f})."
        )

    return {
        "product_id": product_id,
        "product_name": product_name,
        "configuration": {
            "granularity": granularity,
            "horizon": horizon,
            "ma_window": ma_window,
            "ses_alpha": chosen_alpha,
            "holdout_periods": n_holdout,
            "confidence_level": confidence_level,
        },
        "descriptive_stats": desc,
        "daily_empirical_moments": {
            "avg_daily_demand": daily_stats["mean"],
            "daily_demand_std": daily_stats["std"],
            "daily_observations": daily_stats["observations"],
        },
        "historical_series": series,
        "holdout_labels": holdout_labels,
        "holdout_actuals": [round(float(x), 2) for x in actual_holdout.tolist()],
        "models": ranked,
        "recommended_model": best["method_key"],
        "recommended_model_label": best["method_label"],
        "recommended_forecast_for_milp": [pt["recommended_integer_forecast"] for pt in best["future_forecast"]],
        "days_per_bucket": days_per_bucket,
        "explanation": verdict,
    }
