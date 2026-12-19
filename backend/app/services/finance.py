"""Plan operations in INR, using one budget-constrained solve for both routes."""

from decimal import ROUND_HALF_UP, Decimal

from ..finance_schemas import (
    PAISA, ZERO, BaselineComparison, BudgetSummary, ChartData, CostMetrics, Donation,
    DonationLedger, ExpensePoint, FinanceRequest, FinanceResponse, FundingCategory,
    FundingShortfall, PlannedExpenses, PlanPoint, TargetProjection,
)
from ..routing_schemas import OptimizeResponse
from .optimizer import optimize


def _route_amount(inr: float) -> Decimal:
    """Phase 2 exposes integer-paisa amounts as JSON numbers in rupees."""
    return Decimal(str(inr)).quantize(PAISA)


def _ratio(amount: Decimal, denominator: int | Decimal) -> Decimal | None:
    if not denominator:
        return None
    return (amount / denominator).quantize(PAISA, rounding=ROUND_HALF_UP)


def summarize_donations(entries: list[Donation]) -> DonationLedger:
    """Only confirmed, undesignated donations are available for unrestricted use."""
    pending = unrestricted = ZERO
    restricted: dict[FundingCategory, Decimal] = {}
    for entry in entries:
        if entry.status == "pending":
            pending += entry.amount_inr
        elif entry.restricted_to is None:
            unrestricted += entry.amount_inr
        else:
            category = entry.funding_category
            restricted[category] = restricted.get(category, ZERO) + entry.amount_inr
    return DonationLedger(
        entries=entries,
        confirmed_inr=unrestricted + sum(restricted.values(), ZERO),
        pending_inr=pending,
        available_unrestricted_inr=unrestricted,
        restricted_by_category_inr=restricted,
    )


def _comparison(routes: OptimizeResponse, non_transport: Decimal) -> BaselineComparison:
    base, chosen = routes.baseline, routes.optimized
    before = _route_amount(base.transport_cost_inr)
    after = _route_amount(chosen.transport_cost_inr)
    savings = before - after
    delta = routes.comparison
    changed = {s.id for s in base.unserved_shelters} != {s.id for s in chosen.unserved_shelters}
    note = delta.note
    if changed and not (delta.delivered_meals_delta or delta.high_priority_meals_delta):
        note = "The same total and high-priority meal counts reached different shelters."
    if changed and savings > 0:
        note += " Lower spending alone does not establish improved efficiency."
    return BaselineComparison(
        baseline_transport_cost_inr=before,
        optimized_transport_cost_inr=after,
        transport_savings_inr=savings,
        transport_savings_pct=_ratio(savings * 100, before),
        baseline_cost_per_delivered_meal_inr=_ratio(non_transport + before, base.delivered_meals),
        optimized_cost_per_delivered_meal_inr=_ratio(non_transport + after, chosen.delivered_meals),
        baseline_expenditure_inr=non_transport + before,
        optimized_expenditure_inr=non_transport + after,
        expenditure_delta_inr=after - before,
        delivered_meals_delta=delta.delivered_meals_delta,
        unserved_meals_delta=delta.unserved_meals_delta,
        high_priority_meals_delta=delta.high_priority_meals_delta,
        coverage_changed=changed,
        service_note=note,
    )


def _project_target(
    request: FinanceRequest, budget: BudgetSummary, expenses: PlannedExpenses,
    delivered: int,
) -> TargetProjection | None:
    """Price only increments over the selected plan. Reuse any prepared surplus."""
    target = request.target_meals
    rate = request.additional_capacity_cost_per_meal_inr
    if target is None:
        if rate is None:
            return None
        target = sum(site.demand_meals for site in request.routing.shelters)
    extra_stock = max(0, target - request.prepared_meals)
    extra_deliveries = max(0, target - delivered)
    preparation = extra_stock * (
        request.food_cost_per_meal_inr + request.packaging_cost_per_meal_inr
    )
    if not extra_deliveries:
        basis, capacity = "already_met", ZERO
    elif rate is None:
        basis, capacity = "lower_bound", None
    else:
        basis, capacity = "estimated", rate * extra_deliveries
    # A transport cap increase may require reallocating existing funds. It is
    # a separate policy change and must never be added to the funding gap.
    cap_increase = None
    if capacity is not None:
        cap_increase = max(
            ZERO, expenses.transportation_inr + capacity - budget.requested_transport_budget_inr
        )
    return TargetProjection(
        basis=basis,
        target_meals=target,
        additional_meals_to_prepare=extra_stock,
        additional_meals_to_deliver=extra_deliveries,
        extra_preparation_and_packaging_inr=preparation,
        additional_capacity_cost_per_meal_inr=rate,
        additional_capacity_cost_inr=capacity,
        funding_shortfall_inr=max(
            ZERO, preparation + (capacity or ZERO) - budget.balance_after_reserve_inr
        ),
        transport_cap_increase_inr=cap_increase,
    )


