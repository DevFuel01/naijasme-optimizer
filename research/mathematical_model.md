# Mathematical Model Specification — NaijaSME Optimizer

**Project:** NaijaSME Optimizer: Mathematical Decision Intelligence for Small Business Inventory Optimization  
**Track:** Optimization & Decision Science  
**Document Purpose:** Complete mathematical formulation, variable and parameter dictionary, linear matrix structure, variable bounds, edge-case consistency analysis, and future arrival-timing extension architecture.

---

## 1. Decision Problem Statement

A Nigerian small or medium retail enterprise manages $N$ distinct stock-keeping units (SKUs) over a discrete planning horizon of $T$ periods (default: $P_{\text{days}} = 7$ days per planning period, $T = 4$ weekly periods forming a 1-month retail cash-budgeting cycle; configurable up to $52$ periods; $365$ days per year). In each period $t \in \{1, \dots, T\}$, the business faces:

- Limited purchasing working capital $B_t$ (NGN),
- Limited shared physical storage capacity $W_t$ ($\text{m}^3$),
- Fixed order-placement / logistics costs $K_i$ (NGN/order),
- Supplier minimum order quantities $\text{MOQ}_i$ and maximum delivery quantities $M_i$ (units),
- Per-period inventory holding costs $h_i$ (NGN/unit/period), and
- Economic consequences of unmet customer demand $p_i$ (NGN/unit).

**Core Research Question:**  
*Given limited purchasing capital, uncertain customer demand, storage capacity, and supplier restrictions, what integer quantities of different products should a small business purchase across planning periods to minimize total inventory-related costs while maintaining an acceptable level of customer demand fulfillment?*

---

## 2. Complete Variable and Parameter Dictionary

### 2.1 Index Sets

| Symbol | Domain | Description |
|---|---|---|
| $i$ | $\{1, \dots, N\}$ | Product (SKU) index |
| $t$ | $\{1, \dots, T\}$ | Planning period index (1-based) |
| $s$ | $\{1, \dots, S\}$ | Monte Carlo simulation replication index |

### 2.2 Time & Unit Conventions

| Symbol | Default | Units | Description |
|---|---|---|---|
| $D_{\text{year}}$ | $365$ | days/year | Calendar days per year for annualizing daily demand and converting holding costs |
| $P_{\text{days}}$ | $7$ | days/period | Length of one discrete MILP planning period (1 week) |

### 2.3 Parameters (Modules A, B, C & D)

| Symbol | Module(s) | Units | Domain | Description |
|---|---|---|---|---|
| $D_i$ | A (EOQ) | units/year | $D_i \ge 0$ | Annual demand for product $i$ ($D_i = D_{\text{year}} \cdot \bar{d}_i$) |
| $S_i$ | A (EOQ) | NGN/order | $S_i \ge 0$ | Fixed ordering cost per replenishment order (equals $K_i$ in MILP) |
| $H_i$ | A (EOQ) | NGN/unit/year | $H_i > 0$ | Annual holding cost per unit |
| $\bar{d}_i$ | B, C | units/day | $\bar{d}_i \ge 0$ | Average daily demand for product $i$ |
| $\sigma_{d,i}$ | C | units/day | $\sigma_{d,i} \ge 0$ | Standard deviation of daily demand for product $i$ |
| $L_i$ | B, C | days | $L_i \ge 0$ | Mean supplier replenishment lead time |
| $\sigma_{L,i}$ | C (optional) | days | $\sigma_{L,i} \ge 0$ | Standard deviation of supplier lead time (used *only* when explicitly provided and $> 0$) |
| $\alpha$ | B, C | probability | $0.5 \le \alpha < 1$ | Target Cycle Service Level (CSL, Type-1 probability of no cycle stockout) |
| $z$ | B, C | dimensionless | $z = \Phi^{-1}(\alpha) \ge 0$ | Standard normal service-level factor |
| $c_i$ | D (MILP) | NGN/unit | $c_i \ge 0$ | Unit purchase (wholesale acquisition) cost |
| $K_i$ | D (MILP) | NGN/order | $K_i \ge 0$ | Fixed ordering cost incurred when $y_{i,t} = 1$ |
| $h_i$ | D (MILP) | NGN/unit/period | $h_i \ge 0$ | Holding cost per unit of ending inventory per planning period ($h_i = H_i \cdot P_{\text{days}} / D_{\text{year}}$) |
| $p_i$ | D (MILP) | NGN/unit | $p_i \ge 0$ | Unmet-demand economic penalty per unit (see Section 6.1 for $p_i > c_i$ equivalence) |
| $d_{i,t}$ | D (MILP) | units/period | $d_{i,t} \in \mathbb{Z}_{\ge 0}$ (or $\mathbb{R}_{\ge 0}$) | Forecast demand for product $i$ in planning period $t$ |
| $B_t$ | D (MILP) | NGN/period | $B_t \ge 0$ | Available purchasing capital budget in period $t$ |
| $v_i$ | D (MILP) | $\text{m}^3$/unit | $v_i \ge 0$ | Physical storage volume required per unit of product $i$ |
| $W_t$ | D (MILP) | $\text{m}^3$ | $W_t \ge 0$ | Total available physical storage capacity in period $t$ |
| $M_i$ | D (MILP) | units/order | $M_i \in \mathbb{Z}_{\ge 0}$ | Maximum supplier order quantity per period for product $i$ |
| $\text{MOQ}_i$ | D (MILP) | units/order | $\text{MOQ}_i \in \mathbb{Z}_{\ge 0}$ | Minimum order quantity required by supplier whenever an order is placed |
| $I_{i,0}$ | D (MILP) | units | $I_{i,0} \in \mathbb{Z}_{\ge 0}$ | Initial on-hand inventory at the beginning of period $t=1$ |

