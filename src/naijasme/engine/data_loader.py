"""Dataset loading, CSV validation, and OptimizationProblem construction utilities."""

from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from naijasme.config import (
    DATA_DIR,
    DAYS_PER_YEAR,
    DEFAULT_PERIOD_DAYS,
    DEFAULT_STORAGE_CAPACITY_M3,
    DEFAULT_WEEKLY_BUDGET_NGN,
    MAX_CSV_UPLOAD_BYTES,
    MAX_PRODUCTS_ALLOWED,
)
from naijasme.engine.milp_optimizer import OptimizationProblem, ProductSpec

REQUIRED_PRODUCT_CSV_COLUMNS = {
    "product_id",
    "product_name",
    "unit_cost_ngn",
    "avg_daily_demand",
    "daily_demand_std",
    "initial_inventory",
    "fixed_order_cost_ngn",
    "annual_holding_cost_ngn",
    "holding_cost_per_period_ngn",
    "shortage_penalty_ngn",
    "lead_time_days",
    "moq",
    "max_supplier_qty",
    "storage_volume_m3",
}


def _clean_opt_str(val: Any, default: str = "") -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return default
    s = str(val).strip()
    return default if s.lower() == "nan" else s


def _clean_opt_int(val: Any, default: int | None = None) -> int | None:
    if val is None or (isinstance(val, float) and np.isnan(val)) or str(val).strip() == "":
        return default
    return int(round(float(val)))


def load_sample_dataset(data_dir: Path | None = None) -> dict[str, Any]:
    """Load synthetic Nigerian retail SME dataset from CSV files in data/."""
    base = Path(data_dir) if data_dir is not None else DATA_DIR
    products_df = pd.read_csv(base / "products.csv")
    suppliers_df = pd.read_csv(base / "suppliers.csv")
    demand_df = pd.read_csv(base / "demand.csv")

    merged = products_df.merge(
        suppliers_df,
        on="product_id",
        how="left",
        suffixes=("", "_supplier"),
    )

    products_list: list[dict[str, Any]] = []
    for _, row in merged.iterrows():
        lt_std_val = row.get("lead_time_std_days", None)
        lt_std = None if (pd.isna(lt_std_val) or lt_std_val == "") else float(lt_std_val)
        retail_val = row.get("illustrative_retail_price_ngn", None)
        retail_price = None if (pd.isna(retail_val) or retail_val == "") else float(retail_val)
        init_inv = int(row["initial_inventory"])
        curr_inv = _clean_opt_int(row.get("current_inventory"), init_inv)
        avg_d = float(row["avg_daily_demand"])
        ann_d_raw = row.get("annual_demand")
        ann_d = round(avg_d * DAYS_PER_YEAR, 1) if (ann_d_raw is None or pd.isna(ann_d_raw)) else float(ann_d_raw)

        products_list.append(
            {
                "product_id": str(row["product_id"]),
                "product_name": str(row["product_name"]),
                "barcode": _clean_opt_str(row.get("barcode"), ""),
                "description": _clean_opt_str(row.get("description"), ""),
                "category": _clean_opt_str(row.get("category"), "General Staples"),
                "brand": _clean_opt_str(row.get("brand"), "House Brand"),
                "unit_of_measurement": _clean_opt_str(row.get("unit_of_measurement"), "Unit"),
                "image_url": _clean_opt_str(row.get("image_url"), ""),
                "unit_cost": float(row["unit_cost_ngn"]),
                "retail_price": retail_price,
                "avg_daily_demand": avg_d,
                "daily_demand_std": float(row["daily_demand_std"]),
                "annual_demand": ann_d,
                "initial_inventory": init_inv,
                "current_inventory": curr_inv if curr_inv is not None else init_inv,
                "min_inventory": _clean_opt_int(row.get("min_inventory"), None),
                "max_inventory": _clean_opt_int(row.get("max_inventory"), None),
                "fixed_order_cost": float(row["fixed_order_cost_ngn"]),
                "annual_holding_cost": float(row["annual_holding_cost_ngn"]),
                "holding_cost_per_period": float(row["holding_cost_per_period_ngn"]),
                "shortage_penalty": float(row["shortage_penalty_ngn"]),
                "lead_time_days": float(row["lead_time_days"]),
                "lead_time_std": lt_std,
                "moq": int(row["moq"]),
                "max_supplier_qty": int(row["max_supplier_qty"]),
                "storage_volume": float(row["storage_volume_m3"]),
                "product_status": _clean_opt_str(row.get("product_status"), "active"),
                "expiration_date": _clean_opt_str(row.get("expiration_date"), "") or None,
                "location_id": _clean_opt_str(row.get("location_id"), "LOC-MAIN"),
                "supplier_id": _clean_opt_str(row.get("supplier_id"), ""),
                "supplier_name": _clean_opt_str(row.get("supplier_name"), "Regional Wholesale Distributor"),
            }
        )

    # Deduplicated supplier records
    seen_sups: set[str] = set()
    suppliers_list: list[dict[str, Any]] = []
    for _, srow in suppliers_df.iterrows():
        sid = _clean_opt_str(srow.get("supplier_id"), "")
        if not sid or sid in seen_sups:
            continue
        seen_sups.add(sid)
        is_pref_raw = srow.get("is_preferred", False)
        is_pref = str(is_pref_raw).strip().lower() in {"true", "1", "yes"}
        suppliers_list.append(
            {
                "supplier_id": sid,
                "business_name": _clean_opt_str(srow.get("supplier_name"), sid),
                "contact_name": _clean_opt_str(srow.get("contact_name"), "Sales Desk"),
                "phone": _clean_opt_str(srow.get("phone"), ""),
                "email": _clean_opt_str(srow.get("email"), ""),
                "address": _clean_opt_str(srow.get("address"), "Lagos, Nigeria"),
                "category": _clean_opt_str(srow.get("category"), "General Wholesale"),
                "capacity_units": int(_clean_opt_int(srow.get("capacity_units"), 500) or 500),
                "delivery_schedule": _clean_opt_str(srow.get("delivery_schedule"), "Weekly"),
                "payment_terms": _clean_opt_str(srow.get("payment_terms"), "Net 7 Days"),
                "is_preferred": is_pref,
            }
        )

    periods = sorted(int(p) for p in demand_df["period"].unique())
    demand_matrix: dict[str, list[int]] = {}
    for prod in products_list:
        pid = prod["product_id"]
        sub = demand_df[demand_df["product_id"] == pid].sort_values("period")
        demand_matrix[pid] = [int(v) for v in sub["forecast_demand"].tolist()]

    n_periods = len(periods)
    budgets = [DEFAULT_WEEKLY_BUDGET_NGN for _ in range(n_periods)]
    storage_capacities = [DEFAULT_STORAGE_CAPACITY_M3 for _ in range(n_periods)]

    return {
        "dataset_notice": (
            "SYNTHETIC ILLUSTRATIVE DATASET (Seed=42): Represents a stylized Nigerian neighborhood retail SME "
            "in Nigerian Naira (NGN). Not empirical survey data."
        ),
        "period_days": DEFAULT_PERIOD_DAYS,
        "periods": periods,
        "products": products_list,
        "suppliers": suppliers_list,
        "demand_matrix": demand_matrix,
        "budgets": budgets,
        "storage_capacities": storage_capacities,
    }


