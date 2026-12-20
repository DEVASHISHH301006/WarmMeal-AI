"""Exercise the real finance API, including all six synthetic Swagger scenarios."""

import json
import re
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from app.main import app
from tests.test_optimize_api import audit

PATH = "/api/v1/finance/analyze"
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


def example(key="A"):
    operation = app.openapi()["paths"][PATH]["post"]
    examples = operation["requestBody"]["content"]["application/json"]["examples"]
    assert set(examples) == set("ABCDEF")
    assert "synthetic" in examples[key]["description"].lower()
    return deepcopy(examples[key]["value"])


async def test_finance_contract_examples_round_trip(client):
    contract = Path(__file__).resolve().parents[2] / "docs" / "API_CONTRACT.md"
    section = contract.read_text(encoding="utf-8").split("## POST " + PATH)[1].split("## Errors")[0]
    request, expected, invalid = [
        json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", section, re.DOTALL)
    ]
    response = await client.post(PATH, json=request)
    assert response.status_code == 200
    # Logarithm results can differ by one floating point step across platforms.
    # Keep exact comparisons for costs, counts, status and all other values.
    for variant in ("optimized", "baseline"):
        for route in expected["routing"][variant]["routes"]:
            limit = route["max_delivery_minutes"]
            if limit is not None:
                route["max_delivery_minutes"] = pytest.approx(limit, abs=1e-12, rel=0)
    assert response.json() == expected
    request["food_cost_per_meal_inr"] = 25.001
    response = await client.post(PATH, json=request)
    assert response.status_code == 422
    assert response.json() == invalid


@pytest.mark.parametrize("key,cap,delivered,transport,expenditure", [
    ("A", "900.00", (315, 365), (63083, 66921), "11389.21"),
    ("B", "450.00", (220, 235), (43586, 41283), "11132.83"),
    ("C", "367.50", (155, 195), (31394, 28195), "11914.45"),
    ("D", "0.00", (0, 0), (0, 0), "10720.00"),
    ("E", "900.00", (155, 140), (31394, 18058), "5020.58"),
    ("F", "900.00", (0, 0), (0, 0), "10720.00"),
])
async def test_scenarios_use_same_feasible_routes_for_finance_and_charts(
    client, key, cap, delivered, transport, expenditure,
):
    body = example(key)
    response = await client.post(PATH, json=body)
    assert response.status_code == 200
    report = response.json()
    assert report["currency"] == "INR"
    assert report["budget_summary"]["effective_transport_budget_inr"] == cap
    assert report["planned_expenses"]["total_expenditure_inr"] == expenditure
    assert report["actual_expenditure_inr"] is None
    assert report["recommendations"] and report["assumptions"]
    routing = report["routing"]
    assert routing["optimality_proven"]
    assert routing["assumptions"]["transport_budget_inr"] == float(cap)
    effective = body["routing"] | {"transport_budget_inr": float(cap)}
    for i, name in enumerate(("baseline", "optimized")):
        plan = routing[name]
        assert not plan["constraint_violations"]
        assert plan["delivered_meals"] == delivered[i] <= body["prepared_meals"]
        assert plan["unserved_meals"] == 365 - delivered[i]
        assert plan["transport_cost_inr"] == transport[i] / 100
        if delivered[i]:
            # Phase 2's independent oracle replays distance, temperature, load and cost.
            audit(effective, plan)
        else:
            assert all(not route["stops"] for route in plan["routes"])
            assert plan["minimum_arrival_temp_c"] is None
        point = report["chart_data"]["plans"][i]
        assert point["plan"] == name
        assert point["transport_paise"] == transport[i]
        assert point["delivered_meals"] == delivered[i]
        assert point["unserved_meals"] == 365 - delivered[i]
        assert point["expenditure_paise"] == Decimal(
            report["baseline_comparison"][name + "_expenditure_inr"]
        ) * 100
    comparison = report["baseline_comparison"]
    assert comparison["delivered_meals_delta"] == delivered[1] - delivered[0]
    assert comparison["unserved_meals_delta"] == delivered[0] - delivered[1]
    assert Decimal(comparison["transport_savings_inr"]) * 100 == transport[0] - transport[1]
    assert Decimal(comparison["expenditure_delta_inr"]) * 100 == transport[1] - transport[0]
    assert comparison["coverage_changed"] == (delivered[0] != delivered[1])
    if comparison["coverage_changed"]:
        assert comparison["service_note"] in report["warnings"]
    metrics = report["cost_metrics"]
    assert metrics["undelivered_meals"] == body["prepared_meals"] - delivered[1]
    assert metrics["cost_per_delivered_meal_inr"] == comparison["optimized_cost_per_delivered_meal_inr"]
    if key == "A":
        assert comparison["transport_savings_pct"] == "-6.08"
        assert metrics["cost_per_delivered_meal_inr"] == "31.20"
    elif key == "B":
        target = report["funding_shortfall"]["target"]
        assert target["additional_capacity_cost_inr"] == "1300.00"
        assert target["funding_shortfall_inr"] == "432.83"
        assert target["transport_cap_increase_inr"] == "1262.83"
        assert metrics["undelivered_food_and_packaging_inr"] == "3640.00"
    elif key == "D":
        assert report["funding_shortfall"]["expenditure_shortfall_inr"] == "1220.00"
        assert report["funding_shortfall"]["current_plan_including_reserve_inr"] == "1720.00"
    elif key == "E":
        assert "Fewer meals" in comparison["service_note"]
        assert comparison["high_priority_meals_delta"] == 65
        assert comparison["baseline_cost_per_delivered_meal_inr"] == "33.25"
        assert comparison["optimized_cost_per_delivered_meal_inr"] == "35.86"
    elif key == "F":
        assert routing["optimized"]["thermal_warnings"]
        assert metrics["cost_per_delivered_meal_inr"] is None
        assert comparison["transport_savings_pct"] is None


