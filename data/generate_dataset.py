"""Reproducible synthetic Nigerian retail SME dataset generator (Seed = 42).

Generates:
- data/products.csv              (5 staple SKUs with full math + catalog attributes)
- data/suppliers.csv             (4 synthetic Nigerian wholesale suppliers)
- data/demand.csv                (4-week monthly forecast demand, bit-exact Seed=42)
- data/sales_history.csv         (90-day synthetic historical daily demand, Seed=4201)
- data/supplier_deliveries.csv   (40 synthetic historical delivery logs, Seed=4202)
- data/sample_input.json         (complete API-ready sample bundle)

IMPORTANT: All numeric figures are clearly labeled SYNTHETIC ILLUSTRATIVE NGN
parameters created for reproducible mathematical modeling experiments, NOT empirical
survey data from actual stores.
"""

from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np

SEED = 42
SALES_HISTORY_SEED = 4201
DELIVERY_HISTORY_SEED = 4202

PERIOD_DAYS = 7
DAYS_PER_YEAR = 365.0
NUM_PERIODS = 4
HISTORY_DAYS = 90
DEFAULT_WEEKLY_BUDGET_NGN = 800000.0
DEFAULT_STORAGE_CAPACITY_M3 = 1.20
REFERENCE_ANCHOR_DATE = date(2026, 12, 27)

# Mild weekly seasonality factors across a 4-week monthly retail cycle (Week 4 salary/month-end peak)
SEASONALITY_FACTORS = [0.96, 1.00, 1.03, 1.12]
DAY_OF_WEEK_FACTORS = [0.92, 0.94, 0.96, 0.98, 1.08, 1.18, 0.94]  # Fri/Sat retail peak

SYNTHETIC_SUPPLIERS = [
    {
        "supplier_id": "SUP-LAG-01",
        "business_name": "Mile 12 Staples Wholesale Ltd (Synthetic)",
        "contact_name": "Chinedu Okafor",
        "phone": "+234-803-000-0101",
        "email": "orders@mile12staples.example.ng",
        "address": "Plot 14, Mile 12 Commodity Market, Ketu, Lagos",
        "category": "Grains & Dry Staples",
        "capacity_units": 900,
        "delivery_schedule": "Mon / Wed / Fri",
        "payment_terms": "Net 7 Days / Bank Transfer",
        "is_preferred": True,
    },
    {
        "supplier_id": "SUP-LAG-02",
        "business_name": "Apapa Edible Oils Distributors (Synthetic)",
        "contact_name": "Amina Bello",
        "phone": "+234-809-000-0202",
        "email": "dispatch@apapaoils.example.ng",
        "address": "Warehouse 7, Creek Road Logistics Hub, Apapa, Lagos",
        "category": "Cooking Oils & Condiments",
        "capacity_units": 450,
        "delivery_schedule": "Tue / Fri",
        "payment_terms": "50% Advance / 50% On Delivery",
        "is_preferred": True,
    },
    {
        "supplier_id": "SUP-LAG-03",
        "business_name": "Ikeja Dairy & Provisions Depot (Synthetic)",
        "contact_name": "Tunde Adeyemi",
        "phone": "+234-802-000-0303",
        "email": "sales@ikejadairy.example.ng",
        "address": "22 Oba Akran Avenue, Ikeja, Lagos",
        "category": "Dairy & Beverages",
        "capacity_units": 350,
        "delivery_schedule": "Tue / Thu",
        "payment_terms": "Cash / Instant Transfer on Delivery",
        "is_preferred": False,
    },
    {
        "supplier_id": "SUP-LAG-04",
        "business_name": "Trade Fair Pasta & Dry Goods Hub (Synthetic)",
        "contact_name": "Ngozi Eze",
        "phone": "+234-818-000-0404",
        "email": "wholesale@tradefairpasta.example.ng",
        "address": "Block C, ASPAMDA Trade Fair Complex, Ojo, Lagos",
        "category": "Pasta & Packaged Foods",
        "capacity_units": 800,
        "delivery_schedule": "Daily (Mon - Sat)",
        "payment_terms": "Net 14 Days",
        "is_preferred": True,
    },
]

