# Experimental Results — NaijaSME Optimizer

> **Reproducibility & Honesty Notice:** Every numerical result in this document was generated directly by running `python scripts/run_all_experiments.py` against the synthetic Nigerian retail SME dataset (`data/products.csv`, `data/suppliers.csv`, `data/demand.csv`; NumPy PCG64 `seed = 42`). All figures are verifiable against `outputs/*_expected.json`. Synthetic dataset values are illustrative NGN parameters, not empirical business survey records.

---

## 1. Distinction Between Theoretical and Experimental Results

- **Theoretical Results (Proven Mathematically / Verified Analytically):**
  - Classical EOQ optimality identity $C_{\text{order}}(\text{EOQ}) = C_{\text{hold}}(\text{EOQ}) = \frac{1}{2}\sqrt{2DSH}$ and convex integer selection verified to machine precision on Reference Cases 1A and 1B (Test A).
  - Exact MILP global optimality on hand-derived analytical Reference Case 2 (Inventory Conservation, $Z^* = 13{,}700.00$) and Reference Case 3 (Budget-Constrained Allocation, $q^* = [10, 3]$, $Z^* = 37{,}000.00$) (Tests D & E).
  - Dominance bound: Because the conventional $(s, Q)$ baseline satisfies all MILP constraints on deterministic inputs, a proven global optimal MILP solution satisfies $Z^*_{\text{MILP}} \le Z_{\text{baseline}}$ by mathematical necessity (Test K).
- **Experimental Findings (Computational Results on Synthetic Nigerian SME Dataset):**
  - All quantitative cost savings, fill-rate gains, priority rankings, sensitivity spans, and Monte Carlo distributions below are empirical outputs of our computational model on the 5-SKU, 4-week synthetic Nigerian retail dataset ($B_t = \text{NGN } 800{,}000/\text{week}$, $W_t = 1.20\text{ m}^3$).

---

## 2. Primary Optimization vs. Conventional Baseline (Hypothesis H1)

**Solver Certification:** `scipy.optimize.milp` (HiGHS) proved **global optimality** (`status = optimal`, achieved MIP gap $= 1.90 \times 10^{-7}$, solve time $= 652.8\text{ ms}$). Independent 8-point pure-NumPy verification **PASSED (8/8 checks)** for both MILP and Baseline solutions.

| Metric | Optimized (MILP) | Conventional Baseline $(s, Q)$ | Absolute Diff (Opt − Base) | % Difference |
|---|---:|---:|---:|---:|
| **Total Inventory Cost ($Z$)** | **₦3,180,827.15** | ₦3,925,511.39 | **−₦744,684.24** | **−18.97%** |
| **Inventory Operating Cost** *(excl. purchase)* | **₦78,827.15** | ₦727,911.39 | **−₦649,084.24** | **−89.17%** |
| Purchase Expenditure | ₦3,102,000.00 | ₦3,197,600.00 | −₦95,600.00 | −2.99% |
| Fixed Ordering Cost | ₦75,500.00 | ₦44,000.00 | +₦31,500.00 | +71.59% |
| Holding Cost | ₦3,327.15 | ₦10,161.39 | −₦6,834.24 | −67.26% |
| Unmet-Demand Penalty Cost | **₦0.00** | ₦673,750.00 | **−₦673,750.00** | **−100.00%** |
| **Fill Rate (Type-2 Demand Fulfillment)** | **100.00%** | 81.18% | **+18.82 pp** | +23.18% |
| Stockout Units | **0 units** | 395 units | −395 units | −100.00% |
| Horizon Inventory Turnover | **14.81x** | 5.33x | +9.48x | +177.81% |
| Budget Utilization | 96.94% | 99.93% | −2.99 pp | −2.99% |

### Optimal Weekly Purchasing Schedule $q^*_{i,t}$ (Units)

| SKU | Product | Week 1 | Week 2 | Week 3 | Week 4 | Orders Placed | Fill Rate |
|---|---|---:|---:|---:|---:|---:|---:|
| `SKU-001` | Rice (1kg) | 198 | 0 | 134 | 146 | 3 | 100.0% |
| `SKU-002` | Vegetable Oil (1L) | 42 | 152 | 0 | 85 | 3 | 100.0% |
| `SKU-003` | Sugar (1kg) | 153 | 0 | 105 | 113 | 3 | 100.0% |
| `SKU-004` | Milk (400g) | 36 | 59 | 119 | 0 | 3 | 100.0% |
| `SKU-005` | Spaghetti | 95 | 230 | 82 | 172 | 4 | 100.0% |
| **Weekly Spend** | **Budget = ₦800,000/wk** | **₦790,700 (98.8%)** | **₦791,300 (98.9%)** | **₦799,850 (100.0%)** | **₦720,150 (90.0%)** | **16 orders** | **100.0%** |
| **Ending Storage** | **Capacity = 1.20 $\text{m}^3$** | **0.348 $\text{m}^3$ (29.0%)** | **0.325 $\text{m}^3$ (27.1%)** | **0.132 $\text{m}^3$ (11.0%)** | **0.000 $\text{m}^3$ (0.0%)** | — | — |

