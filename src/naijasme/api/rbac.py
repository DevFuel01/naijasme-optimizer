"""Module 19: Role-Based Access Control (RBAC) & Competition Demo Mode Guard.

Preserves zero-friction competition demonstration when `demo_mode_rbac` is enabled:
- Judges never face a login wall and can switch roles live via the UI Role Switcher (`X-Demo-Role`).
- Role permissions are genuinely enforced on backend routes (e.g., switching to `viewer` blocks mutations with HTTP 403).
- When Demo Mode is disabled in System Administration, standard PBKDF2-SHA256 authenticated sessions apply.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

from fastapi import HTTPException, Request

ROLE_DEFINITIONS: dict[str, dict[str, Any]] = {
    "business_owner": {
        "label": "Business Owner",
        "description": "Executive owner with complete oversight of capital, business settings, exports, optimization, and user access.",
        "permissions": {
            "read",
            "view_products",
            "write_products",
            "stock_operations",
            "write_suppliers",
            "write_forecast",
            "run_optimization",
            "run_simulations",
            "export_reports",
            "manage_settings",
            "manage_data",
            "manage_users",
            "manage_system",
        },
    },
    "admin": {
        "label": "Administrator",
        "description": "Full platform control across optimization, data, users, security events, and system settings.",
        "permissions": {
            "read",
            "view_products",
            "write_products",
            "stock_operations",
            "write_suppliers",
            "write_forecast",
            "run_optimization",
            "run_simulations",
            "export_reports",
            "manage_settings",
            "manage_data",
            "manage_users",
            "manage_system",
        },
    },
    "inventory_manager": {
        "label": "Inventory Manager",
        "description": "Manages product catalog, stock movements, batches, reconciliation, transfers, monitoring, and replenishment.",
        "permissions": {
            "read",
            "view_products",
            "write_products",
            "stock_operations",
            "write_forecast",
            "run_optimization",
            "run_simulations",
            "export_reports",
            "manage_data",
        },
    },
    "purchasing_manager": {
        "label": "Purchasing Manager",
        "description": "Manages suppliers, quotes, purchase receipts, working-capital budgets, and optimization runs.",
        "permissions": {
            "read",
            "view_products",
            "write_suppliers",
            "stock_operations",
            "run_optimization",
            "run_simulations",
            "export_reports",
            "manage_settings",
        },
    },
    "store_manager": {
        "label": "Store Manager (Legacy Alias)",
        "description": "Manages business settings, catalog, stock movements, suppliers, budgets, and optimization.",
        "permissions": {
            "read",
            "view_products",
            "write_products",
            "stock_operations",
            "write_suppliers",
            "write_forecast",
            "run_optimization",
            "run_simulations",
            "export_reports",
            "manage_settings",
            "manage_data",
        },
    },
    "analyst": {
        "label": "Operations Research Analyst",
        "description": "Runs MILP, multi-supplier models, scenarios, sensitivity, Monte Carlo, forecasting, validation, and reports.",
        "permissions": {
            "read",
            "view_products",
            "write_forecast",
            "run_optimization",
            "run_simulations",
            "export_reports",
            "manage_data",
        },
    },
    "clerk": {
        "label": "Inventory Clerk",
        "description": "Records daily stock movements, purchase receipts, deliveries, and historical sales entries.",
        "permissions": {
            "read",
            "view_products",
            "stock_operations",
            "write_forecast",
        },
    },
    "viewer": {
        "label": "Read-Only Viewer (Competition Guest)",
        "description": "Guest/judge read-only inspection of dashboards, models, interactive simulations, research docs, and exports without registration.",
        "permissions": {
            "read",
            "view_products",
            "run_optimization",
            "run_simulations",
            "export_reports",
        },
    },
}

ALL_PERMISSIONS = sorted({p for meta in ROLE_DEFINITIONS.values() for p in meta["permissions"]})


def hash_password(password: str, salt: str | None = None) -> str:
    use_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), use_salt.encode("utf-8"), 120_000).hex()
    return f"pbkdf2_sha256${use_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, expected = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        candidate = hash_password(password, salt=salt).split("$", 2)[2]
        return hmac.compare_digest(candidate, expected)
    except ValueError:
        return False


def get_permission_matrix() -> list[dict[str, Any]]:
    rows = []
    for role_key, meta in ROLE_DEFINITIONS.items():
        rows.append(
            {
                "role": role_key,
                "label": meta["label"],
                "description": meta["description"],
                "permissions": {perm: (perm in meta["permissions"]) for perm in ALL_PERMISSIONS},
            }
        )
    return rows


def resolve_actor(request: Request) -> dict[str, str]:
    """Identify the active user & role from Competition Demo Mode header or session token."""
    store = request.app.state.store
    profile = store.get_business_profile()
    demo_mode = bool(profile.get("demo_mode_rbac", True))

    # Check explicit session token first if supplied
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        session = getattr(request.app.state, "sessions", {}).get(token)
        if session:
            return {"actor": session["username"], "role": session["role"], "mode": "authenticated"}

    if demo_mode:
        requested_role = request.headers.get("X-Demo-Role", "admin").strip().lower()
        role = requested_role if requested_role in ROLE_DEFINITIONS else "admin"
        actor = request.headers.get("X-Demo-Actor", f"demo_{role}").strip() or f"demo_{role}"
        return {"actor": actor, "role": role, "mode": "demo"}

    raise HTTPException(
        status_code=401,
        detail="Authentication required because Competition Demo Mode is disabled in System Administration.",
    )


def require_permission(request: Request, permission: str) -> dict[str, str]:
    """Enforce RBAC permission on mutating or administrative endpoints."""
    ctx = resolve_actor(request)
    role = ctx["role"]
    allowed = ROLE_DEFINITIONS.get(role, {}).get("permissions", set())
    if permission not in allowed:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Access denied for role '{role}' ({ROLE_DEFINITIONS.get(role, {}).get('label', role)}): "
                f"missing required permission '{permission}'."
            ),
        )
    return ctx