def _target_guidance(target: TargetProjection, warnings: list[str], actions: list[str]) -> None:
    if target.basis == "lower_bound":
        warnings.append("The target gap excludes unpriced extra delivery capacity.")
        actions.append("Supply additional_capacity_cost_per_meal_inr to estimate extra transport.")
    if target.funding_shortfall_inr:
        qualifier = "at least" if target.basis == "lower_bound" else "an estimated"
        actions.append(
            f"Budget {qualifier} INR {target.funding_shortfall_inr} more for the target, "
            "including the current gap."
        )
    if target.transport_cap_increase_inr:
        actions.append(
            f"Review an estimated INR {target.transport_cap_increase_inr} "
            "transport cap increase for the target."
        )
    actions.append("Verify target demand and route feasibility before committing extra funds.")


def _guidance(
    budget: BudgetSummary, expenses: PlannedExpenses, metrics: CostMetrics,
    gaps: FundingShortfall, comparison: BaselineComparison, routes: OptimizeResponse,
) -> tuple[list[str], list[str]]:
    plan = routes.optimized
    warnings, actions = [], []
    preparation = expenses.food_preparation_inr + expenses.packaging_inr
    if preparation > budget.operational_budget_inr:
        warnings.append("Food and packaging alone exceed the operational budget.")
        actions.append("Secure preparation funds or revise the batch size before dispatch.")
    if gaps.current_plan_including_reserve_inr:
        warnings.append("Funds fall short of the plan and reserve. Transport is capped at INR 0.")
        actions.append(
            f"Add INR {gaps.current_plan_including_reserve_inr} to cover this plan and reserve."
        )
    elif budget.effective_transport_budget_inr < budget.requested_transport_budget_inr:
        warnings.append(
            f"The operational budget limits transport to INR {budget.effective_transport_budget_inr}."
        )
    if not gaps.current_plan_including_reserve_inr and plan.remaining_budget_inr == 0:
        warnings.append("No transport budget remains.")
    reasons = {reason for site in plan.unserved_shelters for reason in site.reasons}
    if "transport_budget" in reasons:
        warnings.append("The transport cap blocks some route extensions.")
        actions.append("Review both budget limits and rerun routing before adding paid trips.")
    if "prepared_meals" in reasons:
        actions.append("Check available meals against each shelter's full demand.")
    if "initial_below_target" in reasons:
        warnings.append("Packing temperature is below target. No dispatch is possible.")
    if reasons.intersection({"thermal_deadline", "initial_below_target"}):
        actions.append("Review packing temperature, insulation and travel times.")
    if reasons.intersection({"capacity", "no_available_vehicle"}):
        actions.append("Check available vehicle capacity for missed shelters.")
    if metrics.undelivered_meals:
        warnings.append(f"{metrics.undelivered_meals} prepared meals remain undelivered.")
        actions.append("Review unserved shelters and match the batch size to feasible deliveries.")
    # Compare unit costs before rounding, without dividing by a zero meal count.
    if (preparation and metrics.delivered_meals and
            expenses.transportation_inr * metrics.prepared_meals > preparation * metrics.delivered_meals):
        warnings.append("Transport per delivered meal exceeds food and packaging per prepared meal.")
        actions.append("Compare vehicle rates while holding delivery coverage constant.")
    if comparison.coverage_changed:
        warnings.append(comparison.service_note)
    if gaps.target and gaps.target.additional_meals_to_deliver:
        _target_guidance(gaps.target, warnings, actions)
    if not routes.optimality_proven:
        warnings.append("Routing optimality was not proven. Figures use the selected feasible plan.")
    if not actions:
        actions.append("Reconcile planned costs against recorded spending after dispatch.")
    return warnings, actions


