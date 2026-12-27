# Model Validation Protocol & Analytical Reference Test Cases — NaijaSME Optimizer

Mathematical credibility requires that every analytical formula and optimization output be independently verifiable without trusting the solver blindly. This document specifies the analytical reference test cases, the 8-point independent solution verifier, and automated Tests A–M.

---

## 1. Analytical Reference Test Cases (Hand-Derived)

### 1.1 Analytical EOQ Test Case (Reference Case 1 — Exact & Fractional)

**Case 1A (Exact Integer Optimum):**
- Inputs: $D = 2{,}000$ units/year, $S = 4{,}000$ NGN/order, $H = 400$ NGN/unit/year.
- Exact analytical derivation:
  $$\text{EOQ} = \sqrt{\frac{2 \times 2{,}000 \times 4{,}000}{400}} = \sqrt{40{,}000} = 200.000000\text{ units}$$
  - $Q^*_{\text{int}} = 200$ units.
  - Annual ordering cost: $C_{\text{order}} = \frac{2{,}000}{200} \times 4{,}000 = 40{,}000.00$ NGN.
  - Annual holding cost: $C_{\text{hold}} = \frac{200}{2} \times 400 = 40{,}000.00$ NGN.
  - Total relevant annual cost: $\text{TRC} = 80{,}000.00$ NGN.
  - Analytical check: $C_{\text{order}} = C_{\text{hold}}$ holds to machine precision.

**Case 1B (Non-Integer Continuous EOQ — Convex Integer Rounding Check):**
- Inputs: $D = 10{,}000$ units/year, $S = 5{,}000$ NGN/order, $H = 250$ NGN/unit/year.
- Exact continuous EOQ:
  $$\text{EOQ} = \sqrt{\frac{2 \times 10{,}000 \times 5{,}000}{250}} = \sqrt{400{,}000} \approx 632.4555320337\text{ units}$$
- Exact continuous costs: $C_{\text{order}} = C_{\text{hold}} \approx 79{,}056.94150421$ NGN; $\text{TRC}(\text{EOQ}) \approx 158{,}113.88300842$ NGN.
- Candidate integer evaluation:
  - $\text{TRC}(632) = 79{,}113.924051 + 79{,}000.000000 = 158{,}113.924051$ NGN.
  - $\text{TRC}(633) = 78{,}988.941548 + 79{,}125.000000 = 158{,}113.941548$ NGN.
  - Since $632 \times 633 = 400{,}056 > 400{,}000$, $Q^*_{\text{int}} = 632$ strictly minimizes integer relevant cost.

### 1.2 Inventory Conservation Test Case (Reference Case 2)

- Setup: $N = 1$ product, $T = 3$ periods, $I_{1,0} = 20$ units, $d_1 = [30, 40, 25]$, $c_1 = 100$, $K_1 = 0$, $h_1 = 5$, $p_1 = 500$, $v_1 = 1.0$, $W = [100, 100, 100]$, $\text{MOQ}_1 = 0$, $M_1 = 50$, budgets $B = [5{,}000, 0, 1{,}000]$ (forces $q_{1,1} \le 50$, $q_{1,2} = 0$, $q_{1,3} \le 10$).
- Analytical optimal trajectory:
  - Period 1: Buy maximum $q_{1,1} = 50$ (cost $5{,}000$ NGN; carry surplus to cover Period 2 where $B_2 = 0$, since $h_1 = 5 \ll p_1 - c_1 = 400$). Ending stock $I_{1,1} = 20 + 50 - 30 = 40$, $u_{1,1} = 0$.
  - Period 2: Budget $B_2 = 0 \implies q_{1,2} = 0$. Available stock $40$ exactly satisfies $d_{1,2} = 40 \implies I_{1,2} = 0$, $u_{1,2} = 0$.
  - Period 3: Budget $B_3 = 1{,}000 \implies q_{1,3} = 10$. Available stock $10 < d_{1,3} = 25 \implies I_{1,3} = 0$, $u_{1,3} = 15$.
- Period-by-period balance verification:
  - $t=1$: $40 = 20 + 50 - 30 + 0$ ✓
  - $t=2$: $0 = 40 + 0 - 40 + 0$ ✓
  - $t=3$: $0 = 0 + 10 - 25 + 15$ ✓
- Global horizon conservation identity:
  $$I_{1,0} + \sum_{t=1}^{3} q_{1,t} + \sum_{t=1}^{3} u_{1,t} = 20 + 60 + 15 = 95 = 0 + 95 = I_{1,3} + \sum_{t=1}^{3} d_{1,t}$$
- Exact optimal objective:
  $$Z^* = 100(50 + 0 + 10) + 5(40 + 0 + 0) + 500(0 + 0 + 15) = 6{,}000 + 200 + 7{,}500 = 13{,}700\text{ NGN.}$$

### 1.3 Budget-Constrained Multi-Product Optimization Test Case (Reference Case 3)

