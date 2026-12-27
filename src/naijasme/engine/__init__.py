"""Pure mathematical optimization, simulation, and verification engine (framework-independent)."""

from naijasme.engine.baseline import (
    build_three_way_policy_comparison,
    compare_optimized_vs_baseline,
    compute_baseline_policy_parameters,
    simulate_baseline_policy,
    simulate_rop_order_up_to_baseline,
)
from naijasme.engine.calculators import CALCULATOR_REGISTRY, run_calculator
from naijasme.engine.capital_financial import analyze_capital_allocation, analyze_financial_performance
from naijasme.engine.data_loader import (
    build_problem_from_dict,
    export_products_to_csv,
    load_sample_dataset,
    load_sample_sales_history,
    load_sample_supplier_deliveries,
    parse_products_csv_bytes,
    parse_sales_history_csv_bytes,
)
from naijasme.engine.eoq import calculate_eoq
from naijasme.engine.forecasting import (
    aggregate_demand_series,
    compute_descriptive_stats,
    evaluate_forecast_errors,
    run_demand_forecast,
)
from naijasme.engine.metrics import compare_policy_metrics, compute_inventory_metrics, safe_policy_diff, safe_ratio
from naijasme.engine.milp_optimizer import (
    ArrivalTimingConfig,
    OptimizationProblem,
    ProductSpec,
    analyze_binding_constraints,
    solve_inventory_milp,
)
from naijasme.engine.monte_carlo import run_monte_carlo_evaluation
from naijasme.engine.multi_supplier_milp import (
    MultiSupplierProblem,
    SupplierQuote,
    build_default_multi_supplier_quotes,
    solve_multi_supplier_milp,
    verify_multi_supplier_solution,
)
from naijasme.engine.reorder_point import calculate_reorder_point
from naijasme.engine.safety_stock import calculate_safety_stock
from naijasme.engine.scenarios import (
    PREDEFINED_SCENARIO_CATALOG,
    build_side_by_side_scenario_comparison,
    clone_and_modify_problem,
    run_default_scenarios,
    run_single_scenario,
)
from naijasme.engine.sensitivity import (
    SUPPORTED_SENSITIVITY_PARAMETERS,
    run_multi_parameter_sensitivity,
    run_one_way_sensitivity,
    run_tornado_analysis,
    run_two_way_sensitivity,
)
from naijasme.engine.stock_classification import classify_catalog, classify_product_stock
from naijasme.engine.supplier_analytics import compare_suppliers_overview, compute_supplier_analytics
from naijasme.engine.verifier import VerificationCheck, VerificationReport, verify_solution

__all__ = [
    "ArrivalTimingConfig",
    "CALCULATOR_REGISTRY",
    "MultiSupplierProblem",
    "OptimizationProblem",
    "PREDEFINED_SCENARIO_CATALOG",
    "ProductSpec",
    "SUPPORTED_SENSITIVITY_PARAMETERS",
    "SupplierQuote",
    "VerificationCheck",
    "VerificationReport",
    "aggregate_demand_series",
    "analyze_binding_constraints",
    "analyze_capital_allocation",
    "analyze_financial_performance",
    "build_default_multi_supplier_quotes",
    "build_problem_from_dict",
    "build_side_by_side_scenario_comparison",
    "build_three_way_policy_comparison",
    "calculate_eoq",
    "calculate_reorder_point",
    "calculate_safety_stock",
    "classify_catalog",
    "classify_product_stock",
    "clone_and_modify_problem",
    "compare_optimized_vs_baseline",
    "compare_policy_metrics",
    "compare_suppliers_overview",
    "compute_baseline_policy_parameters",
    "compute_descriptive_stats",
    "compute_inventory_metrics",
    "compute_supplier_analytics",
    "evaluate_forecast_errors",
    "export_products_to_csv",
    "load_sample_dataset",
    "load_sample_sales_history",
    "load_sample_supplier_deliveries",
    "parse_products_csv_bytes",
    "parse_sales_history_csv_bytes",
    "run_calculator",
    "run_default_scenarios",
    "run_demand_forecast",
    "run_monte_carlo_evaluation",
    "run_multi_parameter_sensitivity",
    "run_one_way_sensitivity",
    "run_single_scenario",
    "run_tornado_analysis",
    "run_two_way_sensitivity",
    "safe_policy_diff",
    "safe_ratio",
    "simulate_baseline_policy",
    "simulate_rop_order_up_to_baseline",
    "solve_inventory_milp",
    "solve_multi_supplier_milp",
    "verify_multi_supplier_solution",
    "verify_solution",
]