### 2.4 Decision Variables (Module D — MILP)

| Symbol | Domain | Integrality | Units | Description |
|---|---|---|---|---|
| $q_{i,t}$ | $[0, q_{i,t}^{\max}]$ | Integer ($\mathbb{Z}_{\ge 0}$) | units | Quantity of product $i$ purchased and received in period $t$ |
| $I_{i,t}$ | $[0, I_{i,t}^{\max}]$ | Integer ($\mathbb{Z}_{\ge 0}$) | units | Ending on-hand inventory of product $i$ at the end of period $t$ |
| $u_{i,t}$ | $[0, d_{i,t}]$ | Continuous ($\mathbb{R}_{\ge 0}$; automatically integer when $I_{i,0}, d_{i,t} \in \mathbb{Z}$) | units | Unmet (lost-sale) demand for product $i$ in period $t$ |
| $y_{i,t}$ | $\{0, 1\}$ | Binary | dimensionless | Order-placement indicator: $1$ if an order is placed for SKU $i$ in period $t$, $0$ otherwise |

Total decision variables for $N$ products and $T$ periods: $4NT$.

---

## 3. Classical Analytical Modules (A, B, C)

### 3.1 Module A: Economic Order Quantity (EOQ)

The classical Harris–Wilson EOQ minimizes total relevant annual inventory cost (ordering plus average cycle-stock holding cost) for a single unconstrained SKU with constant continuous demand $D > 0$, fixed order cost $S > 0$, and annual holding cost $H > 0$:

$$\text{TRC}(Q) = \frac{D}{Q} S + \frac{Q}{2} H$$

Differentiating with respect to $Q$ and setting $\frac{d\text{TRC}}{dQ} = 0$:

$$-\frac{DS}{Q^2} + \frac{H}{2} = 0 \implies \text{EOQ} = \sqrt{\frac{2DS}{H}}$$

Second-order optimality holds strictly because $\frac{d^2\text{TRC}}{dQ^2} = \frac{2DS}{Q^3} > 0$ for all $Q > 0$.

- **Annual ordering cost at continuous EOQ:** $C_{\text{order}}(\text{EOQ}) = \frac{D}{\text{EOQ}} S$
- **Annual holding cost at continuous EOQ:** $C_{\text{hold}}(\text{EOQ}) = \frac{\text{EOQ}}{2} H$
- **Analytical optimality invariant:** At continuous EOQ, $C_{\text{order}}(\text{EOQ}) = C_{\text{hold}}(\text{EOQ}) = \frac{1}{2}\sqrt{2DSH}$, and $\text{TRC}(\text{EOQ}) = \sqrt{2DSH}$.
- **Optimal integer order quantity $Q^*_{\text{int}}$:** Because $\text{TRC}(Q)$ is strictly convex on $(0, \infty)$, the optimal positive integer order quantity lies in $\{\max(1, \lfloor \text{EOQ} \rfloor), \lceil \text{EOQ} \rceil\}$ and is selected by direct cost comparison:
  $$Q^*_{\text{int}} = \arg\min_{Q \in \{\max(1,\lfloor\text{EOQ}\rfloor),\, \lceil\text{EOQ}\rceil\}} \left(\frac{D}{Q}S + \frac{Q}{2}H\right)$$
  (Equivalently, $\lceil\text{EOQ}\rceil$ is strictly better than $\lfloor\text{EOQ}\rfloor$ if and only if $\text{EOQ}^2 > \lfloor\text{EOQ}\rfloor \lceil\text{EOQ}\rceil$.)
