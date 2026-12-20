"""Deterministic baseline and route replay shared by both planners."""

from dataclasses import dataclass

from ..routing_schemas import (
    Comparison, DeliveryPlan, DeliveryStop, UnservedShelter, VehicleRoute,
)
from .routing import Problem, Routes, Truck
from .thermal import temperature_point


@dataclass(frozen=True)
class Trip:
    last: int = 0
    meals: int = 0
    arrival: int = 0
    cost: int = 0  # includes the return to the kitchen
    metres: int = 0

    outbound: int = 0

    def append(self, p: Problem, truck: Truck, node: int) -> "Trip":
        def extra(matrix: list[list[int]]) -> int:
            # Replace the previous homeward leg with a visit and a new return.
            return matrix[self.last][node] + matrix[node][0] - matrix[self.last][0]

        return Trip(
            node,
            self.meals + p.meals[node],
            self.arrival + p.service[self.last] + p.seconds[self.last][node],
            self.cost + extra(truck.costs),
            self.metres + extra(p.metres),
            self.outbound + p.metres[self.last][node],
        )

    def blockers(self, truck: Truck, budget: int) -> set[str]:
        reasons = set()
        if self.outbound > 15000:
            reasons.add("delivery_range_15_km")
        if self.meals > truck.vehicle.capacity_meals:
            reasons.add("capacity")
        if self.arrival > truck.latest_second:
            reasons.add("thermal_deadline")
        if self.cost > budget:
            reasons.add("transport_budget")
        return reasons


def nearest_neighbour(p: Problem) -> Routes:
    """Visit the closest feasible remaining stop in input fleet order."""
    remaining = set(p.nodes)
    budget = p.budget
    stock = p.prepared_meals
    routes: Routes = []
    for truck in p.trucks:
        route: list[int] = []
        routes.append(route)
        if not truck.vehicle.available:
            continue
        trip = Trip()
        while remaining:
            def key(node: int) -> tuple[int, str]:
                return p.metres[trip.last][node], p.request.shelters[node - 1].id

            for node in sorted(remaining, key=key):
                candidate = trip.append(p, truck, node)
                if candidate.meals <= stock and not candidate.blockers(truck, budget):
                    trip = candidate
                    route.append(node)
                    remaining.remove(node)
                    break
            else:
                break
        budget -= trip.cost
        stock -= trip.meals
    return routes


def _explain(p: Problem, trips: list[Trip], node: int, remaining: int, stock: int) -> list[str]:
    """Explain appending to these specific routes, without claiming global infeasibility."""
    if p.request.initial_temp_c < p.request.target_temp_c:
        return ["initial_below_target"]
    reasons = set()
    for truck, trip in zip(p.trucks, trips, strict=True):
        if truck.vehicle.available:
            candidate = trip.append(p, truck, node)
            blocked = candidate.blockers(truck, remaining + trip.cost)
            if p.meals[node] > stock:
                blocked.add("prepared_meals")
            if not blocked:
                return ["not_selected"]
            reasons.update(blocked)
    return sorted(reasons) or ["no_available_vehicle"]


