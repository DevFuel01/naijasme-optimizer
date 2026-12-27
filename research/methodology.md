# Research Methodology & Experimental Specifications — NaijaSME Optimizer

## 0. Research Problem Statement & Research Questions

### Problem Statement
Small and medium retail enterprises (SMEs) in Nigeria operate under acute working-capital scarcity, volatile daily consumer demand, uncertain supplier delivery times, and limited shopfloor/storeroom capacity. Conventional item-by-item heuristics (fixed EOQ batches or ad-hoc restocking) ignore cross-product capital competition, leading either to working-capital lock-up and high holding costs or to frequent stockouts on high-margin essentials.

### Research Questions
- **RQ1:** Under shared weekly purchasing budgets, warehouse storage limits, MOQs, and supplier delivery caps, how much total inventory cost reduction and fill-rate improvement does a joint multi-product Mixed-Integer Linear Program (MILP) achieve compared to conventional single-SKU $(s, Q)$ and $(s, S)$ replenishment policies?
- **RQ2:** How do optimal purchasing quantities and product-level capital allocations shift when small businesses experience severe capital cuts ($-10\%, -20\%, -30\%$), demand shocks ($+30\%$), wholesale price inflation ($+15\%$), or supply-chain lead-time disruptions ($+50\%$)?
- **RQ3:** Which operational and economic parameters exert the largest verified impact on total inventory cost and decision structure across one-way, Tornado, and two-variable sensitivity sweeps?
- **RQ4:** How robust are deterministic forecast-planned MILP schedules when executed out-of-sample under stochastic demand, supplier lead-time slippage, and macroeconomic regime uncertainty via Common-Random-Numbers Monte Carlo simulation?

## 1. Research Objectives

1. Formulate a mathematically rigorous, mixed-integer linear programming (MILP) inventory optimization model tailored to capital- and storage-constrained Nigerian retail SMEs.
2. Benchmark the constrained multi-product MILP against a transparent, textbook single-item fixed-quantity baseline policy under identical operating conditions.
3. Quantify decision resilience under five structured operational stress scenarios (Normal Operations, Demand Shock, Supply Disruption, Capital Reduction, Holding Cost Increase) plus user-defined scenarios.
4. Characterize parameter sensitivities and identify computationally verified decision-change thresholds.
5. Evaluate out-of-sample robustness of deterministic forecast-based MILP plans under uncertain realized demand via reproducible Common-Random-Numbers (CRN) Monte Carlo simulation.
6. Guarantee mathematical integrity through automated invariant testing and an independent 8-point post-solve verification routine.

---

## 2. Research Hypotheses

The following hypotheses are formulated *a priori* and tested strictly against actual computational outputs from the model (reported in `research/results.md`):

- **H1 (Cost Efficiency Under Shared Constraints):** Under binding weekly purchasing capital and storage limits, the multi-product MILP achieves a lower total inventory cost $Z$ than the conventional single-item fixed-quantity $(s, Q)$ baseline evaluated on identical inputs.
- **H2 (Capital Shock Resilience):** As purchasing capital is tightened by 10%, 20%, and 30%, the MILP reallocates scarce capital toward products with higher economic shortage penalty per Naira spent ($p_i / c_i$), preserving a higher fill rate and lower shortage penalty than the baseline heuristic.
- **H3 (Demand Shock Prioritization):** Under a +30% demand shock with fixed capital, the MILP exhibits structured purchasing priority shifts driven by marginal shortage savings per Naira and fixed-cost amortization.
- **H4 (Robustness Under Stochastic Demand):** When forecast-planned MILP quantities are executed against stochastic realized demand (1,000 CRN replications, seed = 42), the MILP retains lower mean total cost than the baseline, while exhibiting quantifiable fill-rate variance caused by open-loop forecast error—highlighting the exact operational role of safety stock and motivating future stochastic optimization.

---

## 3. Solver Methodology (Module D)