- **Boundary / Edge-Case Validation:**
  - $D < 0$, $S < 0$, or $H \le 0$: rejected with explicit validation error (prevents division by zero and unphysical costs).
  - $D = 0$ (with $S \ge 0, H > 0$): $\text{EOQ} = 0$, $Q^*_{\text{int}} = 0$, $C_{\text{order}} = C_{\text{hold}} = \text{TRC} = 0$.
  - $D > 0, S = 0, H > 0$: continuous EOQ degenerates to $0$ (zero fixed cost favors arbitrarily small continuous deliveries); recommended discrete minimum lot is $Q^*_{\text{int}} = 1$ with an explicit mathematical boundary warning.

### 3.2 Module C: Safety Stock (SS)

Let $\alpha \in [0.5, 1)$ be the target Cycle Service Level (probability of zero stockout during replenishment lead time) and $z = \Phi^{-1}(\alpha)$ be the standard normal quantile.

1. **Formulation 1 — Variable Daily Demand, Fixed Lead Time** (used whenever $\sigma_L$ is absent or $\sigma_L = 0$):
   $$\text{SS}_{\text{fixed}} = z \cdot \sigma_d \cdot \sqrt{L}$$
   Derived assuming i.i.d. daily demands with standard deviation $\sigma_d$ over deterministic lead time $L \ge 0$, so lead-time demand variance is $\text{Var}(D_L) = L \sigma_d^2$.

2. **Formulation 2 — Independent Variable Daily Demand and Variable Lead Time** (used *strictly* when $\sigma_L > 0$ and $\bar{d}$ are explicitly supplied):
   $$\text{SS}_{\text{variable}} = z \cdot \sqrt{L \cdot \sigma_d^2 + \bar{d}^2 \cdot \sigma_L^2}$$
   Derived via the Law of Total Variance for the compound sum $D_L = \sum_{k=1}^{L} D_k$ assuming $L$ and $\{D_k\}$ are mutually independent:
   $$\text{Var}(D_L) = \mathbb{E}[L]\text{Var}(D_1) + (\mathbb{E}[D_1])^2 \text{Var}(L) = L\sigma_d^2 + \bar{d}^2 \sigma_L^2.$$

Both exact real-valued $\text{SS}$ and conservative integer recommendation $\lceil \text{SS} \rceil$ are reported.

### 3.3 Module B: Reorder Point (ROP)

$$\text{ROP} = \bar{d} \cdot L + \text{SS}$$

Where $\bar{d} \cdot L$ is expected demand during lead time and $\text{SS}$ is obtained from Module C using the appropriate formula based on available input data. Both exact $\text{ROP}$ and integer threshold $\lceil \text{ROP} \rceil$ are returned.

---

## 4. Module D: Multi-Product Multi-Period MILP Formulation

### 4.1 Objective Function

Minimize total multi-period inventory-related cost:

$$\min_{q, I, u, y} \; Z = \sum_{i=1}^{N} \sum_{t=1}^{T} \left( c_i q_{i,t} + K_i y_{i,t} + h_i I_{i,t} + p_i u_{i,t} \right)$$

Decomposed explicitly into four auditable components:
- **Purchase Expenditure:** $C_{\text{purchase}} = \sum_{i,t} c_i q_{i,t}$
- **Fixed Ordering Cost:** $C_{\text{ordering}} = \sum_{i,t} K_i y_{i,t}$
- **Inventory Holding Cost:** $C_{\text{holding}} = \sum_{i,t} h_i I_{i,t}$
- **Unmet-Demand Penalty Cost:** $C_{\text{shortage}} = \sum_{i,t} p_i u_{i,t}$
- **Inventory-Related Operating Cost (excluding purchase spend):** $C_{\text{operating}} = C_{\text{ordering}} + C_{\text{holding}} + C_{\text{shortage}}$

