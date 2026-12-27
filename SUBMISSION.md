# NaijaSME Optimizer — Submission Summary

**Mathematical Decision Intelligence for Small Business Inventory Optimization**
*Make Every Naira Count. Optimize Every Decision.*

- **Track:** Optimization & Decision Science
- **Entrant:** Solo
- **Source code (public, no access request needed):** https://github.com/DevFuel01/naijasme-optimizer
- **Software:** Python 3.11+ (tested on 3.14.0), NumPy 2.4.2, SciPy 1.17.0 (HiGHS MILP solver), Pandas 3.1.1. All free and open source.
- **Random seed:** 42 (NumPy PCG64) for the dataset and all Monte Carlo runs.

---

## 1. The decision this model informs

**Decision:** *How many units of each product should a Nigerian small shop buy in each of the next four weeks, given a fixed weekly cash budget, limited storage space and supplier minimum/maximum order sizes?*

The shop owner faces a trade-off. Buying too much ties up scarce cash and storage; buying too little causes stockouts and lost customers. Products also compete for the same budget: every Naira spent on rice cannot be spent on milk.

**Objective:** minimize total inventory-related cost over the 4-week horizon (purchase cost + fixed ordering cost + holding cost + shortage penalty).

**Constraints:** weekly purchasing budget, shared storage volume, supplier maximum order quantity, minimum order quantity (MOQ), inventory balance, integer units, and unmet demand cannot exceed demand.

**One result that matters:** On the synthetic 5-product, 4-week test shop, the optimized plan costs **NGN 3,180,827**, against **NGN 3,925,511** for a standard reorder policy (EOQ + reorder point, checked weekly). That saves **NGN 744,684 (18.97%)** and raises the fill rate from **81.18% to 100%**, while spending **NGN 95,600 less** on purchases. The solver proved the plan optimal (MIP gap 1.9 × 10^-7).

---

## 2. Mathematical model

### 2.1 Indices, decision variables and units

| Symbol | Meaning | Unit | Domain |
|---|---|---|---|
| i | Product (5 products) | — | 1..5 |
| t | Week (planning period) | — | 1..4 |
| q[i,t] | Units purchased of product i in week t | units | integer, 0..M[i] |
| I[i,t] | Ending inventory of product i at end of week t | units | integer, ≥ 0 |
| u[i,t] | Unmet demand (lost sales) | units | 0..d[i,t] |
| y[i,t] | 1 if an order for product i is placed in week t | binary | {0, 1} |

### 2.2 Parameters

| Symbol | Meaning | Unit |
|---|---|---|
| c[i] | Unit purchase cost | NGN/unit |
| K[i] | Fixed cost per order placed | NGN/order |
| h[i] | Holding cost per unit per week | NGN/unit/week |
| p[i] | Shortage penalty per unit of unmet demand (lost revenue + goodwill) | NGN/unit |
| d[i,t] | Forecast demand | units/week |
| B[t] | Purchasing budget | NGN/week |
| v[i] | Storage volume per unit | m³/unit |
| W[t] | Storage capacity | m³ |
| M[i], MOQ[i] | Supplier maximum and minimum order quantity | units/order |
| I0[i] | Initial inventory | units |

### 2.3 Objective function

```
minimize  Z = SUM over i,t of ( c[i]*q[i,t] + K[i]*y[i,t] + h[i]*I[i,t] + p[i]*u[i,t] )
```

Every term is in NGN, so Z is the total inventory-related cost in NGN over the horizon.

### 2.4 Constraints

```
(1) Inventory balance   I[i,t] = I[i,t-1] + q[i,t] - d[i,t] + u[i,t]      (I[i,0] = I0[i])
(2) Budget              SUM_i c[i]*q[i,t] <= B[t]                          for every week t
(3) Storage             SUM_i v[i]*I[i,t] <= W[t]                          for every week t
(4) Supplier maximum    q[i,t] <= M[i]*y[i,t]
(5) Minimum order       q[i,t] >= MOQ[i]*y[i,t]
(6) Domains             q, I integer >= 0;  y binary
(7) Unmet-demand bound  0 <= u[i,t] <= d[i,t]
```

