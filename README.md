# NaijaSME Optimizer

**Full Title:** NaijaSME Optimizer: Mathematical Decision Intelligence for Small Business Inventory Optimization  
**Tagline:** *Make Every Naira Count. Optimize Every Decision.*  
**Competition:** Global Mathematical Modeling & Innovation Challenge  
**Track:** Optimization & Decision Science

---

## Overview

NaijaSME Optimizer is a mathematically rigorous, computationally reproducible inventory optimization and decision-intelligence platform engineered for capital- and storage-constrained Nigerian small and medium retail enterprises (SMEs).

The mathematical model is the central product; the web application provides an institutional interface for exploring analytical benchmarks, solving exact Mixed-Integer Linear Programs (MILP), running stress-test scenarios, conducting sensitivity sweeps, performing Common-Random-Numbers Monte Carlo evaluations, and auditing every solution through an independent 8-point mathematical verifier.

> **Transparency Notice:** The default dataset in `data/` (`products.csv`, `suppliers.csv`, `demand.csv`, `sample_input.json`) is a **clearly labeled synthetic illustrative Nigerian retail SME dataset** generated reproducibly with `seed = 42`. It is not presented as empirical business survey data.

---

## Core Mathematical Engine (Framework-Independent Python)

All mathematical modules reside in `src/naijasme/engine/` with zero web-framework or UI coupling:

| Module | File | Mathematical Capability |
|---|---|---|
| **Module A** | `src/naijasme/engine/eoq.py` | Classical EOQ $\sqrt{2DS/H}$, convex-optimal integer lot selection, zero-demand/negative-input guards, cost breakdown |
| **Module B** | `src/naijasme/engine/reorder_point.py` | Reorder Point $\text{ROP} = \bar{d}L + \text{SS}$ with configurable Cycle Service Level $\alpha$ |
| **Module C** | `src/naijasme/engine/safety_stock.py` | Fixed-LT ($z\sigma_d\sqrt{L}$) and Variable-LT ($z\sqrt{L\sigma_d^2 + \bar{d}^2\sigma_L^2}$, gated strictly on available $\sigma_L$) |
| **Module D** | `src/naijasme/engine/milp_optimizer.py` | Multi-product multi-period MILP via `scipy.optimize.milp` (HiGHS), tight physical bounds, strict optimality/infeasibility classification, future `ArrivalTimingConfig` hook |
| **Verifier** | `src/naijasme/engine/verifier.py` | Decoupled pure-NumPy 8-point post-solve audit (solver status, objective recomputation, balance, budget, storage, MOQ/max, integrality, bounds) |
| **Baseline** | `src/naijasme/engine/baseline.py` | Textbook single-SKU $(s, Q)$ fixed-quantity policy evaluated under identical constraints and zero-safe comparison metrics |
| **Scenarios** | `src/naijasme/engine/scenarios.py` | All 12 predefined operational & macroeconomic scenarios (14 verified runs including -10/-20/-30% budget tiers) + persistent SQLite Custom Scenarios with Save/Duplicate/Compare |
| **Sensitivity** | `src/naijasme/engine/sensitivity.py` | OAT & multi-parameter sweeps across all 11 parameters (+ storage & supplier capacity), Tornado impact ranking, 2-variable interaction grid, and binding-constraint transitions |
| **Multi-Supplier** | `src/naijasme/engine/multi_supplier_milp.py` | Multi-supplier selection MILP ($q_{i,s,t}, y_{i,s,t}$) with supplier-specific prices, MOQs, capacities, aggregate caps, and independent 8-point verifier |
| **Calculators** | `src/naijasme/engine/calculators.py` | Complete 13-calculator mathematical suite (EOQ, ROP, SS, Total/Holding/Ordering/Stockout Costs, Turnover, Fill Rate, Budget Util, Avg Inventory, ABC Pareto, Reorder Frequency) |
| **Monte Carlo** | `src/naijasme/engine/monte_carlo.py` | Reproducible 1,000-run (`seed = 42`) Common Random Numbers evaluation across Clipped Normal, Poisson, and Negative Binomial demand |

