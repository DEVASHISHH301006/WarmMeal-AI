"""Small INR examples with known round trips, stock limits and funding gaps."""

from decimal import Decimal

import pytest
from ortools.sat.python import cp_model

from app.finance_schemas import FinanceRequest
from app.services.finance import analyze
from tests.test_routing import VAN, request, shelter


def inputs(**changes):
    # At 10 INR/km each 1,001 metre leg costs 10.01 INR.
    return FinanceRequest.model_validate({
        "routing": request(shelters=[shelter(meals=4)]),
        "operational_budget_inr": 21.75,
        "prepared_meals": 4,
        "food_cost_per_meal_inr": 0.10,
        "packaging_cost_per_meal_inr": 0.20,
        "fixed_expenses_inr": 0.03,
        "contingency_reserve_inr": 0.50,
    } | changes)


def test_exact_budget_and_half_paisa_rounding_without_double_counting():
    data = inputs(actual_expenditure_inr=55)
    report = analyze(data)
    assert data.routing.transport_budget_inr == 1000  # Input is reusable.
    assert report.actual_expenditure_inr == 55
    assert report.planned_expenses.model_dump(mode="json") == {
        "food_preparation_inr": "0.40",
        "packaging_inr": "0.80",
        "fixed_expenses_inr": "0.03",
        "transportation_inr": "20.02",
        "total_expenditure_inr": "21.25",
    }
    assert report.budget_summary.effective_transport_budget_inr == Decimal("20.02")
    assert report.budget_summary.remaining_budget_inr == Decimal("0.50")
    assert report.budget_summary.balance_after_reserve_inr == 0
    assert report.budget_summary.budget_utilization_pct == Decimal("97.70")
    assert report.cost_metrics.cost_per_prepared_meal_inr == Decimal("5.31")
    assert report.cost_metrics.cost_per_delivered_meal_inr == Decimal("5.31")
    assert report.cost_metrics.transport_cost_per_delivered_meal_inr == Decimal("5.01")
    assert report.funding_shortfall.current_plan_including_reserve_inr == 0
    assert report.baseline_comparison.transport_savings_pct == 0
    assert any("No transport budget" in w for w in report.warnings)
    assert any("vehicle rates" in text for text in report.recommendations)
    assert sum(item.amount_paise for item in report.chart_data.expenses) == 2125


@pytest.mark.parametrize("budget,cap", [(21.74, 1000), (100, 20.01)])
def test_either_budget_can_block_both_planners_by_one_paisa(budget, cap):
    routing = request(shelters=[shelter(meals=4)], transport_budget_inr=cap)
    report = analyze(inputs(routing=routing, operational_budget_inr=budget))
    assert report.budget_summary.effective_transport_budget_inr == Decimal("20.01")
    assert report.routing.assumptions.transport_budget_inr == 20.01
    for plan in (report.routing.baseline, report.routing.optimized):
        assert plan.delivered_meals == plan.transport_cost_inr == 0
        assert plan.unserved_shelters[0].reasons == ["transport_budget"]
    assert report.planned_expenses.total_expenditure_inr == Decimal("1.23")
    assert report.cost_metrics.undelivered_food_and_packaging_inr == Decimal("1.20")
    assert report.cost_metrics.cost_per_delivered_meal_inr is None
    assert report.cost_metrics.transport_cost_per_delivered_meal_inr is None
    assert report.baseline_comparison.baseline_cost_per_delivered_meal_inr is None
    assert report.baseline_comparison.transport_savings_pct is None


def test_zero_budget_reports_gap_and_never_passes_negative_budget():
    result = analyze(inputs(operational_budget_inr=0))
    assert result.budget_summary.budget_utilization_pct is None
    assert result.budget_summary.effective_transport_budget_inr == 0
    assert result.budget_summary.remaining_budget_inr == Decimal("-1.23")
    assert result.funding_shortfall.expenditure_shortfall_inr == Decimal("1.23")
    assert result.funding_shortfall.current_plan_including_reserve_inr == Decimal("1.73")
    assert any("Food and packaging" in w for w in result.warnings)
    assert any("1.73" in r for r in result.recommendations)


def test_reserve_shortfall_is_separate_from_expenses():
    result = analyze(inputs(operational_budget_inr=1.23))
    assert result.budget_summary.budget_utilization_pct == 100
    assert result.funding_shortfall.expenditure_shortfall_inr == 0
    assert result.funding_shortfall.current_plan_including_reserve_inr == Decimal("0.50")
    assert result.planned_expenses.total_expenditure_inr == Decimal("1.23")