def load_sample_sales_history(data_dir: Path | None = None) -> list[dict[str, Any]]:
    base = Path(data_dir) if data_dir is not None else DATA_DIR
    path = base / "sales_history.csv"
    if not path.exists():
        return []
    df = pd.read_csv(path)
    return [
        {
            "record_date": str(r["record_date"])[:10],
            "product_id": str(r["product_id"]),
            "location_id": _clean_opt_str(r.get("location_id"), "LOC-MAIN"),
            "actual_demand": float(r["actual_demand"]),
            "source": _clean_opt_str(r.get("source"), "SYNTHETIC_HISTORICAL_SEED_4201"),
        }
        for _, r in df.iterrows()
    ]


def load_sample_supplier_deliveries(data_dir: Path | None = None) -> list[dict[str, Any]]:
    base = Path(data_dir) if data_dir is not None else DATA_DIR
    path = base / "supplier_deliveries.csv"
    if not path.exists():
        return []
    df = pd.read_csv(path)
    return [
        {
            "delivery_id": str(r["delivery_id"]),
            "supplier_id": str(r["supplier_id"]),
            "product_id": str(r["product_id"]),
            "ordered_date": str(r["ordered_date"])[:10],
            "promised_date": str(r["promised_date"])[:10],
            "delivered_date": str(r["delivered_date"])[:10],
            "qty_ordered": int(r["qty_ordered"]),
            "qty_delivered": int(r["qty_delivered"]),
            "unit_price_ngn": float(r["unit_price_ngn"]),
            "notes": _clean_opt_str(r.get("notes"), ""),
        }
        for _, r in df.iterrows()
    ]