def _charts(routes: OptimizeResponse, expenses: PlannedExpenses) -> ChartData:
    points = [
        ExpensePoint(category=label, amount_paise=int(amount * 100))
        for label, amount in (
            ("food", expenses.food_preparation_inr), ("packaging", expenses.packaging_inr),
            ("transport", expenses.transportation_inr), ("fixed", expenses.fixed_expenses_inr),
        )
    ]
    non_transport = expenses.total_expenditure_inr - expenses.transportation_inr
    plans = []
    for label, plan in (("baseline", routes.baseline), ("optimized", routes.optimized)):
        cost = _route_amount(plan.transport_cost_inr)
        plans.append(PlanPoint(
            plan=label, transport_paise=int(cost * 100),
            expenditure_paise=int((non_transport + cost) * 100),
            delivered_meals=plan.delivered_meals, unserved_meals=plan.unserved_meals,
        ))
    return ChartData(expenses=points, plans=plans)


def analyze(request: FinanceRequest) -> FinanceResponse:
    prepared = request.prepared_meals
    food = prepared * request.food_cost_per_meal_inr
    packaging = prepared * request.packaging_cost_per_meal_inr
    non_transport = food + packaging + request.fixed_expenses_inr
    available = request.operational_budget_inr - non_transport - request.contingency_reserve_inr
    requested = _route_amount(request.routing.transport_budget_inr)
    effective = min(requested, max(ZERO, available))
    # Bridge only at the Phase 2 schema boundary. The solver converts back to paise.
    routing = request.routing.model_copy(update={"transport_budget_inr": float(effective)})
    routes = optimize(routing, prepared_meals=prepared)
    comparison = _comparison(routes, non_transport)
    delivered = routes.optimized.delivered_meals
    transport = comparison.optimized_transport_cost_inr
    total = non_transport + transport
    remaining = request.operational_budget_inr - total
    budget = BudgetSummary(
        operational_budget_inr=request.operational_budget_inr,
        requested_transport_budget_inr=requested,
        effective_transport_budget_inr=effective,
        contingency_reserve_inr=request.contingency_reserve_inr,
        remaining_budget_inr=remaining,
        balance_after_reserve_inr=remaining - request.contingency_reserve_inr,
        budget_utilization_pct=_ratio(total * 100, request.operational_budget_inr),
    )
    expenses = PlannedExpenses(
        food_preparation_inr=food, packaging_inr=packaging, transportation_inr=transport,
        fixed_expenses_inr=request.fixed_expenses_inr, total_expenditure_inr=total,
    )
    metrics = CostMetrics(
        prepared_meals=prepared, delivered_meals=delivered, undelivered_meals=prepared - delivered,
        undelivered_food_and_packaging_inr=(prepared - delivered) * (
            request.food_cost_per_meal_inr + request.packaging_cost_per_meal_inr
        ),
        cost_per_prepared_meal_inr=_ratio(total, prepared),
        cost_per_delivered_meal_inr=comparison.optimized_cost_per_delivered_meal_inr,
        transport_cost_per_delivered_meal_inr=_ratio(transport, delivered),
    )
    gaps = FundingShortfall(
        expenditure_shortfall_inr=max(ZERO, -remaining),
        current_plan_including_reserve_inr=max(ZERO, -budget.balance_after_reserve_inr),
        target=_project_target(request, budget, expenses, delivered),
    )
    warnings, recommendations = _guidance(budget, expenses, metrics, gaps, comparison, routes)
    return FinanceResponse(
        budget_summary=budget, planned_expenses=expenses,
        actual_expenditure_inr=request.actual_expenditure_inr,
        cost_metrics=metrics, baseline_comparison=comparison, funding_shortfall=gaps,
        donation_ledger=summarize_donations(request.donations),
        warnings=warnings, recommendations=recommendations, chart_data=_charts(routes, expenses),
        assumptions=[
            "Both plans prepare and package the same stock. Undelivered costs are already included.",
            "Transport includes vehicle rates and returns once. Fixed costs must exclude these charges.",
            "Reserves reduce spending capacity. Actual expenditure is separately reported by the caller.",
            "Synthetic donations are informational and never change the operational budget.",
            "Current gaps use the selected routes. Targets extrapolate extra costs without routing them.",
            "Ratios round half up to two decimals. A zero denominator gives null.",
        ],
        routing=routes,
    )
