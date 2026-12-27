"""Strict Pydantic v2 schemas for API request validation and structured JSON responses."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from naijasme.config import (
    DEFAULT_MONTE_CARLO_RUNS,
    DEFAULT_PERIOD_DAYS,
    DEFAULT_SEED,
    DEFAULT_SERVICE_LEVEL,
    DEFAULT_SOLVER_TIME_LIMIT_SEC,
    MAX_MONTE_CARLO_RUNS,
    MAX_PERIODS_ALLOWED,
    MAX_PRODUCTS_ALLOWED,
    MAX_SERVICE_LEVEL,
    MAX_SOLVER_TIME_LIMIT_SEC,
    MIN_SERVICE_LEVEL,
)


class EOQRequest(BaseModel):
    annual_demand: float = Field(..., ge=0.0, description="Annual demand D (units/year)")
    ordering_cost: float = Field(..., ge=0.0, description="Fixed ordering cost S (NGN/order)")
    holding_cost: float = Field(..., gt=0.0, description="Annual holding cost H (NGN/unit/year)")


class SafetyStockRequest(BaseModel):
    daily_demand_std: float = Field(..., ge=0.0, description="Daily demand standard deviation sigma_d")
    lead_time_days: float = Field(..., ge=0.0, description="Mean supplier lead time L (days)")
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL,
        ge=MIN_SERVICE_LEVEL,
        le=MAX_SERVICE_LEVEL,
        description="Target Cycle Service Level alpha in [0.5, 0.9999]",
    )
    avg_daily_demand: float | None = Field(
        default=None, ge=0.0, description="Average daily demand d (required when lead_time_std > 0)"
    )
    lead_time_std: float | None = Field(
        default=None, ge=0.0, description="Optional supplier lead-time standard deviation sigma_L (days)"
    )

    @model_validator(mode="after")
    def validate_variable_lt_requirements(self) -> "SafetyStockRequest":
        if self.lead_time_std is not None and self.lead_time_std > 0.0 and self.avg_daily_demand is None:
            raise ValueError(
                "avg_daily_demand (d) must be provided when lead_time_std (sigma_L) > 0."
            )
        return self


class ReorderPointRequest(BaseModel):
    avg_daily_demand: float = Field(..., ge=0.0, description="Average daily demand d (units/day)")
    lead_time_days: float = Field(..., ge=0.0, description="Mean supplier lead time L (days)")
    daily_demand_std: float = Field(default=0.0, ge=0.0, description="Daily demand std dev sigma_d")
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL,
        ge=MIN_SERVICE_LEVEL,
        le=MAX_SERVICE_LEVEL,
        description="Target Cycle Service Level alpha",
    )
    lead_time_std: float | None = Field(
        default=None, ge=0.0, description="Optional lead-time std dev sigma_L (days)"
    )


class ProductPayload(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    product_name: str = Field(..., min_length=1, max_length=120)
    barcode: str = Field(default="", max_length=64)
    description: str = Field(default="", max_length=500)
    category: str = Field(default="General Staples", max_length=80)
    brand: str = Field(default="House Brand", max_length=80)
    unit_of_measurement: str = Field(default="Unit", max_length=40)
    image_url: str = Field(default="", max_length=500)
    unit_cost: float = Field(..., ge=0.0, description="Unit purchase cost c[i] in NGN")
    retail_price: float | None = Field(default=None, ge=0.0)
    avg_daily_demand: float = Field(default=0.0, ge=0.0)
    daily_demand_std: float = Field(default=0.0, ge=0.0)
    annual_demand: float | None = Field(default=None, ge=0.0)
    initial_inventory: int = Field(default=0, ge=0)
    current_inventory: int | None = Field(default=None, ge=0)
    min_inventory: int | None = Field(default=None, ge=0)
    max_inventory: int | None = Field(default=None, ge=0)
    fixed_order_cost: float = Field(..., ge=0.0, description="Fixed ordering cost K[i] in NGN/order")
    annual_holding_cost: float | None = Field(default=None, gt=0.0)
    holding_cost_per_period: float | None = Field(default=None, ge=0.0)
    shortage_penalty: float = Field(..., ge=0.0, description="Unmet-demand penalty p[i] in NGN/unit")
    lead_time_days: float = Field(default=0.0, ge=0.0)
    lead_time_std: float | None = Field(default=None, ge=0.0)
    moq: int = Field(default=0, ge=0, description="Minimum order quantity")
    max_supplier_qty: int = Field(..., ge=0, description="Maximum supplier quantity per period")
    storage_volume: float = Field(..., ge=0.0, description="Storage volume v[i] in m^3/unit")
    product_status: Literal["active", "inactive", "discontinued"] = Field(default="active")
    expiration_date: str | None = Field(default=None, max_length=20)
    location_id: str = Field(default="LOC-MAIN", max_length=64)
    supplier_id: str = Field(default="", max_length=64)
    supplier_name: str = Field(default="Wholesale Distributor", max_length=120)
    forecast_demands: list[float] | None = Field(default=None)

    @model_validator(mode="after")
    def ensure_holding_cost(self) -> "ProductPayload":
        if self.holding_cost_per_period is None and self.annual_holding_cost is None:
            raise ValueError("Either holding_cost_per_period or annual_holding_cost must be provided.")
        return self


class BulkProductUpdateItem(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    category: str | None = None
    product_status: Literal["active", "inactive", "discontinued"] | None = None
    unit_cost: float | None = Field(default=None, ge=0.0)
    retail_price: float | None = Field(default=None, ge=0.0)
    shortage_penalty: float | None = Field(default=None, ge=0.0)
    min_inventory: int | None = Field(default=None, ge=0)
    max_inventory: int | None = Field(default=None, ge=0)
    location_id: str | None = None
    supplier_id: str | None = None
    supplier_name: str | None = None


class BulkProductUpdatePayload(BaseModel):
    updates: list[BulkProductUpdateItem] = Field(..., min_length=1, max_length=MAX_PRODUCTS_ALLOWED)


class InventoryMovementRequest(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    movement_type: Literal["add", "remove", "adjust", "damage", "expired", "return", "transfer", "receipt", "reconciliation"]
    quantity: int = Field(..., ge=0)
    reason: str = Field(default="", max_length=300)
    to_location_id: str | None = Field(default=None, max_length=64)
    sync_initial_inventory: bool = Field(default=True)


class PurchaseReceiptRequest(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    quantity: int = Field(..., ge=1)
    unit_cost_ngn: float = Field(..., ge=0.0)
    supplier_id: str = Field(default="", max_length=64)
    location_id: str = Field(default="LOC-MAIN", max_length=64)
    batch_number: str = Field(default="", max_length=64)
    expiration_date: str | None = Field(default=None, max_length=20)
    po_reference: str = Field(default="", max_length=64)
    reason: str = Field(default="", max_length=300)


class ReconciliationItemPayload(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    counted_qty: int = Field(..., ge=0)


class StockReconciliationRequest(BaseModel):
    items: list[ReconciliationItemPayload] = Field(..., min_length=1, max_length=MAX_PRODUCTS_ALLOWED)
    reason: str = Field(default="Physical cycle-count reconciliation", max_length=300)


class LocationTransferRequest(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    quantity: int = Field(..., ge=1)
    from_location_id: str = Field(..., min_length=1, max_length=64)
    to_location_id: str = Field(..., min_length=1, max_length=64)
    reason: str = Field(default="", max_length=300)


class BusinessProfilePayload(BaseModel):
    business_name: str | None = Field(default=None, min_length=1, max_length=160)
    business_description: str | None = Field(default=None, max_length=600)
    business_type: str | None = Field(default=None, max_length=100)
    industry_category: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=250)
    country: str | None = Field(default=None, max_length=80)
    state: str | None = Field(default=None, max_length=80)
    currency: str | None = Field(default=None, max_length=12)
    currency_symbol: str | None = Field(default=None, max_length=8)
    operating_days: str | None = Field(default=None, max_length=100)
    working_hours: str | None = Field(default=None, max_length=100)
    default_planning_horizon: int | None = Field(default=None, ge=1, le=52)
    default_service_level: float | None = Field(default=None, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL)
    default_budget_ngn: float | None = Field(default=None, ge=0.0)
    default_storage_m3: float | None = Field(default=None, ge=0.0)
    default_lead_time_days: float | None = Field(default=None, ge=0.0)
    valuation_method: Literal["weighted_average_cost", "fifo", "standard_unit_cost"] | None = None
    date_format: str | None = Field(default=None, max_length=30)
    timezone: str | None = Field(default=None, max_length=80)
    demo_mode_rbac: bool | None = None
    solver_time_limit_sec: float | None = Field(default=None, ge=1.0, le=120.0)
    mip_rel_gap: float | None = Field(default=None, ge=1e-8, le=0.05)
    max_monte_carlo_runs: int | None = Field(default=None, ge=100, le=50000)
    default_monte_carlo_runs: int | None = Field(default=None, ge=10, le=10000)
    expiry_warning_days: int | None = Field(default=None, ge=1, le=365)
    maintenance_mode: bool | None = None
    maintenance_banner: str | None = Field(default=None, max_length=250)


class LocationPayload(BaseModel):
    location_id: str = Field(..., min_length=1, max_length=40)
    name: str = Field(..., min_length=1, max_length=120)
    state: str = Field(default="Lagos", max_length=80)
    address: str = Field(default="", max_length=250)
    storage_capacity_m3: float = Field(..., ge=0.0)
    default_budget_ngn: float = Field(..., ge=0.0)
    is_default: bool = Field(default=False)
    status: Literal["active", "inactive"] = Field(default="active")


class SupplierPayload(BaseModel):
    supplier_id: str = Field(..., min_length=1, max_length=40)
    business_name: str = Field(..., min_length=1, max_length=160)
    contact_name: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=250)
    category: str = Field(default="General Wholesale", max_length=100)
    capacity_units: int = Field(default=500, ge=0)
    delivery_schedule: str = Field(default="", max_length=120)
    payment_terms: str = Field(default="", max_length=120)
    is_preferred: bool = Field(default=False)


class SupplierDeliveryPayload(BaseModel):
    delivery_id: str | None = Field(default=None, max_length=64)
    supplier_id: str = Field(..., min_length=1, max_length=40)
    product_id: str = Field(..., min_length=1, max_length=64)
    ordered_date: str = Field(..., min_length=10, max_length=10)
    promised_date: str = Field(..., min_length=10, max_length=10)
    delivered_date: str = Field(..., min_length=10, max_length=10)
    qty_ordered: int = Field(..., ge=1)
    qty_delivered: int = Field(..., ge=0)
    unit_price_ngn: float = Field(..., ge=0.0)
    notes: str = Field(default="", max_length=300)


class DemandHistoryItemPayload(BaseModel):
    record_date: str = Field(..., min_length=10, max_length=10)
    product_id: str = Field(..., min_length=1, max_length=64)
    location_id: str = Field(default="LOC-MAIN", max_length=64)
    actual_demand: float = Field(..., ge=0.0)
    source: str = Field(default="MANUAL", max_length=60)


class ForecastRunRequest(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    granularity: Literal["daily", "weekly", "monthly"] = Field(default="weekly")
    horizon: int = Field(default=4, ge=1, le=52)
    ma_window: int = Field(default=3, ge=1, le=30)
    ses_alpha: float | None = Field(default=None, ge=0.01, le=0.99)
    holdout_ratio: float = Field(default=0.30, ge=0.10, le=0.50)
    confidence_level: float = Field(default=0.95, ge=0.50, le=0.995)


class ApplyForecastRequest(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    forecast_demands: list[int] = Field(..., min_length=1, max_length=52)
    avg_daily_demand: float | None = Field(default=None, ge=0.0)
    daily_demand_std: float | None = Field(default=None, ge=0.0)


class UserUpsertPayload(BaseModel):
    user_id: str | None = Field(default=None, max_length=40)
    username: str = Field(..., min_length=2, max_length=40)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=120)
    role: Literal[
        "business_owner",
        "admin",
        "inventory_manager",
        "purchasing_manager",
        "store_manager",
        "analyst",
        "clerk",
        "viewer",
    ]
    password: str | None = Field(default=None, min_length=8, max_length=128)
    status: Literal["active", "inactive"] = Field(default="active")


class RegisterUserPayload(BaseModel):
    username: str = Field(..., min_length=2, max_length=40)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["analyst", "inventory_manager", "purchasing_manager", "viewer"] = Field(default="analyst")


class PasswordResetPayload(BaseModel):
    username: str = Field(..., min_length=2, max_length=40)
    current_password: str | None = Field(default=None, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class ProfileUpdatePayload(BaseModel):
    username: str = Field(..., min_length=2, max_length=40)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=120)


class DatasetVersionPayload(BaseModel):
    label: str = Field(..., min_length=1, max_length=120)
    seed: int = Field(default=DEFAULT_SEED, ge=0, le=2_147_483_647)
    notes: str = Field(default="", max_length=400)


class SyntheticDatasetGenRequest(BaseModel):
    seed: int = Field(default=DEFAULT_SEED, ge=0, le=2_147_483_647)
    num_periods: int = Field(default=4, ge=1, le=24)
    demand_scale: float = Field(default=1.0, gt=0.1, le=5.0)
    budget_per_period_ngn: float = Field(default=800000.0, gt=0.0, le=50_000_000.0)
    apply_to_workspace: bool = Field(default=True)


class LoginPayload(BaseModel):
    username: str = Field(..., min_length=1, max_length=40)
    password: str = Field(..., min_length=1, max_length=128)


class BudgetConfigPayload(BaseModel):
    period_days: float = Field(default=DEFAULT_PERIOD_DAYS, gt=0.0, le=365.0)
    budgets: list[float] = Field(..., min_length=1, max_length=MAX_PERIODS_ALLOWED)
    storage_capacities: list[float] = Field(..., min_length=1, max_length=MAX_PERIODS_ALLOWED)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )

    @model_validator(mode="after")
    def validate_lengths_and_values(self) -> "BudgetConfigPayload":
        if len(self.budgets) != len(self.storage_capacities):
            raise ValueError("budgets and storage_capacities must have the same number of periods.")
        if any(b < 0.0 for b in self.budgets):
            raise ValueError("All period budgets must be >= 0.")
        if any(w < 0.0 for w in self.storage_capacities):
            raise ValueError("All period storage capacities must be >= 0.")
        return self


class SupplierConstraintItem(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    lead_time_days: float = Field(..., ge=0.0)
    lead_time_std: float | None = Field(default=None, ge=0.0)
    moq: int = Field(..., ge=0)
    max_supplier_qty: int = Field(..., ge=0)
    fixed_order_cost: float = Field(..., ge=0.0)


class SupplierConstraintsPayload(BaseModel):
    suppliers: list[SupplierConstraintItem] = Field(..., min_length=1, max_length=MAX_PRODUCTS_ALLOWED)


class ProblemPayloadBase(BaseModel):
    products: list[ProductPayload] | None = Field(default=None, max_length=MAX_PRODUCTS_ALLOWED)
    demand_matrix: dict[str, list[float]] | None = Field(default=None)
    budgets: list[float] | None = Field(default=None, min_length=1, max_length=MAX_PERIODS_ALLOWED)
    storage_capacities: list[float] | None = Field(default=None, min_length=1, max_length=MAX_PERIODS_ALLOWED)
    period_days: float = Field(default=DEFAULT_PERIOD_DAYS, gt=0.0, le=365.0)
    min_ending_inventory: list[float] | None = Field(default=None)
    use_workspace_defaults: bool = Field(
        default=True,
        description="If products/budgets are omitted, automatically load from the active workspace/sample dataset.",
    )


class CapitalAllocationRequest(ProblemPayloadBase):
    budget_multipliers: list[float] | None = Field(default=None, min_length=2, max_length=12)
    instant_cash_ngn: float | None = Field(default=None, ge=0.0)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )


class OptimizeRequest(ProblemPayloadBase):
    time_limit_sec: float = Field(
        default=DEFAULT_SOLVER_TIME_LIMIT_SEC, gt=0.1, le=MAX_SOLVER_TIME_LIMIT_SEC
    )
    include_baseline_comparison: bool = Field(default=True)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )
    run_label: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=400)


class CalculatorRunRequest(BaseModel):
    inputs: dict[str, Any] = Field(default_factory=dict)


class MultiSupplierQuotePayload(BaseModel):
    supplier_id: str = Field(..., min_length=1, max_length=64)
    supplier_name: str = Field(..., min_length=1, max_length=160)
    product_id: str = Field(..., min_length=1, max_length=64)
    unit_cost: float = Field(..., ge=0.0)
    fixed_order_cost: float = Field(..., ge=0.0)
    moq: int = Field(default=0, ge=0)
    max_order_qty: int = Field(..., ge=0)


class MultiSupplierOptimizeRequest(ProblemPayloadBase):
    quotes: list[MultiSupplierQuotePayload] | None = Field(default=None)
    supplier_aggregate_capacities: dict[str, int] | None = Field(default=None)
    time_limit_sec: float = Field(
        default=DEFAULT_SOLVER_TIME_LIMIT_SEC, gt=0.1, le=MAX_SOLVER_TIME_LIMIT_SEC
    )


class OptimizeCompareRequest(BaseModel):
    run_id_a: str = Field(..., min_length=1, max_length=120)
    run_id_b: str = Field(..., min_length=1, max_length=120)


class BaselineRequest(ProblemPayloadBase):
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )


class CustomScenarioPayload(BaseModel):
    scenario_name: str = Field(default="Custom Scenario", max_length=120)
    description: str = Field(default="User-defined operational assumption stress test.", max_length=400)
    demand_multiplier: float = Field(default=1.0, gt=0.0, le=10.0)
    budget_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    lead_time_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    holding_cost_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    unit_cost_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    ordering_cost_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    shortage_penalty_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    storage_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    supplier_capacity_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    seasonal_multipliers: list[float] | None = Field(default=None, max_length=12)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )


class SavedScenarioPayload(BaseModel):
    scenario_id: str | None = Field(default=None, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    description: str = Field(default="", max_length=400)
    demand_multiplier: float = Field(default=1.0, gt=0.0, le=10.0)
    budget_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    lead_time_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    holding_cost_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    unit_cost_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    ordering_cost_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    shortage_penalty_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    storage_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    supplier_capacity_multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    seasonal_multipliers: list[float] | None = Field(default=None, max_length=12)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )


class ScenarioCompareRequest(ProblemPayloadBase):
    predefined_keys: list[str] = Field(default_factory=list, max_length=15)
    saved_scenario_ids: list[str] = Field(default_factory=list, max_length=10)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )


class ScenarioRequest(ProblemPayloadBase):
    scenario_keys: list[str] | None = Field(
        default=None,
        description="Subset of the 12 predefined scenarios (omit to run all 12).",
    )
    custom_scenario: CustomScenarioPayload | None = Field(default=None)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )


class SensitivityRequest(ProblemPayloadBase):
    parameter: Literal[
        "demand",
        "demand_variability",
        "budget",
        "purchase_price",
        "holding_cost",
        "ordering_cost",
        "lead_time",
        "shortage_penalty",
        "service_level",
        "storage_capacity",
        "supplier_capacity",
    ] = Field(default="budget")
    levels: list[float] | None = Field(default=None, min_length=2, max_length=25)
    multi_parameters: list[str] | None = Field(default=None)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )
    include_baseline: bool = Field(default=True)


class TornadoRequest(ProblemPayloadBase):
    perturbation_pct: float = Field(default=0.20, gt=0.01, lt=0.90)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )


class TwoWaySensitivityRequest(ProblemPayloadBase):
    param_x: Literal[
        "demand",
        "demand_variability",
        "budget",
        "purchase_price",
        "holding_cost",
        "ordering_cost",
        "lead_time",
        "shortage_penalty",
        "service_level",
        "storage_capacity",
        "supplier_capacity",
    ] = Field(default="budget")
    param_y: Literal[
        "demand",
        "demand_variability",
        "budget",
        "purchase_price",
        "holding_cost",
        "ordering_cost",
        "lead_time",
        "shortage_penalty",
        "service_level",
        "storage_capacity",
        "supplier_capacity",
    ] = Field(default="demand")
    levels_x: list[float] | None = Field(default=None, min_length=2, max_length=6)
    levels_y: list[float] | None = Field(default=None, min_length=2, max_length=6)
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )


class MonteCarloRequest(ProblemPayloadBase):
    n_simulations: int = Field(default=DEFAULT_MONTE_CARLO_RUNS, ge=10, le=MAX_MONTE_CARLO_RUNS)
    seed: int = Field(default=DEFAULT_SEED, ge=0, le=2_147_483_647)
    distribution: Literal["normal_truncated", "poisson", "negative_binomial"] = Field(
        default="normal_truncated"
    )
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )
    enable_lead_time_uncertainty: bool = Field(default=False)
    scenario_uncertainty_mode: Literal["none", "regime_mix"] = Field(default="none")
    include_scenario_comparison: bool = Field(default=False)


class ValidationRunRequest(ProblemPayloadBase):
    service_level: float = Field(
        default=DEFAULT_SERVICE_LEVEL, ge=MIN_SERVICE_LEVEL, le=MAX_SERVICE_LEVEL
    )
    monte_carlo_check_runs: int = Field(default=100, ge=20, le=1000)


class APIResponse(BaseModel):
    success: bool
    endpoint: str
    input_summary: dict[str, Any] = Field(default_factory=dict)
    calculations: dict[str, Any] = Field(default_factory=dict)
    results: dict[str, Any] = Field(default_factory=dict)
    solver_status: dict[str, Any] | None = None
    warnings: list[str] = Field(default_factory=list)
    mathematical_explanation: str = ""