**Why these equations:** (1) is conservation of units: stock carried in + units bought − units demanded + units not served = stock carried out. Adding u[i,t] keeps the model feasible when cash is short and turns shortages into an explicit, priced decision. (4) and (5) link the order quantity to the binary order decision, so the fixed cost K[i] is paid only when an order is actually placed. The supplier cap M[i] doubles as a tight, physically meaningful "big-M", so no arbitrary large constant is needed.

**Why a MILP fits this question:** order sizes are whole units, ordering has a fixed cost (an on/off decision), and the budget and storage limits couple all products together. Item-by-item rules such as EOQ cannot see that coupling; an integer program can, and the solver (HiGHS via `scipy.optimize.milp`) can prove the plan is globally optimal rather than just "good".

### 2.5 Key assumptions

1. Demand forecasts d[i,t] are treated as known inside the optimizer (deterministic). Uncertainty is evaluated afterwards with Monte Carlo (Section 5.3).
2. Units ordered in week t arrive in week t. Supplier lead time is handled separately through safety stock and reorder points; a buffered variant tests longer lead times (Section 6.4).
3. Unmet demand is lost, not backordered, and costs p[i] per unit. p[i] is set above the retail price to represent lost revenue plus customer goodwill.
4. All costs are linear and constant over the 4 weeks (no inflation, no quantity discounts).
5. Products are non-perishable within the horizon and stored in one location.

### 2.6 Supporting formulas (used by the baseline and the safety-stock analysis)

```
EOQ          Q* = sqrt(2*D*S / H)            D = annual demand (units/yr), S = cost per order (NGN), H = holding cost (NGN/unit/yr)
Safety stock SS = z * sigma_d * sqrt(L)      z = standard normal quantile of the service level, sigma_d = daily demand std dev, L = lead time (days)
Reorder pt.  ROP = d_bar * L + SS            d_bar = average daily demand (units/day)
Fill rate    = units fulfilled / units demanded x 100%
```

---

## 3. Inputs (synthetic, clearly labeled)

All data is **synthetic and illustrative**, generated by `data/generate_dataset.py` with seed 42. It is not survey data. Files: `data/products.csv`, `data/demand.csv`, `data/suppliers.csv`, `data/sample_input.json`.

| Product | Unit cost c (NGN) | Penalty p (NGN) | p / c | Avg daily demand | Order cost K (NGN) | MOQ | Max qty |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rice (1kg) | 1,450 | 2,400 | 1.66 | 18.0 | 5,000 | 40 | 300 |
| Vegetable Oil (1L) | 2,600 | 3,650 | 1.40 | 11.0 | 5,500 | 24 | 200 |
| Sugar (1kg) | 1,250 | 1,650 | 1.32 | 14.0 | 4,000 | 30 | 250 |
| Milk (400g) | 3,400 | 5,200 | 1.53 | 8.0 | 6,000 | 18 | 150 |
| Spaghetti | 850 | 1,350 | 1.59 | 22.0 | 3,500 | 50 | 350 |

Weekly budget B = NGN 800,000; storage W = 1.20 m³; 4 weekly periods; total forecast demand over the horizon = 2,099 units; initial stock = 178 units.

---

## 4. Result

### 4.1 Optimized plan vs. standard reorder policy (same data, same constraints)

| Metric | Optimized (MILP) | Baseline (s, Q) | Difference |
|---|---:|---:|---:|
| **Total inventory cost Z** | **NGN 3,180,827** | NGN 3,925,511 | **−NGN 744,684 (−18.97%)** |
| Purchase spending | NGN 3,102,000 | NGN 3,197,600 | −NGN 95,600 |
| Fixed ordering cost | NGN 75,500 | NGN 44,000 | +NGN 31,500 |
| Holding cost | NGN 3,327 | NGN 10,161 | −NGN 6,834 |
| Shortage penalty | NGN 0 | NGN 673,750 | −NGN 673,750 |
| **Fill rate** | **100.00%** | 81.18% | +18.82 points |
| Stockout units | 0 | 395 | −395 |
| Budget utilization | 96.94% | 99.93% | −2.99 points |

