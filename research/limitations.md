# Methodological Limitations and Scope Boundaries — NaijaSME Optimizer

Honest scientific modeling requires explicitly identifying what the mathematical model does **not** capture and how those limitations affect operational interpretation.

---

## 1. Deterministic Forecast Demand Inside the MILP

The MILP (Module D) optimizes purchasing decisions against deterministic point forecasts $d_{i,t}$. Although Monte Carlo simulation (Module 8) evaluates how well the resulting deterministic plan performs under uncertain realized demand, the optimizer itself does **not** solve a two-stage stochastic program or robust optimization problem. Consequently:

- The MILP does not automatically hedge against upward demand surprises unless safety stock buffers or scenario stress-testing are consulted alongside the plan.
- Under highly volatile demand, an open-loop deterministic schedule can suffer higher stockouts than an adaptive or stochastic policy; the Monte Carlo Laboratory quantifies this exact gap honestly rather than hiding it.

## 2. Classical EOQ Idealizations

Module A (EOQ) assumes constant continuous demand, zero stockouts, constant unit prices, and zero capital or storage constraints. In practice, Nigerian retail SMEs face inflationary price changes, bulk supplier tier discounts, shared cash constraints, and discrete packaging (cartons/bags). EOQ is therefore presented strictly as a classical single-item benchmark—not a stand-alone multi-product purchasing prescription.

## 3. Demand Distribution Simplifications

- Modules B and C assume lead-time demand is approximately normally distributed with independent daily demand increments. For low-volume SKUs or sudden festive spikes (e.g., Sallah, Christmas, back-to-school weeks), normality can underestimate upper tail risk.
- Monte Carlo simulations assume independent demand realizations across products and periods (no cross-product substitution such as customers buying Spaghetti when Rice is out of stock, and no cross-period demand autocorrelation).

## 4. Supplier Lead-Time Modeling and Absence of Pipeline Scheduling in v1

In version 1, the MILP models $q_{i,t}$ as replenishment received within period $t$, while supplier lead time $L_i$ is modeled operationally through Reorder Point (Module B) and Safety Stock (Module C). Multi-period in-transit pipeline delivery lags ($q_{i,t-\ell_i}$) and stochastic delivery delays are not directly scheduled inside the v1 MILP constraints. Although the software architecture includes `ArrivalTimingConfig` hooks for future pipeline lags, operational users facing long or erratic lead times ($L_i > P_{\text{days}}$) must combine MILP quantities with Module B reorder triggers.

## 5. Fixed Linear Shortage Penalties and Cost Structure

- Unmet-demand penalties $p_i$ are modeled as constant per-unit linear costs. In reality, repeated stockouts of staple items (e.g., Rice or Milk) can cause nonlinear customer churn (permanent loss of a regular buyer).
- Fixed ordering costs $K_i$ are charged per SKU ordered rather than modeling joint multi-SKU transport consolidation (where ordering Rice and Sugar from the same wholesale market shares one delivery van fee).
- Inflationary supplier price increases, foreign-exchange volatility, supplier trade credit (buy-now-pay-later), and cash rollover from sales revenue into next-period budgets are excluded from the v1 linear formulation.

## 6. Synthetic Dataset Limitations

All datasets included in `data/` (`products.csv`, `demand.csv`, `suppliers.csv`) are **synthetic illustrative Nigerian retail SME datasets** generated via a documented fixed-seed procedure (`seed = 42`). They demonstrate mathematical correctness and realistic Nigerian market orders of magnitude, but do **not** constitute empirical survey evidence from live retail stores. Real-world deployment requires calibrating demand forecasts, holding rates, and shortage penalties from actual POS/sales ledgers.

## 7. Single-Location, Non-Perishable Scope

The model assumes a single storage location and non-perishable packaged staples over a 6-week planning horizon. Extending the engine to perishable fresh produce (tomatoes, meat, dairy) would require age-indexed inventory variables and spoilage constraints.
