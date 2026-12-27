# NaijaSME Optimizer — Application Screenshots

Full-page captures of every module, rendered from the live application (`python run_server.py`) using the default synthetic seed = 42 dataset. All figures shown are computed live by the mathematical engine; nothing is mocked.

| File | Module |
|---|---|
| `00_platform_overview.png` | Landing page / Platform Overview |
| `01_executive_dashboard.png` | 01 Executive Dashboard |
| `02_business_profile.png` | 02 Business Profile & Settings |
| `03_product_inventory.png` | 03 Product & Inventory Management |
| `04_supplier_management.png` | 04 Supplier Management |
| `05_demand_forecasting.png` | 05 Demand Forecasting |
| `06_mathematical_calculator.png` | 06 Mathematical Calculator (13 calculators) |
| `07_optimization_engine.png` | 07 Inventory Optimization Engine (MILP) |
| `08_capital_allocation.png` | 08 Capital Allocation |
| `09_scenario_laboratory.png` | 09 Scenario Laboratory |
| `10_sensitivity_analysis.png` | 10 Sensitivity Analysis |
| `11_monte_carlo_simulation.png` | 11 Monte Carlo Simulation (1,000 runs, seed 42) |
| `12_baseline_comparison.png` | 12 Baseline Comparison |
| `13_inventory_monitoring.png` | 13 Inventory Monitoring |
| `14_cost_financial_analysis.png` | 14 Cost & Financial Analysis |
| `15_validation_center.png` | 15 Mathematical Validation Center |
| `16_research_methodology.png` | 16 Research & Methodology Center |
| `17_reports_exports.png` | 17 Reports & Exports (14 reports × PDF/XLSX/CSV/JSON) |
| `18_data_management.png` | 18 Data Management |
| `19_user_access_management.png` | 19 User & Access Management |
| `20_system_administration.png` | 20 System Administration |

## Regenerate

With the server running on `http://127.0.0.1:8000`:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\capture_screenshots.ps1
```

The script uses an isolated headless Chrome/Edge profile (1440 px wide).