def test_free_delivery_with_no_budget_and_no_expenses():
    routing = request(shelters=[shelter(meals=4)], vehicles=[VAN | {"cost_per_km_inr": 0}])
    report = analyze(FinanceRequest(
        routing=routing, operational_budget_inr=0, prepared_meals=4,
        food_cost_per_meal_inr=0, packaging_cost_per_meal_inr=0,
    ))
    assert report.cost_metrics.delivered_meals == 4
    assert report.cost_metrics.cost_per_delivered_meal_inr == 0
    assert report.baseline_comparison.transport_savings_pct is None
    assert report.funding_shortfall.current_plan_including_reserve_inr == 0
    assert report.actual_expenditure_inr is None


def test_zero_stock_blocks_dispatch_and_nulls_cost_per_prepared_meal():
    report = analyze(inputs(prepared_meals=0, operational_budget_inr=100))
    assert report.cost_metrics.cost_per_prepared_meal_inr is None
    assert report.cost_metrics.undelivered_meals == 0
    assert report.planned_expenses.total_expenditure_inr == Decimal("0.03")
    for plan in [report.routing.optimized, report.routing.baseline]:
        assert plan.delivered_meals == 0
        assert plan.unserved_shelters[0].reasons == ["prepared_meals"]


def test_stock_shared_across_trucks_and_never_split():
    routing = request(
        vehicles=[VAN, VAN | {"id": "V2"}],
        shelters=[shelter(meals=80), shelter("B", lon=-0.009, meals=80)],
    )
    report = analyze(inputs(routing=routing, prepared_meals=159, operational_budget_inr=200))
    for plan in (report.routing.baseline, report.routing.optimized):
        assert plan.delivered_meals == 80
        assert plan.unserved_meals == 80
        assert "prepared_meals" in plan.unserved_shelters[0].reasons
        assert not plan.constraint_violations
    assert report.cost_metrics.undelivered_meals == 79
    assert report.cost_metrics.undelivered_food_and_packaging_inr == Decimal("23.70")


def test_equal_coverage_savings_calculated_from_two_vehicle_rates():
    routing = request(
        vehicles=[VAN, VAN | {"id": "V2", "cost_per_km_inr": 5}],
        shelters=[shelter(meals=4)],
    )
    report = analyze(inputs(routing=routing))
    change = report.baseline_comparison
    assert change.baseline_transport_cost_inr == Decimal("20.02")
    assert change.optimized_transport_cost_inr == Decimal("10.02")
    assert change.transport_savings_inr == 10
    assert change.transport_savings_pct == Decimal("49.95")
    assert change.expenditure_delta_inr == -10
    assert change.baseline_cost_per_delivered_meal_inr == Decimal("5.31")
    assert change.optimized_cost_per_delivered_meal_inr == Decimal("2.81")
    assert not change.coverage_changed


def test_target_without_transport_price_reports_only_a_lower_bound():
    result = analyze(inputs(operational_budget_inr=1, target_meals=10))
    target = result.funding_shortfall.target
    assert target.basis == "lower_bound"
    assert target.additional_meals_to_prepare == 6
    assert target.additional_meals_to_deliver == 10
    assert target.extra_preparation_and_packaging_inr == Decimal("1.80")
    assert target.additional_capacity_cost_inr is None
    assert target.transport_cap_increase_inr is None
    assert target.funding_shortfall_inr == Decimal("2.53")
    assert any("unpriced" in text for text in result.warnings)


def test_price_only_defaults_target_to_demand_and_reuses_prepared_stock():
    report = analyze(inputs(operational_budget_inr=1, additional_capacity_cost_per_meal_inr=0.29))
    target = report.funding_shortfall.target
    assert target.basis == "estimated"
    assert target.target_meals == 4
    assert target.extra_preparation_and_packaging_inr == 0
    assert target.additional_capacity_cost_inr == Decimal("1.16")
    assert target.funding_shortfall_inr == Decimal("1.89")
    assert target.transport_cap_increase_inr == 0
    assert report.planned_expenses.total_expenditure_inr == Decimal("1.23")


def test_smaller_target_never_refunds_committed_costs():
    result = analyze(inputs(target_meals=2, additional_capacity_cost_per_meal_inr=8))
    target = result.funding_shortfall.target
    assert target.basis == "already_met"
    assert target.additional_capacity_cost_inr == target.additional_meals_to_prepare == 0
    assert result.planned_expenses.total_expenditure_inr == Decimal("21.25")


def test_fallback_still_obeys_stock_and_produces_no_fictitious_savings(monkeypatch):
    monkeypatch.setattr(cp_model.CpSolver, "solve", lambda self, model: cp_model.UNKNOWN)
    result = analyze(inputs(prepared_meals=3))
    assert result.routing.solution_source == "baseline_fallback"
    assert result.routing.optimized == result.routing.baseline
    assert result.cost_metrics.delivered_meals == 0
    assert result.baseline_comparison.transport_savings_inr == 0
    assert any("optimality" in warning for warning in result.warnings)
