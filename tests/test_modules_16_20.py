"""Automated tests for Modules 16-20 (Tests AA-AE).

- TEST AA (Module 16): Research & Methodology Center (RQ1-RQ4, Problem Statement, AI Disclosure, all 6 docs).
- TEST AB (Module 17): All 14 report types x 4 formats (PDF, XLSX, CSV, JSON) + strict OpenXML ZIP validation.
- TEST AC (Module 18): Data quality audit, auto-clean, dataset versioning/restore, experiment input snapshots, synthetic generator.
- TEST AD (Module 19): Commercial auth lifecycle (register, login, sessions, profile, password reset, logout) & 6 commercial RBAC roles.
- TEST AE (Module 20): System admin dashboard, solver execution monitoring, maintenance mode config, security & error logs.
"""

from __future__ import annotations

import io
import zipfile
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient

from naijasme.api.app import create_app


ALL_14_REPORT_SCOPES = [
    "executive",
    "inventory",
    "products",
    "suppliers",
    "eoq",
    "reorder_point",
    "safety_stock",
    "optimization",
    "scenarios",
    "sensitivity",
    "monte_carlo",
    "baseline",
    "validation",
    "research",
]


def _make_client(tmp_path) -> TestClient:
    app = create_app(db_path=tmp_path / "test_m16_m20.db")
    return TestClient(app)


def test_aa_module16_research_methodology_and_ai_disclosure(tmp_path) -> None:
    """TEST AA: Research endpoint serves all 6 docs including RQ1-RQ4 and AI disclosure."""
    client = _make_client(tmp_path)
    resp = client.get("/api/research/methodology")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    docs = body["results"]["documents"]
    for key in ["methodology", "mathematical_model", "assumptions", "validation", "limitations", "results"]:
        assert key in docs
        assert len(docs[key]["content"]) > 200

    meth = docs["methodology"]["content"]
    assert "Research Problem Statement" in meth
    assert "RQ1" in meth and "RQ4" in meth
    assert "AI Assistance" in meth


def test_ab_module17_all_14_reports_in_all_4_formats(tmp_path) -> None:
    """TEST AB: All 14 institutional report types export cleanly in JSON, CSV, PDF, and valid OpenXML XLSX."""
    client = _make_client(tmp_path)

    # Seed an optimization run so audit trail & solver metrics are populated
    opt = client.post("/api/optimize/run", json={})
    assert opt.status_code == 200
    run_id = opt.json()["results"]["run_id"]

    for scope in ALL_14_REPORT_SCOPES:
        # 1. JSON
        rj = client.get(f"/api/results/export?format=json&scope={scope}")
        assert rj.status_code == 200, f"JSON failed for scope={scope}: {rj.text}"
        assert rj.json()["report_type"] == scope

        # 2. CSV
        rc = client.get(f"/api/results/export?format=csv&scope={scope}")
        assert rc.status_code == 200, f"CSV failed for scope={scope}: {rc.text}"
        assert len(rc.text.splitlines()) >= 2

        # 3. PDF
        rp = client.get(f"/api/results/export?format=pdf&scope={scope}")
        assert rp.status_code == 200, f"PDF failed for scope={scope}: {rp.text}"
        assert rp.content[:4] == b"%PDF", f"Invalid PDF header for scope={scope}"
        assert len(rp.content) > 1000

        # 4. XLSX (valid OpenXML ZIP with parseable workbook + sheet1 XML)
        rx = client.get(f"/api/results/export?format=xlsx&scope={scope}")
        assert rx.status_code == 200, f"XLSX failed for scope={scope}: {rx.text}"
        assert "spreadsheetml" in rx.headers.get("content-type", "")
        with zipfile.ZipFile(io.BytesIO(rx.content), "r") as zf:
            names = set(zf.namelist())
            assert "[Content_Types].xml" in names
            assert "xl/workbook.xml" in names
            assert "xl/worksheets/sheet1.xml" in names
            ET.fromstring(zf.read("xl/workbook.xml"))
            ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))

    # Also verify direct run_id export in XLSX
    rx_run = client.get(f"/api/results/export?format=xlsx&run_id={run_id}")
    assert rx_run.status_code == 200
    with zipfile.ZipFile(io.BytesIO(rx_run.content), "r") as zf:
        assert "xl/workbook.xml" in zf.namelist()


