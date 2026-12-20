"""Targeted solver cases with tiny, independently understandable instances."""

import math

import pytest
from ortools.sat.python import cp_model

from app.routing_schemas import OptimizeRequest
from app.services.optimizer import optimize
from app.services.routing import build_problem, haversine_km

KITCHEN = dict(id="K", name="Kitchen", latitude=0, longitude=0)
VAN = dict(id="V", capacity_meals=100, cost_per_km_inr=10, insulation_type="insulated_box")


def shelter(key="A", lon=0.009, meals=40, priority="medium", service=0):
    return dict(id=key, name=key, latitude=0, longitude=lon, demand_meals=meals,
                priority=priority, service_minutes=service)


def request(**changes):
    data = dict(kitchen=KITCHEN, shelters=[shelter()], vehicles=[VAN],
                initial_temp_c=80, ambient_temp_c=5, target_temp_c=60,
                speed_kmh=60, transport_budget_inr=1000)
    return OptimizeRequest.model_validate(data | changes)


def test_haversine_and_conservative_travel_time_matrices():
    data = request(shelters=[shelter(lon=1), shelter("B", lon=0)])
    assert haversine_km(data.kitchen, data.shelters[0]) == pytest.approx(111.194927, abs=1e-6)
    p = build_problem(data)
    assert p.metres == [[0, 111195, 0], [111195, 0, 111195], [0, 111195, 0]]
    assert p.seconds[0][1] == p.seconds[1][0] == 6672
    slower = build_problem(request(speed_kmh=30, road_distance_factor=1.2))
    assert slower.metres[0][1] == 1201
    assert slower.seconds[0][1] == 145


def test_real_cost_of_a_round_trip_and_exact_budget_boundary():
    result = optimize(request(transport_budget_inr=20.02))
    for plan in (result.baseline, result.optimized):
        route = plan.routes[0]
        assert route.stops[0].estimated_leg_km == 1.001
        assert route.estimated_distance_km == 2.002
        assert route.stops[0].estimated_arrival_minutes == 61 / 60
        assert route.estimated_return_minutes == 122 / 60
        assert plan.transport_cost_inr == 20.02
        assert plan.remaining_budget_inr == 0
    too_little = optimize(request(transport_budget_inr=20.01))
    for plan in (too_little.baseline, too_little.optimized):
        assert plan.service_status == "none"
        assert plan.budget_warnings
        assert plan.unserved_shelters[0].reasons == ["transport_budget"]


def test_zero_budget_blocks_paid_travel_but_permits_free_travel():
    blocked = optimize(request(transport_budget_inr=0))
    assert blocked.optimized.unserved_meals == 40
    assert blocked.optimized.transport_cost_inr == 0
    free = optimize(request(transport_budget_inr=0, vehicles=[VAN | {"cost_per_km_inr": 0}]))
    assert free.optimized.delivered_meals == 40
    assert free.optimized.remaining_budget_inr == 0


def test_budget_is_shared_even_when_each_trip_individually_fits():
    result = optimize(request(
        transport_budget_inr=21, vehicles=[VAN, VAN | {"id": "V2"}],
        shelters=[shelter(meals=80), shelter("B", lon=-0.009, meals=80)],
    ))
    assert result.optimized.delivered_meals == 80
    assert result.optimized.transport_cost_inr == 20.02
    assert result.optimized.unserved_meals == 80
    assert "transport_budget" in result.optimized.unserved_shelters[0].reasons


def test_whole_shelter_cannot_be_split_over_two_vehicles():
    result = optimize(request(
        vehicles=[VAN, VAN | {"id": "V2"}], shelters=[shelter(meals=101)],
    ))
    assert result.optimized.service_status == "none"
    assert result.optimized.unserved_shelters[0].reasons == ["capacity"]
    assert result.optimized.unserved_meals == 101
    assert result.optimized.minimum_arrival_temp_c is None
    assert result.comparison.minimum_arrival_temp_c_delta is None
    assert result.solver_status == "OPTIMAL"  # dropping demand is explicitly permitted


def test_available_vehicle_and_vehicle_specific_insulation_override_cheaper_travel():
    vehicles = [
        VAN | {"cost_per_km_inr": 1, "insulation_type": "basic_box"},
        VAN | {"id": "V2", "insulation_type": "thermal_carrier"},
        VAN | {"id": "V3", "available": False, "cost_per_km_inr": 0},
    ]
    result = optimize(request(vehicles=vehicles, shelters=[shelter(lon=0.3)]))
    basic, insulated, unavailable = result.optimized.routes
    assert basic.max_delivery_minutes < 34 < insulated.max_delivery_minutes
    assert not basic.stops and not unavailable.stops
    assert insulated.stops[0].id == "A"
    assert insulated.stops[0].predicted_temp_c >= 60


