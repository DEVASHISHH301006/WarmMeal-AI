"""Black-box API checks. This oracle does not use the application routing services."""

import math
from copy import deepcopy
from itertools import permutations, product

import httpx
import pytest

from app.main import app

PATH = "/api/v1/optimize"
PRESETS = {"basic_box": 0.012, "insulated_box": 0.007, "thermal_carrier": 0.004}
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as session:
        yield session


def example(key):
    operation = app.openapi()["paths"][PATH]["post"]
    examples = operation["requestBody"]["content"]["application/json"]["examples"]
    return deepcopy(examples[key]["value"])


def leg(a, b, vehicle, data):
    # Independent spherical law of cosines for the synthetic city coordinates.
    a_lat, b_lat = map(math.radians, (a["latitude"], b["latitude"]))
    d_lon = math.radians(b["longitude"] - a["longitude"])
    dot = math.sin(a_lat) * math.sin(b_lat) + math.cos(a_lat) * math.cos(b_lat) * math.cos(d_lon)
    km = 0 if a == b else 6371 * math.acos(max(-1, min(1, dot)))
    metres = math.ceil(1000 * km * data["road_distance_factor"])
    seconds = math.ceil(metres * 3.6 / data["speed_kmh"])
    rate = round(vehicle["cost_per_km_inr"] * 100)
    return metres, seconds, math.ceil(metres * rate / 1000)


def audit(data, plan):
    shelters = {s["id"]: s for s in data["shelters"]}
    seen = set()
    totals = dict(meals=0, high=0, metres=0, paise=0)
    temperatures = []
    for v, route in zip(data["vehicles"], plan["routes"], strict=True):
        assert route["vehicle_id"] == v["id"]
        assert route["available"] == v.get("available", True)
        assert route["available"] or not route["stops"]
        previous = data["kitchen"]
        load = elapsed = distance = cost = 0
        k = PRESETS[v["insulation_type"]]
        ambient = data["ambient_temp_c"]
        target = data["target_temp_c"]
        initial = data["initial_temp_c"]
        deadline = math.log((initial - ambient) / (target - ambient)) / k
        assert route["max_delivery_minutes"] == pytest.approx(deadline)
        for stop in route["stops"]:
            s = shelters[stop["id"]]
            assert s["id"] not in seen
            seen.add(s["id"])
            for field in ("latitude", "longitude", "priority", "service_minutes", "name"):
                assert stop[field] == s[field]
            assert stop["delivered_meals"] == s["demand_meals"]
            load += s["demand_meals"]
            if s["priority"] == "high":
                totals["high"] += s["demand_meals"]
            metres, seconds, paise = leg(previous, s, v, data)
            distance += metres
            cost += paise
            elapsed += seconds
            assert stop["estimated_leg_km"] == metres / 1000
            assert stop["estimated_arrival_minutes"] == elapsed / 60
            assert elapsed / 60 <= deadline
            temp = ambient + (initial - ambient) * math.exp(-k * elapsed / 60)
            assert stop["predicted_temp_c"] == pytest.approx(temp)
            assert temp >= target
            temperatures.append(temp)
            elapsed += s["service_minutes"] * 60
            previous = s

        metres, seconds, paise = leg(previous, data["kitchen"], v, data)
        distance += metres
        cost += paise
        assert load == route["delivered_meals"] <= v["capacity_meals"]
        assert route["utilization_pct"] == round(100 * load / v["capacity_meals"], 2)
        assert route["estimated_return_minutes"] == (elapsed + seconds) / 60
        assert route["estimated_distance_km"] == distance / 1000
        assert route["transport_cost_inr"] == cost / 100
        totals["meals"] += load
        totals["metres"] += distance
        totals["paise"] += cost

    missed = plan["unserved_shelters"]
    assert {s["id"] for s in missed} == shelters.keys() - seen
    assert len(missed) == len(shelters) - len(seen)
    assert all(s["reasons"] for s in missed)
    assert sum(s["demand_meals"] for s in missed) == plan["unserved_meals"]
    assert totals["meals"] == plan["delivered_meals"]
    assert totals["high"] == plan["high_priority_meals_delivered"]
    assert totals["metres"] / 1000 == plan["estimated_distance_km"]
    assert totals["paise"] / 100 == plan["transport_cost_inr"] <= data["transport_budget_inr"]
    assert plan["remaining_budget_inr"] == pytest.approx(data["transport_budget_inr"] - totals["paise"] / 100)
    assert plan["minimum_arrival_temp_c"] == pytest.approx(min(temperatures))
    assert plan["constraint_violations"] == []
    return (-totals["high"], -totals["meals"], totals["paise"], totals["metres"])


