# Synthetic Nigerian Retail SME Dataset Documentation

> **Transparency Notice:** All datasets in this directory (`products.csv`, `suppliers.csv`, `demand.csv`, `sample_input.json`) are **synthetic illustrative datasets** generated programmatically via `data/generate_dataset.py` using fixed random seed `42` (`numpy.random.default_rng(42)`). They are **not** presented as empirical business survey records.

## 1. Retail SME Scenario Context

The dataset models a stylized Nigerian neighborhood provisions/grocery SME managing 5 core fast-moving staple SKUs over a 4-week monthly planning cycle ($T = 4$, $P_{\text{days}} = 7$ days/period; configurable up to 52 periods in the web application):

1. `SKU-001` — **Rice (1kg)**
2. `SKU-002` — **Vegetable Oil (1L)**
3. `SKU-003` — **Sugar (1kg)**
4. `SKU-004` — **Milk (400g)**
5. `SKU-005` — **Spaghetti**

Default shared resource limits:
- **Weekly Purchasing Budget ($B_t$):** ₦800,000 per week (₦3,200,000 total over 4 weeks)
- **Shared Storage Capacity ($W_t$):** $1.20\text{ m}^3$ per week

## 2. Parameter Derivation Rules

- **Unit Cost ($c_i$) & Illustrative Retail Price ($r_i$):** Stylized wholesale acquisition costs and neighborhood retail prices in Nigerian Naira (NGN).
- **Unmet-Demand Penalty ($p_i$):** Defined consistently with the profit-maximization equivalence $p_i = r_i + g_i > c_i$ (retail price plus category-specific customer goodwill loss $g_i$, reflecting higher anchor criticality for Rice, Spaghetti, and Milk than substitutable commodity Sugar).
- **Holding Costs ($H_i, h_i$):** Annual holding cost $H_i = \text{rate}_i \times c_i$ (21%–24% annual carrying rate reflecting working-capital financing cost, storage overhead, and shrinkage); weekly holding cost $h_i = H_i \times (7 / 365)$.
- **Weekly Forecast Demand ($d_{i,t}$):** Drawn reproducibly using `seed = 42` around $7 \bar{d}_i \times \text{seasonality}_t$ with seasonality profile `[0.96, 1.00, 1.03, 1.12]` (modeling a Week-4 salary/month-end shopping peak) and rounded to positive integer units.

## 3. Reproducing the Dataset Files

```powershell
python data/generate_dataset.py
```