def build_problem_from_dict(payload: dict[str, Any]) -> OptimizationProblem:
    """Construct an OptimizationProblem instance from a validated API or sample dict."""
    raw_products = payload["products"]
    period_days = float(payload.get("period_days", DEFAULT_PERIOD_DAYS))
    budgets = np.array([float(x) for x in payload["budgets"]], dtype=float)
    storage = np.array([float(x) for x in payload["storage_capacities"]], dtype=float)
    n_periods = len(budgets)

    specs: list[ProductSpec] = []
    demands_rows: list[list[float]] = []
    demand_matrix = payload.get("demand_matrix")

    for p in raw_products:
        pid = str(p["product_id"])
        annual_h = p.get("annual_holding_cost")
        period_h = p.get("holding_cost_per_period")
        if period_h is None and annual_h is not None:
            period_h = float(annual_h) * (period_days / DAYS_PER_YEAR)
        elif annual_h is None and period_h is not None:
            annual_h = float(period_h) * (DAYS_PER_YEAR / period_days)
        elif period_h is None and annual_h is None:
            raise ValueError(f"Product '{pid}' requires holding_cost_per_period or annual_holding_cost.")

        specs.append(
            ProductSpec(
                product_id=pid,
                product_name=str(p["product_name"]),
                unit_cost=float(p["unit_cost"]),
                fixed_order_cost=float(p["fixed_order_cost"]),
                holding_cost_per_period=float(period_h),
                shortage_penalty=float(p["shortage_penalty"]),
                storage_volume=float(p["storage_volume"]),
                moq=int(p["moq"]),
                max_supplier_qty=int(p["max_supplier_qty"]),
                initial_inventory=int(p["initial_inventory"]),
                avg_daily_demand=float(p.get("avg_daily_demand", 0.0)),
                daily_demand_std=float(p.get("daily_demand_std", 0.0)),
                lead_time_days=float(p.get("lead_time_days", 0.0)),
                lead_time_std=(
                    None if p.get("lead_time_std") is None else float(p["lead_time_std"])
                ),
                annual_holding_cost=float(annual_h) if annual_h is not None else None,
                retail_price=None if p.get("retail_price") is None else float(p["retail_price"]),
            )
        )

        if isinstance(demand_matrix, dict) and pid in demand_matrix:
            d_row = [float(x) for x in demand_matrix[pid]]
        elif "forecast_demands" in p and p["forecast_demands"] is not None:
            d_row = [float(x) for x in p["forecast_demands"]]
        else:
            default_period_d = float(round(float(p.get("avg_daily_demand", 0.0)) * period_days))
            d_row = [default_period_d for _ in range(n_periods)]

        if len(d_row) != n_periods:
            raise ValueError(
                f"Product '{pid}' forecast demand length ({len(d_row)}) must match budgets length ({n_periods})."
            )
        demands_rows.append(d_row)

    min_end = payload.get("min_ending_inventory")
    min_end_arr = np.array([float(x) for x in min_end], dtype=float) if min_end is not None else None

    return OptimizationProblem(
        products=specs,
        demands=np.array(demands_rows, dtype=float),
        budgets=budgets,
        storage_capacities=storage,
        period_days=period_days,
        min_ending_inventory=min_end_arr,
    )