SYNTHETIC_PRODUCTS = [
    {
        "product_id": "SKU-001",
        "product_name": "Rice (1kg)",
        "barcode": "6151100001015",
        "description": "Long-grain parboiled Nigerian retail rice, 1kg sealed pack.",
        "category": "Grains & Staples",
        "brand": "NaijaGold (Synthetic)",
        "unit_of_measurement": "1kg Pack",
        "unit_cost_ngn": 1450.0,
        "illustrative_retail_price_ngn": 1800.0,
        "avg_daily_demand": 18.0,
        "daily_demand_std": 4.5,
        "initial_inventory": 45,
        "min_inventory": 30,
        "max_inventory": 260,
        "fixed_order_cost_ngn": 5000.0,
        "annual_holding_rate": 0.22,
        "shortage_penalty_ngn": 2400.0,  # retail_price (1800) + traffic-anchor goodwill loss (600)
        "storage_volume_m3": 0.0018,
        "supplier_id": "SUP-LAG-01",
        "supplier_name": "Mile 12 Staples Wholesale Ltd (Synthetic)",
        "lead_time_days": 4.0,
        "lead_time_std_days": 1.0,
        "moq": 40,
        "max_supplier_qty": 300,
        "expiry_offset_days": 240,
    },
    {
        "product_id": "SKU-002",
        "product_name": "Vegetable Oil (1L)",
        "barcode": "6151100002029",
        "description": "Refined cholesterol-free vegetable cooking oil, 1-litre bottle.",
        "category": "Cooking Oils",
        "brand": "SunDrop NG (Synthetic)",
        "unit_of_measurement": "1L Bottle",
        "unit_cost_ngn": 2600.0,
        "illustrative_retail_price_ngn": 3100.0,
        "avg_daily_demand": 11.0,
        "daily_demand_std": 3.0,
        "initial_inventory": 25,
        "min_inventory": 20,
        "max_inventory": 180,
        "fixed_order_cost_ngn": 5500.0,
        "annual_holding_rate": 0.22,
        "shortage_penalty_ngn": 3650.0,  # retail_price (3100) + goodwill loss (550)
        "storage_volume_m3": 0.0015,
        "supplier_id": "SUP-LAG-02",
        "supplier_name": "Apapa Edible Oils Distributors (Synthetic)",
        "lead_time_days": 5.0,
        "lead_time_std_days": 1.5,
        "moq": 24,
        "max_supplier_qty": 200,
        "expiry_offset_days": 180,
    },
    {
        "product_id": "SKU-003",
        "product_name": "Sugar (1kg)",
        "barcode": "6151100003033",
        "description": "Vitamin-A fortified refined granulated white sugar, 1kg pouch.",
        "category": "Sweeteners",
        "brand": "SweetCane NG (Synthetic)",
        "unit_of_measurement": "1kg Pouch",
        "unit_cost_ngn": 1250.0,
        "illustrative_retail_price_ngn": 1450.0,
        "avg_daily_demand": 14.0,
        "daily_demand_std": 3.5,
        "initial_inventory": 35,
        "min_inventory": 22,
        "max_inventory": 220,
        "fixed_order_cost_ngn": 4000.0,
        "annual_holding_rate": 0.22,
        "shortage_penalty_ngn": 1650.0,  # retail_price (1450) + lower commodity goodwill loss (200)
        "storage_volume_m3": 0.0014,
        "supplier_id": "SUP-LAG-01",
        "supplier_name": "Mile 12 Staples Wholesale Ltd (Synthetic)",
        "lead_time_days": 3.0,
        "lead_time_std_days": 0.8,
        "moq": 30,
        "max_supplier_qty": 250,
        "expiry_offset_days": 300,
    },
    {
        "product_id": "SKU-004",
        "product_name": "Milk (400g)",
        "barcode": "6151100004047",
        "description": "Instant full-cream powdered milk refill pouch, 400g.",
        "category": "Dairy & Beverages",
        "brand": "PeakValue NG (Synthetic)",
        "unit_of_measurement": "400g Refill",
        "unit_cost_ngn": 3400.0,
        "illustrative_retail_price_ngn": 4200.0,
        "avg_daily_demand": 8.0,
        "daily_demand_std": 2.4,
        "initial_inventory": 18,
        "min_inventory": 15,
        "max_inventory": 130,
        "fixed_order_cost_ngn": 6000.0,
        "annual_holding_rate": 0.24,
        "shortage_penalty_ngn": 5200.0,  # retail_price (4200) + high family-staple goodwill loss (1000)
        "storage_volume_m3": 0.0022,
        "supplier_id": "SUP-LAG-03",
        "supplier_name": "Ikeja Dairy & Provisions Depot (Synthetic)",
        "lead_time_days": 6.0,
        "lead_time_std_days": 1.5,
        "moq": 18,
        "max_supplier_qty": 150,
        "expiry_offset_days": 22,  # Intentionally near-expiry to demonstrate live expiry alerts
    },
    {
        "product_id": "SKU-005",
        "product_name": "Spaghetti",
        "barcode": "6151100005051",
        "description": "Durum wheat spaghetti pasta, 500g retail pack.",
        "category": "Pasta & Dry Goods",
        "brand": "GoldenStrand NG (Synthetic)",
        "unit_of_measurement": "500g Pack",
        "unit_cost_ngn": 850.0,
        "illustrative_retail_price_ngn": 1050.0,
        "avg_daily_demand": 22.0,
        "daily_demand_std": 5.5,
        "initial_inventory": 55,
        "min_inventory": 35,
        "max_inventory": 310,
        "fixed_order_cost_ngn": 3500.0,
        "annual_holding_rate": 0.21,
        "shortage_penalty_ngn": 1350.0,  # retail_price (1050) + fast-mover goodwill loss (300)
        "storage_volume_m3": 0.0025,
        "supplier_id": "SUP-LAG-04",
        "supplier_name": "Trade Fair Pasta & Dry Goods Hub (Synthetic)",
        "lead_time_days": 3.0,
        "lead_time_std_days": 0.7,
        "moq": 50,
        "max_supplier_qty": 350,
        "expiry_offset_days": 270,
    },
]