def test_earlier_service_counts_but_final_service_and_return_have_no_deadline():
    custom = dict(id="V", capacity_meals=100, cost_per_km_inr=10,
                  cooling_coefficient_per_minute=math.log(75 / 55) / 4)
    fast = optimize(request(vehicles=[custom], shelters=[shelter(), shelter("B", 0.018)]))
    assert fast.optimized.delivered_meals == 80
    slow = optimize(request(vehicles=[custom], shelters=[
        shelter(service=5), shelter("B", 0.018, service=5),
    ]))
    for plan in (slow.optimized, slow.baseline):
        assert plan.delivered_meals == 40
        assert plan.routes[0].estimated_return_minutes > 4
        assert plan.unserved_shelters[0].reasons == ["thermal_deadline"]
        assert plan.thermal_warnings
        assert not plan.constraint_violations


def test_zero_deadline_allows_only_a_colocated_stop():
    result = optimize(request(initial_temp_c=60, shelters=[shelter(), shelter("B", 0)]))
    route = result.optimized.routes[0]
    assert route.max_delivery_minutes == 0
    assert [s.id for s in route.stops] == ["B"]
    assert route.stops[0].predicted_temp_c == 60
    assert result.optimized.unserved_shelters[0].id == "A"


@pytest.mark.parametrize("ambient", [5, 95])
def test_initial_violation_blocks_even_colocated_or_warming_deliveries(ambient):
    result = optimize(request(initial_temp_c=55, ambient_temp_c=ambient, shelters=[shelter(lon=0)]))
    assert result.optimized.service_status == "none"
    assert result.optimized.thermal_warnings
    assert result.optimized.unserved_shelters[0].reasons == ["initial_below_target"]


@pytest.mark.parametrize("ambient", [60, 85])
def test_unlimited_deadline_has_no_artificial_cutoff(ambient):
    result = optimize(request(ambient_temp_c=ambient, shelters=[
        shelter(service=1440), shelter("B", 0.018, service=1440),
    ]))
    route = result.optimized.routes[0]
    assert route.max_delivery_minutes is None
    assert route.deadline_status == "no_deadline"
    assert route.stops[-1].estimated_arrival_minutes > 1440


def test_all_vehicles_unavailable():
    plan = optimize(request(vehicles=[VAN | {"available": False}])).optimized
    assert plan.service_status == "none"
    assert plan.unserved_shelters[0].reasons == ["no_available_vehicle"]
    assert plan.transport_cost_inr == plan.estimated_distance_km == 0


def test_high_priority_outweighs_more_meals_and_reports_the_tradeoff():
    data = request(shelters=[shelter(meals=100), shelter("B", 0.03, 1, "high")])
    result = optimize(data)
    assert result.baseline.delivered_meals == 100
    assert result.optimized.high_priority_meals_delivered == 1
    assert result.optimized.delivered_meals == 1
    assert result.comparison.delivered_meals_delta == -99
    assert "Fewer meals" in result.comparison.note
    assert result.optimality_proven
    assert list(result.solver_stages.values()) == ["OPTIMAL"] * 3


def test_same_priority_prefers_more_meals_over_cheaper_route():
    result = optimize(request(shelters=[shelter(meals=40), shelter("B", 0.02, 80)]))
    assert result.optimized.delivered_meals == 80
    assert result.optimized.transport_cost_inr > result.baseline.transport_cost_inr


def test_cost_then_distance_tiebreakers():
    result = optimize(request(vehicles=[VAN, VAN | {"id": "cheap", "cost_per_km_inr": 5}]))
    assert result.optimized.routes[1].delivered_meals == 40
    free = optimize(request(
        vehicles=[VAN | {"cost_per_km_inr": 0}],
        shelters=[shelter(meals=80), shelter("B", 0.02, 80)],
    ))
    assert free.optimized.routes[0].stops[0].id == "A"


def test_timeout_with_no_incumbent_returns_labelled_baseline(monkeypatch):
    monkeypatch.setattr(cp_model.CpSolver, "solve", lambda self, model: cp_model.UNKNOWN)
    result = optimize(request())
    assert result.solver_status == "UNKNOWN"
    assert result.solver_stages == {"unserved_penalty": "UNKNOWN"}
    assert not result.optimality_proven
    assert result.solution_source == "baseline_fallback"
    assert result.optimized == result.baseline
