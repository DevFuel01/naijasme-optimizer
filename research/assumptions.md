# Mathematical, Statistical, and Operational Assumptions — NaijaSME Optimizer

This document enumerates every modeling assumption underlying NaijaSME Optimizer so that reviewers and decision-makers can evaluate where the model applies and where caution is required.

---

## 1. Classical EOQ Model Assumptions (Module A)

The Harris–Wilson Economic Order Quantity formula $\text{EOQ} = \sqrt{2DS/H}$ rests on the following idealized assumptions:

1. **Constant, deterministic demand rate:** Annual demand $D$ occurs uniformly at a known constant rate throughout the year.
2. **Instantaneous replenishment (or constant deterministic lead time):** Entire ordered lot $Q$ arrives simultaneously in one batch.
3. **No stockouts permitted:** Replenishment is timed so inventory reaches zero exactly upon order arrival.
4. **Constant unit purchase price:** No quantity discounts, supplier rebates, or inflation-driven price jumps.
5. **Fixed ordering cost independent of order size:** Cost $S$ is incurred per order regardless of quantity ordered.
6. **Linear holding cost on average cycle stock:** Annual holding cost is $H \cdot (Q/2)$ with constant $H > 0$.
7. **Single-product independence:** No shared working capital budget, no shared warehouse capacity, and no supplier minimum/maximum quantity bounds.

*Why Module D (MILP) is necessary:* Real Nigerian retail SMEs violate Assumptions 1, 3, and 7 simultaneously. Module A provides an analytical single-SKU benchmark, while Module D jointly optimizes across products under real capital, storage, and supplier constraints.

---

## 2. Safety Stock and Reorder Point Statistical Assumptions (Modules B & C)

1. **Normal approximation of lead-time demand:** Lead-time demand $D_L$ is modeled as approximately Gaussian so that the service-level factor $z = \Phi^{-1}(\alpha)$ yields a Cycle Service Level (Type-1 probability of no cycle stockout) of $\alpha$. This approximation is most accurate for moderate-to-high demand rates; for very slow-moving SKUs with small discrete counts, Gaussian tails can under- or over-estimate exact discrete quantiles.
2. **Stationary, i.i.d. daily demands:** Daily demands $D_1, D_2, \dots$ are assumed identically distributed with mean $\bar{d}$, standard deviation $\sigma_d$, and zero day-to-day autocorrelation ($\text{Cov}(D_j, D_k) = 0$ for $j \ne k$).
3. **Fixed vs. variable lead time separation:**
   - **Formula 1** ($\text{SS} = z \sigma_d \sqrt{L}$) assumes deterministic lead time $L$ ($\sigma_L = 0$).
   - **Formula 2** ($\text{SS} = z \sqrt{L \sigma_d^2 + \bar{d}^2 \sigma_L^2}$) assumes lead time $L$ is a random variable with mean $L$ and standard deviation $\sigma_L > 0$, statistically **independent** of daily demand. Formula 2 is *strictly* invoked only when $\sigma_L$ is explicitly supplied.
4. **Type-1 vs. Type-2 service distinction:** $\alpha$ is Cycle Service Level (no-stockout probability per replenishment cycle), not Fill Rate (fraction of units fulfilled).

---

## 3. Multi-Product MILP Assumptions (Module D)