### 4.2 Recommended weekly purchases (units)

| Product | Week 1 | Week 2 | Week 3 | Week 4 |
|---|---:|---:|---:|---:|
| Rice (1kg) | 198 | 0 | 134 | 146 |
| Vegetable Oil (1L) | 42 | 152 | 0 | 85 |
| Sugar (1kg) | 153 | 0 | 105 | 113 |
| Milk (400g) | 36 | 59 | 119 | 0 |
| Spaghetti | 95 | 230 | 82 | 172 |

### 4.3 Why the model produces this result

The baseline treats each product on its own: when a product hits its reorder point, it orders a full EOQ-sized batch. Several products trigger in the same week, the budget runs out, and the products left over run short (395 units lost). The MILP sees all products and weeks at once, so it **staggers** purchases: Rice and Sugar are bought early in Week 1, Oil and Spaghetti mostly in Week 2, and Milk in Week 3. No single week's budget is overloaded. It accepts NGN 31,500 more in ordering cost (16 smaller orders instead of fewer large ones) to avoid NGN 673,750 of shortages.

**Honest reading of the saving:** about 90% of the saving (NGN 673,750 of NGN 744,684) comes from avoided shortage penalties, which depend on the assumed value of p. In pure cash terms the plan buys NGN 95,600 less stock and still serves 395 more customer units. Section 6.3 tests how much the conclusion depends on p.

---

## 5. Validation

### 5.1 Known cases with hand-derived answers

| Check | Known answer | Model output |
|---|---|---|
| EOQ, D = 2,000, S = 4,000, H = 400 | Q* = 200; ordering cost = holding cost = NGN 40,000 | 200.0000; equal to machine precision |
| EOQ integer rounding, D = 10,000, S = 5,000, H = 250 | Q* = 632.46 → best integer 632 (not 633) | 632 |
| 1 product, 3 weeks, budgets [5,000, 0, 1,000] | Z* = NGN 13,700; buy [50, 0, 10]; 15 units unmet | Z* = 13,700.00 |
| 2 products, NGN 16,000 budget, buy best value per Naira first | q* = [10, 3], Z* = NGN 37,000 | q* = [10, 3], Z* = 37,000.00 |
| Infeasible case (initial stock exceeds storage) | Must report "infeasible", never "optimal" | Status = infeasible |

### 5.2 Independent verification and a mathematical bound

- Every solution is re-checked by a separate NumPy routine (8 checks: solver status, objective recomputation, inventory balance, budget, storage, supplier max and MOQ, integrality, variable bounds). All 8 pass, for example objective discrepancy 4.7 × 10^-10 and inventory balance residual 1.1 × 10^-13.
- **Bound:** the baseline plan satisfies the same constraints, so a proven-optimal MILP must cost no more than the baseline. This holds in every scenario and every sensitivity level below.

### 5.3 Out-of-sample test under uncertain demand (Monte Carlo)

The MILP plans using forecast demand. To test that plan against reality, both policies were run on **1,000 random demand paths** (seed 42), using the **same** random path for both in each run (Common Random Numbers).

| Metric (1,000 runs) | MILP plan | Baseline |
|---|---:|---:|
| Mean total cost | NGN 3,313,538 | NGN 3,971,364 |
| 5th–95th percentile cost | 3,213,963 – 3,448,869 | 3,844,586 – 4,112,603 |
| Mean fill rate | 97.47% | 80.69% |
| Runs where MILP is cheaper | **100%** | — |

Result: the plan remains cheaper in every simulated run (mean paired saving NGN 657,826). A Poisson demand model gives the same conclusion (MILP cheaper in 100% of runs). However, the MILP's fill rate drops from 100% (on forecast) to 97.47%, because the plan ends each week with almost no spare stock. That is a real weakness, discussed in Section 7.