**Economic Interpretation (H1 Supported):** Conventional item-by-item EOQ+ROP orders large independent batches whenever individual SKUs hit their trigger, consuming 99.93% of weekly cash while starving co-stocked items (causing 395 stockout units and ₦673,750 in shortage penalties). In contrast, the MILP staggers multi-week lots (e.g., pre-buying Rice and Sugar in Week 1, Oil and Spaghetti in Week 2, Milk in Week 3) to spend *less* cash (96.94% utilization), accept ₦31,500 higher ordering cost, cut holding cost by 67.3%, and eliminate stockouts completely.

---

## 3. Scenario Stress-Test Results (Hypotheses H2 & H3)

Every default scenario proved **global optimality** (`is_optimal = True`) and passed all 8 independent verification checks:

| Scenario | MILP Cost (NGN) | Baseline Cost (NGN) | MILP Savings (NGN) | MILP Fill Rate | Baseline Fill Rate | MILP Unmet Units | MILP Budget Util |
|---|---:|---:|---:|---:|---:|---:|---:|
| **1. Normal Operations** | ₦3,180,827.15 | ₦3,925,511.39 | ₦744,684.24 | 100.00% | 81.18% | 0 | 96.94% |
| **2. Demand Shock (+30%)** | ₦4,498,890.50 | ₦5,095,272.22 | ₦596,381.72 | 77.68% | 72.47% | 609 | 99.99% |
| **3. Supply Disruption (+50% LT)** *(v1 standard)* | ₦3,180,827.15 | ₦3,925,511.39 | ₦744,684.24 | 100.00% | 81.18% | 0 | 96.94% |
| **4a. Capital Reduction (−10%)** | ₦3,245,328.85 | ₦4,060,198.71 | ₦814,869.86 | 91.71% | 70.51% | 174 | 99.97% |
| **4b. Capital Reduction (−20%)** | ₦3,349,053.06 | ₦4,033,720.54 | ₦684,667.48 | 81.66% | 62.93% | 385 | 100.00% |
| **4c. Capital Reduction (−30%)** | ₦3,466,859.74 | ₦4,061,188.02 | ₦594,328.28 | 74.99% | 51.74% | 525 | 99.98% |
| **5. Holding Cost Increase (+20%)** | ₦3,181,492.58 | ₦3,927,543.67 | ₦746,051.09 | 100.00% | 81.18% | 0 | 96.94% |

### Key Scenario Findings

1. **Capital Reduction Resilience (H2 Supported):** Under a −30% working capital shock (₦560,000/week), the MILP preserves a **74.99% fill rate** versus only **51.74%** for the baseline (+23.25 percentage points) while saving **₦594,328.28**.
2. **Demand Shock (+30%) Purchasing Priority Ranking (H3 Supported):** When demand surges by 30% against fixed capital, the MILP automatically prioritizes SKUs with the highest net shortage-saving-per-Naira ratio $(p_i - c_i)/c_i$:
   - **Protected Tier (~100% fulfilled):** Rice 1kg (`100.0%` fill, ratio `0.655`), Milk 400g (`100.0%`, ratio `0.529`), Spaghetti (`99.88%`, ratio `0.588`).
   - **Partial Fulfillment:** Vegetable Oil 1L (`70.63%`, 116 unmet units, ratio `0.404`).
   - **Shortage Absorber:** Sugar 1kg (`6.64%`, 492 unmet units, lowest ratio `0.320`).
3. **Supply Disruption (+50% Lead Time):** Increasing supplier lead times by 50% raises aggregate Safety Stock requirements by **+60.42 units** (Rice 48u, Oil 43u, Sugar 31u, Milk 32u, Spaghetti 43u). While standard v1 MILP (same-period receipt) stays invariant, enforcing these recalculated safety-stock floors as ending-inventory targets in the supplementary buffered MILP proves optimal at **₦3,645,110.42** and **89.80% fill rate** (100.0% budget utilization), quantifying the exact working-capital cost of lead-time buffer expansion.

---

## 4. Sensitivity Analysis Summary

Sweeping six core parameters via `scripts/run_sensitivity.py` (`outputs/sensitivity_expected.json`) identified the dominant cost drivers and solver-verified material decision-change intervals:

| Parameter Swept | Grid Levels Tested | Total Cost Span (NGN) | Verified Decision-Change Transitions |
|---|---:|---:|---:|
| **Customer Demand ($d_{i,t}$)** | 7 (0.70x – 1.30x) | **₦2,362,607** | 6 verified transitions |
| **Purchasing Budget ($B_t$)** | 7 (0.60x – 1.25x) | **₦434,081** | 6 verified transitions |
| **Shortage Penalties ($p_i$)** | 7 (0.60x – 1.50x) | **₦377,537** | 2 verified transitions |
| **Holding Costs ($h_i, H_i$)** | 7 (0.50x – 3.00x) | **₦8,259** | 1 verified transition |
| **Supplier Lead Time ($L_i$)** | 7 (0.50x – 2.00x) | ₦0 *(v1 MILP invariant; SS/ROP shifts)* | 5 verified safety-stock transitions |
| **Service Level ($\alpha$)** | 6 (0.80 – 0.99) | ₦0 *(v1 MILP invariant; SS/ROP shifts)* | 4 verified safety-stock transitions |

Demand volume and working-capital limits dominate total cost sensitivity by two orders of magnitude compared to per-period holding rates.

---

## 5. Monte Carlo Stochastic Evaluation (1,000 CRN Runs, Seed = 42 — Hypothesis H4)

> **Methodological Disclosure:** The MILP is solved **once** on deterministic forecast demand; Monte Carlo evaluates out-of-sample performance of that forecast-planned MILP schedule against the conventional $(s, Q)$ baseline on 1,000 identical realized demand paths using Common Random Numbers (PCG64 `seed = 42`).

### 5.1 Clipped Normal Realized Demand (Matched to Product $\sigma_{d,i}$)

| Metric | Policy | Mean | Std Dev | Median (P50) | 5th Pct (P5) | 95th Pct (P95) |
|---|---|---:|---:|---:|---:|---:|
| **Total Inventory Cost (NGN)** | **MILP** | **₦3,313,537.68** | ₦69,526.75 | ₦3,303,946.80 | ₦3,213,962.84 | ₦3,448,869.07 |
| | Baseline | ₦3,971,363.73 | ₦84,536.23 | ₦3,961,122.54 | ₦3,844,585.81 | ₦4,112,603.03 |
| **Unmet-Demand Cost (NGN)** | **MILP** | **₦131,778.85** | ₦69,830.84 | ₦122,225.00 | ₦31,585.00 | ₦267,625.00 |
| | Baseline | ₦719,862.05 | ₦84,774.51 | ₦709,575.00 | ₦592,932.50 | ₦862,107.50 |
| **Unmet Demand (Units)** | **MILP** | **53.65** | 28.49 | 50.00 | 13.00 | 105.05 |
| | Baseline | 406.18 | 36.85 | 404.00 | 347.95 | 468.00 |
| **Fill Rate (%)** | **MILP** | **97.47%** | 1.30% | 97.61% | 95.13% | 99.37% |
| | Baseline | 80.69% | 1.43% | 80.71% | 78.29% | 83.05% |
| **Stockout Frequency (% SKU-Per)** | **MILP** | **28.64%** | 11.00% | 30.00% | 10.00% | 45.25% |
| | Baseline | 33.77% | 4.76% | 35.00% | 25.00% | 40.00% |
| **Budget Utilization (%)** | **MILP** | **96.94%** | 0.00% | 96.94% | 96.94% | 96.94% |
| | Baseline | 99.92% | 0.07% | 99.92% | 99.91% | 99.92% |

- **Paired CRN Cost Savings (Baseline − MILP):** Mean **₦657,826.06** (SD ₦67,613.83; 5th–95th pct: ₦552,013.07–₦781,457.51). **MILP outperformed Baseline in 100.0% of all 1,000 replications.**
- **Poisson Robustness Check (1,000 runs, seed = 42):** MILP mean cost **₦3,319,618.43** (fill rate **97.52%**) vs. Baseline mean **₦3,971,114.60** (fill rate **80.77%**); mean paired saving **₦651,496.16**; MILP beats Baseline in **100.0%** of runs.
- **Honest Operational Finding (H4 Supported):** Although the forecast-planned MILP dominates the baseline across 100% of simulated worlds, deterministic zero-buffer ending inventory causes out-of-sample mean realized fill rate to drop from 100.00% (deterministic forecast) to **97.47%** (mean 53.65 unmet units, ₦131,778.85 expected shortage penalty). This empirically demonstrates the operational value of integrating safety-stock buffers or two-stage stochastic optimization in future iterations.