- Setup: $N = 2$ products, $T = 1$ period, $I_{1,0} = I_{2,0} = 0$, $W_1 = 1{,}000$, $v_1 = v_2 = 1.0$, $\text{MOQ}_1 = \text{MOQ}_2 = 0$, $M_1 = M_2 = 100$, $K_1 = K_2 = 0$, $h_1 = h_2 = 10$, budget $B_1 = 16{,}000$ NGN.
  - Product 1: $c_1 = 1{,}000$, $p_1 = 2{,}500$, $d_{1,1} = 10$. Net savings per NGN: $(2500 - 1000)/1000 = 1.50$.
  - Product 2: $c_2 = 2{,}000$, $p_2 = 3{,}000$, $d_{2,1} = 10$. Net savings per NGN: $(3000 - 2000)/2000 = 0.50$.
- Analytical optimum:
  - Fully satisfy Product 1 first: $q_{1,1}^* = 10$ (spend $10{,}000$ NGN), remaining budget $6{,}000$ NGN.
  - Allocate remaining $6{,}000$ NGN to Product 2: $q_{2,1}^* = \lfloor 6{,}000 / 2{,}000 \rfloor = 3$ (spend $6{,}000$ NGN).
  - $I^* = [0, 0]$, $u^* = [0, 7]$.
  - Exact optimal objective: $Z^* = 10(1{,}000) + 3(2{,}000) + 7(3{,}000) = 37{,}000$ NGN.
  - Budget utilization: $100.0\%$; Fill rate: $13 / 20 = 65.0\%$.

---

## 2. Independent 8-Point Post-Solve Verification Routine

Every solution returned by the MILP optimizer (and the baseline simulator) is passed through `naijasme.engine.verifier.verify_solution()` using pure NumPy arithmetic independent of the SciPy solver matrix:

1. **Solver Status Audit:** Confirms whether the solver established optimality (`optimal`) vs. `feasible_suboptimal`, `infeasible`, or `solver_error`.
2. **Independent Objective Recomputation:** Recomputes $Z_{\text{indep}} = \sum_{i,t}(c_i q_{i,t} + K_i y_{i,t} + h_i I_{i,t} + p_i u_{i,t})$ directly from decision arrays and verifies $|Z_{\text{indep}} - Z_{\text{solver}}| \le \epsilon_{\text{obj}}$ ($\max(10^{-4}, 10^{-6}|Z|)$).
3. **Inventory Conservation Verification:** Checks $|I_{i,t} - (I_{i,t-1} + q_{i,t} - d_{i,t} + u_{i,t})| \le 10^{-6}$ for every $(i, t)$ plus global flow balance.
4. **Purchasing Budget Verification:** Checks $\sum_i c_i q_{i,t} \le B_t + 10^{-6}$ for every $t$.
5. **Storage Capacity Verification:** Checks $\sum_i v_i I_{i,t} \le W_t + 10^{-6}$ for every $t$.
6. **Supplier Max & MOQ Restriction Verification:** Checks $q_{i,t} \le M_i y_{i,t} + 10^{-6}$ and $q_{i,t} \ge \text{MOQ}_i y_{i,t} - 10^{-6}$ for every $(i, t)$.
7. **Integrality Verification:** Checks $|q_{i,t} - \text{round}(q_{i,t})| \le 10^{-6}$, $|I_{i,t} - \text{round}(I_{i,t})| \le 10^{-6}$, and $y_{i,t} \in \{0, 1\}$ within $10^{-6}$.
8. **Variable Domain & Bounds Verification:** Checks $q_{i,t} \ge -10^{-6}$, $I_{i,t} \ge -10^{-6}$, and $-10^{-6} \le u_{i,t} \le d_{i,t} + 10^{-6}$.

A validation badge in the web UI or API is **strictly gated** on all 8 checks evaluating to `True`.

---

## 3. Automated Validation Test Matrix (Tests A–M)