---

## 6. Sensitivity analysis: does the recommendation still hold?

Each experiment re-solves the full MILP and re-runs the baseline at each level. Every solve was proven optimal and passed all 8 verification checks.

### 6.1 Purchasing budget (the most important constraint for an SME)

| Budget | MILP cost | MILP fill | Baseline cost | Baseline fill | MILP saving |
|---|---:|---:|---:|---:|---:|
| 0.60× (−40%) | 3,599,384 | 69.03% | 4,069,268 | 46.78% | 469,883 |
| 0.70× (−30%) | 3,466,860 | 74.99% | 4,061,188 | 51.74% | 594,328 |
| 0.80× (−20%) | 3,349,053 | 81.66% | 4,033,721 | 62.93% | 684,667 |
| 0.90× (−10%) | 3,245,329 | 91.71% | 4,060,199 | 70.51% | 814,870 |
| 1.00× | 3,180,827 | 100.00% | 3,925,511 | 81.18% | 744,684 |
| 1.25× (+25%) | 3,165,303 | 100.00% | 4,314,120 | 87.90% | 1,148,817 |

**Interpretation:** the recommendation to use the joint plan **holds at every budget level tested.** What changes is *which* products get the cash. As the budget shrinks, the optimizer drops products in order of value per Naira: at −20% Sugar falls to 31 units (from 371); at −40% both Sugar and Oil are cut to zero, while Rice, Milk and Spaghetti stay fully funded. This follows the shortage-saving-per-Naira ratio (p − c)/c, where Sugar (0.32) and Oil (0.40) are the lowest.

### 6.2 Demand level

Demand from 0.70× to 1.30× of forecast moves MILP cost from NGN 2.14M to 4.50M, the largest effect of any parameter. The MILP beats the baseline at every level (savings NGN 540k–1.13M). Above +10% demand the budget binds and the MILP again sacrifices Sugar first (0 units bought at +20% and +30%).

### 6.3 Shortage penalty: where the recommendation changes

| Penalty level | MILP fill | Units bought | What happens |
|---|---:|---:|---|
| 0.60× | 8.48% | 0 | Every product has p < c, so buying costs more than the penalty it avoids. The optimizer buys **nothing**. |
| 0.75× | 79.94% | 1,500 | Sugar has p/c = 0.99 < 1 and is dropped; the others are bought |
| 0.90× – 1.50× | 100% | 1,921 | Plan unchanged; only the baseline cost changes |

This threshold can be derived by hand: a unit is worth buying only if p[i] > c[i] (plus its share of order and holding cost). The solver reproduces the hand-derived threshold exactly, which is further evidence the model is correct. It also shows **when the model would mislead** (Section 7).

### 6.4 Holding cost and lead time

- Holding cost from 0.5× to 3× changes total cost by only NGN 8,259; the purchase plan is identical. The decision is **not** sensitive to holding cost here, because the plan carries very little stock.
- Lead time +50%: the basic MILP is unchanged by design (same-week delivery assumption), but safety stock rises by about 60 units. Requiring that safety stock as a minimum ending inventory (buffered variant) raises cost to NGN 3,645,110 and lowers fill rate to 89.80% within the same budget. This is the cash cost of protecting against slower suppliers.

---

## 7. Recommendation, trade-off and limitations

### 7.1 Recommendation

For the test shop: **adopt the jointly optimized weekly purchase schedule in Section 4.2 instead of reordering each product separately.** It costs less, uses slightly less cash and serves all forecast demand. When cash is cut, keep Rice, Milk and Spaghetti fully stocked and reduce Sugar first, then Vegetable Oil.

### 7.2 The trade-off

The optimized plan places more, smaller orders (16 orders, +NGN 31,500 in ordering cost) and carries almost no stock between weeks. In return it avoids NGN 673,750 of shortages. The price of this lean plan is fragility: under random demand its fill rate falls to 97.5%.

### 7.3 When the recommendation would change