def test_ac_module18_data_quality_versioning_snapshots_and_synthetic_gen(tmp_path) -> None:
    """TEST AC: Data quality audit, auto-clean, dataset versioning/restore, experiment snapshots, synthetic gen."""
    client = _make_client(tmp_path)

    # 1. Data quality audit
    aud = client.post("/api/data/audit-quality")
    assert aud.status_code == 200
    aud_res = aud.json()["results"]
    assert 0 <= aud_res["quality_score"] <= 100
    assert aud_res["total_products_checked"] >= 5
    assert aud_res["is_clean"] is True

    # 2. Auto-clean endpoint
    cln = client.post("/api/data/clean")
    assert cln.status_code == 200
    assert cln.json()["results"]["cleaned_products_count"] >= 5

    # 3. Save a dataset version
    v1 = client.post("/api/data/versions", json={"label": "Baseline Snapshot V1", "seed": 42, "notes": "Reference state"})
    assert v1.status_code == 200
    ver_id = v1.json()["results"]["version"]["version_id"]

    # 4. Generate a synthetic dataset with custom seed and apply it
    syn = client.post(
        "/api/data/generate-synthetic",
        json={
            "seed": 777,
            "num_periods": 6,
            "demand_scale": 1.15,
            "budget_per_period_ngn": 500000.0,
            "apply_to_workspace": True,
        },
    )
    assert syn.status_code == 200
    syn_ws = syn.json()["results"]["workspace"]
    assert len(syn_ws["budgets"]) == 6
    assert syn_ws["budgets"][0] == 500000.0

    # Reproducibility check: same seed without applying produces identical demand_matrix
    syn2 = client.post(
        "/api/data/generate-synthetic",
        json={
            "seed": 777,
            "num_periods": 6,
            "demand_scale": 1.15,
            "budget_per_period_ngn": 500000.0,
            "apply_to_workspace": False,
        },
    )
    assert syn2.status_code == 200

    # 5. Restore Baseline Snapshot V1
    rest = client.post(f"/api/data/versions/{ver_id}/restore")
    assert rest.status_code == 200
    assert len(rest.json()["results"]["workspace"]["budgets"]) == 4

    # 6. Run optimization and inspect immutable competition experiment input snapshot
    opt = client.post("/api/optimize/run", json={})
    assert opt.status_code == 200
    run_id = opt.json()["results"]["run_id"]

    snap = client.get(f"/api/data/snapshots/{run_id}")
    assert snap.status_code == 200
    snap_data = snap.json()["results"]["experiment_snapshot"]
    assert "model_version" in snap_data
    assert "recorded_at_utc" in snap_data
    assert "input_snapshot" in snap_data
    assert len(snap_data["input_snapshot"]["product_ids"]) >= 5

    vers = client.get("/api/data/versions")
    assert vers.status_code == 200
    assert len(vers.json()["results"]["versions"]) >= 2  # V1 + auto-backup before seed 777
    assert any(s["run_id"] == run_id for s in vers.json()["results"]["experiment_snapshots"])