def generate_dataset(output_dir: Path | None = None) -> dict:
    out_dir = Path(output_dir) if output_dir is not None else Path(__file__).resolve().parent
    out_dir.mkdir(parents=True, exist_ok=True)

    # IMPORTANT: Primary RNG stream kept bit-identical to original Seed=42 for zero regression!
    rng = np.random.default_rng(SEED)
    rng_sales = np.random.default_rng(SALES_HISTORY_SEED)
    rng_deliv = np.random.default_rng(DELIVERY_HISTORY_SEED)

    sup_map = {s["supplier_id"]: s for s in SYNTHETIC_SUPPLIERS}

    products_rows = []
    suppliers_rows = []
    demand_rows = []
    sales_history_rows = []
    delivery_rows = []
    demand_matrix = {}
    sample_products = []

    for item in SYNTHETIC_PRODUCTS:
        annual_h = round(item["unit_cost_ngn"] * item["annual_holding_rate"], 2)
        period_h = round(annual_h * (PERIOD_DAYS / DAYS_PER_YEAR), 4)
        annual_d = round(item["avg_daily_demand"] * DAYS_PER_YEAR, 1)
        exp_date_str = (REFERENCE_ANCHOR_DATE + timedelta(days=item["expiry_offset_days"])).isoformat()

        products_rows.append(
            {
                "product_id": item["product_id"],
                "product_name": item["product_name"],
                "barcode": item["barcode"],
                "description": item["description"],
                "category": item["category"],
                "brand": item["brand"],
                "unit_of_measurement": item["unit_of_measurement"],
                "unit_cost_ngn": item["unit_cost_ngn"],
                "illustrative_retail_price_ngn": item["illustrative_retail_price_ngn"],
                "avg_daily_demand": item["avg_daily_demand"],
                "daily_demand_std": item["daily_demand_std"],
                "annual_demand": annual_d,
                "initial_inventory": item["initial_inventory"],
                "current_inventory": item["initial_inventory"],
                "min_inventory": item["min_inventory"],
                "max_inventory": item["max_inventory"],
                "fixed_order_cost_ngn": item["fixed_order_cost_ngn"],
                "annual_holding_cost_ngn": annual_h,
                "holding_cost_per_period_ngn": period_h,
                "shortage_penalty_ngn": item["shortage_penalty_ngn"],
                "lead_time_days": item["lead_time_days"],
                "lead_time_std_days": item["lead_time_std_days"],
                "moq": item["moq"],
                "max_supplier_qty": item["max_supplier_qty"],
                "storage_volume_m3": item["storage_volume_m3"],
                "product_status": "active",
                "expiration_date": exp_date_str,
                "location_id": "LOC-MAIN",
                "supplier_id": item["supplier_id"],
                "supplier_name": item["supplier_name"],
                "data_origin": "SYNTHETIC_ILLUSTRATIVE_SEED_42",
            }
        )

        sup_meta = sup_map[item["supplier_id"]]
        suppliers_rows.append(
            {
                "supplier_id": item["supplier_id"],
                "supplier_name": item["supplier_name"],
                "contact_name": sup_meta["contact_name"],
                "phone": sup_meta["phone"],
                "email": sup_meta["email"],
                "address": sup_meta["address"],
                "category": sup_meta["category"],
                "capacity_units": sup_meta["capacity_units"],
                "delivery_schedule": sup_meta["delivery_schedule"],
                "payment_terms": sup_meta["payment_terms"],
                "is_preferred": sup_meta["is_preferred"],
                "product_id": item["product_id"],
                "lead_time_days": item["lead_time_days"],
                "lead_time_std_days": item["lead_time_std_days"],
                "moq": item["moq"],
                "max_supplier_qty": item["max_supplier_qty"],
                "fixed_order_cost_ngn": item["fixed_order_cost_ngn"],
            }
        )

        # Primary 4-week forecast demand (bit-identical to original seed=42)
        weekly_mean = item["avg_daily_demand"] * PERIOD_DAYS
        weekly_std = item["daily_demand_std"] * np.sqrt(PERIOD_DAYS) * 0.45
        sku_demands = []
        for idx_t in range(NUM_PERIODS):
            period_num = idx_t + 1
            mean_t = weekly_mean * SEASONALITY_FACTORS[idx_t]
            sampled = rng.normal(loc=mean_t, scale=weekly_std)
            forecast_int = max(1, int(round(sampled)))
            sku_demands.append(forecast_int)
            demand_rows.append(
                {
                    "product_id": item["product_id"],
                    "product_name": item["product_name"],
                    "period": period_num,
                    "period_label": f"Week {period_num}",
                    "period_days": PERIOD_DAYS,
                    "seasonality_factor": SEASONALITY_FACTORS[idx_t],
                    "forecast_demand": forecast_int,
                    "generation_seed": SEED,
                }
            )
        demand_matrix[item["product_id"]] = sku_demands

        # 90-day synthetic historical daily sales (separate RNG stream, Seed=4201)
        start_day = REFERENCE_ANCHOR_DATE - timedelta(days=HISTORY_DAYS)
        for day_offset in range(HISTORY_DAYS):
            cur_day = start_day + timedelta(days=day_offset)
            dow_factor = DAY_OF_WEEK_FACTORS[cur_day.weekday()]
            trend_factor = 1.0 + 0.06 * ((day_offset / HISTORY_DAYS) - 0.5)
            mu_day = item["avg_daily_demand"] * dow_factor * trend_factor
            draw = int(max(0, round(rng_sales.normal(loc=mu_day, scale=item["daily_demand_std"] * 0.75))))
            sales_history_rows.append(
                {
                    "record_date": cur_day.isoformat(),
                    "product_id": item["product_id"],
                    "product_name": item["product_name"],
                    "location_id": "LOC-MAIN",
                    "actual_demand": draw,
                    "source": "SYNTHETIC_HISTORICAL_SEED_4201",
                }
            )

        # 8 synthetic historical deliveries per SKU (40 total across 4 suppliers, Seed=4202)
        for k_del in range(8):
            order_day = REFERENCE_ANCHOR_DATE - timedelta(days=88 - k_del * 11)
            promised_lt = int(round(item["lead_time_days"]))
            promised_day = order_day + timedelta(days=promised_lt)
            actual_lt = max(1, int(round(rng_deliv.normal(loc=item["lead_time_days"], scale=item["lead_time_std_days"]))))
            delivered_day = order_day + timedelta(days=actual_lt)
            q_ord = int(min(item["max_supplier_qty"], max(item["moq"], round(item["avg_daily_demand"] * 10))))
            short_drop = 0 if rng_deliv.random() > 0.18 else int(rng_deliv.integers(1, max(2, int(q_ord * 0.08))))
            q_del = max(0, q_ord - short_drop)
            price_drift = 1.0 + 0.025 * (k_del / 7.0) + float(rng_deliv.normal(0.0, 0.015))
            u_price = round(item["unit_cost_ngn"] * price_drift, 2)
            delivery_rows.append(
                {
                    "delivery_id": f"DEL-{item['product_id'][-3:]}-{k_del + 1:02d}",
                    "supplier_id": item["supplier_id"],
                    "product_id": item["product_id"],
                    "ordered_date": order_day.isoformat(),
                    "promised_date": promised_day.isoformat(),
                    "delivered_date": delivered_day.isoformat(),
                    "qty_ordered": q_ord,
                    "qty_delivered": q_del,
                    "unit_price_ngn": u_price,
                    "notes": "Synthetic historical replenishment record (Seed=4202)",
                }
            )

        sample_products.append(
            {
                "product_id": item["product_id"],
                "product_name": item["product_name"],
                "barcode": item["barcode"],
                "description": item["description"],
                "category": item["category"],
                "brand": item["brand"],
                "unit_of_measurement": item["unit_of_measurement"],
                "image_url": "",
                "unit_cost": item["unit_cost_ngn"],
                "retail_price": item["illustrative_retail_price_ngn"],
                "avg_daily_demand": item["avg_daily_demand"],
                "daily_demand_std": item["daily_demand_std"],
                "annual_demand": annual_d,
                "initial_inventory": item["initial_inventory"],
                "current_inventory": item["initial_inventory"],
                "min_inventory": item["min_inventory"],
                "max_inventory": item["max_inventory"],
                "fixed_order_cost": item["fixed_order_cost_ngn"],
                "annual_holding_cost": annual_h,
                "holding_cost_per_period": period_h,
                "shortage_penalty": item["shortage_penalty_ngn"],
                "lead_time_days": item["lead_time_days"],
                "lead_time_std": item["lead_time_std_days"],
                "moq": item["moq"],
                "max_supplier_qty": item["max_supplier_qty"],
                "storage_volume": item["storage_volume_m3"],
                "product_status": "active",
                "expiration_date": exp_date_str,
                "location_id": "LOC-MAIN",
                "supplier_id": item["supplier_id"],
                "supplier_name": item["supplier_name"],
            }
        )

    def _write_csv(filename: str, rows: list[dict]) -> None:
        with (out_dir / filename).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    _write_csv("products.csv", products_rows)
    _write_csv("suppliers.csv", suppliers_rows)
    _write_csv("demand.csv", demand_rows)
    _write_csv("sales_history.csv", sales_history_rows)
    _write_csv("supplier_deliveries.csv", delivery_rows)

    sample_payload = {
        "dataset_notice": (
            "SYNTHETIC ILLUSTRATIVE DATASET (Seed=42) for a stylized Nigerian retail SME in NGN. "
            "Not empirical business survey data."
        ),
        "period_days": PERIOD_DAYS,
        "periods": list(range(1, NUM_PERIODS + 1)),
        "budgets": [DEFAULT_WEEKLY_BUDGET_NGN for _ in range(NUM_PERIODS)],
        "storage_capacities": [DEFAULT_STORAGE_CAPACITY_M3 for _ in range(NUM_PERIODS)],
        "products": sample_products,
        "suppliers": SYNTHETIC_SUPPLIERS,
        "demand_matrix": demand_matrix,
    }
    with (out_dir / "sample_input.json").open("w", encoding="utf-8") as fh:
        json.dump(sample_payload, fh, indent=2)

    return sample_payload


if __name__ == "__main__":
    payload = generate_dataset()
    print("Generated synthetic Nigerian SME dataset (seed=42, sales=4201, deliveries=4202) successfully.")
    for pid, vals in payload["demand_matrix"].items():
        print(f"  {pid}: weekly forecast demands = {vals} (sum={sum(vals)})")