| Test ID | Test Module | Verified Mathematical Invariant |
|---|---|---|
| **TEST A** | `tests/test_eoq.py` | Analytical EOQ accuracy, $C_{\text{order}} = C_{\text{hold}}$, convex integer optimum, zero-demand & negative-input rejection |
| **TEST B** | `tests/test_safety_stock_rop.py` | Fixed-LT vs. Variable-LT safety stock formulas, strict gating of Formula 2, $z$-score precision |
| **TEST C** | `tests/test_safety_stock_rop.py` | Reorder Point identity $\text{ROP} = \bar{d}L + \text{SS}$ under both fixed and variable LT |
| **TEST D** | `tests/test_milp_invariants.py` | Period-by-period and horizon inventory conservation (including Reference Case 2) |
| **TEST E** | `tests/test_milp_invariants.py` | Per-period budget enforcement (including Reference Case 3 exact analytical optimum) |
| **TEST F** | `tests/test_milp_invariants.py` | Per-period shared storage volume enforcement $\sum_i v_i I_{i,t} \le W_t$ |
| **TEST G** | `tests/test_milp_invariants.py` | Supplier maximum order quantity $q_{i,t} \le M_i y_{i,t}$ and binary linking |
| **TEST H** | `tests/test_milp_invariants.py` | Supplier minimum order quantity $q_{i,t} \ge \text{MOQ}_i y_{i,t}$ (strict jump from $0$ to $\ge \text{MOQ}_i$) |
| **TEST I** | `tests/test_milp_invariants.py` | Exact integrality of $q_{i,t}, I_{i,t}$ and binarity of $y_{i,t}$ |
| **TEST J** | `tests/test_milp_invariants.py` | Honest infeasible model detection (initial inventory storage overflow) without fake optimal reporting |
| **TEST K** | `tests/test_baseline.py` | Bit-exact baseline reproducibility, constraint feasibility via 8-point verifier, safe comparison metrics |
| **TEST L** | `tests/test_monte_carlo.py` | Bit-exact Monte Carlo reproducibility (`seed=42`), CRN pairing, distribution non-negativity, percentile ordering ($P_5 \le \text{Median} \le P_{95}$) |
| **TEST M** | `tests/test_sensitivity.py` | Monotonicity of optimal cost under budget tightening across all 11 parameters, verified decision-change threshold detection |
| **TEST N** | `tests/test_extended_modules.py` | Causal walk-forward demand forecasting (MAE/MSE/RMSE/zero-safe MAPE) vs Naive Baseline honesty |
| **TEST O** | `tests/test_extended_modules.py` | Rule-based stock classification boundaries (Out of Stock, Critical, Low, Healthy, Overstocked, Excess) |
| **TEST P** | `tests/test_extended_modules.py` | Empirical supplier reliability score, on-time delivery rate, price CV, and capital/financial bridges |
| **TEST Q** | `tests/test_extended_modules.py` | RBAC permission matrix enforcement (`viewer` 403 rejection vs `admin`), audit logs, and backup/restore |
| **TEST R** | `tests/test_modules_06_10.py` | Complete 13-calculator suite analytical correctness and explicit zero-denominator guards |
| **TEST S** | `tests/test_modules_06_10.py` | Multi-Supplier Selection MILP optimality, vendor switching savings, aggregate capacity cap, 8-point verifier, binding constraints, and run comparison |
| **TEST T** | `tests/test_modules_06_10.py` | MILP-driven Capital Allocation (−30% to +30% simulator), all 12 predefined scenarios (14 verified runs), and persistent custom scenario CRUD/comparison |
| **TEST U** | `tests/test_modules_06_10.py` | All 11 sensitivity parameters (`storage_capacity`, `supplier_capacity`), Tornado impact ranking, and 2-variable interaction grid |
| **TEST V** | `tests/test_modules_11_15.py` | Monte Carlo lead-time & scenario regime uncertainty, ECDF monotonicity, box-plot quantile ordering, CVaR 95%, and simulation-vs-model uncertainty split |
| **TEST W** | `tests/test_modules_11_15.py` | 3-way Baseline Comparison (`(s, Q)` + `(s, S)` + MILP), 8-point verification of `(s, S)`, inventory trajectories, and honest baseline-win disclosure |
| **TEST X** | `tests/test_modules_11_15.py` | Inventory Monitoring purchase receipts, FEFO batch/expiry tracking, physical stock reconciliation variance math, multi-location transfer, and barcode/QR lookup |
| **TEST Y** | `tests/test_modules_11_15.py` | Financial Objective-vs-Accounting-vs-Cash separation, category/supplier cost conservation (`sum == Z*`), carrying rates, and empirical price variation |
| **TEST Z** | `tests/test_modules_11_15.py` | Validation Center 8-field competition audit records (Expected, Actual, Tolerance, Status, Explanation, Timestamp, Model Version) & Golden Regression check |
| **TEST AA** | `tests/test_modules_16_20.py` | Research & Methodology Center completeness: Problem Statement, RQ1–RQ4, Equations, Assumptions, Limitations, and AI Assistance Disclosure |
| **TEST AB** | `tests/test_modules_16_20.py` | All 14 institutional report types verified across all 4 formats (`PDF`, `XLSX`, `CSV`, `JSON`) including strict OpenXML ZIP/XML validation |
| **TEST AC** | `tests/test_modules_16_20.py` | Data Quality Audit, Auto-Cleaning, Dataset Versioning & Restore, Immutable Experiment Input Snapshots (`model_version` + inputs), and PCG64 Synthetic Generator |
| **TEST AD** | `tests/test_modules_16_20.py` | Commercial Auth Lifecycle (Register, PBKDF2 Login, Active Sessions, Profile Update, Password Reset, Logout) and 6-Role Commercial RBAC Matrix (`403` enforcement) |
| **TEST AE** | `tests/test_modules_16_20.py` | System Administration Dashboard, HiGHS Solver Execution Telemetry, Maintenance Mode Settings, Security Event Records, and Error Logs |