---

## Quick Start & Setup

### Prerequisites
- Python **3.11+** (tested on Python 3.14.0 with NumPy 2.4.2, SciPy 1.17.0, Pandas 3.1.1, FastAPI 0.168.5, Pydantic 2.14.4, Pytest 9.2.0)

### 1. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 2. Run the Web Application & REST API

```powershell
python run_server.py
```

Open in your browser:
- **Web Application (All 20 Institutional Modules + Platform Overview):** `http://127.0.0.1:8000`
- **Interactive OpenAPI / Swagger Docs:** `http://127.0.0.1:8000/docs`
- **ReDoc Reference:** `http://127.0.0.1:8000/redoc`

---

## Reproducibility Commands (For Judges & Reviewers)

All reported findings in `research/results.md` and `outputs/*.json` can be reproduced from scratch with zero paid software:

| Experiment / Audit | Command | Generated Artifact |
|---|---|---|
| **One-Command Core Validation Suite** (Tests A–AE + 8-Point Audit) | `python scripts/run_validation.py` | `outputs/validation_report.json` |
| **Run All Automated Pytest Tests** | `python -m pytest -v` | Console report (76 tests: Tests A–AE covering all 20 modules, 8-point verifier, regression, 14×4 PDF/XLSX/CSV/JSON reports, snapshots & RBAC) |
| **Regenerate Synthetic Dataset (Seed = 42)** | `python data/generate_dataset.py` | `data/products.csv`, `suppliers.csv`, `demand.csv`, `sample_input.json` |
| **Reproduce Baseline Experiment** | `python scripts/run_baseline.py` | `outputs/baseline_expected.json` |
| **Reproduce MILP Optimization Experiment** | `python scripts/run_optimization.py` | `outputs/optimization_expected.json` |
| **Reproduce All Default Stress Scenarios** | `python scripts/run_scenarios.py` | `outputs/scenarios_expected.json` |
| **Reproduce Sensitivity Sweeps** | `python scripts/run_sensitivity.py` | `outputs/sensitivity_expected.json` |
| **Reproduce 1,000-Run Monte Carlo (Seed = 42)** | `python scripts/run_monte_carlo.py` | `outputs/monte_carlo_expected.json` |
| **Reproduce Complete Suite End-to-End** | `python scripts/run_all_experiments.py` | All `outputs/*.json` files |

---

## REST API Endpoints

- `GET /api/health` — System health and exact scientific library versions
- `GET /api/sample-data` — Synthetic Nigerian retail SME dataset (seed = 42)
- `GET /api/workspace` & `/api/workspace/products*`, `/api/workspace/budget`, `/api/workspace/reset` — SQLite workspace CRUD & validated CSV import/export
- `POST /api/eoq/calculate` — Module A (EOQ)
- `POST /api/safety-stock/calculate` — Module C (Safety Stock: Fixed & Variable LT)
- `POST /api/reorder-point/calculate` — Module B (Reorder Point)
- `POST /api/optimize/run` — Module D (MILP + 8-point verifier + baseline comparison)
- `POST /api/baseline/run` — Conventional $(s, Q)$ baseline policy
- `POST /api/scenarios/run` — Default Scenarios 1–5 and Custom Scenario 6
- `POST /api/sensitivity/run` — OAT and multi-parameter sensitivity sweeps
- `POST /api/monte-carlo/run` — Reproducible CRN Monte Carlo evaluation
- `POST /api/validation/run` — Live analytical, invariant, and reproducibility validation suite
- `GET /api/research/methodology` — Repository research documentation
- `GET /api/results/export?format=pdf|xlsx|csv|json&scope=executive|inventory|products|suppliers|eoq|reorder_point|safety_stock|optimization|scenarios|sensitivity|monte_carlo|baseline|validation|research` — All 14 institutional report types in 4 formats (PDF, Excel XLSX, CSV, JSON)
- `POST /api/data/audit-quality`, `POST /api/data/clean`, `/api/data/versions*`, `GET /api/data/snapshots/{run_id}`, `POST /api/data/generate-synthetic` — Module 18 Data Quality, Versioning, Competition Experiment Input Snapshots & Synthetic Generator
- `POST /api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/reset-password`, `PUT /api/auth/profile`, `/api/auth/sessions*`, `GET /api/rbac/roles` — Module 19 Commercial Auth & 6-Role RBAC (Guest demo mode enabled by default)
- `GET /api/admin/overview`, `PUT /api/admin/config`, `GET /api/admin/logs` — Module 20 System Administration, Solver Telemetry, Maintenance Mode, Security & Error Logs