### 4.2 Linear Constraints

1. **Inventory Balance (Conservation of Flow)** — for all $i \in \{1,\dots,N\}, t \in \{1,\dots,T\}$:
   $$I_{i,t} - I_{i,t-1} - q_{i,t} - u_{i,t} = -d_{i,t}$$
   where $I_{i,0} = I_{\text{initial}, i}$ is given for $t = 1$. Equivalently:
   $$I_{i,t} = I_{i,t-1} + q_{i,t} - d_{i,t} + u_{i,t}$$

2. **Per-Period Purchasing Capital Budget** — for all $t \in \{1,\dots,T\}$:
   $$\sum_{i=1}^{N} c_i q_{i,t} \le B_t$$

3. **Per-Period Shared Storage Capacity** — for all $t \in \{1,\dots,T\}$:
   $$\sum_{i=1}^{N} v_i I_{i,t} \le W_t$$

4. **Supplier Maximum Order Quantity & Binary Linking** — for all $i \in \{1,\dots,N\}, t \in \{1,\dots,T\}$:
   $$q_{i,t} - M_i y_{i,t} \le 0 \quad \Longleftrightarrow \quad q_{i,t} \le M_i y_{i,t}$$

5. **Supplier Minimum Order Quantity (MOQ)** — for all $i \in \{1,\dots,N\}, t \in \{1,\dots,T\}$:
   $$\text{MOQ}_i y_{i,t} - q_{i,t} \le 0 \quad \Longleftrightarrow \quad q_{i,t} \ge \text{MOQ}_i y_{i,t}$$

6. **Unmet Demand Boundaries** — for all $i \in \{1,\dots,N\}, t \in \{1,\dots,T\}$:
   $$0 \le u_{i,t} \le d_{i,t}$$

7. **Integrality & Non-Negativity Domains** — for all $i \in \{1,\dots,N\}, t \in \{1,\dots,T\}$:
   $$q_{i,t} \in \mathbb{Z}_{\ge 0}, \quad I_{i,t} \in \mathbb{Z}_{\ge 0}, \quad u_{i,t} \in \mathbb{R}_{\ge 0}, \quad y_{i,t} \in \{0, 1\}$$

### 4.3 Tight Finite Variable Bounds (Eliminating Arbitrary Big-M Constants)

No arbitrary large big-$M$ constants are introduced. The upper linking coefficient $M_i$ is the actual physical supplier maximum order limit. Tight valid finite bounds are computed directly from physical parameters:

$$q_{i,t}^{\max} = \begin{cases} \min\!\left(M_i,\, \left\lfloor \dfrac{B_t}{c_i} \right\rfloor\right) & \text{if } c_i > 0 \\ M_i & \text{if } c_i = 0 \end{cases}$$

$$I_{i,t}^{\max} = \begin{cases} \min\!\left(\left\lfloor \dfrac{W_t}{v_i} \right\rfloor,\, I_{i,0} + \sum_{\tau=1}^{t} q_{i,\tau}^{\max}\right) & \text{if } v_i > 0 \\ I_{i,0} + \sum_{\tau=1}^{t} q_{i,\tau}^{\max} & \text{if } v_i = 0 \end{cases}$$

$$u_{i,t}^{\max} = d_{i,t}, \qquad y_{i,t} \in [0, 1] \cap \mathbb{Z}$$

### 4.4 Canonical SciPy `optimize.milp` Matrix Representation

Variables are stacked into a flat vector $x \in \mathbb{R}^{4NT}$ using index offset $k(i, t) = i \cdot T + t$ (0-based):
- $q_{i,t} \mapsto x_{k(i,t)}$ (integrality $= 1$)
- $I_{i,t} \mapsto x_{NT + k(i,t)}$ (integrality $= 1$)
- $u_{i,t} \mapsto x_{2NT + k(i,t)}$ (integrality $= 0$)
- $y_{i,t} \mapsto x_{3NT + k(i,t)}$ (integrality $= 1$)

