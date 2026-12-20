"""Compare full re-optimisations with a single resolved reference temperature."""

from ..finance_schemas import FinanceRequest
from ..weather_schemas import (
    DisruptionDelta, DisruptionRequest, DisruptionResponse, PlanSummary, Scenario,
)
from .finance import analyze
from .weather import resolve_plan


def _summary(request: FinanceRequest) -> PlanSummary:
    report = analyze(request)
    routes = report.routing
    plan = routes.optimized
    return PlanSummary(
        ambient_temp_c=routes.assumptions.ambient_temp_c,
        service_status=plan.service_status, solution_source=routes.solution_source,
        optimality_proven=routes.optimality_proven,
        delivered_meals=plan.delivered_meals,
        unserved_meals=plan.unserved_meals,
        high_priority_meals_delivered=plan.high_priority_meals_delivered,
        deadline_minutes_by_vehicle={v.vehicle_id: v.max_delivery_minutes for v in plan.routes},
        arrival_temp_c_by_shelter={
            s.id: s.predicted_temp_c for v in plan.routes for s in v.stops
        },
        minimum_arrival_temp_c=plan.minimum_arrival_temp_c,
        transport_cost_inr=report.planned_expenses.transportation_inr,
        total_expenditure_inr=report.planned_expenses.total_expenditure_inr,
        cost_per_delivered_meal_inr=report.cost_metrics.cost_per_delivered_meal_inr,
    )


def _delta(reference: PlanSummary, scenario: PlanSummary) -> DisruptionDelta:
    def difference(after, before):
        return None if after is None or before is None else after - before

    original = reference.arrival_temp_c_by_shelter
    current = scenario.arrival_temp_c_by_shelter
    return DisruptionDelta(
        delivered_meals=scenario.delivered_meals - reference.delivered_meals,
        unserved_meals=scenario.unserved_meals - reference.unserved_meals,
        high_priority_meals_delivered=(
            scenario.high_priority_meals_delivered - reference.high_priority_meals_delivered
        ),
        newly_served=sorted(current.keys() - original.keys()),
        no_longer_served=sorted(original.keys() - current.keys()),
        deadline_minutes_by_vehicle={
            key: difference(value, reference.deadline_minutes_by_vehicle[key])
            for key, value in scenario.deadline_minutes_by_vehicle.items()
        },
        arrival_temp_c_by_shelter={
            key: current[key] - original[key] for key in current if key in original
        },
        minimum_arrival_temp_c=difference(
            scenario.minimum_arrival_temp_c, reference.minimum_arrival_temp_c
        ),
        transport_cost_inr=scenario.transport_cost_inr - reference.transport_cost_inr,
        total_expenditure_inr=scenario.total_expenditure_inr - reference.total_expenditure_inr,
        cost_per_delivered_meal_inr=difference(
            scenario.cost_per_delivered_meal_inr, reference.cost_per_delivered_meal_inr
        ),
    )


def compare_weather(request: DisruptionRequest) -> DisruptionResponse:
    plan, context = resolve_plan(request.plan)
    reference = _summary(plan)
    summaries = {reference.ambient_temp_c: reference}
    scenarios = []
    for temperature in request.scenario_temperatures_c:
        if temperature not in summaries:
            routing = plan.routing.model_copy(update={"ambient_temp_c": temperature})
            summaries[temperature] = _summary(plan.model_copy(update={"routing": routing}))
        summary = summaries[temperature]
        scenarios.append(Scenario(plan=summary, delta=_delta(reference, summary)))
    return DisruptionResponse(
        temperature_context=context, reference=reference, scenarios=scenarios
    )
