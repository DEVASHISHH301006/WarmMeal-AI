"""Exercise the real ASGI application in memory with HTTPX."""

import math

import httpx
import pytest

from app.config import CORS_ORIGINS
from app.main import app

pytestmark = pytest.mark.anyio
PREDICT = "/api/v1/thermal/predict"
CURVE = "/api/v1/thermal/curve"
CONDITIONS = {"initial_temp_c": 80, "ambient_temp_c": 5, "target_temp_c": 60}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as session:
        yield session


async def test_health_and_openapi(client):
    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "version": app.version}
    spec = (await client.get("/openapi.json")).json()
    for path, method in [
        ("/health", "get"), ("/api/v1/demo", "get"), (PREDICT, "post"), (CURVE, "post")
    ]:
        operation = spec["paths"][path][method]
        assert "application/json" in operation["responses"]["200"]["content"]
        if method == "post":
            assert "requestBody" in operation
            assert "422" in operation["responses"]


@pytest.mark.parametrize("path", [PREDICT, CURVE])
async def test_swagger_example_runs_without_editing(client, path):
    spec = (await client.get("/openapi.json")).json()
    body = spec["paths"][path]["post"]["requestBody"]["content"]["application/json"]
    example = body["examples"]["winter_demo"]["value"]
    response = await client.post(path, json=example)
    assert response.status_code == 200
    assert response.json()["deadline_status"] == "finite"


async def test_demo_data_and_every_vehicle_preset_work_with_predict(client):
    response = await client.get("/api/v1/demo")
    assert response.status_code == 200
    demo = response.json()
    assert demo["synthetic"] is True
    assert "illustrative" in demo["model_note"]
    assert "do not establish food safety" in demo["model_note"]
    assert demo["transport_budget_inr"] > 0
    shelters = demo["shelters"]
    vehicles = demo["vehicles"]
    assert 6 <= len(shelters) <= 8
    assert len(vehicles) == 3
    assert len({s["priority"] for s in shelters}) == 3
    assert len({s["demand_meals"] for s in shelters}) > 1
    assert len({v["capacity_meals"] for v in vehicles}) == 3
    records = [demo["kitchen"], *shelters, *vehicles]
    assert len({record["id"] for record in records}) == len(records)
    for vehicle in vehicles:
        preset = vehicle["insulation_type"]
        inputs = {key: demo[key] for key in CONDITIONS}
        inputs.update(insulation_type=preset, elapsed_minutes=15)
        result = (await client.post(PREDICT, json=inputs)).json()
        assert result["insulation_type"] == preset
        assert result["cooling_coefficient_per_minute"] == demo[
            "insulation_coefficients_per_minute"
        ][preset]


async def test_arrival_with_custom_coefficient(client):
    inputs = dict(**CONDITIONS, elapsed_minutes=10.5, cooling_coefficient_per_minute=0.01)
    response = await client.post(PREDICT, json=inputs)
    assert response.status_code == 200
    result = response.json()
    assert result["predicted_temp_c"] == pytest.approx(5 + 75 * math.exp(-0.105))
    assert result["insulation_type"] is None
    assert result["coefficient_source"] == "user_supplied"
    assert result["cooling_coefficient_per_minute"] == 0.01


async def test_curve_and_arrival_agree_and_warn_below_target(client):
    response = await client.post(CURVE, json=dict(**CONDITIONS, duration_minutes=60))
    assert response.status_code == 200
    curve = response.json()
    assert curve["insulation_type"] == "insulated_box"
    assert len(curve["points"]) == 13
    assert curve["warnings"]
    assert not curve["points"][0]["below_target"]
    arrival = (await client.post(PREDICT, json=dict(**CONDITIONS, elapsed_minutes=60))).json()
    assert arrival["below_target"]
    assert arrival["warnings"]
    assert curve["max_delivery_minutes"] == arrival["max_delivery_minutes"]
    assert curve["points"][-1]["predicted_temp_c"] == arrival["predicted_temp_c"]


@pytest.mark.parametrize(
    ("path", "fields"),
    [
        (PREDICT, {}),
        (PREDICT, {"elapsed_minutes": -1}),
        (PREDICT, {"elapsed_minutes": True}),
        (PREDICT, {"elapsed_minutes": "30"}),
        (PREDICT, {"elapsed_minutes": 10, "ambient_temp_c": -274}),
        (PREDICT, {"elapsed_minutes": 10, "cooling_coefficient_per_minute": 0}),
        (PREDICT, {"elapsed_minutes": 10, "insulation_type": "unknown"}),
        (PREDICT, {"elapsed_minutes": 10, "unexpected": 1}),
        (PREDICT, {
            "elapsed_minutes": 10, "insulation_type": "basic_box",
            "cooling_coefficient_per_minute": 0.01,
        }),
        (CURVE, {"duration_minutes": -1}),
        (CURVE, {"duration_minutes": 1441}),
        (CURVE, {"duration_minutes": 10, "step_minutes": 0}),
        (CURVE, {"duration_minutes": 10, "step_minutes": 0.5}),
    ],
)
async def test_invalid_requests_return_a_consistent_error(client, path, fields):
    response = await client.post(path, json=CONDITIONS | fields)
    assert response.status_code == 422
    issue = response.json()["detail"][0]
    assert set(issue) == {"loc", "msg", "type"}
    assert issue["loc"][0] == "body"


@pytest.mark.parametrize("body", ['{"elapsed_minutes": NaN}', '{"target_temp_c": Infinity}', '{'])
async def test_nonfinite_or_malformed_json_never_causes_server_error(client, body):
    response = await client.post(PREDICT, content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["detail"]


async def test_local_development_preflight(client):
    origin = CORS_ORIGINS[0]
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    }
    allowed = await client.options(PREDICT, headers=headers)
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == origin
    denied = await client.options(PREDICT, headers=headers | {"Origin": "https://other.invalid"})
    assert "access-control-allow-origin" not in denied.headers