- **Algorithm:** Branch-and-Cut Mixed-Integer Linear Programming via `scipy.optimize.milp` (HiGHS C++ solver).
- **Optimality Tolerances:** Relative MIP gap `mip_rel_gap = 1e-6`, feasibility & integrality verification tolerance `1e-6`, explicit solver time limit (default `30.0` seconds).
- **Strict Outcome Classification:**
  - `optimal`: HiGHS returns `status == 0` AND independent 8-point verifier passes all checks.
  - `feasible_suboptimal`: HiGHS returns a feasible incumbent (e.g., time limit reached, `status == 1` with valid `x`) — *never* labeled optimal.
  - `infeasible`: HiGHS proves primal infeasibility (`status == 2`) — accompanied by automated root-cause diagnostics (e.g., initial inventory storage overflow).
  - `unbounded`: HiGHS returns `status == 3` (prevented structurally by finite bounds, handled defensively).
  - `solver_error`: Any numerical, timeout-without-incumbent, or unexpected solver failure (`status >= 4`).

---

## 4. Baseline Comparison Specification

### 4.1 Conventional Fixed-Quantity Policy $(s, Q)$

The baseline represents standard single-item inventory management practiced via spreadsheet/textbook rules, designed to be genuinely competent (not artificially weakened):

1. **Fixed Order Quantity $Q_i$:** Compute classical integer EOQ from annualized demand $D_i = 365 \bar{d}_i$, fixed ordering cost $K_i$, and annual holding cost $H_i = h_i \cdot (365 / P_{\text{days}})$, then clamp to supplier bounds:
   $$Q_i = \min\!\left(M_i,\, \max\!\left(\text{MOQ}_i,\, Q^*_{\text{EOQ}, i}\right)\right)$$
   If $D_i = 0$, $Q_i = 0$.
2. **Periodic-Review Reorder Trigger $s_i$:** Because review occurs once per planning period ($P_{\text{days}}$ days), a reorder is triggered at the start of period $t$ whenever starting inventory $I_{i,t-1}$ falls at or below:
   $$s_i = \max\!\left(\lceil \text{ROP}_i \rceil,\, \lceil P_{\text{days}} \cdot \bar{d}_i \rceil\right)$$
   where $\text{ROP}_i = \bar{d}_i L_i + \text{SS}_i$ at default service level $\alpha = 0.95$. This guarantees the baseline triggers restocking whenever on-hand stock cannot safely cover the upcoming review period or lead-time protection level.
3. **Priority Allocation Under Shared Constraints:** When multiple triggered SKUs compete for period budget $B_t$ or storage $W_t$, sort triggered SKUs ascending by days-of-cover $I_{i,t-1} / \max(\bar{d}_i, 10^{-9})$ (tie-break by SKU ID). For each triggered SKU in priority order:
   - Compute budget cap: $q_i^{\text{bud}} = \lfloor B_t^{\text{rem}} / c_i \rfloor$ (if $c_i > 0$, else $M_i$).
   - Compute exact remaining storage cap $q_i^{\text{stor}}$ ensuring total period-end storage $\sum_j v_j I_{j,t} \le W_t$ given already-committed orders and expected period demand.
   - Set feasible quantity $q_i^{\text{feas}} = \min(Q_i, M_i, q_i^{\text{bud}}, q_i^{\text{stor}})$.
   - Place order $q_{i,t} = q_i^{\text{feas}}, y_{i,t} = 1$ if $q_i^{\text{feas}} \ge \text{MOQ}_i$ and $q_i^{\text{feas}} > 0$; otherwise $q_{i,t} = 0, y_{i,t} = 0$.
4. **Identical Evaluation:** Apply identical inventory conservation, objective calculation, and 8-point constraint verification.
5. **Comparison Outputs:** Report optimized value, baseline value, absolute difference ($\text{Opt} - \text{Base}$), and safe percentage difference for total cost, purchase expenditure, ordering cost, holding cost, unmet-demand cost, operating cost, fill rate, stockout units, inventory turnover, and budget utilization.

---

## 5. Scenario Simulation Specification

All six scenarios execute the live MILP solver, baseline policy, and ROP/SS modules directly:

1. **Scenario 1 — Normal Operations:** Unmodified baseline demand, lead times, budgets, and costs.
2. **Scenario 2 — Demand Shock (+30%):** Multiply forecast demand $d_{i,t}$ and daily demand $\bar{d}_i$ by $1.30$ (rounded to integer period units), keeping budget $B_t$, storage $W_t$, and costs fixed. Identifies SKU purchasing priority shifts via quantity change and demand-fulfillment share.
3. **Scenario 3 — Supply Disruption (+50% Lead Time):** Increase supplier lead times $L_i$ by $50\%$ (and $\sigma_{L,i}$ by $50\%$ where present). Recalculates Module C Safety Stock and Module B Reorder Points, updates the baseline's $(s, Q)$ trigger $s_i$, and also evaluates an optional safety-buffered MILP ending-stock policy comparison alongside standard v1 MILP to clearly show operational impact of lead-time expansion.
4. **Scenario 4 — Capital Reduction (-10%, -20%, -30%):** Runs three sub-experiments scaling $B_t$ by $0.90$, $0.80$, and $0.70$, tracking total cost, fill rate, unmet demand, and budget utilization curves.
5. **Scenario 5 — Holding Cost Increase (+20%):** Scales $h_i$ and $H_i$ by $1.20$, measuring order-quantity and ordering-frequency shifts in both MILP and EOQ/baseline.
6. **Scenario 6 — Custom Scenario:** User-configurable multipliers for demand, budget, lead time, holding cost, purchase cost, ordering cost, shortage penalty, storage capacity, and service level.

---

## 6. Sensitivity Analysis Specification

### 6.1 Supported Parameters (One-Variable-at-a-Time & Multi-Level)

Users may sweep any of the 9 parameters across configurable percentage or absolute grids:
1. Demand ($d_{i,t}$ & $\bar{d}_i$)
2. Demand variability ($\sigma_{d,i}$ — impacts Safety Stock, ROP, Baseline triggers, and Monte Carlo variance)
3. Purchasing budget ($B_t$)
4. Purchase prices ($c_i$)
5. Holding costs ($h_i, H_i$)
6. Ordering costs ($K_i, S_i$)
7. Supplier lead time ($L_i$)
8. Shortage penalties ($p_i$)
9. Service-level target ($\alpha \in [0.50, 0.999]$)

### 6.2 Tracked Outputs & Verified Decision-Change Thresholds

At every sweep level, the engine solves the actual mathematical model and records:
- Per-product and total purchasing quantities $\sum_t q_{i,t}$,
- Total inventory cost $Z$, purchase spend, ordering cost, holding cost, shortage cost,
- Fill rate (%) and budget utilization (%),
- Solver status and verification pass/fail.

**Verified Threshold Identification Rule:** A transition between adjacent sweep levels $(v_{k}, v_{k+1})$ is flagged as a *material decision-change threshold* only when verified directly from computed optimal solutions satisfying at least one explicit quantitative criterion:
- Total purchasing quantity changes by $\ge 5\%$ (or $\ge 1$ unit when baseline is $0$), OR
- Order-placement binary structure ($y_{i,t}$) changes (an SKU order is added, dropped, or shifted across periods), OR
- Fill rate changes by $\ge 2.0$ percentage points, OR
- Solver feasibility status changes.

No threshold is called a "tipping point" unless verified directly by the solver across computed grid points.

---

## 7. Monte Carlo Experimental Specification

- **Default Replications:** $S = 1{,}000$ runs (user-configurable up to $10{,}000$).
- **Default Random Seed:** `42` (`numpy.random.Generator(PCG64(42))`).
- **Variance Reduction:** Common Random Numbers (CRN) — the exact same $S \times N \times T$ realized demand tensor $\tilde{d}$ is applied to both the forecast-planned MILP policy and the conventional baseline policy.
- **Forecast vs. Realized Separation:**
  1. MILP solves once on deterministic forecast $d^{\text{forecast}}$ to yield planned orders $q^{\text{MILP}}_{i,t}$.
  2. In each replication $s$, realized demand $\tilde{d}^{(s)}_{i,t}$ is drawn from the chosen nonnegative distribution (`normal_truncated`, `poisson`, or `negative_binomial`).
  3. Both policies execute sequentially across $t = 1, \dots, T$ from identical initial stock $I_{i,0}$, respecting budget $B_t$, supplier bounds $[\text{MOQ}_i, M_i]$, and non-anticipative storage feasibility guards based on known $\tilde{I}_{i,t-1}$ and $d^{\text{forecast}}_{i,t}$.
