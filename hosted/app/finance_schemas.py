"""Validated INR inputs and exact decimal results for the operations planner."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BeforeValidator, Field, StringConstraints, field_validator, model_validator

from .routing_schemas import OptimizeRequest, OptimizeResponse
from .schemas import ApiModel

PAISA = Decimal("0.01")
ZERO = Decimal("0.00")
MealCount = Annotated[int, Field(ge=0, le=30_000_000)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
FundingCategory = Literal["general", "food", "packaging", "transport", "operations"]


def _inr(minimum: Decimal = ZERO, maximum: int = 1_000_000_000) -> BeforeValidator:
    """Use the same amount limits for validation and the numeric OpenAPI input."""
    def parse(value: object) -> Decimal:
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise ValueError("Supply a JSON number in INR.")
        amount = Decimal(str(value))
        if not amount.is_finite() or not minimum <= amount <= maximum:
            raise ValueError(f"Supply a finite amount from {minimum} to {maximum} INR.")
        if amount != amount.quantize(PAISA):
            raise ValueError("Supply INR amounts in whole paise.")
        return ZERO if not amount else amount.quantize(PAISA)

    bounds = Field(ge=float(minimum), le=maximum, multiple_of=0.01)
    return BeforeValidator(parse, json_schema_input_type=Annotated[float, bounds])


Amount = Annotated[Decimal, _inr()]
# Keep chart totals in integer paise within JavaScript's safe integer range.
UnitCost = Annotated[Decimal, _inr(maximum=1_000_000)]


class Donation(ApiModel):
    donation_id: Label
    donor_display_name: Label
    amount_inr: Annotated[Decimal, _inr(minimum=PAISA)]
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    funding_category: FundingCategory
    restricted_to: Label | None = None
    status: Literal["confirmed", "pending"]

    @field_validator("date")
    @classmethod
    def calendar_date(cls, value: str) -> str:
        date.fromisoformat(value)
        return value


class FinanceRequest(ApiModel):
    routing: OptimizeRequest
    operational_budget_inr: Amount
    prepared_meals: MealCount
    food_cost_per_meal_inr: UnitCost
    packaging_cost_per_meal_inr: UnitCost
    fixed_expenses_inr: Amount = Field(default=ZERO, json_schema_extra={"default": 0})
    contingency_reserve_inr: Amount = Field(default=ZERO, json_schema_extra={"default": 0})
    target_meals: MealCount | None = None
    additional_capacity_cost_per_meal_inr: UnitCost | None = None
    actual_expenditure_inr: Amount | None = None
    donations: list[Donation] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def unique_donations(self) -> Self:
        if len({entry.donation_id for entry in self.donations}) != len(self.donations):
            raise ValueError("Donation IDs must be unique within the ledger.")
        return self


class BudgetSummary(ApiModel):
    operational_budget_inr: Decimal
    requested_transport_budget_inr: Decimal
    effective_transport_budget_inr: Decimal
    contingency_reserve_inr: Decimal
    remaining_budget_inr: Decimal
    balance_after_reserve_inr: Decimal
    budget_utilization_pct: Decimal | None


class PlannedExpenses(ApiModel):
    food_preparation_inr: Decimal
    packaging_inr: Decimal
    transportation_inr: Decimal
    fixed_expenses_inr: Decimal
    total_expenditure_inr: Decimal


class CostMetrics(ApiModel):
    prepared_meals: int
    delivered_meals: int
    undelivered_meals: int
    undelivered_food_and_packaging_inr: Decimal
    cost_per_prepared_meal_inr: Decimal | None
    cost_per_delivered_meal_inr: Decimal | None
    transport_cost_per_delivered_meal_inr: Decimal | None


class BaselineComparison(ApiModel):
    baseline_transport_cost_inr: Decimal
    optimized_transport_cost_inr: Decimal
    transport_savings_inr: Decimal
    transport_savings_pct: Decimal | None
    baseline_cost_per_delivered_meal_inr: Decimal | None
    optimized_cost_per_delivered_meal_inr: Decimal | None
    baseline_expenditure_inr: Decimal
    optimized_expenditure_inr: Decimal
    expenditure_delta_inr: Decimal
    delivered_meals_delta: int
    unserved_meals_delta: int
    high_priority_meals_delta: int
    coverage_changed: bool
    service_note: str


class TargetProjection(ApiModel):
    basis: Literal["estimated", "lower_bound", "already_met"]
    target_meals: int
    additional_meals_to_prepare: int
    additional_meals_to_deliver: int
    extra_preparation_and_packaging_inr: Decimal
    additional_capacity_cost_per_meal_inr: Decimal | None
    additional_capacity_cost_inr: Decimal | None
    funding_shortfall_inr: Decimal
    transport_cap_increase_inr: Decimal | None


class FundingShortfall(ApiModel):
    expenditure_shortfall_inr: Decimal
    current_plan_including_reserve_inr: Decimal
    target: TargetProjection | None


class DonationLedger(ApiModel):
    synthetic: Literal[True] = True
    entries: list[Donation]
    confirmed_inr: Decimal
    pending_inr: Decimal
    available_unrestricted_inr: Decimal
    restricted_by_category_inr: dict[FundingCategory, Decimal]


class ExpensePoint(ApiModel):
    category: Literal["food", "packaging", "transport", "fixed"]
    amount_paise: int


class PlanPoint(ApiModel):
    plan: Literal["baseline", "optimized"]
    transport_paise: int
    expenditure_paise: int
    delivered_meals: int
    unserved_meals: int


class ChartData(ApiModel):
    expenses: list[ExpensePoint]
    plans: list[PlanPoint]


class FinanceResponse(ApiModel):
    currency: Literal["INR"] = "INR"
    budget_summary: BudgetSummary
    planned_expenses: PlannedExpenses
    actual_expenditure_inr: Decimal | None
    cost_metrics: CostMetrics
    baseline_comparison: BaselineComparison
    funding_shortfall: FundingShortfall
    donation_ledger: DonationLedger
    warnings: list[str]
    recommendations: list[str]
    chart_data: ChartData
    assumptions: list[str]
    routing: OptimizeResponse