1. **Deterministic forecast demand in optimization:** The MILP optimizes against point forecast demands $d_{i,t}$. It is a *deterministic* mixed-integer linear program; demand uncertainty is evaluated post-optimization via Monte Carlo simulation rather than inside a two-stage stochastic program.
2. **Lost-sales (not backordered) unmet demand:** Unmet demand $u_{i,t}$ is lost permanently in period $t$ and does not carry over as backlog into period $t+1$. This reflects typical Nigerian neighborhood retail behavior where customers walk to a nearby stall when a staple item (rice, oil, milk) is out of stock.
3. **Same-period order receipt (v1):** Purchased quantities $q_{i,t}$ are received and available to satisfy demand within period $t$. Supplier lead-time exposure is captured separately via ROP and Safety Stock modules; pipeline lag hooks are provided for future multi-period lead-time scheduling.
4. **Linear per-unit and fixed-per-order costs:** Purchase costs ($c_i q_{i,t}$), holding costs ($h_i I_{i,t}$), and shortage penalties ($p_i u_{i,t}$) scale linearly with units, and fixed order cost $K_i$ is incurred independently per SKU per ordering period (no joint multi-SKU truck-sharing discount).
5. **End-of-period holding cost & storage accounting:** Holding cost $h_i I_{i,t}$ and shared storage capacity $\sum_i v_i I_{i,t} \le W_t$ are evaluated on period-ending inventory $I_{i,t}$.
6. **Period-specific non-rollover purchasing budget:** Each period $t$ has a specified purchasing budget $B_t$ representing available working capital allocated to restocking in period $t$ (unspent cash in period $t$ does not automatically accumulate into $B_{t+1}$, modeling cash-flow discipline where weekly receipts fund non-inventory overheads and fixed replenishment caps).
7. **Discrete physical inventory units:** Purchased quantities $q_{i,t}$ and ending inventory $I_{i,t}$ are restricted to nonnegative integers. Forecast demands scaled in scenario experiments are rounded to integer units so physical unit conservation holds cleanly.
8. **Economic interpretation of $p_i$:** Unmet-demand penalty $p_i$ represents total opportunity cost of a lost sale in cost-minimization form: $p_i = r_i + g_i = c_i + m_i + g_i$ (unit cost + foregone gross margin + customer goodwill loss), hence economically $p_i > c_i$.
9. **No perishability or shelf-life expiration:** Products are staple dry/packaged groceries (rice, vegetable oil, sugar, powdered milk, spaghetti) whose shelf life far exceeds the 6-week planning horizon.

---

## 4. Baseline Policy Assumptions

1. **Conventional single-SKU $(s, Q)$ fixed-quantity policy:** Reorder threshold $s_i$ and fixed batch size $Q_i$ are computed independently per SKU from classical ROP and EOQ clamped to $[\text{MOQ}_i, M_i]$.
2. **Deterministic shortage-urgency tie-breaking:** When shared weekly budget $B_t$ or storage $W_t$ cannot fund all triggered SKUs, products are prioritized deterministically by lowest days-of-cover ($I_{i,t-1} / \bar{d}_i$), breaking ties by SKU ID.
3. **Identical environment:** Baseline and MILP face the exact same initial stock, demand trajectories, budgets, storage caps, MOQs, supplier maximums, and cost parameters.

---

## 5. Monte Carlo Simulation Assumptions

1. **Separation of forecast and realized demand:** The deterministic MILP computes its schedule using forecast demand $d_{i,t}^{\text{forecast}}$ only (non-anticipative). Both policies are then evaluated on randomly realized demand paths $\tilde{d}^{(s)}_{i,t}$.
2. **Common Random Numbers (CRN):** Replication $s$ presents the *identical* realized demand matrix $\tilde{d}^{(s)}$ to both the optimized and baseline policies, eliminating Monte Carlo sampling noise from paired policy comparisons.
3. **Demand probability distributions:** Realized period demands are drawn independently across $(i, t)$ from user-selected nonnegative discrete distributions:
   - **Truncated/Clipped Normal (rounded integer):** $\tilde{d}_{i,t} = \max(0, \text{round}(\mathcal{N}(d_{i,t}^{\text{forecast}}, \sigma_{d,i}^2 P_{\text{days}})))$, matching empirical product demand variability.
   - **Poisson:** $\tilde{d}_{i,t} \sim \text{Poisson}(d_{i,t}^{\text{forecast}})$, natural count model when $\text{Var} = \text{Mean}$.
   - **Negative Binomial:** Exact overdispersed discrete count distribution matching $\mu = d_{i,t}^{\text{forecast}}$ and $\sigma^2 = \sigma_{d,i}^2 P_{\text{days}}$ when $\sigma^2 > \mu$ (reducing to Poisson otherwise).
4. **Reproducibility:** Fixed default seed (`42`) using NumPy's `Generator(PCG64(seed))` guarantees bit-exact reproducibility across runs.

---

## 6. Synthetic Dataset Assumptions

All product prices, demands, holding rates, lead times, and capacities in `data/products.csv`, `data/demand.csv`, and `data/suppliers.csv` are **clearly labeled synthetic illustrative Nigerian Naira (NGN) parameters** constructed for reproducible modeling experiments. They represent a stylized Lagos/Abuja neighborhood retail provisions SME and are **not** presented as empirical field survey statistics.