- **Recorded Per-Run Metrics:** Total cost $Z^{(s)}$, purchase expenditure, holding cost, ordering cost, unmet demand cost, unmet units, fill rate (%), stockout event indicator / frequency (fraction of SKU-periods with $u_{i,t} > 0$), budget utilization (%), and paired cost savings $Z_{\text{base}}^{(s)} - Z_{\text{opt}}^{(s)}$.
- **Summary Statistics:** Mean, sample standard deviation, median (50th percentile), 5th percentile, 95th percentile, plus probability that the optimized policy outperforms the baseline ($P(Z_{\text{opt}} < Z_{\text{base}})$).

---

## 8. Synthetic Dataset Generation Methodology

The dataset generator (`data/generate_dataset.py`) uses fixed seed `42` to create `products.csv`, `suppliers.csv`, and `demand.csv` for 5 staple Nigerian retail SKUs over a 4-week monthly planning cycle (configurable up to 52 periods):
1. Rice (1kg) — `SKU-001`
2. Vegetable Oil (1L) — `SKU-002`
3. Sugar (1kg) — `SKU-003`
4. Milk (400g) — `SKU-004`
5. Spaghetti — `SKU-005`

Weekly forecast demand $d_{i,t}$ is generated from each SKU's mean weekly demand $7\bar{d}_i$ with mild documented weekly seasonality factors (representing month-end salary peaks typical in Nigerian urban retail) and fixed-seed Gaussian perturbation rounded to positive integers. Every synthetic parameter is explicitly labeled illustrative.

---

## 9. References and Attribution

### Classical Operations Research & Statistical Modeling Literature
1. **Harris, F. W. (1913).** "How Many Parts to Make at Once." *Factory, The Magazine of Management*, 10(2), 135–136, 152. *(Classical Economic Order Quantity formulation.)*
2. **Silver, E. A., Pyke, D. F., & Thomas, D. J. (2016).** *Inventory and Production Management in Supply Chains* (4th ed.). CRC Press. *(Reorder Point, Cycle Service Level vs. Fill Rate distinction, fixed vs. variable lead-time safety stock, and periodic-review $(s, Q)$ replenishment policies.)*
3. **Nahmias, S., & Olsen, T. L. (2015).** *Production and Operations Analysis* (7th ed.). Waveland Press. *(Multi-period lot sizing, holding/ordering/shortage cost structures, and lost-sales inventory balance equations.)*
4. **Pochet, Y., & Wolsey, L. A. (2006).** *Production Planning by Mixed Integer Programming*. Springer. *(Fixed-charge binary linking formulations and tight finite upper-bound strengthening for MILP lot sizing.)*
5. **Law, A. M. (2015).** *Simulation Modeling and Analysis* (5th ed.). McGraw-Hill. *(Monte Carlo evaluation methodology and Common Random Numbers variance reduction for paired policy comparison.)*

### Open-Source Software & Solver Attribution
- **HiGHS Optimization Solver:** Huangfu, Q., & Hall, J. A. J. (2018). "Parallelizing the dual revised simplex method." *Mathematical Programming Computation*, 10(1), 119–142. Accessed via `scipy.optimize.milp`.
- **SciPy:** Virtanen, P., et al. (2020). "SciPy 1.0: Fundamental Algorithms for Scientific Computing in Python." *Nature Methods*, 17, 261–272.
- **NumPy:** Harris, C. R., et al. (2020). "Array programming with NumPy." *Nature*, 585, 357–362.
- **Additional Open-Source Libraries:** Pandas, FastAPI, Pydantic, Uvicorn, Pytest, fpdf2, Chart.js, and KaTeX.