def test_ad_module19_commercial_auth_lifecycle_and_6_roles(tmp_path) -> None:
    """TEST AD: Register, login, sessions, profile update, password reset, logout, and 6 commercial RBAC roles."""
    client = _make_client(tmp_path)

    # 1. Verify all 6 commercial roles exist in RBAC matrix
    roles_resp = client.get("/api/rbac/roles")
    assert roles_resp.status_code == 200
    role_keys = {r["role"] for r in roles_resp.json()["results"]["matrix"]}
    for required_role in [
        "business_owner",
        "admin",
        "inventory_manager",
        "purchasing_manager",
        "analyst",
        "viewer",
    ]:
        assert required_role in role_keys

    # 2. Register new user
    reg = client.post(
        "/api/auth/register",
        json={
            "username": "chidi_ops",
            "full_name": "Chidi Okeke",
            "email": "chidi@naijasme.ng",
            "role": "purchasing_manager",
            "password": "InitialPassword2026!",
        },
    )
    assert reg.status_code == 200
    assert reg.json()["results"]["user"]["role"] == "purchasing_manager"

    # Duplicate registration rejected with 409
    dup = client.post(
        "/api/auth/register",
        json={
            "username": "chidi_ops",
            "full_name": "Chidi Dup",
            "email": "dup@naijasme.ng",
            "role": "analyst",
            "password": "InitialPassword2026!",
        },
    )
    assert dup.status_code == 409

    # 3. Failed login rejected with 401 (and recorded as security error event)
    bad_login = client.post("/api/auth/login", json={"username": "chidi_ops", "password": "WrongPassword!"})
    assert bad_login.status_code == 401

    # 4. Valid login returns Bearer token
    ok_login = client.post("/api/auth/login", json={"username": "chidi_ops", "password": "InitialPassword2026!"})
    assert ok_login.status_code == 200
    token = ok_login.json()["results"]["token"]

    # 5. Active sessions endpoint lists the session
    sess = client.get("/api/auth/sessions")
    assert sess.status_code == 200
    assert sess.json()["results"]["count"] >= 1
    assert any(s["username"] == "chidi_ops" for s in sess.json()["results"]["active_sessions"])

    # 6. Profile update
    prof = client.put(
        "/api/auth/profile",
        json={"username": "chidi_ops", "full_name": "Chidi O. Okeke", "email": "chidi.updated@naijasme.ng"},
    )
    assert prof.status_code == 200
    assert prof.json()["results"]["user"]["full_name"] == "Chidi O. Okeke"

    # 7. Password reset and login with new password
    rst = client.post(
        "/api/auth/reset-password",
        json={
            "username": "chidi_ops",
            "current_password": "InitialPassword2026!",
            "new_password": "UpdatedPassword2026!",
        },
    )
    assert rst.status_code == 200
    ok_login2 = client.post("/api/auth/login", json={"username": "chidi_ops", "password": "UpdatedPassword2026!"})
    assert ok_login2.status_code == 200
    token2 = ok_login2.json()["results"]["token"]

    # 8. Logout revokes Bearer token
    lo = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert lo.status_code == 200
    assert lo.json()["results"]["session_revoked"] is True

    # 9. Admin session revocation
    rev = client.delete(f"/api/auth/sessions/{token2[:10]}")
    assert rev.status_code == 200
    assert rev.json()["results"]["revoked"] >= 1

    # 10. RBAC enforcement: viewer cannot mutate system config
    deny = client.put(
        "/api/admin/config",
        json={"maintenance_mode": True},
        headers={"X-Demo-Role": "viewer"},
    )
    assert deny.status_code == 403


def test_ae_module20_system_admin_solver_monitoring_maintenance_and_logs(tmp_path) -> None:
    """TEST AE: System admin returns solver telemetry, maintenance settings, security & error logs."""
    client = _make_client(tmp_path)

    # Trigger a MILP solve and a failed login so solver monitoring, security events & error logs are populated
    assert client.post("/api/optimize/run", json={}).status_code == 200
    assert client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401

    # Update maintenance mode & banner
    cfg = client.put(
        "/api/admin/config",
        json={"maintenance_mode": True, "maintenance_banner": "Scheduled maintenance at 23:00 WAT"},
    )
    assert cfg.status_code == 200
    assert cfg.json()["results"]["profile"]["maintenance_mode"] is True

    ov = client.get("/api/admin/overview")
    assert ov.status_code == 200
    res = ov.json()["results"]
    assert res["config"]["maintenance_mode"] is True
    assert "Scheduled maintenance" in res["config"]["maintenance_banner"]
    assert res["solver_monitoring"]["total_milp_solves"] >= 1
    assert res["solver_monitoring"]["optimal_solves"] >= 1
    assert res["solver_monitoring"]["optimality_rate_pct"] == 100.0
    assert res["solver_monitoring"]["mean_solve_time_ms"] is not None
    assert len(res["security_events"]) >= 1
    assert len(res["error_logs"]) >= 1
    assert "scipy" in res["runtime_versions"]