async def test_optimize_contract_is_unchanged_and_no_ledger_funds_are_added(client):
    data = example()
    result = (await client.post(PATH, json=data)).json()
    direct = (await client.post("/api/v1/optimize", json=data["routing"])).json()
    assert result["routing"] == direct
    assert set(direct) == {
        "solver_status", "solver_stages", "solution_source", "optimality_proven", "kitchen",
        "baseline", "optimized", "assumptions", "comparison",
    }
    without = (await client.post(PATH, json=data | {"donations": []})).json()
    assert without.pop("donation_ledger")["confirmed_inr"] == "0.00"
    ledger = result.pop("donation_ledger")
    assert result == without
    assert ledger["synthetic"] is True
    assert ledger["confirmed_inr"] == "3200.25"
    assert ledger["pending_inr"] == "1250.00"
    assert ledger["available_unrestricted_inr"] == "2500.25"
    assert ledger["restricted_by_category_inr"] == {"transport": "700.00"}


async def test_donation_restrictions_aggregate_separately_and_pending_never_counts(client):
    body = example("F")
    entries = body["donations"]
    entries.extend([
        entries[1] | {"donation_id": "04", "amount_inr": 0.29},
        entries[2] | {"donation_id": "05", "status": "confirmed", "amount_inr": 0.01},
        entries[0] | {"donation_id": "06", "status": "pending", "amount_inr": 50},
    ])
    result = (await client.post(PATH, json=body)).json()["donation_ledger"]
    assert len(result["entries"]) == 6
    assert result["confirmed_inr"] == "3200.55"
    assert result["pending_inr"] == "1300.00"
    assert result["available_unrestricted_inr"] == "2500.25"
    assert result["restricted_by_category_inr"] == {"transport": "700.29", "food": "0.01"}


@pytest.mark.parametrize(("path", "value"), [
    (("operational_budget_inr",), -1),
    (("operational_budget_inr",), True),
    (("operational_budget_inr",), "100"),
    (("operational_budget_inr",), 1000000001),
    (("food_cost_per_meal_inr",), 0.001),
    (("food_cost_per_meal_inr",), 1000000.01),
    (("packaging_cost_per_meal_inr",), -0.01),
    (("contingency_reserve_inr",), -1),
    (("fixed_expenses_inr",), -1),
    (("actual_expenditure_inr",), -1),
    (("prepared_meals",), -1),
    (("prepared_meals",), 1.5),
    (("prepared_meals",), True),
    (("target_meals",), -10),
    (("additional_capacity_cost_per_meal_inr",), -2),
    (("delivered_meals",), 1),
    (("routing", "transport_budget_inr"), -0.01),
    (("routing", "vehicles", 0, "cost_per_km_inr"), 0.345),
    (("donations", 0, "donation_id"), " DEMO-02 "),
    (("donations", 0, "donor_display_name"), "   "),
    (("donations", 0, "amount_inr"), 0),
    (("donations", 0, "date"), "2026-02-29"),
    (("donations", 0, "funding_category"), "unknown"),
    (("donations", 0, "restricted_to"), " "),
    (("donations", 0, "status"), "settled"),
])
async def test_strict_validation(client, path, value):
    body = example()
    container = body
    for part in path[:-1]:
        container = container[part]
    container[path[-1]] = value
    response = await client.post(PATH, json=body)
    assert response.status_code == 422
    error = response.json()["detail"][0]
    assert set(error) == {"loc", "msg", "type"}
    assert error["loc"][0] == "body"


@pytest.mark.parametrize("invalid", ["NaN", "Infinity"])
async def test_nonfinite_amounts_return_validation_error(client, invalid):
    response = await client.post(
        PATH, content='{"operational_budget_inr": ' + invalid + '}',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert any(issue["loc"] == ["body", "operational_budget_inr"]
               for issue in response.json()["detail"])