*Attribution Integrity Note:* No unpublished or unconducted field studies are cited. All experimental datasets in this repository are synthetic illustrative benchmarks generated reproducibly via `data/generate_dataset.py` (`seed = 42`).

---

## 10. AI Assistance Disclosure

This project was built by a **solo entrant** during the event with substantial AI assistance. The disclosure below names the tool, states what it produced, and explains how its output was checked.

### 10.1 Tool used
- **Google Antigravity** — an agentic AI coding assistant — running **Google Gemini** and **Anthropic Claude** large language models. It edited files, ran commands and executed the test suite inside the project workspace.

### 10.2 What the AI assistant produced (substantive)
- Most of the Python source code: the mathematical engine (`src/naijasme/engine/` — EOQ, safety stock, reorder point, MILP matrix construction, baseline simulators, scenario, sensitivity and Monte Carlo modules, independent verifier), the FastAPI backend, and the vanilla-JavaScript web interface.
- The automated pytest suite (76 tests) and the reproduction scripts in `scripts/`.
- The synthetic dataset generator (`data/generate_dataset.py`) and the illustrative NGN parameter values.
- First drafts of the research documents in `research/`, `README.md` and `SUBMISSION.md`.

### 10.3 What the author did
- Chose the track, the decision question and the Nigerian SME context.
- Wrote the project specification the AI worked from: the model structure (decision variables, objective, the seven constraint families), the required validation tests (A–M), the baseline and Monte Carlo requirements, and explicit honesty rules (no fabricated results, no weakened baseline, never label a non-optimal solve as optimal, label all data as synthetic).
- Directed each development phase, requested corrections, ran the application and test suite, and reviewed the generated outputs and documents before submission.

### 10.4 How the AI-produced work was checked
1. **Known analytical cases.** Hand-derivable reference problems with known answers must be reproduced exactly: EOQ = 200 units with equal ordering and holding cost (NGN 40,000 each); Reference Case 2, Z* = NGN 13,700; Reference Case 3, q* = [10, 3], Z* = NGN 37,000 (`research/validation.md`, Tests A, D, E).
2. **Independent verifier.** Every MILP solution is re-checked by `verifier.py`, which recomputes the objective and every constraint directly from the decision arrays with plain NumPy, separately from the solver's constraint matrix.
3. **Mathematical bound.** Because the baseline plan is feasible for the same constraints, a proven-optimal MILP must satisfy Z*(MILP) ≤ Z(baseline); this holds in every scenario and sensitivity level reported.
4. **Behavioural sanity check derived by hand.** Buying a unit is only worthwhile if its shortage penalty exceeds its unit cost (p_i > c_i). The sensitivity sweep reproduces this exactly: at 0.60× penalties every product has p_i/c_i < 1 and the optimizer buys nothing; at 0.75× only Sugar (p/c = 0.99) is dropped.
5. **Automated tests and regression files.** `python scripts/run_validation.py` runs 76 tests, including regression checks against the stored `outputs/*_expected.json` files.
6. **No hand-typed results.** Every number in `research/results.md` and `SUBMISSION.md` is taken from output files generated by the scripts, not written from memory by the AI. A reviewer can regenerate them with the commands in `README.md`.

---

## 11. Credits

- **Author:** solo entrant (see the Devpost project page). No teammates.
- **Data:** entirely synthetic and illustrative, generated with NumPy PCG64 `seed = 42`. No private or real business data is used.
- **Methods:** classical EOQ (Harris, 1913); reorder-point and safety-stock theory (Silver, Pyke & Thomas, 2016); fixed-charge MILP lot-sizing formulations (Pochet & Wolsey, 2006); Monte Carlo with Common Random Numbers (Law, 2015) — full references in Section 9.
- **Software reused:** SciPy (`optimize.milp`, HiGHS solver), NumPy, Pandas, FastAPI, Pydantic, Uvicorn, Pytest, fpdf2, Chart.js and KaTeX — all open source.

