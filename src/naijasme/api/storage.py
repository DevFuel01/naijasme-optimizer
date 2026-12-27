"""Relational SQLite persistence for the complete 20-module NaijaSME Optimizer platform.

Stores:
- Active optimization workspace (backward-compatible with all core endpoints)
- Module 02: Business Profile & Settings + Multi-Location registry
- Module 03 & 13: Extended product catalog + immutable inventory movements ledger
- Module 04: Suppliers registry + historical supplier deliveries & price history
- Module 05: Historical daily demand/sales records
- Module 17: Experiment run history
- Module 19 & 20: RBAC users + persistent audit & solver execution logs
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from naijasme.api.rbac import hash_password
from naijasme.config import (
    DEFAULT_HORIZON_PERIODS,
    DEFAULT_MONTE_CARLO_RUNS,
    DEFAULT_SERVICE_LEVEL,
    DEFAULT_SOLVER_TIME_LIMIT_SEC,
    DEFAULT_STORAGE_CAPACITY_M3,
    DEFAULT_WEEKLY_BUDGET_NGN,
    MIP_REL_GAP,
    PROJECT_ROOT,
)
from naijasme.engine.data_loader import (
    load_sample_dataset,
    load_sample_sales_history,
    load_sample_supplier_deliveries,
)


DEFAULT_BUSINESS_PROFILE: dict[str, Any] = {
    "business_name": "NaijaMart Provisions & Staples Ltd (Synthetic Demo)",
    "business_description": "Neighborhood Nigerian retail SME specializing in fast-moving household staples optimized via mathematical decision intelligence.",
    "business_type": "Retail SME / Neighborhood Minimart",
    "industry_category": "Fast-Moving Consumer Goods (FMCG) Retail",
    "address": "18 Herbert Macaulay Way, Yaba",
    "country": "Nigeria",
    "state": "Lagos",
    "currency": "NGN",
    "currency_symbol": "\u20a6",
    "operating_days": "Monday - Saturday (6 days/week)",
    "working_hours": "07:30 - 20:30 WAT",
    "default_planning_horizon": DEFAULT_HORIZON_PERIODS,
    "default_service_level": DEFAULT_SERVICE_LEVEL,
    "default_budget_ngn": DEFAULT_WEEKLY_BUDGET_NGN,
    "default_storage_m3": DEFAULT_STORAGE_CAPACITY_M3,
    "default_lead_time_days": 4.0,
    "valuation_method": "weighted_average_cost",
    "date_format": "YYYY-MM-DD",
    "timezone": "Africa/Lagos (WAT, UTC+1)",
    "logo_data_uri": "",
    "demo_mode_rbac": True,
    "solver_time_limit_sec": DEFAULT_SOLVER_TIME_LIMIT_SEC,
    "mip_rel_gap": MIP_REL_GAP,
    "max_monte_carlo_runs": 10000,
    "default_monte_carlo_runs": DEFAULT_MONTE_CARLO_RUNS,
    "expiry_warning_days": 30,
    "maintenance_mode": False,
    "maintenance_banner": "",
}

DEFAULT_LOCATIONS: list[dict[str, Any]] = [
    {
        "location_id": "LOC-MAIN",
        "name": "Yaba Main Retail Store",
        "state": "Lagos",
        "address": "18 Herbert Macaulay Way, Yaba, Lagos",
        "storage_capacity_m3": 1.20,
        "default_budget_ngn": 800000.0,
        "is_default": True,
        "status": "active",
    },
    {
        "location_id": "LOC-ANNEX",
        "name": "Surulere Annex Storeroom",
        "state": "Lagos",
        "address": "42 Bode Thomas Street, Surulere, Lagos",
        "storage_capacity_m3": 0.85,
        "default_budget_ngn": 450000.0,
        "is_default": False,
        "status": "active",
    },
]

DEFAULT_USERS: list[dict[str, str]] = [
    {
        "user_id": "USR-001",
        "username": "admin",
        "full_name": "Dr. Adebayo Ogunleye (Demo Admin)",
        "email": "admin@naijasme.example.ng",
        "role": "admin",
        "password": "DemoPassword2026!",
    },
    {
        "user_id": "USR-002",
        "username": "analyst",
        "full_name": "Zainab Ibrahim (OR Analyst)",
        "email": "analyst@naijasme.example.ng",
        "role": "analyst",
        "password": "DemoPassword2026!",
    },
    {
        "user_id": "USR-003",
        "username": "manager",
        "full_name": "Emeka Nwosu (Store Manager)",
        "email": "manager@naijasme.example.ng",
        "role": "store_manager",
        "password": "DemoPassword2026!",
    },
    {
        "user_id": "USR-004",
        "username": "clerk",
        "full_name": "Funke Balogun (Inventory Clerk)",
        "email": "clerk@naijasme.example.ng",
        "role": "clerk",
        "password": "DemoPassword2026!",
    },
    {
        "user_id": "USR-005",
        "username": "judge",
        "full_name": "Competition Reviewer (Read-Only)",
        "email": "reviewer@naijasme.example.ng",
        "role": "viewer",
        "password": "DemoPassword2026!",
    },
]


class WorkspaceStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else (PROJECT_ROOT / "data" / "naijasme_workspace.sqlite3")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workspace_state (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS experiment_runs (
                    run_id TEXT PRIMARY KEY,
                    run_type TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS locations (
                    location_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    state TEXT NOT NULL,
                    address TEXT NOT NULL,
                    storage_capacity_m3 REAL NOT NULL,
                    default_budget_ngn REAL NOT NULL,
                    is_default INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'active'
                );
                CREATE TABLE IF NOT EXISTS suppliers (
                    supplier_id TEXT PRIMARY KEY,
                    business_name TEXT NOT NULL,
                    contact_name TEXT NOT NULL DEFAULT '',
                    phone TEXT NOT NULL DEFAULT '',
                    email TEXT NOT NULL DEFAULT '',
                    address TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT '',
                    capacity_units INTEGER NOT NULL DEFAULT 500,
                    delivery_schedule TEXT NOT NULL DEFAULT '',
                    payment_terms TEXT NOT NULL DEFAULT '',
                    is_preferred INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS supplier_deliveries (
                    delivery_id TEXT PRIMARY KEY,
                    supplier_id TEXT NOT NULL,
                    product_id TEXT NOT NULL,
                    ordered_date TEXT NOT NULL,
                    promised_date TEXT NOT NULL,
                    delivered_date TEXT NOT NULL,
                    qty_ordered INTEGER NOT NULL,
                    qty_delivered INTEGER NOT NULL,
                    unit_price_ngn REAL NOT NULL,
                    notes TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS inventory_movements (
                    movement_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    product_id TEXT NOT NULL,
                    location_id TEXT NOT NULL DEFAULT 'LOC-MAIN',
                    to_location_id TEXT,
                    movement_type TEXT NOT NULL,
                    quantity_delta INTEGER NOT NULL,
                    balance_before INTEGER NOT NULL,
                    balance_after INTEGER NOT NULL,
                    unit_cost_ngn REAL NOT NULL,
                    valuation_delta_ngn REAL NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    actor TEXT NOT NULL DEFAULT 'system'
                );
                CREATE TABLE IF NOT EXISTS demand_history (
                    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_date TEXT NOT NULL,
                    product_id TEXT NOT NULL,
                    location_id TEXT NOT NULL DEFAULT 'LOC-MAIN',
                    actual_demand REAL NOT NULL,
                    source TEXT NOT NULL DEFAULT 'MANUAL'
                );
                CREATE INDEX IF NOT EXISTS idx_demand_hist_prod_date
                    ON demand_history (product_id, record_date);
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    role TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    role TEXT NOT NULL,
                    module TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'success',
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE TABLE IF NOT EXISTS saved_scenarios (
                    scenario_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    params_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS inventory_batches (
                    batch_id TEXT PRIMARY KEY,
                    product_id TEXT NOT NULL,
                    location_id TEXT NOT NULL DEFAULT 'LOC-MAIN',
                    batch_number TEXT NOT NULL,
                    qty_remaining INTEGER NOT NULL,
                    unit_cost_ngn REAL NOT NULL,
                    received_date TEXT NOT NULL,
                    expiration_date TEXT,
                    supplier_id TEXT NOT NULL DEFAULT '',
                    po_reference TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS dataset_versions (
                    version_id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    seed INTEGER NOT NULL DEFAULT 42,
                    num_products INTEGER NOT NULL,
                    num_periods INTEGER NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    snapshot_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

            # Seed workspace if missing
            if conn.execute("SELECT COUNT(*) FROM workspace_state WHERE key = 'active_workspace'").fetchone()[0] == 0:
                self._seed_default_workspace(conn)
            else:
                # Ensure existing products have extended fields hydrated cleanly on upgrade
                self._migrate_existing_workspace_fields(conn)

            if conn.execute("SELECT COUNT(*) FROM workspace_state WHERE key = 'business_profile'").fetchone()[0] == 0:
                self._seed_business_profile(conn)

            if conn.execute("SELECT COUNT(*) FROM locations").fetchone()[0] == 0:
                self._seed_locations(conn)

            if conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0] == 0:
                self._seed_suppliers_and_deliveries(conn)

            if conn.execute("SELECT COUNT(*) FROM demand_history").fetchone()[0] == 0:
                self._seed_demand_history(conn)

            if conn.execute("SELECT COUNT(*) FROM inventory_movements").fetchone()[0] == 0:
                self._seed_initial_movements(conn)

            if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
                self._seed_users(conn)

            if conn.execute("SELECT COUNT(*) FROM inventory_batches").fetchone()[0] == 0:
                self._seed_inventory_batches(conn)

    def _migrate_existing_workspace_fields(self, conn: sqlite3.Connection) -> None:
        row = conn.execute("SELECT value_json FROM workspace_state WHERE key = 'active_workspace'").fetchone()
        if not row:
            return
        ws = json.loads(row["value_json"])
        sample = load_sample_dataset()
        sample_by_id = {p["product_id"]: p for p in sample["products"]}
        changed = False
        for p in ws.get("products", []):
            ref = sample_by_id.get(p["product_id"], {})
            defaults = {
                "barcode": ref.get("barcode", ""),
                "description": ref.get("description", ""),
                "category": ref.get("category", "General Staples"),
                "brand": ref.get("brand", "House Brand"),
                "unit_of_measurement": ref.get("unit_of_measurement", "Unit"),
                "image_url": ref.get("image_url", ""),
                "annual_demand": ref.get("annual_demand", round(float(p.get("avg_daily_demand", 0)) * 365.0, 1)),
                "current_inventory": p.get("initial_inventory", 0),
                "min_inventory": ref.get("min_inventory"),
                "max_inventory": ref.get("max_inventory"),
                "product_status": "active",
                "expiration_date": ref.get("expiration_date"),
                "location_id": "LOC-MAIN",
                "supplier_id": ref.get("supplier_id", ""),
            }
            for k, v in defaults.items():
                if k not in p:
                    p[k] = v
                    changed = True
        if changed:
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                "UPDATE workspace_state SET value_json = ?, updated_at = ? WHERE key = 'active_workspace'",
                (json.dumps(ws), now),
            )

    def _seed_default_workspace(self, conn: sqlite3.Connection) -> dict[str, Any]:
        sample = load_sample_dataset()
        sample["service_level"] = DEFAULT_SERVICE_LEVEL
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT OR REPLACE INTO workspace_state (key, value_json, updated_at) VALUES (?, ?, ?)",
            ("active_workspace", json.dumps(sample), now),
        )
        return sample

    def _seed_business_profile(self, conn: sqlite3.Connection) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT OR REPLACE INTO workspace_state (key, value_json, updated_at) VALUES (?, ?, ?)",
            ("business_profile", json.dumps(DEFAULT_BUSINESS_PROFILE), now),
        )
        return dict(DEFAULT_BUSINESS_PROFILE)

    def _seed_locations(self, conn: sqlite3.Connection) -> None:
        for loc in DEFAULT_LOCATIONS:
            conn.execute(
                """
                INSERT OR REPLACE INTO locations
                (location_id, name, state, address, storage_capacity_m3, default_budget_ngn, is_default, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    loc["location_id"],
                    loc["name"],
                    loc["state"],
                    loc["address"],
                    loc["storage_capacity_m3"],
                    loc["default_budget_ngn"],
                    1 if loc["is_default"] else 0,
                    loc["status"],
                ),
            )

    def _seed_suppliers_and_deliveries(self, conn: sqlite3.Connection) -> None:
        sample = load_sample_dataset()
        now = datetime.now(timezone.utc).isoformat()
        for sup in sample.get("suppliers", []):
            conn.execute(
                """
                INSERT OR REPLACE INTO suppliers
                (supplier_id, business_name, contact_name, phone, email, address, category,
                 capacity_units, delivery_schedule, payment_terms, is_preferred, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sup["supplier_id"],
                    sup["business_name"],
                    sup.get("contact_name", ""),
                    sup.get("phone", ""),
                    sup.get("email", ""),
                    sup.get("address", ""),
                    sup.get("category", ""),
                    int(sup.get("capacity_units", 500)),
                    sup.get("delivery_schedule", ""),
                    sup.get("payment_terms", ""),
                    1 if sup.get("is_preferred") else 0,
                    now,
                ),
            )
        for d in load_sample_supplier_deliveries():
            conn.execute(
                """
                INSERT OR REPLACE INTO supplier_deliveries
                (delivery_id, supplier_id, product_id, ordered_date, promised_date, delivered_date,
                 qty_ordered, qty_delivered, unit_price_ngn, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d["delivery_id"],
                    d["supplier_id"],
                    d["product_id"],
                    d["ordered_date"],
                    d["promised_date"],
                    d["delivered_date"],
                    d["qty_ordered"],
                    d["qty_delivered"],
                    d["unit_price_ngn"],
                    d["notes"],
                ),
            )

    def _seed_demand_history(self, conn: sqlite3.Connection) -> None:
        rows = load_sample_sales_history()
        conn.executemany(
            """
            INSERT INTO demand_history (record_date, product_id, location_id, actual_demand, source)
            VALUES (?, ?, ?, ?, ?)
            """,
            [(r["record_date"], r["product_id"], r["location_id"], r["actual_demand"], r["source"]) for r in rows],
        )

    def _seed_initial_movements(self, conn: sqlite3.Connection) -> None:
        sample = load_sample_dataset()
        base_dt = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
        for idx, p in enumerate(sample["products"]):
            ts = (base_dt + timedelta(days=idx)).isoformat()
            qty = int(p["initial_inventory"])
            cost = float(p["unit_cost"])
            conn.execute(
                """
                INSERT OR REPLACE INTO inventory_movements
                (movement_id, created_at, product_id, location_id, to_location_id, movement_type,
                 quantity_delta, balance_before, balance_after, unit_cost_ngn, valuation_delta_ngn, reason, actor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"MOV-INIT-{idx + 1:03d}",
                    ts,
                    p["product_id"],
                    p.get("location_id", "LOC-MAIN"),
                    None,
                    "add",
                    qty,
                    0,
                    qty,
                    cost,
                    round(qty * cost, 2),
                    "Synthetic opening inventory baseline (Seed=42)",
                    "system",
                ),
            )

    def _seed_users(self, conn: sqlite3.Connection) -> None:
        now = datetime.now(timezone.utc).isoformat()
        for u in DEFAULT_USERS:
            conn.execute(
                """
                INSERT OR IGNORE INTO users
                (user_id, username, full_name, email, role, password_hash, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'active', ?)
                """,
                (
                    u["user_id"],
                    u["username"],
                    u["full_name"],
                    u["email"],
                    u["role"],
                    hash_password(u["password"]),
                    now,
                ),
            )

    def _seed_inventory_batches(self, conn: sqlite3.Connection) -> None:
        sample = load_sample_dataset()
        now = datetime.now(timezone.utc).isoformat()
        for idx, p in enumerate(sample["products"]):
            qty = int(p["initial_inventory"])
            main_qty = max(1, int(round(qty * 0.75)))
            annex_qty = max(0, qty - main_qty)
            exp = p.get("expiration_date") or "2027-06-30"
            conn.execute(
                """
                INSERT OR REPLACE INTO inventory_batches
                (batch_id, product_id, location_id, batch_number, qty_remaining, unit_cost_ngn,
                 received_date, expiration_date, supplier_id, po_reference, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"BAT-{idx + 1:03d}-A",
                    p["product_id"],
                    "LOC-MAIN",
                    f"LOT-2026-{idx + 1:02d}A",
                    main_qty,
                    float(p["unit_cost"]),
                    "2026-12-10",
                    exp,
                    p.get("supplier_id", ""),
                    f"PO-INIT-{idx + 1:03d}",
                    now,
                ),
            )
            if annex_qty > 0:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO inventory_batches
                    (batch_id, product_id, location_id, batch_number, qty_remaining, unit_cost_ngn,
                     received_date, expiration_date, supplier_id, po_reference, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"BAT-{idx + 1:03d}-B",
                        p["product_id"],
                        "LOC-ANNEX",
                        f"LOT-2026-{idx + 1:02d}B",
                        annex_qty,
                        float(p["unit_cost"]),
                        "2026-12-18",
                        exp,
                        p.get("supplier_id", ""),
                        f"PO-INIT-{idx + 1:03d}B",
                        now,
                    ),
                )

    # -----------------------------------------------------------------------
    # Workspace & Product Operations
    # -----------------------------------------------------------------------
    def get_workspace(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM workspace_state WHERE key = 'active_workspace'"
            ).fetchone()
            if row is None:
                return self._seed_default_workspace(conn)
            return json.loads(row["value_json"])

    def save_workspace(self, workspace: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO workspace_state (key, value_json, updated_at) VALUES (?, ?, ?)",
                ("active_workspace", json.dumps(workspace), now),
            )
        return workspace

    def reset_to_sample(self) -> dict[str, Any]:
        with self._connect() as conn:
            ws = self._seed_default_workspace(conn)
            conn.execute("DELETE FROM suppliers")
            conn.execute("DELETE FROM supplier_deliveries")
            conn.execute("DELETE FROM demand_history")
            conn.execute("DELETE FROM inventory_movements")
            conn.execute("DELETE FROM inventory_batches")
            self._seed_locations(conn)
            self._seed_suppliers_and_deliveries(conn)
            self._seed_demand_history(conn)
            self._seed_initial_movements(conn)
            self._seed_inventory_batches(conn)
            return ws

    def upsert_product(self, product: dict[str, Any]) -> dict[str, Any]:
        ws = self.get_workspace()
        products = ws["products"]
        n_periods = len(ws["budgets"])
        period_days = float(ws.get("period_days", 7.0))

        if product.get("holding_cost_per_period") is None and product.get("annual_holding_cost") is not None:
            product["holding_cost_per_period"] = round(float(product["annual_holding_cost"]) * (period_days / 365.0), 4)
        if product.get("annual_holding_cost") is None and product.get("holding_cost_per_period") is not None:
            product["annual_holding_cost"] = round(float(product["holding_cost_per_period"]) * (365.0 / period_days), 2)
        if product.get("current_inventory") is None:
            product["current_inventory"] = int(product.get("initial_inventory", 0))
        if product.get("annual_demand") is None:
            product["annual_demand"] = round(float(product.get("avg_daily_demand", 0.0)) * 365.0, 1)
        product.setdefault("category", "General Staples")
        product.setdefault("brand", "House Brand")
        product.setdefault("unit_of_measurement", "Unit")
        product.setdefault("product_status", "active")
        product.setdefault("location_id", "LOC-MAIN")
        product.setdefault("barcode", "")
        product.setdefault("description", "")
        product.setdefault("image_url", "")

        pid = product["product_id"]
        forecast_demands = product.pop("forecast_demands", None)

        replaced = False
        for idx, existing in enumerate(products):
            if existing["product_id"] == pid:
                products[idx] = {**existing, **product}
                replaced = True
                break
        if not replaced:
            products.append(product)

        dm = ws.setdefault("demand_matrix", {})
        if forecast_demands is not None and len(forecast_demands) == n_periods:
            dm[pid] = [int(round(float(x))) for x in forecast_demands]
        elif pid not in dm or len(dm[pid]) != n_periods:
            weekly = max(1, int(round(float(product.get("avg_daily_demand", 0.0)) * period_days)))
            dm[pid] = [weekly for _ in range(n_periods)]

        return self.save_workspace(ws)

    def bulk_update_products(self, updates: list[dict[str, Any]]) -> dict[str, Any]:
        ws = self.get_workspace()
        by_id = {p["product_id"]: p for p in ws["products"]}
        for upd in updates:
            pid = upd["product_id"]
            if pid not in by_id:
                raise KeyError(f"Product '{pid}' not found.")
            prod = by_id[pid]
            for k, v in upd.items():
                if k != "product_id" and v is not None:
                    prod[k] = v
            if upd.get("annual_holding_cost") is not None and upd.get("holding_cost_per_period") is None:
                prod["holding_cost_per_period"] = round(
                    float(prod["annual_holding_cost"]) * (float(ws.get("period_days", 7.0)) / 365.0), 4
                )
        return self.save_workspace(ws)

    def delete_product(self, product_id: str) -> dict[str, Any]:
        ws = self.get_workspace()
        before = len(ws["products"])
        ws["products"] = [p for p in ws["products"] if p["product_id"] != product_id]
        if len(ws["products"]) == before:
            raise KeyError(f"Product '{product_id}' not found.")
        ws.get("demand_matrix", {}).pop(product_id, None)
        return self.save_workspace(ws)

    def replace_products(self, products: list[dict[str, Any]]) -> dict[str, Any]:
        ws = self.get_workspace()
        n_periods = len(ws["budgets"])
        period_days = float(ws.get("period_days", 7.0))
        ws["products"] = products
        new_dm: dict[str, list[int]] = {}
        old_dm = ws.get("demand_matrix", {})
        for p in products:
            pid = p["product_id"]
            if pid in old_dm and len(old_dm[pid]) == n_periods:
                new_dm[pid] = old_dm[pid]
            else:
                weekly = max(0, int(round(float(p.get("avg_daily_demand", 0.0)) * period_days)))
                new_dm[pid] = [weekly for _ in range(n_periods)]
        ws["demand_matrix"] = new_dm
        return self.save_workspace(ws)

    def update_budget_config(
        self,
        *,
        period_days: float,
        budgets: list[float],
        storage_capacities: list[float],
        service_level: float,
    ) -> dict[str, Any]:
        ws = self.get_workspace()
        old_periods = len(ws["budgets"])
        new_periods = len(budgets)

        ws["period_days"] = float(period_days)
        ws["periods"] = list(range(1, new_periods + 1))
        ws["budgets"] = [float(b) for b in budgets]
        ws["storage_capacities"] = [float(w) for w in storage_capacities]
        ws["service_level"] = float(service_level)

        dm = ws.setdefault("demand_matrix", {})
        for p in ws["products"]:
            pid = p["product_id"]
            if p.get("annual_holding_cost") is not None:
                p["holding_cost_per_period"] = round(
                    float(p["annual_holding_cost"]) * (period_days / 365.0), 4
                )
            existing = dm.get(pid, [])
            if len(existing) == new_periods and old_periods == new_periods:
                continue
            default_d = max(0, int(round(float(p.get("avg_daily_demand", 0.0)) * period_days)))
            if len(existing) >= new_periods:
                dm[pid] = existing[:new_periods]
            else:
                dm[pid] = list(existing) + [default_d for _ in range(new_periods - len(existing))]

        return self.save_workspace(ws)

    def update_supplier_constraints(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        ws = self.get_workspace()
        by_id = {p["product_id"]: p for p in ws["products"]}
        for item in items:
            pid = item["product_id"]
            if pid not in by_id:
                raise KeyError(f"Product '{pid}' not found in workspace.")
            prod = by_id[pid]
            prod["lead_time_days"] = float(item["lead_time_days"])
            prod["lead_time_std"] = None if item.get("lead_time_std") is None else float(item["lead_time_std"])
            prod["moq"] = int(item["moq"])
            prod["max_supplier_qty"] = int(item["max_supplier_qty"])
            prod["fixed_order_cost"] = float(item["fixed_order_cost"])
        return self.save_workspace(ws)

    # -----------------------------------------------------------------------
    # Module 03 & 13: Inventory Operations & Movement Ledger
    # -----------------------------------------------------------------------
    def record_inventory_movement(
        self,
        *,
        product_id: str,
        movement_type: str,
        quantity: int,
        reason: str = "",
        actor: str = "system",
        to_location_id: str | None = None,
        sync_initial_inventory: bool = True,
    ) -> dict[str, Any]:
        ws = self.get_workspace()
        prod = next((p for p in ws["products"] if p["product_id"] == product_id), None)
        if prod is None:
            raise KeyError(f"Product '{product_id}' not found.")

        before = int(prod.get("current_inventory", prod.get("initial_inventory", 0)))
        if movement_type in {"add", "return", "receipt"}:
            if quantity <= 0:
                raise ValueError("Quantity must be > 0 for stock additions, receipts, or returns.")
            delta = int(quantity)
            after = before + delta
        elif movement_type in {"remove", "damage", "expired"}:
            if quantity <= 0:
                raise ValueError(f"Quantity must be > 0 for '{movement_type}' operations.")
            if quantity > before:
                raise ValueError(
                    f"Cannot deduct {quantity} units of {product_id}; current inventory is only {before} units."
                )
            delta = -int(quantity)
            after = before + delta
        elif movement_type in {"adjust", "reconciliation"}:
            if quantity < 0:
                raise ValueError("Adjusted/reconciled stock level cannot be negative.")
            after = int(quantity)
            delta = after - before
        elif movement_type == "transfer":
            if not to_location_id:
                raise ValueError("to_location_id is required for stock transfers.")
            if quantity <= 0:
                raise ValueError("Transfer quantity must be > 0.")
            if quantity > before:
                raise ValueError(f"Cannot transfer {quantity} units; current inventory is {before}.")
            delta = 0  # Total business stock unchanged; location updated/tracked
            after = before
            prod["location_id"] = to_location_id
        else:
            raise ValueError(f"Unsupported movement_type '{movement_type}'.")

        prod["current_inventory"] = after
        if sync_initial_inventory:
            prod["initial_inventory"] = after
        self.save_workspace(ws)

        unit_cost = float(prod["unit_cost"])
        val_delta = round(delta * unit_cost, 2)
        now = datetime.now(timezone.utc).isoformat()
        mov_id = f"MOV-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
        loc_id = str(prod.get("location_id", "LOC-MAIN"))

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO inventory_movements
                (movement_id, created_at, product_id, location_id, to_location_id, movement_type,
                 quantity_delta, balance_before, balance_after, unit_cost_ngn, valuation_delta_ngn, reason, actor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mov_id,
                    now,
                    product_id,
                    loc_id,
                    to_location_id,
                    movement_type,
                    delta,
                    before,
                    after,
                    unit_cost,
                    val_delta,
                    reason,
                    actor,
                ),
            )

        return {
            "movement_id": mov_id,
            "created_at": now,
            "product_id": product_id,
            "location_id": loc_id,
            "to_location_id": to_location_id,
            "movement_type": movement_type,
            "quantity_delta": delta,
            "balance_before": before,
            "balance_after": after,
            "unit_cost_ngn": unit_cost,
            "valuation_delta_ngn": val_delta,
            "reason": reason,
            "actor": actor,
        }

    def list_inventory_movements(
        self,
        *,
        product_id: str | None = None,
        movement_type: str | None = None,
        location_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if product_id:
            clauses.append("product_id = ?")
            params.append(product_id)
        if movement_type:
            clauses.append("movement_type = ?")
            params.append(movement_type)
        if location_id:
            clauses.append("location_id = ?")
            params.append(location_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM inventory_movements {where} ORDER BY created_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    # -----------------------------------------------------------------------
    # Module 02: Business Profile & Multi-Location Settings
    # -----------------------------------------------------------------------
    def get_business_profile(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT value_json FROM workspace_state WHERE key = 'business_profile'").fetchone()
            if row is None:
                return self._seed_business_profile(conn)
            stored = json.loads(row["value_json"])
            return {**DEFAULT_BUSINESS_PROFILE, **stored}

    def update_business_profile(self, updates: dict[str, Any]) -> dict[str, Any]:
        profile = self.get_business_profile()
        for k, v in updates.items():
            if v is not None:
                profile[k] = v
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO workspace_state (key, value_json, updated_at) VALUES (?, ?, ?)",
                ("business_profile", json.dumps(profile), now),
            )
        return profile

    def list_locations(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM locations ORDER BY is_default DESC, name ASC").fetchall()
            return [{**dict(r), "is_default": bool(r["is_default"])} for r in rows]

    def upsert_location(self, loc: dict[str, Any]) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if loc.get("is_default"):
                conn.execute("UPDATE locations SET is_default = 0")
            conn.execute(
                """
                INSERT OR REPLACE INTO locations
                (location_id, name, state, address, storage_capacity_m3, default_budget_ngn, is_default, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    loc["location_id"],
                    loc["name"],
                    loc.get("state", "Lagos"),
                    loc.get("address", ""),
                    float(loc["storage_capacity_m3"]),
                    float(loc["default_budget_ngn"]),
                    1 if loc.get("is_default") else 0,
                    loc.get("status", "active"),
                ),
            )
        return self.list_locations()

    def delete_location(self, location_id: str) -> list[dict[str, Any]]:
        locs = self.list_locations()
        if len(locs) <= 1:
            raise ValueError("Cannot delete the last remaining business location.")
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM locations WHERE location_id = ?", (location_id,))
            if cur.rowcount == 0:
                raise KeyError(f"Location '{location_id}' not found.")
        return self.list_locations()

    # -----------------------------------------------------------------------
    # Module 04: Supplier Registry & Delivery History
    # -----------------------------------------------------------------------
    def list_suppliers(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM suppliers ORDER BY is_preferred DESC, business_name ASC").fetchall()
            return [{**dict(r), "is_preferred": bool(r["is_preferred"])} for r in rows]

    def upsert_supplier(self, sup: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO suppliers
                (supplier_id, business_name, contact_name, phone, email, address, category,
                 capacity_units, delivery_schedule, payment_terms, is_preferred, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sup["supplier_id"],
                    sup["business_name"],
                    sup.get("contact_name", ""),
                    sup.get("phone", ""),
                    sup.get("email", ""),
                    sup.get("address", ""),
                    sup.get("category", "General Wholesale"),
                    int(sup.get("capacity_units", 500)),
                    sup.get("delivery_schedule", ""),
                    sup.get("payment_terms", ""),
                    1 if sup.get("is_preferred") else 0,
                    now,
                ),
            )
        return {**sup, "is_preferred": bool(sup.get("is_preferred"))}

    def delete_supplier(self, supplier_id: str) -> None:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM suppliers WHERE supplier_id = ?", (supplier_id,))
            if cur.rowcount == 0:
                raise KeyError(f"Supplier '{supplier_id}' not found.")

    def list_supplier_deliveries(self, supplier_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if supplier_id:
                rows = conn.execute(
                    "SELECT * FROM supplier_deliveries WHERE supplier_id = ? ORDER BY delivered_date DESC LIMIT ?",
                    (supplier_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM supplier_deliveries ORDER BY delivered_date DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def add_supplier_delivery(self, rec: dict[str, Any]) -> dict[str, Any]:
        deliv_id = rec.get("delivery_id") or f"DEL-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO supplier_deliveries
                (delivery_id, supplier_id, product_id, ordered_date, promised_date, delivered_date,
                 qty_ordered, qty_delivered, unit_price_ngn, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    deliv_id,
                    rec["supplier_id"],
                    rec["product_id"],
                    rec["ordered_date"],
                    rec["promised_date"],
                    rec["delivered_date"],
                    int(rec["qty_ordered"]),
                    int(rec["qty_delivered"]),
                    float(rec["unit_price_ngn"]),
                    rec.get("notes", ""),
                ),
            )
        return {**rec, "delivery_id": deliv_id}

    # -----------------------------------------------------------------------
    # Module 05: Demand / Sales History
    # -----------------------------------------------------------------------
    def list_demand_history(
        self,
        *,
        product_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        location_id: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if product_id:
            clauses.append("product_id = ?")
            params.append(product_id)
        if start_date:
            clauses.append("record_date >= ?")
            params.append(start_date[:10])
        if end_date:
            clauses.append("record_date <= ?")
            params.append(end_date[:10])
        if location_id:
            clauses.append("location_id = ?")
            params.append(location_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM demand_history {where} ORDER BY record_date ASC",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def add_demand_history_rows(self, rows: list[dict[str, Any]], replace_product: str | None = None) -> int:
        with self._connect() as conn:
            if replace_product:
                conn.execute("DELETE FROM demand_history WHERE product_id = ?", (replace_product,))
            conn.executemany(
                """
                INSERT INTO demand_history (record_date, product_id, location_id, actual_demand, source)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        str(r["record_date"])[:10],
                        str(r["product_id"]),
                        str(r.get("location_id", "LOC-MAIN")),
                        float(r["actual_demand"]),
                        str(r.get("source", "MANUAL")),
                    )
                    for r in rows
                ],
            )
        return len(rows)

    def apply_forecast_to_workspace(
        self,
        *,
        product_id: str,
        forecast_demands: list[int],
        avg_daily_demand: float | None = None,
        daily_demand_std: float | None = None,
    ) -> dict[str, Any]:
        ws = self.get_workspace()
        prod = next((p for p in ws["products"] if p["product_id"] == product_id), None)
        if prod is None:
            raise KeyError(f"Product '{product_id}' not found.")
        n_periods = len(ws["budgets"])
        if len(forecast_demands) >= n_periods:
            aligned = [int(max(0, round(x))) for x in forecast_demands[:n_periods]]
        else:
            pad = forecast_demands[-1] if forecast_demands else 0
            aligned = [int(max(0, round(x))) for x in forecast_demands] + [int(pad)] * (n_periods - len(forecast_demands))

        ws.setdefault("demand_matrix", {})[product_id] = aligned
        if avg_daily_demand is not None and avg_daily_demand >= 0:
            prod["avg_daily_demand"] = round(float(avg_daily_demand), 3)
            prod["annual_demand"] = round(float(avg_daily_demand) * 365.0, 1)
        if daily_demand_std is not None and daily_demand_std >= 0:
            prod["daily_demand_std"] = round(float(daily_demand_std), 3)
        return self.save_workspace(ws)

    # -----------------------------------------------------------------------
    # Module 19 & 20: Users, Audit Logs, Backup & Experiment Runs
    # -----------------------------------------------------------------------
    def list_users(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT user_id, username, full_name, email, role, status, created_at FROM users ORDER BY user_id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            return dict(row) if row else None

    def upsert_user(self, user: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        uid = user.get("user_id") or f"USR-{uuid.uuid4().hex[:6].upper()}"
        with self._connect() as conn:
            existing = conn.execute("SELECT password_hash FROM users WHERE user_id = ?", (uid,)).fetchone()
            if user.get("password"):
                pw_hash = hash_password(user["password"])
            elif existing:
                pw_hash = existing["password_hash"]
            else:
                pw_hash = hash_password("DemoPassword2026!")
            conn.execute(
                """
                INSERT OR REPLACE INTO users
                (user_id, username, full_name, email, role, password_hash, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    user["username"].strip().lower(),
                    user["full_name"].strip(),
                    user["email"].strip(),
                    user["role"],
                    pw_hash,
                    user.get("status", "active"),
                    now,
                ),
            )
        return {
            "user_id": uid,
            "username": user["username"].strip().lower(),
            "full_name": user["full_name"].strip(),
            "email": user["email"].strip(),
            "role": user["role"],
            "status": user.get("status", "active"),
        }

    def delete_user(self, user_id: str) -> None:
        users = self.list_users()
        if len(users) <= 1:
            raise ValueError("Cannot delete the last remaining user.")
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
            if cur.rowcount == 0:
                raise KeyError(f"User '{user_id}' not found.")

    def log_audit(
        self,
        *,
        actor: str,
        role: str,
        module: str,
        action: str,
        status: str = "success",
        details: dict[str, Any] | None = None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (timestamp, actor, role, module, action, status, details_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (now, actor, role, module, action, status, json.dumps(details or {})),
            )
            conn.execute(
                """
                DELETE FROM audit_logs WHERE log_id NOT IN (
                    SELECT log_id FROM audit_logs ORDER BY log_id DESC LIMIT 500
                )
                """
            )

    def list_audit_logs(self, *, module: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if module:
                rows = conn.execute(
                    "SELECT * FROM audit_logs WHERE module = ? ORDER BY log_id DESC LIMIT ?",
                    (module, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM audit_logs ORDER BY log_id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [{**dict(r), "details": json.loads(r["details_json"])} for r in rows]

    def export_full_backup(self) -> dict[str, Any]:
        return {
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "business_profile": self.get_business_profile(),
            "locations": self.list_locations(),
            "workspace": self.get_workspace(),
            "suppliers": self.list_suppliers(),
            "supplier_deliveries": self.list_supplier_deliveries(limit=1000),
            "inventory_movements": self.list_inventory_movements(limit=1000),
            "demand_history": self.list_demand_history(),
        }

    def restore_full_backup(self, backup: dict[str, Any]) -> None:
        if "workspace" not in backup or "products" not in backup["workspace"]:
            raise ValueError("Invalid backup JSON: missing 'workspace.products'.")
        self.save_workspace(backup["workspace"])
        if "business_profile" in backup:
            self.update_business_profile(backup["business_profile"])
        if "locations" in backup:
            with self._connect() as conn:
                conn.execute("DELETE FROM locations")
            for loc in backup["locations"]:
                self.upsert_location(loc)
        if "suppliers" in backup:
            with self._connect() as conn:
                conn.execute("DELETE FROM suppliers")
            for sup in backup["suppliers"]:
                self.upsert_supplier(sup)
        if "supplier_deliveries" in backup:
            with self._connect() as conn:
                conn.execute("DELETE FROM supplier_deliveries")
            for d in backup["supplier_deliveries"]:
                self.add_supplier_delivery(d)
        if "demand_history" in backup:
            with self._connect() as conn:
                conn.execute("DELETE FROM demand_history")
            self.add_demand_history_rows(backup["demand_history"])

    def get_db_telemetry(self) -> dict[str, Any]:
        size_bytes = self.db_path.stat().st_size if self.db_path.exists() else 0
        with self._connect() as conn:
            counts = {}
            for tbl in [
                "locations",
                "suppliers",
                "supplier_deliveries",
                "inventory_movements",
                "inventory_batches",
                "demand_history",
                "experiment_runs",
                "saved_scenarios",
                "dataset_versions",
                "users",
                "audit_logs",
            ]:
                counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
        return {
            "db_path": str(self.db_path.name),
            "db_size_kb": round(size_bytes / 1024.0, 2),
            "table_row_counts": counts,
        }

    def record_run(
        self,
        run_type: str,
        payload: dict[str, Any],
        input_snapshot: dict[str, Any] | None = None,
        model_version: str = "1.0.0",
    ) -> str:
        now = datetime.now(timezone.utc)
        run_id = f"{run_type}_{now.strftime('%Y%m%dT%H%M%S_%f')}"
        stored_payload = dict(payload)
        if "experiment_snapshot" not in stored_payload:
            ws = self.get_workspace()
            stored_payload["experiment_snapshot"] = {
                "run_id": run_id,
                "run_type": run_type,
                "recorded_at_utc": now.isoformat(),
                "model_version": model_version,
                "input_snapshot": input_snapshot if input_snapshot is not None else {
                    "num_products": len(ws.get("products", [])),
                    "num_periods": len(ws.get("budgets", [])),
                    "period_days": ws.get("period_days", 7.0),
                    "budgets": ws.get("budgets", []),
                    "storage_capacities": ws.get("storage_capacities", []),
                    "service_level": ws.get("service_level", 0.95),
                    "product_ids": [p["product_id"] for p in ws.get("products", [])],
                },
            }
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO experiment_runs (run_id, run_type, created_at, payload_json) VALUES (?, ?, ?, ?)",
                (run_id, run_type, now.isoformat(), json.dumps(stored_payload)),
            )
            conn.execute(
                """
                DELETE FROM experiment_runs
                WHERE run_id NOT IN (
                    SELECT run_id FROM experiment_runs ORDER BY created_at DESC LIMIT 60
                )
                """
            )
        return run_id

    def get_run(self, run_id: str | None = None, run_type: str | None = None) -> dict[str, Any] | None:
        with self._connect() as conn:
            if run_id:
                row = conn.execute(
                    "SELECT run_id, run_type, created_at, payload_json FROM experiment_runs WHERE run_id = ?",
                    (run_id,),
                ).fetchone()
            elif run_type:
                row = conn.execute(
                    "SELECT run_id, run_type, created_at, payload_json FROM experiment_runs "
                    "WHERE run_type = ? ORDER BY created_at DESC LIMIT 1",
                    (run_type,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT run_id, run_type, created_at, payload_json FROM experiment_runs "
                    "ORDER BY created_at DESC LIMIT 1"
                ).fetchone()
            if row is None:
                return None
            return {
                "run_id": row["run_id"],
                "run_type": row["run_type"],
                "created_at": row["created_at"],
                "data": json.loads(row["payload_json"]),
            }

    def list_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT run_id, run_type, created_at FROM experiment_runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [
                {"run_id": r["run_id"], "run_type": r["run_type"], "created_at": r["created_at"]}
                for r in rows
            ]

    def list_optimization_runs(self, limit: int = 25) -> list[dict[str, Any]]:
        """List saved optimization runs with structured executive metrics for comparison."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT run_id, created_at, payload_json FROM experiment_runs "
                "WHERE run_type = 'optimization' ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            data = json.loads(r["payload_json"])
            opt = data.get("optimization") or {}
            om = opt.get("metrics") or {}
            meta = data.get("meta") or {}
            solver = opt.get("solver") or {}
            binds = (opt.get("binding_constraints") or {}).get("active_constraint_types", [])
            out.append(
                {
                    "run_id": r["run_id"],
                    "created_at": r["created_at"],
                    "label": meta.get("label") or r["run_id"],
                    "notes": meta.get("notes") or "",
                    "solver_status": solver.get("status", "unknown"),
                    "is_optimal": bool(solver.get("is_optimal", False)),
                    "verification_passed": bool((opt.get("verification") or {}).get("passed", False)),
                    "total_cost_ngn": (om.get("costs") or {}).get("total_inventory_cost"),
                    "purchase_expenditure_ngn": (om.get("costs") or {}).get("purchase_expenditure"),
                    "remaining_budget_ngn": (om.get("purchasing_and_resources") or {}).get("total_remaining_budget"),
                    "fill_rate_pct": (om.get("service_and_demand") or {}).get("fill_rate_pct"),
                    "unmet_units": (om.get("service_and_demand") or {}).get("stockout_units"),
                    "budget_utilization_pct": (om.get("purchasing_and_resources") or {}).get("budget_utilization_pct"),
                    "binding_constraints": binds,
                    "num_products": len(om.get("per_product") or []),
                }
            )
        return out

    # -----------------------------------------------------------------------
    # Module 09: Persistent Saved Custom Scenarios
    # -----------------------------------------------------------------------
    def list_saved_scenarios(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT scenario_id, name, description, params_json, created_at "
                "FROM saved_scenarios ORDER BY created_at DESC"
            ).fetchall()
            return [
                {
                    "scenario_id": r["scenario_id"],
                    "name": r["name"],
                    "description": r["description"],
                    "params": json.loads(r["params_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def get_saved_scenario(self, scenario_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT scenario_id, name, description, params_json, created_at "
                "FROM saved_scenarios WHERE scenario_id = ?",
                (scenario_id,),
            ).fetchone()
            if row is None:
                return None
            return {
                "scenario_id": row["scenario_id"],
                "name": row["name"],
                "description": row["description"],
                "params": json.loads(row["params_json"]),
                "created_at": row["created_at"],
            }

    def save_scenario(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        sc_id = payload.get("scenario_id") or f"SC-{uuid.uuid4().hex[:8].upper()}"
        params = {
            "demand_multiplier": float(payload.get("demand_multiplier", 1.0)),
            "budget_multiplier": float(payload.get("budget_multiplier", 1.0)),
            "lead_time_multiplier": float(payload.get("lead_time_multiplier", 1.0)),
            "holding_cost_multiplier": float(payload.get("holding_cost_multiplier", 1.0)),
            "unit_cost_multiplier": float(payload.get("unit_cost_multiplier", 1.0)),
            "ordering_cost_multiplier": float(payload.get("ordering_cost_multiplier", 1.0)),
            "shortage_penalty_multiplier": float(payload.get("shortage_penalty_multiplier", 1.0)),
            "storage_multiplier": float(payload.get("storage_multiplier", 1.0)),
            "supplier_capacity_multiplier": float(payload.get("supplier_capacity_multiplier", 1.0)),
            "seasonal_multipliers": payload.get("seasonal_multipliers"),
            "service_level": float(payload.get("service_level", DEFAULT_SERVICE_LEVEL)),
        }
        name = str(payload.get("name", "Custom Scenario")).strip()
        desc = str(payload.get("description", "")).strip()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO saved_scenarios
                (scenario_id, name, description, params_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (sc_id, name, desc, json.dumps(params), now),
            )
        return {
            "scenario_id": sc_id,
            "name": name,
            "description": desc,
            "params": params,
            "created_at": now,
        }

    def duplicate_scenario(self, scenario_id: str) -> dict[str, Any]:
        src = self.get_saved_scenario(scenario_id)
        if src is None:
            raise KeyError(f"Saved scenario '{scenario_id}' not found.")
        copy_payload = {
            **src["params"],
            "name": f"{src['name']} (Copy)",
            "description": src["description"],
        }
        return self.save_scenario(copy_payload)

    def delete_scenario(self, scenario_id: str) -> None:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM saved_scenarios WHERE scenario_id = ?", (scenario_id,))
            if cur.rowcount == 0:
                raise KeyError(f"Saved scenario '{scenario_id}' not found.")

    # -----------------------------------------------------------------------
    # Module 13: Batches, Purchase Receipts, Reconciliation, Transfers & Lookup
    # -----------------------------------------------------------------------
    def list_batches(
        self,
        *,
        product_id: str | None = None,
        location_id: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if product_id:
            clauses.append("product_id = ?")
            params.append(product_id)
        if location_id:
            clauses.append("location_id = ?")
            params.append(location_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM inventory_batches {where} ORDER BY COALESCE(expiration_date, '9999-12-31') ASC, received_date ASC",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def record_purchase_receipt(
        self,
        *,
        product_id: str,
        quantity: int,
        unit_cost_ngn: float,
        supplier_id: str = "",
        location_id: str = "LOC-MAIN",
        batch_number: str = "",
        expiration_date: str | None = None,
        po_reference: str = "",
        reason: str = "",
        actor: str = "system",
    ) -> dict[str, Any]:
        if quantity <= 0:
            raise ValueError("Purchase receipt quantity must be > 0.")
        now = datetime.now(timezone.utc)
        batch_id = f"BAT-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
        b_num = batch_number.strip() or f"LOT-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:3].upper()}"
        rec_date = now.date().isoformat()
        mov = self.record_inventory_movement(
            product_id=product_id,
            movement_type="receipt",
            quantity=int(quantity),
            reason=reason or f"Purchase receipt {po_reference or b_num} into {location_id}",
            actor=actor,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO inventory_batches
                (batch_id, product_id, location_id, batch_number, qty_remaining, unit_cost_ngn,
                 received_date, expiration_date, supplier_id, po_reference, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batch_id,
                    product_id,
                    location_id,
                    b_num,
                    int(quantity),
                    float(unit_cost_ngn),
                    rec_date,
                    expiration_date,
                    supplier_id,
                    po_reference,
                    now.isoformat(),
                ),
            )
        batch_rec = {
            "batch_id": batch_id,
            "product_id": product_id,
            "location_id": location_id,
            "batch_number": b_num,
            "qty_remaining": int(quantity),
            "unit_cost_ngn": float(unit_cost_ngn),
            "received_date": rec_date,
            "expiration_date": expiration_date,
            "supplier_id": supplier_id,
            "po_reference": po_reference,
        }
        return {"batch": batch_rec, "movement": mov}

    def reconcile_stock(
        self,
        *,
        items: list[dict[str, Any]],
        reason: str = "Physical cycle-count reconciliation",
        actor: str = "system",
    ) -> dict[str, Any]:
        ws = self.get_workspace()
        by_id = {p["product_id"]: p for p in ws["products"]}
        results: list[dict[str, Any]] = []
        tot_unit_var = 0
        tot_val_var = 0.0
        adjusted_count = 0

        for it in items:
            pid = it["product_id"]
            if pid not in by_id:
                raise KeyError(f"Product '{pid}' not found.")
            prod = by_id[pid]
            sys_qty = int(prod.get("current_inventory", prod.get("initial_inventory", 0)))
            counted = int(it["counted_qty"])
            if counted < 0:
                raise ValueError(f"Counted stock for {pid} cannot be negative.")
            var_u = counted - sys_qty
            val_var = round(var_u * float(prod["unit_cost"]), 2)
            tot_unit_var += var_u
            tot_val_var = round(tot_val_var + val_var, 2)
            mov_id = None
            if var_u != 0:
                mov = self.record_inventory_movement(
                    product_id=pid,
                    movement_type="reconciliation",
                    quantity=counted,
                    reason=f"{reason} (system {sys_qty} -> physical {counted}, variance {var_u:+d})",
                    actor=actor,
                )
                mov_id = mov["movement_id"]
                adjusted_count += 1
            results.append(
                {
                    "product_id": pid,
                    "product_name": prod["product_name"],
                    "system_qty": sys_qty,
                    "physical_counted_qty": counted,
                    "variance_units": var_u,
                    "valuation_variance_ngn": val_var,
                    "adjusted": var_u != 0,
                    "movement_id": mov_id,
                }
            )
        return {
            "items": results,
            "adjusted_skus_count": adjusted_count,
            "net_unit_variance": tot_unit_var,
            "net_valuation_variance_ngn": tot_val_var,
        }

    def transfer_stock_between_locations(
        self,
        *,
        product_id: str,
        quantity: int,
        from_location_id: str,
        to_location_id: str,
        reason: str = "",
        actor: str = "system",
    ) -> dict[str, Any]:
        if from_location_id == to_location_id:
            raise ValueError("Source and destination locations must be distinct.")
        if quantity <= 0:
            raise ValueError("Transfer quantity must be > 0.")

        ws = self.get_workspace()
        prod = next((p for p in ws["products"] if p["product_id"] == product_id), None)
        if prod is None:
            raise KeyError(f"Product '{product_id}' not found.")

        src_batches = self.list_batches(product_id=product_id, location_id=from_location_id)
        avail_src = sum(int(b["qty_remaining"]) for b in src_batches)
        if avail_src < quantity:
            raise ValueError(
                f"Insufficient stock of {product_id} at {from_location_id}: {avail_src} available vs {quantity} requested."
            )

        rem = int(quantity)
        now = datetime.now(timezone.utc)
        last_exp = prod.get("expiration_date")
        with self._connect() as conn:
            for b in src_batches:
                if rem <= 0:
                    break
                take = min(rem, int(b["qty_remaining"]))
                new_q = int(b["qty_remaining"]) - take
                last_exp = b.get("expiration_date") or last_exp
                conn.execute("UPDATE inventory_batches SET qty_remaining = ? WHERE batch_id = ?", (new_q, b["batch_id"]))
                rem -= take
            new_bid = f"BAT-TRF-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
            conn.execute(
                """
                INSERT INTO inventory_batches
                (batch_id, product_id, location_id, batch_number, qty_remaining, unit_cost_ngn,
                 received_date, expiration_date, supplier_id, po_reference, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_bid,
                    product_id,
                    to_location_id,
                    f"TRF-{from_location_id}->{to_location_id}",
                    int(quantity),
                    float(prod["unit_cost"]),
                    now.date().isoformat(),
                    last_exp,
                    prod.get("supplier_id", ""),
                    f"TRANSFER-{now.strftime('%Y%m%d')}",
                    now.isoformat(),
                ),
            )

        mov = self.record_inventory_movement(
            product_id=product_id,
            movement_type="transfer",
            quantity=int(quantity),
            to_location_id=to_location_id,
            reason=reason or f"Multi-location transfer {from_location_id} -> {to_location_id} ({quantity} units)",
            actor=actor,
            sync_initial_inventory=False,
        )
        return {"movement": mov, "transferred_qty": int(quantity), "from_location_id": from_location_id, "to_location_id": to_location_id}

    def lookup_product_by_code(self, code: str) -> dict[str, Any] | None:
        q = code.strip().lower()
        if not q:
            return None
        ws = self.get_workspace()
        for p in ws["products"]:
            if (
                p["product_id"].strip().lower() == q
                or str(p.get("barcode", "")).strip().lower() == q
                or q in p["product_name"].strip().lower()
            ):
                return {"product": p, "matched_on": "product_or_barcode", "batches": self.list_batches(product_id=p["product_id"])}
        # Fallback: check batch number
        for b in self.list_batches():
            if b["batch_number"].strip().lower() == q or b["batch_id"].strip().lower() == q:
                prod = next((p for p in ws["products"] if p["product_id"] == b["product_id"]), None)
                if prod:
                    return {"product": prod, "matched_on": "batch_number", "matched_batch": b, "batches": self.list_batches(product_id=prod["product_id"])}
        return None

    # -----------------------------------------------------------------------
    # Module 18, 19 & 20: Dataset Versioning, Snapshots, Password Reset & Telemetry
    # -----------------------------------------------------------------------
    def save_dataset_version(self, label: str, seed: int = 42, notes: str = "") -> dict[str, Any]:
        ws = self.get_workspace()
        now = datetime.now(timezone.utc)
        vid = f"VER-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO dataset_versions
                (version_id, label, seed, num_products, num_periods, notes, snapshot_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vid,
                    label.strip() or f"Snapshot {now.strftime('%Y-%m-%d %H:%M')}",
                    int(seed),
                    len(ws.get("products", [])),
                    len(ws.get("budgets", [])),
                    notes.strip(),
                    json.dumps(ws),
                    now.isoformat(),
                ),
            )
        return {
            "version_id": vid,
            "label": label.strip() or f"Snapshot {now.strftime('%Y-%m-%d %H:%M')}",
            "seed": int(seed),
            "num_products": len(ws.get("products", [])),
            "num_periods": len(ws.get("budgets", [])),
            "notes": notes.strip(),
            "created_at": now.isoformat(),
        }

    def list_dataset_versions(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT version_id, label, seed, num_products, num_periods, notes, created_at "
                "FROM dataset_versions ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def restore_dataset_version(self, version_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT snapshot_json FROM dataset_versions WHERE version_id = ?",
                (version_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Dataset version '{version_id}' not found.")
            ws = json.loads(row["snapshot_json"])
        return self.save_workspace(ws)

    def list_experiment_snapshots(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT run_id, run_type, created_at, payload_json FROM experiment_runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            data = json.loads(r["payload_json"])
            snap = data.get("experiment_snapshot") or {}
            out.append(
                {
                    "run_id": r["run_id"],
                    "run_type": r["run_type"],
                    "created_at": r["created_at"],
                    "model_version": snap.get("model_version", "1.0.0"),
                    "input_snapshot": snap.get("input_snapshot", {}),
                }
            )
        return out

    def update_user_password(self, username: str, new_password: str) -> None:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE username = ?",
                (hash_password(new_password), username.strip().lower()),
            )
            if cur.rowcount == 0:
                raise KeyError(f"User '{username}' not found.")

    def update_user_profile(self, username: str, full_name: str, email: str) -> dict[str, Any]:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE users SET full_name = ?, email = ? WHERE username = ?",
                (full_name.strip(), email.strip(), username.strip().lower()),
            )
            if cur.rowcount == 0:
                raise KeyError(f"User '{username}' not found.")
            row = conn.execute(
                "SELECT user_id, username, full_name, email, role, status, created_at FROM users WHERE username = ?",
                (username.strip().lower(),),
            ).fetchone()
            return dict(row)

    def get_solver_execution_metrics(self) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT run_id, run_type, created_at, payload_json FROM experiment_runs ORDER BY created_at DESC LIMIT 60"
            ).fetchall()
        solve_times: list[float] = []
        optimal_count = 0
        infeasible_count = 0
        total_opt = 0
        by_type: dict[str, int] = {}
        recent_solves = []
        for r in rows:
            rt = r["run_type"]
            by_type[rt] = by_type.get(rt, 0) + 1
            data = json.loads(r["payload_json"])
            opt = data.get("optimization") or data.get("multi_supplier")
            if isinstance(opt, dict) and isinstance(opt.get("solver"), dict):
                sv = opt["solver"]
                total_opt += 1
                if sv.get("is_optimal"):
                    optimal_count += 1
                if sv.get("status") == "infeasible":
                    infeasible_count += 1
                if sv.get("solve_time_ms") is not None:
                    solve_times.append(float(sv["solve_time_ms"]))
                if len(recent_solves) < 12:
                    recent_solves.append(
                        {
                            "run_id": r["run_id"],
                            "run_type": rt,
                            "created_at": r["created_at"],
                            "status": sv.get("status"),
                            "solve_time_ms": sv.get("solve_time_ms"),
                            "num_variables": sv.get("num_variables"),
                            "num_constraints": sv.get("num_constraints"),
                        }
                    )
        return {
            "total_experiment_runs": len(rows),
            "runs_by_type": by_type,
            "total_milp_solves": total_opt,
            "optimal_solves": optimal_count,
            "infeasible_solves": infeasible_count,
            "optimality_rate_pct": round((optimal_count / total_opt) * 100.0, 1) if total_opt > 0 else 100.0,
            "mean_solve_time_ms": round(sum(solve_times) / len(solve_times), 2) if solve_times else 0.0,
            "max_solve_time_ms": round(max(solve_times), 2) if solve_times else 0.0,
            "recent_solves": recent_solves,
        }

    def list_audit_logs_filtered(
        self,
        *,
        module: str | None = None,
        status: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if module:
            clauses.append("module = ?")
            params.append(module)
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM audit_logs {where} ORDER BY log_id DESC LIMIT ?",
                params,
            ).fetchall()
            return [{**dict(r), "details": json.loads(r["details_json"])} for r in rows]