def feasible_tours(data, vehicle):
    """Exhaustive reference only for the small seven-shelter Swagger examples."""
    yield (0, 0, 0, 0, 0)
    if not vehicle.get("available", True):
        return
    sites = [data["kitchen"], *data["shelters"]]
    matrix = [[leg(a, b, vehicle, data) for b in sites] for a in sites]
    k = PRESETS[vehicle["insulation_type"]]
    ambient = data["ambient_temp_c"]
    capacity = vehicle["capacity_meals"]
    max_count = capacity // min(s["demand_meals"] for s in data["shelters"])
    for size in range(1, min(len(sites) - 1, max_count) + 1):
        for sequence in permutations(range(1, len(sites)), size):
            meals = sum(sites[i]["demand_meals"] for i in sequence)
            if meals > capacity:
                continue
            mask = high = cost = metres = elapsed = previous = 0
            for i in sequence:
                distance, seconds, paise = matrix[previous][i]
                elapsed += seconds
                temp = ambient + (data["initial_temp_c"] - ambient) * math.exp(-k * elapsed / 60)
                if temp < data["target_temp_c"]:
                    break
                mask |= 1 << i
                if sites[i]["priority"] == "high":
                    high += sites[i]["demand_meals"]
                cost += paise
                metres += distance
                elapsed += sites[i]["service_minutes"] * 60
                previous = i
            else:
                home, _, price = matrix[previous][0]
                yield (mask, -high, -meals, cost + price, metres + home)


def exhaustive_best(data):
    best = None
    for tours in product(*(feasible_tours(data, v) for v in data["vehicles"])):
        visited = 0
        for tour in tours:
            if visited & tour[0]:
                break
            visited |= tour[0]
        else:
            score = tuple(sum(t[i] for t in tours) for i in range(1, 5))
            if score[2] <= 100 * data["transport_budget_inr"]:
                best = score if best is None else min(best, score)
    return best


@pytest.mark.parametrize("key", list("ABCDE"))
async def test_scenarios_are_feasible_and_match_exhaustive_search(key, client):
    data = example(key)
    response = await client.post(PATH, json=data)
    assert response.status_code == 200
    result = response.json()
    assert result["kitchen"] == data["kitchen"]
    baseline = audit(data, result["baseline"])
    optimized = audit(data, result["optimized"])
    assert optimized <= baseline
    assert optimized == exhaustive_best(data)
    assert result["solver_status"] == "OPTIMAL"
    assert result["optimality_proven"]
    assert result["solution_source"] == "ortools"
    delta = result["comparison"]
    assert delta["delivered_meals_delta"] == baseline[1] - optimized[1]
    assert delta["transport_cost_inr_delta"] == (optimized[2] - baseline[2]) / 100
    assert delta["estimated_distance_km_delta"] == (optimized[3] - baseline[3]) / 1000
    assert delta["constraint_violations_delta"] == 0


@pytest.mark.parametrize(("path", "value"), [
    (("vehicles",), []),
    (("shelters",), []),
    (("vehicles", 0, "capacity_meals"), 0),
    (("vehicles", 0, "available"), "false"),
    (("vehicles", 0, "cost_per_km_inr"), -0.01),
    (("vehicles", 0, "cost_per_km_inr"), 1.999),
    (("vehicles", 0, "cooling_coefficient_per_minute"), 0.02),
    (("vehicles", 0, "id"), "V02"),
    (("shelters", 0, "id"), "K01"),
    (("shelters", 0, "demand_meals"), -1),
    (("shelters", 0, "service_minutes"), -1),
    (("shelters", 0, "latitude"), 91),
    (("shelters", 0, "priority"), "urgent"),
    (("transport_budget_inr",), -1),
    (("transport_budget_inr",), 100.001),
    (("speed_kmh",), 0),
    (("solver_time_limit_seconds",), 0),
    (("solver_time_limit_seconds",), 1000),
    (("road_distance_factor",), 0.5),
    (("extra_option",), True),
])
async def test_api_validation(path, value, client):
    data = example("A")
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    response = await client.post(PATH, json=data)
    assert response.status_code == 422
    issue = response.json()["detail"][0]
    assert set(issue) == {"loc", "msg", "type"}
    assert issue["loc"][0] == "body"