All $3NT + 2T$ linear constraints are assembled into a sparse CSC matrix $A$ with exact lower and upper bounds $(l_b, u_b)$ passed to `scipy.optimize.milp` (backed by the HiGHS MILP solver):
- $NT$ equality rows ($l_b = u_b$) for inventory balance,
- $T$ inequality rows ($-\infty \le A_{\text{bud}} x \le B_t$) for purchasing budget,
- $T$ inequality rows ($-\infty \le A_{\text{stor}} x \le W_t$) for storage capacity,
- $NT$ inequality rows ($-\infty \le q_{i,t} - M_i y_{i,t} \le 0$) for supplier max limits,
- $NT$ inequality rows ($-\infty \le \text{MOQ}_i y_{i,t} - q_{i,t} \le 0$) for MOQ enforcement.

---

## 5. Performance Metric Definitions

| Metric | Formula | Zero-Denominator Policy |
|---|---|---|
| **Fill Rate (%)** (Type-2 Service) | $\dfrac{\sum_{i,t}(d_{i,t} - u_{i,t})}{\sum_{i,t} d_{i,t}} \times 100$ | Returns `None` (`undefined_zero_demand`) if $\sum_{i,t} d_{i,t} = 0$ |
| **Budget Utilization (%)** | $\dfrac{\sum_{i,t} c_i q_{i,t}}{\sum_{t} B_t} \times 100$ | Returns `None` (`undefined_zero_budget`) if $\sum_{t} B_t = 0$ |
| **Storage Utilization (%)** | $\dfrac{\sum_{i} v_i I_{i,t}}{W_t} \times 100$ (per period & peak/mean) | Returns `None` (`undefined_zero_storage`) if $W_t = 0$ |
| **COGS (NGN)** | $\sum_{i,t} c_i (d_{i,t} - u_{i,t})$ | Always defined ($\ge 0$) |
| **Average Inventory Value (NGN)** | $\dfrac{1}{T} \sum_{t=1}^{T} \sum_{i=1}^{N} c_i \dfrac{I_{i,t-1} + I_{i,t}}{2}$ | Always defined ($\ge 0$) |
| **Inventory Turnover (Horizon)** | $\dfrac{\text{COGS}}{\text{Average Inventory Value}}$ | Returns `None` (`undefined_zero_average_inventory`) if denominator $= 0$ |
| **Percentage Difference vs Baseline** | $\dfrac{V_{\text{opt}} - V_{\text{base}}}{V_{\text{base}}} \times 100$ | Returns `None` (`not_applicable_zero_baseline`) if $|V_{\text{base}}| \le 10^{-9}$ |

*Distinction Warning:* **Cycle Service Level ($\alpha$)** in Modules B & C is the *probability* of zero stockout during a replenishment cycle (Type-1 service), whereas **Fill Rate** is the *fraction of total unit demand satisfied* (Type-2 service). The platform never conflates these two quantities.

---

## 6. Mathematical Consistency Review & Edge-Case Audit

Prior to software implementation, the formulation was audited for mathematical consistency and missing constraints:

1. **Economic Consistency of Shortage Penalty ($p_i > c_i$):**  
   In a pure cost-minimization objective omitting sales revenue $\sum_{i,t} r_i (d_{i,t} - u_{i,t})$, maximizing profit $\sum_{i,t}[r_i(d_{i,t}-u_{i,t}) - c_i q_{i,t} - K_i y_{i,t} - h_i I_{i,t} - g_i u_{i,t}]$ (where $r_i$ is retail selling price and $g_i \ge 0$ is goodwill loss) is algebraically identical to minimizing $Z$ with $p_i = r_i + g_i = c_i + m_i + g_i > c_i$. If a user inputs $p_i \le c_i$, the optimizer rationally declines to buy product $i$ because incurring the penalty is cheaper than purchasing the item. The solver explicitly detects $p_i \le c_i$ and emits a structured economic warning without altering the user's input.

2. **Simultaneous Positive Inventory and Positive Unmet Demand ($I_{i,t} > 0, u_{i,t} > 0$):**  
   Because $h_i > 0$ and $p_i$ is time-invariant, simultaneously holding $I_{i,t} \ge 1$ and leaving $u_{i,t} \ge 1$ is strictly suboptimal: reducing both by $1$ preserves feasibility in period $t$, reduces storage usage, and yields a net cost change $\le -h_i < 0$. If $h_i = 0$, a degenerate tie can theoretically occur; the verifier checks for zero-holding ties and flags any simultaneous $I_{i,t} > 0, u_{i,t} > 0$ condition.