def parse_products_csv_bytes(raw_bytes: bytes) -> list[dict[str, Any]]:
    """Safely parse and validate uploaded products CSV bytes."""
    if len(raw_bytes) > MAX_CSV_UPLOAD_BYTES:
        raise ValueError(f"Uploaded CSV exceeds maximum allowed size of {MAX_CSV_UPLOAD_BYTES // (1024 * 1024)} MB.")
    if not raw_bytes.strip():
        raise ValueError("Uploaded CSV file is empty.")

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Uploaded CSV must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("Uploaded CSV is missing a header row.")

    headers = {h.strip() for h in reader.fieldnames if h}
    missing = sorted(REQUIRED_PRODUCT_CSV_COLUMNS - headers)
    if missing:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing)}.")

    parsed: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row_num, row in enumerate(reader, start=2):
        if len(parsed) >= MAX_PRODUCTS_ALLOWED:
            raise ValueError(f"CSV exceeds maximum supported product limit ({MAX_PRODUCTS_ALLOWED}).")

        pid = str(row.get("product_id", "")).strip()
        name = str(row.get("product_name", "")).strip()
        if not pid or not name:
            raise ValueError(f"Row {row_num}: product_id and product_name must be non-empty.")
        if pid in seen:
            raise ValueError(f"Row {row_num}: duplicate product_id '{pid}'.")
        seen.add(pid)

        def req_float(col: str, positive: bool = False) -> float:
            raw = str(row.get(col, "")).strip()
            try:
                val = float(raw)
            except ValueError as exc:
                raise ValueError(f"Row {row_num}: '{col}' must be numeric (got '{raw}').") from exc
            if not np.isfinite(val) or val < 0 or (positive and val <= 0):
                cond = "> 0" if positive else ">= 0"
                raise ValueError(f"Row {row_num}: '{col}' must be finite and {cond}.")
            return val

        def req_int(col: str) -> int:
            val = req_float(col, positive=False)
            if abs(val - round(val)) > 1e-9:
                raise ValueError(f"Row {row_num}: '{col}' must be an integer.")
            return int(round(val))

        def opt_int(col: str, default: int | None = None) -> int | None:
            raw = str(row.get(col, "")).strip()
            if raw == "":
                return default
            return req_int(col)

        lt_std_raw = str(row.get("lead_time_std_days", "")).strip()
        lt_std = None if lt_std_raw == "" else req_float("lead_time_std_days", positive=False)

        retail_raw = str(row.get("illustrative_retail_price_ngn", "")).strip()
        retail_price = None if retail_raw == "" else req_float("illustrative_retail_price_ngn", positive=False)

        init_inv = req_int("initial_inventory")
        curr_inv = opt_int("current_inventory", init_inv)
        avg_d = req_float("avg_daily_demand")
        ann_d_raw = str(row.get("annual_demand", "")).strip()
        ann_d = round(avg_d * DAYS_PER_YEAR, 1) if ann_d_raw == "" else req_float("annual_demand")

        parsed.append(
            {
                "product_id": pid,
                "product_name": name,
                "barcode": str(row.get("barcode", "")).strip(),
                "description": str(row.get("description", "")).strip(),
                "category": str(row.get("category", "General Staples")).strip() or "General Staples",
                "brand": str(row.get("brand", "House Brand")).strip() or "House Brand",
                "unit_of_measurement": str(row.get("unit_of_measurement", "Unit")).strip() or "Unit",
                "image_url": str(row.get("image_url", "")).strip(),
                "unit_cost": req_float("unit_cost_ngn"),
                "retail_price": retail_price,
                "avg_daily_demand": avg_d,
                "daily_demand_std": req_float("daily_demand_std"),
                "annual_demand": ann_d,
                "initial_inventory": init_inv,
                "current_inventory": curr_inv if curr_inv is not None else init_inv,
                "min_inventory": opt_int("min_inventory", None),
                "max_inventory": opt_int("max_inventory", None),
                "fixed_order_cost": req_float("fixed_order_cost_ngn"),
                "annual_holding_cost": req_float("annual_holding_cost_ngn", positive=True),
                "holding_cost_per_period": req_float("holding_cost_per_period_ngn"),
                "shortage_penalty": req_float("shortage_penalty_ngn"),
                "lead_time_days": req_float("lead_time_days"),
                "lead_time_std": lt_std,
                "moq": req_int("moq"),
                "max_supplier_qty": req_int("max_supplier_qty"),
                "storage_volume": req_float("storage_volume_m3"),
                "product_status": str(row.get("product_status", "active")).strip() or "active",
                "expiration_date": str(row.get("expiration_date", "")).strip() or None,
                "location_id": str(row.get("location_id", "LOC-MAIN")).strip() or "LOC-MAIN",
                "supplier_id": str(row.get("supplier_id", "")).strip(),
                "supplier_name": str(row.get("supplier_name", "Custom Supplier")).strip() or "Custom Supplier",
            }
        )

    if not parsed:
        raise ValueError("Uploaded CSV contains headers but no product rows.")
    return parsed