---

## Research Documentation

- [Mathematical Model & Variable Dictionary](research/mathematical_model.md)
- [Research Methodology & Experimental Specs](research/methodology.md)
- [Mathematical & Operational Assumptions](research/assumptions.md)
- [Validation Protocol & Analytical Reference Cases](research/validation.md)
- [Methodological Limitations](research/limitations.md)
- [Experimental Results (Model-Generated)](research/results.md)
- [Competition Submission Summary](SUBMISSION.md) & [Submission Report PDF](SUBMISSION.pdf)
- [Application Screenshots Index](screenshots/README.md)

---

## Credits & Acknowledgments

- **Author:** Solo entrant (Global Mathematical Modeling & Innovation Challenge — Optimization & Decision Science Track).
- **Dataset:** Fully synthetic illustrative Nigerian retail SME dataset generated reproducibly with NumPy PCG64 `seed = 42` (`data/generate_dataset.py`). No real or private business data is included.
- **Mathematical Literature:** Classical EOQ (Harris, 1913); Reorder-Point & Safety-Stock theory (Silver, Pyke & Thomas, 2016); Mixed-Integer Lot Sizing (Pochet & Wolsey, 2006); Monte Carlo & Common Random Numbers (Law, 2015). Full citations in [research/methodology.md](research/methodology.md).
- **Open-Source Software:** Python, SciPy / HiGHS (`scipy.optimize.milp`), NumPy, Pandas, FastAPI, Pydantic, Uvicorn, Pytest, fpdf2, Chart.js, and KaTeX.

---

## AI Assistance Disclosure

This project was developed by a **solo entrant** with substantive AI engineering assistance:

- **AI Tool & Models:** **Google Antigravity** (agentic AI coding assistant) running **Google Gemini** and **Anthropic Claude** models.
- **What AI Helped Produce:** Most of the Python source code (`src/naijasme/engine/` mathematical modules, FastAPI API layer, and independent 8-point verifier), the vanilla-JavaScript web UI, the 76 automated pytest tests, the synthetic dataset generator, and initial drafts of `research/*.md`, `README.md`, and `SUBMISSION.md`.
- **Author's Role:** Selected the track, problem domain, and decision question; authored the mathematical and validation specifications (variables, objective, constraints, Tests A–M, baseline comparability, honesty constraints); directed each engineering phase; executed tests and verified outputs.
- **Verification & Audit Process:** Verified against hand-derived analytical test cases (EOQ = 200; Reference Case 2 $Z^* = \text{NGN } 13{,}700$; Reference Case 3 $q^* = [10, 3], Z^* = \text{NGN } 37{,}000$), an independent pure-NumPy 8-point verifier checking every solve, the feasibility dominance bound $Z^*_{\text{MILP}} \le Z_{\text{baseline}}$, hand-derived $p_i = c_i$ economic shutdown thresholds, 76 automated pytest checks (`python scripts/run_validation.py`), and direct extraction of all reported metrics from `outputs/*_expected.json`.

Full disclosure: [`research/methodology.md` (Section 10)](research/methodology.md).

---

## Containerized Deployment

```powershell
docker build -t naijasme-optimizer .
docker run -p 8000:8000 naijasme-optimizer
```
