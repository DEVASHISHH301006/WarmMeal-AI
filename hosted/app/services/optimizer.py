"""Whole-shelter capacitated routing with Google OR-Tools CP-SAT."""

from time import monotonic

from ortools.sat.python import cp_model

from ..routing_schemas import Assumptions, DeliveryPlan, OptimizeRequest, OptimizeResponse
from .planning import compare, make_plan, nearest_neighbour
from .routing import Problem, Routes, build_problem

Edges = dict[tuple[int, int], cp_model.IntVar]


def _model(p: Problem):
    model = cp_model.CpModel()
    # One shared time variable per shelter works because deliveries cannot be split.
    arrival = [0] + [model.new_int_var(0, p.horizon, f"time_{i}") for i in p.nodes]
    visits = {i: [] for i in p.nodes}
    costs, distances = [], []
    fleet_edges: list[Edges] = []

    for v, truck in enumerate(p.trucks):
        edges: Edges = {}
        fleet_edges.append(edges)
        if not truck.vehicle.available:
            continue
        # Exclude even an isolated round trip if it would break a hard limit.
        eligible = [
            i for i in p.nodes
            if p.meals[i] <= truck.vehicle.capacity_meals
            and p.seconds[0][i] <= truck.latest_second
            and truck.costs[0][i] + truck.costs[i][0] <= p.budget
        ]
        if not eligible:
            continue

        used = model.new_bool_var(f"used_{v}")
        circuit = [(0, 0, used.Not())]
        loads = []
        for i in eligible:
            visit = model.new_bool_var(f"visit_{v}_{i}")
            visits[i].append(visit)
            loads.append(p.meals[i] * visit)
            # A self-loop skips this shelter. A real visit must include the depot.
            circuit.append((i, i, visit.Not()))
            model.add_implication(visit, used)
            model.add(arrival[i] <= truck.latest_second).only_enforce_if(visit)
        model.add(sum(loads) <= truck.vehicle.capacity_meals)

        for i in [0, *eligible]:
            for j in [0, *eligible]:
                if i == j:
                    continue
                arc = model.new_bool_var(f"arc_{v}_{i}_{j}")
                edges[i, j] = arc
                circuit.append((i, j, arc))
                costs.append(truck.costs[i][j] * arc)
                distances.append(p.metres[i][j] * arc)
                if j != 0:
                    # The return is priced but has no meal arrival deadline.
                    model.add(
                        arrival[j] == arrival[i] + p.service[i] + p.seconds[i][j]
                    ).only_enforce_if(arc)
        # Only the outbound path carries meals.
        model.add(sum(p.metres[i][j]*arc for (i,j),arc in edges.items() if j!=0)<=15000)
        model.add_circuit(circuit)

    penalties = []
    unserved = []
    high_weight = sum(p.meals) + 1
    for i in p.nodes:
        dropped = model.new_bool_var(f"unserved_{i}")
        model.add(sum(visits[i]) + dropped == 1)
        unserved.append(p.meals[i] * dropped)
        high = p.request.shelters[i - 1].priority == "high"
        # One lost high-priority meal outweighs the entire possible total demand.
        penalties.append(p.meals[i] * (1 + high_weight * high) * dropped)

    if p.prepared_meals < sum(p.meals):
        model.add(sum(unserved) >= sum(p.meals) - p.prepared_meals)
    cost = sum(costs)
    model.add(cost <= p.budget)
    return model, fleet_edges, {
        "unserved_penalty": sum(penalties),
        "transport_cost": cost,
        "distance": sum(distances),
    }


def _extract(solver: cp_model.CpSolver, fleet_edges: list[Edges]) -> Routes:
    routes = []
    for edges in fleet_edges:
        following = {i: j for (i, j), arc in edges.items() if solver.boolean_value(arc)}
        route = []
        node = following.get(0, 0)
        while node:
            route.append(node)
            node = following[node]
        routes.append(route)
    return routes


def _search(p: Problem, baseline: Routes) -> tuple[Routes | None, dict[str, str]]:
    model, fleet_edges, objectives = _model(p)
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 0
    end = monotonic() + p.request.solver_time_limit_seconds
    incumbent = None
    stages = {}
    for name, objective in objectives.items():
        remaining = end - monotonic()
        if remaining <= 0 and stages:
            break
        model.minimize(objective)
        model.clear_hints()
        for edges, route in zip(fleet_edges, incumbent or baseline, strict=True):
            selected = set(zip([0, *route], [*route, 0], strict=True))
            for pair, arc in edges.items():
                model.add_hint(arc, int(pair in selected))
        solver.parameters.max_time_in_seconds = max(0.000001, end - monotonic())
        status = solver.solve(model)
        stages[name] = solver.status_name(status)
        if status not in (cp_model.FEASIBLE, cp_model.OPTIMAL):
            break
        incumbent = _extract(solver, fleet_edges)
        if status != cp_model.OPTIMAL:
            break
        # Fix the proven minimum before considering a lower-priority objective.
        model.add(objective == solver.value(objective))
    return incumbent, stages


def _rank(plan: DeliveryPlan) -> tuple[int, int, float, float]:
    return (-plan.high_priority_meals_delivered, -plan.delivered_meals,
            plan.transport_cost_inr, plan.estimated_distance_km)


def optimize(request: OptimizeRequest, *, prepared_meals: int | None = None) -> OptimizeResponse:
    p = build_problem(request, prepared_meals=prepared_meals)
    greedy = nearest_neighbour(p)
    baseline = make_plan(p, greedy)
    routes, stages = _search(p, greedy)
    candidate = make_plan(p, routes) if routes is not None else None
    # A short search may find no incumbent or one worse than the feasible hint.
    fallback = (
        candidate is None or bool(candidate.constraint_violations)
        or _rank(candidate) > _rank(baseline)
    )
    chosen = baseline if fallback else candidate
    return OptimizeResponse(
        solver_status=list(stages.values())[-1],
        solver_stages=stages,
        optimality_proven=not fallback and len(stages) == 3
        and all(value == "OPTIMAL" for value in stages.values()),
        solution_source="baseline_fallback" if fallback else "ortools",
        kitchen=request.kitchen,
        optimized=chosen,
        baseline=baseline,
        comparison=compare(chosen, baseline),
        assumptions=Assumptions(**request.model_dump(exclude={"kitchen", "shelters", "vehicles"})),
    )