3. **Integrality Consistency Under Fractional Scaled Demand:**  
   When $I_{i,0} \in \mathbb{Z}_{\ge 0}$ and $d_{i,t} \in \mathbb{Z}_{\ge 0}$, enforcing $q_{i,t}, I_{i,t} \in \mathbb{Z}_{\ge 0}$ automatically guarantees $u_{i,t} = I_{i,t} - I_{i,t-1} - q_{i,t} + d_{i,t} \in \mathbb{Z}_{\ge 0}$ even when $u_{i,t}$ is declared continuous. When scenario multipliers (e.g., $+30\%$ demand shock) scale demand, forecast demands are rounded to integer physical units before solving and explicitly documented; if a user supplies non-integer $d_{i,t}$ directly via API, declaring $u_{i,t}$ continuous avoids spurious infeasibility while emitting a warning.

4. **Physical Infeasibility Conditions:**  
   Even with slack variable $u_{i,t} \in [0, d_{i,t}]$, the MILP is strictly infeasible if initial stock minus cumulative demand exceeds storage capacity in any period ($\sum_i v_i \max(0, I_{i,0} - \sum_{\tau=1}^t d_{i,\tau}) > W_t$), because inventory cannot be discarded. Also, if $\text{MOQ}_i > M_i$, product $i$ can never be ordered ($y_{i,t} = 0$ is forced); the engine detects and reports this clearly.

5. **Order-Arrival Timing (v1 Scope & Future-Compatible Architecture):**  
   In version 1, $q_{i,t}$ represents replenishment received within planning period $t$, while supplier lead time $L_i$ is modeled operationally through Reorder Point (Module B) and Safety Stock (Module C). To enable seamless extension to multi-period pipeline lead times without breaking schemas, the MILP engine accepts an explicit `ArrivalTimingConfig` containing `mode = "same_period_receipt_v1"`, per-product `arrival_lag_periods` (default $0$), and `scheduled_pipeline_receipts[i, t]` (default $0$). When `arrival_lag_periods[i] = \ell_i > 0` in future versions, the inventory balance generalizes cleanly to:
   $$I_{i,t} = I_{i,t-1} + q_{i,t-\ell_i} + \text{pipeline}_{i,t} - d_{i,t} + u_{i,t}$$
   while purchasing budget still applies when the order is committed in period $t$.

---

## 7. Extended Decision-Intelligence Formulations (Modules 03, 04, 05, 08, 14)

### 7.1 Rule-Based Intelligent Stock Classification (Modules 03 & 13)
Each SKU's on-hand stock $I_{\text{curr},i}$ is classified strictly using live computed thresholds ($\text{SS}_i, \text{ROP}_i, Q^*_{\text{EOQ},i}$) and configured bounds ($I_{\min,i}, I_{\max,i}$), with $I_{\text{crit},i} = \max(\text{SS}_i, I_{\min,i})$:
- **Out of Stock:** $I_{\text{curr},i} = 0$
- **Critical Stock:** $0 < I_{\text{curr},i} \le I_{\text{crit},i}$
- **Low Stock:** $I_{\text{crit},i} < I_{\text{curr},i} \le \text{ROP}_i$ (`reorder_required = True` whenever $I_{\text{curr},i} \le \text{ROP}_i$)
- **Healthy Stock:** $\text{ROP}_i < I_{\text{curr},i} \le I_{\max,i}$
- **Overstocked:** $I_{\max,i} < I_{\text{curr},i} \le 1.25\, I_{\max,i}$
- **Excess Inventory:** $I_{\text{curr},i} > 1.25\, I_{\max,i}$

### 7.2 Empirical Supplier Reliability Analytics (Module 04)
From $n_s$ historical deliveries for supplier $s$, we compute empirical lead time $\hat{L}_s$ and $\hat{\sigma}_{L,s}$, average late delay $\bar{\Delta}_s = \frac{1}{n_s}\sum \max(0, t_{\text{del}} - t_{\text{prom}})$, On-Time Delivery rate $\text{OTD}_s$, quantity fill accuracy $\text{QtyAcc}_s$, and intra-SKU unit-price coefficient of variation $\text{PriceCV}_s$. The transparent composite reliability score is:

$$R_s = 0.45\,\text{OTD}_s + 0.30\,\text{QtyAcc}_s + 0.15\max(0, 100 - 10\bar{\Delta}_s) + 0.10\max(0, 100 - 2\,\text{PriceCV}_s) \in [0, 100]$$

### 7.3 Demand Forecasting & Causal Walk-Forward Evaluation (Module 05)
Given historical demand $\{y_1, \dots, y_n\}$, six models are evaluated strictly via causal one-step walk-forward holdout: **Naive Baseline** ($\hat{y}_t = y_{t-1}$), **Historical Mean Baseline** ($\hat{y}_t = \bar{y}_{1:t-1}$), **Moving Average** ($\text{MA-}k$), **Weighted Moving Average** ($\text{WMA-}k$), **Simple Exponential Smoothing** ($\hat{y}_{t+1} = \alpha y_t + (1-\alpha)\hat{y}_t$), and **Simple Linear Trend** (OLS). Accuracy is measured via $\text{MAE}$, $\text{MSE}$, $\text{RMSE}$, $\text{WAPE}$, and **zero-safe MAPE** restricted to $S_+ = \{t : y_t > 0\}$:

$$\text{MAPE} = \frac{100}{|S_+|} \sum_{t \in S_+} \frac{|y_t - \hat{y}_t|}{y_t}, \qquad \text{Skill}_{\text{RMSE}} = \left(1 - \frac{\text{RMSE}_{\text{model}}}{\text{RMSE}_{\text{naive}}}\right) \times 100\%$$

No sophisticated model is selected unless its out-of-sample RMSE strictly beats the Naive Baseline.

### 7.4 Multi-Supplier Selection MILP Extension (Module 07)
When multiple suppliers $s \in S_i$ quote distinct unit purchase costs $c_{i,s}$, fixed order fees $K_{i,s}$, minimum order quantities $\text{MOQ}_{i,s}$, SKU-level capacities $M_{i,s}$, and optional aggregate vendor capacities $\text{Cap}_s$, the optimization generalizes to supplier-indexed integer decisions $q_{i,s,t} \in \mathbb{Z}_{\ge 0}$ and binary order indicators $y_{i,s,t} \in \{0,1\}$:

$$\min \; Z_{\text{MS}} = \sum_{i=1}^{N}\sum_{s \in S_i}\sum_{t=1}^{T} \left( c_{i,s} q_{i,s,t} + K_{i,s} y_{i,s,t} \right) + \sum_{i=1}^{N}\sum_{t=1}^{T} \left( h_i I_{i,t} + p_i u_{i,t} \right)$$

subject to:
1. **Multi-Supplier Inventory Balance:** $I_{i,t} = I_{i,t-1} + \sum_{s \in S_i} q_{i,s,t} - d_{i,t} + u_{i,t}$
2. **Purchasing Budget:** $\sum_{i=1}^{N}\sum_{s \in S_i} c_{i,s} q_{i,s,t} \le B_t$
3. **Storage Capacity:** $\sum_{i=1}^{N} v_i I_{i,t} \le W_t$
4. **Supplier-SKU Linking & Bounds:** $\text{MOQ}_{i,s} y_{i,s,t} \le q_{i,s,t} \le M_{i,s} y_{i,s,t}$
5. **Aggregate Supplier Capacity (optional):** $\sum_{i : s \in S_i} q_{i,s,t} \le \text{Cap}_s$ for each capped vendor $s$ and period $t$.

Every multi-supplier solution is independently audited by a dedicated 8-point pure-NumPy verifier (`verify_multi_supplier_solution`).

### 7.5 Binding Constraint Diagnostics (Modules 07, 08 & 10)
Because integer purchasing quantities create discrete slacks, a constraint is flagged **actively binding** when remaining slack cannot fund or store another marginal unit (or exceeds threshold utilization):
- **Budget binding in period $t$:** $B_t - \sum_i c_i q_{i,t} < \min_{i : c_i > 0} c_i$ or utilization $\ge 99.0\%$.
- **Storage binding in period $t$:** $W_t - \sum_i v_i I_{i,t} < \min_{i : v_i > 0} v_i$ or utilization $\ge 98.0\%$.
- **Supplier Max / MOQ binding at $(i,t)$:** $y_{i,t} = 1$ and $q_{i,t} = M_i$ (or $q_{i,t} = \text{MOQ}_i$).