def parse_sales_history_csv_bytes(raw_bytes: bytes) -> list[dict[str, Any]]:
    """Safely parse and validate historical sales/demand CSV (record_date, product_id, actual_demand)."""
    if len(raw_bytes) > MAX_CSV_UPLOAD_BYTES:
        raise ValueError(f"Uploaded CSV exceeds maximum allowed size of {MAX_CSV_UPLOAD_BYTES // (1024 * 1024)} MB.")
    if not raw_bytes.strip():
        raise ValueError("Uploaded sales CSV is empty.")

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Uploaded CSV must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("Sales CSV is missing a header row.")

    headers = {h.strip() for h in reader.fieldnames if h}
    required = {"record_date", "product_id", "actual_demand"}
    missing = sorted(required - headers)
    if missing:
        raise ValueError(f"Sales CSV missing required columns: {', '.join(missing)}.")

    rows: list[dict[str, Any]] = []
    for row_num, row in enumerate(reader, start=2):
        dt_str = str(row.get("record_date", "")).strip()[:10]
        try:
            datetime.strptime(dt_str, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"Row {row_num}: record_date must be YYYY-MM-DD (got '{dt_str}').") from exc

        pid = str(row.get("product_id", "")).strip()
        if not pid:
            raise ValueError(f"Row {row_num}: product_id cannot be empty.")

        try:
            qty = float(str(row.get("actual_demand", "")).strip())
        except ValueError as exc:
            raise ValueError(f"Row {row_num}: actual_demand must be numeric.") from exc
        if not np.isfinite(qty) or qty < 0:
            raise ValueError(f"Row {row_num}: actual_demand must be finite and >= 0.")

        rows.append(
            {
                "record_date": dt_str,
                "product_id": pid,
                "location_id": str(row.get("location_id", "LOC-MAIN")).strip() or "LOC-MAIN",
                "actual_demand": qty,
                "source": str(row.get("source", "CSV_IMPORT")).strip() or "CSV_IMPORT",
            }
        )

    if not rows:
        raise ValueError("Sales CSV contains headers but no rows.")
    return rows


def export_products_to_csv(products: list[dict[str, Any]]) -> str:
    """Serialize full product catalog to clean CSV text."""
    fieldnames = [
        "product_id",
        "product_name",
        "barcode",
        "description",
        "category",
        "brand",
        "unit_of_measurement",
        "unit_cost_ngn",
        "illustrative_retail_price_ngn",
        "avg_daily_demand",
        "daily_demand_std",
        "annual_demand",
        "initial_inventory",
        "current_inventory",
        "min_inventory",
        "max_inventory",
        "fixed_order_cost_ngn",
        "annual_holding_cost_ngn",
        "holding_cost_per_period_ngn",
        "shortage_penalty_ngn",
        "lead_time_days",
        "lead_time_std_days",
        "moq",
        "max_supplier_qty",
        "storage_volume_m3",
        "product_status",
        "expiration_date",
        "location_id",
        "supplier_id",
        "supplier_name",
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for p in products:
        writer.writerow(
            {
                "product_id": p["product_id"],
                "product_name": p["product_name"],
                "barcode": p.get("barcode", ""),
                "description": p.get("description", ""),
                "category": p.get("category", "General Staples"),
                "brand": p.get("brand", ""),
                "unit_of_measurement": p.get("unit_of_measurement", "Unit"),
                "unit_cost_ngn": p["unit_cost"],
                "illustrative_retail_price_ngn": "" if p.get("retail_price") is None else p["retail_price"],
                "avg_daily_demand": p["avg_daily_demand"],
                "daily_demand_std": p["daily_demand_std"],
                "annual_demand": p.get("annual_demand", round(p["avg_daily_demand"] * DAYS_PER_YEAR, 1)),
                "initial_inventory": p["initial_inventory"],
                "current_inventory": p.get("current_inventory", p["initial_inventory"]),
                "min_inventory": "" if p.get("min_inventory") is None else p["min_inventory"],
                "max_inventory": "" if p.get("max_inventory") is None else p["max_inventory"],
                "fixed_order_cost_ngn": p["fixed_order_cost"],
                "annual_holding_cost_ngn": p["annual_holding_cost"],
                "holding_cost_per_period_ngn": p["holding_cost_per_period"],
                "shortage_penalty_ngn": p["shortage_penalty"],
                "lead_time_days": p["lead_time_days"],
                "lead_time_std_days": "" if p.get("lead_time_std") is None else p["lead_time_std"],
                "moq": p["moq"],
                "max_supplier_qty": p["max_supplier_qty"],
                "storage_volume_m3": p["storage_volume"],
                "product_status": p.get("product_status", "active"),
                "expiration_date": "" if p.get("expiration_date") is None else p["expiration_date"],
                "location_id": p.get("location_id", "LOC-MAIN"),
                "supplier_id": p.get("supplier_id", ""),
                "supplier_name": p.get("supplier_name", ""),
            }
        )
    return buf.getvalue()