1. **Shortage penalty below unit cost** (p < c): the model recommends not stocking that product at all.
2. **Budget cuts:** the product mix changes (Sugar first, then Oil), although the joint plan still beats the baseline.
3. **Slow or unreliable suppliers:** use the buffered variant with safety stock; expect about 10 points lower fill rate within the same budget.
4. **Highly variable demand:** add safety-stock buffers, because the lean plan's fill rate drops when demand deviates from forecast.

### 7.4 Limitations and when the model would mislead

- **Forecast dependence:** the optimizer trusts the forecast. If demand is systematically higher than forecast, the plan under-buys and the 100% fill rate will not happen.
- **Penalty calibration:** results depend on p, which is hard to measure (lost profit + goodwill). Setting p below unit cost makes the model recommend stocking nothing, which would be clearly wrong for a real shop.
- **Same-week delivery:** the core MILP does not schedule deliveries over lead time. With multi-week supplier delays, the basic plan overstates service.
- **Synthetic data:** the numbers come from an illustrative dataset, not a real business. The *method* and the *direction* of the findings transfer; the exact Naira amounts do not.
- **Not modeled:** inflation, quantity discounts, perishability, substitution between products, and reinvesting sales revenue into next week's budget.

---

## 8. Reproduce one reported output (about 2 minutes)

```
pip install -r requirements.txt
python scripts/run_optimization.py
```

Expected console output:

```
[MILP] Status=optimal | Optimal=True | Verified=True | Total Cost=NGN 3,180,827.15 | Fill Rate=100.00%
MILP reduces total inventory cost by NGN 744,684.24 (18.97%) vs baseline.
Fill rate change: +18.82 percentage points (81.18% baseline -> 100.00% MILP).
```

Other reproduction commands (all write to `outputs/`):

| Experiment | Command |
|---|---|
| Full validation suite (76 tests) | python scripts/run_validation.py |
| Baseline policy | python scripts/run_baseline.py |
| Scenarios | python scripts/run_scenarios.py |
| Sensitivity sweeps | python scripts/run_sensitivity.py |
| Monte Carlo (1,000 runs, seed 42) | python scripts/run_monte_carlo.py |
| Regenerate dataset (seed 42) | python data/generate_dataset.py |
| Web app (optional) | python run_server.py, then open http://127.0.0.1:8000 |

Solve time varies by machine; every cost, quantity and fill-rate figure is deterministic.

---

## 9. Credits and AI assistance disclosure

**Credits.** Solo entrant; no teammates. Data is fully synthetic (seed 42); no private data. Methods: EOQ (Harris, 1913); safety stock and reorder point (Silver, Pyke & Thomas, 2016); MILP lot sizing (Pochet & Wolsey, 2006); Monte Carlo with Common Random Numbers (Law, 2015). Software: SciPy / HiGHS (Huangfu & Hall, 2018), NumPy, Pandas, FastAPI, Pydantic, Pytest, fpdf2, Chart.js, KaTeX (all open source). Full references: `research/methodology.md`, Section 9.

**AI assistance (substantive).**

- **Tool:** Google Antigravity, an agentic AI coding assistant, using Google Gemini and Anthropic Claude models.
- **What it produced:** most of the Python code (mathematical engine, baseline, simulation, verifier), the web interface, the 76 automated tests, the synthetic dataset generator, and first drafts of the documentation including this summary.
- **What the author did:** chose the problem, track and decision; wrote the full specification the AI worked from (variables, objective, constraints, required validation tests, honesty rules); directed and reviewed each phase; ran the software and tests; and reviewed outputs before submission.
- **How it was checked:** (1) hand-derived known cases that the code must match exactly (Section 5.1); (2) an independent verifier that recomputes the objective and every constraint; (3) the bound Z*(MILP) ≤ Z(baseline) in every experiment; (4) the hand-derived p = c threshold reproduced by the solver (Section 6.3); (5) 76 automated tests including regression against stored outputs; (6) every reported number copied from script-generated output files, not typed from memory.

Full disclosure: `research/methodology.md`, Section 10.