def make_plan(p: Problem, routes: Routes) -> DeliveryPlan:
    """Recompute loads, times and round trips from the stop order, independent of solver values."""
    seen = set()
    violations = []
    thermal_warnings = []
    budget_warnings = []
    trips = []
    reports = []
    temperatures = []
    high_meals = 0
    if p.request.initial_temp_c < p.request.target_temp_c:
        thermal_warnings.append("The meal starts below the target. No dispatch is allowed.")

    for truck, route in zip(p.trucks, routes, strict=True):
        v = truck.vehicle
        profile = truck.thermal
        trip = Trip()
        stops = []
        if route and not v.available:
            violations.append(f"{v.id} is unavailable.")
        if v.available and profile.deadline_status == "finite" and truck.latest_second == 0:
            thermal_warnings.append(f"{v.id} can only deliver at minute zero.")
        for node in route:
            shelter = p.request.shelters[node - 1]
            if node in seen:
                violations.append(f"Duplicate delivery to {shelter.id}.")
            seen.add(node)
            leg = p.metres[trip.last][node]
            trip = trip.append(p, truck, node)
            if trip.outbound > 15000:
                violations.append(f"{v.id} exceeds 15 km delivery range.")
            elapsed = trip.arrival / 60
            point = temperature_point(profile, elapsed)
            if trip.arrival > truck.latest_second or point.below_target:
                violations.append(f"Thermal deadline missed at {shelter.id}.")
            temperatures.append(point.predicted_temp_c)
            if shelter.priority == "high":
                high_meals += shelter.demand_meals
            stops.append(DeliveryStop(
                **shelter.model_dump(exclude={"demand_meals"}),
                delivered_meals=shelter.demand_meals,
                estimated_leg_km=leg / 1000,
                estimated_arrival_minutes=elapsed,
                predicted_temp_c=point.predicted_temp_c,
            ))
        if trip.meals > v.capacity_meals:
            violations.append(f"Capacity exceeded on {v.id}.")
        trips.append(trip)
        return_seconds = trip.arrival + p.service[trip.last] + p.seconds[trip.last][0]
        reports.append(VehicleRoute(
            vehicle_id=v.id, available=v.available, capacity_meals=v.capacity_meals,
            delivered_meals=trip.meals, utilization_pct=round(trip.meals * 100 / v.capacity_meals, 2),
            insulation_type=profile.insulation_type,
            cooling_coefficient_per_minute=profile.cooling_coefficient_per_minute,
            deadline_status=profile.deadline_status, max_delivery_minutes=profile.max_delivery_minutes,
            stops=stops, estimated_distance_km=trip.metres / 1000,
            estimated_return_minutes=return_seconds / 60, transport_cost_inr=trip.cost / 100,
        ))

    spent = sum(t.cost for t in trips)
    delivered = sum(t.meals for t in trips)
    if delivered > p.prepared_meals:
        violations.append("Prepared meal stock exceeded.")
    if spent > p.budget:
        violations.append("Fleet transportation budget exceeded.")
    missing = []
    for node in p.nodes:
        if node in seen:
            continue
        shelter = p.request.shelters[node - 1]
        reasons = _explain(p, trips, node, p.budget - spent, p.prepared_meals - delivered)
        missing.append(UnservedShelter(**shelter.model_dump(), reasons=reasons))
        if "thermal_deadline" in reasons:
            thermal_warnings.append(f"A thermal deadline blocks at least one route extension to {shelter.id}.")
        if "transport_budget" in reasons:
            budget_warnings.append(f"The budget blocks at least one route extension to {shelter.id}.")
    if spent == p.budget:
        budget_warnings.append("No transport budget remains.")

    return DeliveryPlan(
        service_status="full" if not missing else ("partial" if seen else "none"),
        routes=reports, delivered_meals=delivered,
        high_priority_meals_delivered=high_meals,
        unserved_meals=sum(s.demand_meals for s in missing), unserved_shelters=missing,
        estimated_distance_km=sum(t.metres for t in trips) / 1000,
        transport_cost_inr=spent / 100, remaining_budget_inr=(p.budget - spent) / 100,
        minimum_arrival_temp_c=min(temperatures, default=None),
        thermal_warnings=thermal_warnings, budget_warnings=budget_warnings,
        constraint_violations=violations,
    )


def compare(optimized: DeliveryPlan, baseline: DeliveryPlan) -> Comparison:
    temps = (optimized.minimum_arrival_temp_c, baseline.minimum_arrival_temp_c)
    meals = optimized.delivered_meals - baseline.delivered_meals
    high = optimized.high_priority_meals_delivered - baseline.high_priority_meals_delivered
    if meals < 0:
        note = "Fewer meals delivered in exchange for higher priority coverage. Compare cost with care."
    elif meals > 0 or high:
        note = "Service differs between plans. The cost difference includes changed coverage."
    else:
        note = "Equal total and high-priority meal counts. The shelters served may differ."
    return Comparison(
        delivered_meals_delta=meals, high_priority_meals_delta=high,
        unserved_meals_delta=optimized.unserved_meals - baseline.unserved_meals,
        estimated_distance_km_delta=round(optimized.estimated_distance_km - baseline.estimated_distance_km, 3),
        transport_cost_inr_delta=round(optimized.transport_cost_inr - baseline.transport_cost_inr, 2),
        minimum_arrival_temp_c_delta=None if None in temps else temps[0] - temps[1],
        constraint_violations_delta=len(optimized.constraint_violations) - len(baseline.constraint_violations),
        note=note,
    )
