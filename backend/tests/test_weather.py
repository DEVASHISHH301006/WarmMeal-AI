"""A local ASGI client with all external Open-Meteo calls intercepted."""

import json
import math
import re
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from app.main import app
from app.services import weather
from app.weather_schemas import Coordinates, WeatherResponse
from tests.test_finance_api import example as finance_example
from tests.test_optimize_api import audit

PATH = "/api/v1/weather"
PREDICT = "/api/v1/thermal/predict"
CURVE = "/api/v1/thermal/curve"
OPTIMIZE = "/api/v1/optimize"
FINANCE = "/api/v1/finance/analyze"
POINT = {"latitude": 28.6304, "longitude": 77.2177}
LIVE = {"source": "live", **POINT}
THERMAL = {"initial_temp_c": 80, "target_temp_c": 60, "elapsed_minutes": 30}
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


@pytest.fixture
def payload():
    # Synthetic weather deliberately separates air and apparent temperatures.
    now = int(datetime.now(UTC).timestamp()) // 900 * 900
    return {
        "timezone": "Asia/Kolkata",
        "current_units": {
            "time": "unixtime", "temperature_2m": "°C", "apparent_temperature": "°C",
            "relative_humidity_2m": "%", "wind_speed_10m": "km/h", "weather_code": "wmo code",
        },
        "current": {
            "time": now, "temperature_2m": -10, "apparent_temperature": -18,
            "relative_humidity_2m": 82, "wind_speed_10m": 30.5, "weather_code": 71,
        },
        "hourly_units": {"time": "unixtime", "temperature_2m": "°C"},
        "hourly": {
            "time": [now // 3600 * 3600 + 3600 * i for i in range(24)],
            "temperature_2m": [-10 + i / 2 for i in range(24)],
        },
    }


@pytest.fixture(autouse=True)
def provider(monkeypatch, payload):
    """Record requests and allow individual tests to queue errors or HTTP statuses."""
    calls, responses = [], []

    def fake_get(url, *, params, timeout):
        calls.append((url, params, timeout))
        outcome = responses.pop(0) if responses else 200
        if isinstance(outcome, Exception):
            raise outcome
        if isinstance(outcome, bytes):
            return httpx.Response(200, content=outcome, request=httpx.Request("GET", url))
        return httpx.Response(outcome, json=payload, request=httpx.Request("GET", url))

    monkeypatch.setattr(weather.httpx, "get", fake_get)
    monkeypatch.setattr(weather, "sleep", lambda seconds: None)
    monkeypatch.setattr(weather, "weather_service", weather.WeatherService(ttl_seconds=300))
    return calls, responses


async def test_current_hourly_units_and_provider_parameters(client, provider, payload):
    response = await client.get(PATH, params=POINT)
    assert response.status_code == 200
    result = response.json()
    assert result["source"] == "Open-Meteo"
    assert result["fetch_status"] == "fresh"
    assert result["timezone"] == "Asia/Kolkata"
    assert result["current"] == {
        "temperature_c": -10, "apparent_temperature_c": -18, "relative_humidity_pct": 82,
        "wind_speed_kmh": 30.5, "weather_code": 71,
    }
    assert datetime.fromisoformat(result["observed_at"]).timestamp() == payload["current"]["time"]
    assert result["fetched_at"].endswith("Z")
    assert not result["warnings"]
    assert len(result["hourly"]) == 24
    for i, point in enumerate(result["hourly"]):
        assert point["temperature_c"] == -10 + i / 2
        assert datetime.fromisoformat(point["time"]).timestamp() == payload["hourly"]["time"][i]
    [(url, params, timeout)] = provider[0]
    assert url == "https://api.open-meteo.com/v1/forecast"
    assert params == {
        **POINT, "current": (
            "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code"
        ),
        "hourly": "temperature_2m", "forecast_hours": 24,
        "timezone": "auto", "temperature_unit": "celsius",
        "wind_speed_unit": "kmh", "timeformat": "unixtime",
    }
    assert timeout.connect == 2 and timeout.read == 4


@pytest.mark.parametrize("params", [
    {}, {"latitude": 30}, {"longitude": 0}, POINT | {"latitude": -91},
    POINT | {"latitude": 90.01}, POINT | {"longitude": -180.001},
    POINT | {"longitude": 181}, POINT | {"latitude": "NaN"},
    POINT | {"longitude": "Infinity"}, POINT | {"latitude": "north"},
])
async def test_invalid_coordinates_do_not_contact_provider(client, provider, params):
    response = await client.get(PATH, params=params)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][0] == "query"
    assert not provider[0]


async def test_cache_exact_keys_ttl_and_refresh(client, provider, payload, monkeypatch):
    clock = [0]
    monkeypatch.setattr(weather, "monotonic", lambda: clock[0])
    first = (await client.get(PATH, params=POINT)).json()
    clock[0] = 299.99
    cached = (await client.get(PATH, params=POINT)).json()
    assert cached["fetch_status"] == "cached" and cached["warnings"]
    for field in ("observed_at", "fetched_at", "current", "hourly"):
        assert cached[field] == first[field]
    assert len(provider[0]) == 1
    payload["current"]["temperature_2m"] = 2
    other = (await client.get(PATH, params={"latitude": -90, "longitude": 180})).json()
    assert other["fetch_status"] == "fresh"
    clock[0] = 300
    refreshed = (await client.get(PATH, params=POINT)).json()
    assert refreshed["fetch_status"] == "fresh"
    assert refreshed["current"]["temperature_c"] == 2
    assert len(provider[0]) == 3


async def test_expired_cache_never_masks_failure(client, provider, monkeypatch):
    monkeypatch.setattr(weather, "monotonic", lambda: 0)
    assert (await client.get(PATH, params=POINT)).status_code == 200
    monkeypatch.setattr(weather, "monotonic", lambda: 301)
    provider[1].extend([503, 503])
    assert (await client.get(PATH, params=POINT)).status_code == 503
    assert (await client.get(PATH, params=POINT)).json()["fetch_status"] == "fresh"
    assert len(provider[0]) == 4


def test_cache_can_be_disabled_and_bounds_its_size(provider, monkeypatch):
    one, two = Coordinates(**POINT), Coordinates(latitude=90, longitude=-180)
    disabled = weather.WeatherService(ttl_seconds=0)
    for _ in range(2):
        assert disabled.get(one).fetch_status == "fresh"
    monkeypatch.setattr(weather, "CACHE_SIZE", 1)
    service = weather.WeatherService(ttl_seconds=10)
    for point in [one, two, one]:
        assert service.get(point).fetch_status == "fresh"
    assert len(provider[0]) == 5


@pytest.mark.parametrize("error,expected,attempts", [
    (httpx.ReadTimeout("private upstream message"), "weather_timeout", 2),
    (httpx.ConnectError("private upstream message"), "weather_unavailable", 2),
    (503, "weather_unavailable", 2),
    (400, "weather_unavailable", 1),
    (429, "weather_unavailable", 1),
    (b"not JSON", "invalid_weather", 1),
    (b'{"error":true}', "invalid_weather", 1),
])
async def test_api_errors_bounded_retries_and_no_error_cache(client, provider, error, expected, attempts):
    calls, responses = provider
    responses.extend([error] * attempts)
    result = await client.get(PATH, params=POINT)
    assert result.status_code == (502 if expected == "invalid_weather" else 503)
    assert result.json()["code"] == expected
    assert "private" not in result.text
    assert len(calls) == attempts
    assert (await client.get(PATH, params=POINT)).json()["fetch_status"] == "fresh"


async def test_retry_can_recover(client, provider):
    provider[1].append(502)
    result = await client.get(PATH, params=POINT)
    assert result.status_code == 200
    assert result.json()["fetch_status"] == "fresh"
    assert len(provider[0]) == 2


@pytest.mark.parametrize("path,value", [
    (("timezone",), " "), (("timezone",), "Invalid/Zone"),
    (("current",), None), (("current", "time"), 1),
    (("current", "time"), 99999999999999999999999),
    (("current", "relative_humidity_2m"), 101), (("current", "wind_speed_10m"), -1),
    (("current", "temperature_2m"), "8"), (("current", "temperature_2m"), None),
    (("current", "apparent_temperature"), False), (("current", "weather_code"), 123),
    (("current_units", "wind_speed_10m"), "mph"), (("hourly_units", "temperature_2m"), "°F"),
    (("hourly", "time", 1), 123), (("hourly", "temperature_2m"), [1]),
    (("hourly", "temperature_2m", 0), None),
])
async def test_invalid_provider_fields_fail_closed(client, provider, payload, path, value):
    container = payload
    for key in path[:-1]:
        container = container[key]
    container[path[-1]] = value
    result = await client.get(PATH, params=POINT)
    assert result.status_code == 502
    assert result.json()["code"] == "invalid_weather"
    assert len(provider[0]) == 1


async def test_manual_legacy_and_explicit_demo_are_offline(client, provider):
    legacy = (await client.post(PREDICT, json=THERMAL | {"ambient_temp_c": 8})).json()
    assert "temperature_context" not in legacy
    for selection, source in [
        ({"ambient_temp_c": 8, "weather": {"source": "manual"}}, "manual"),
        ({"weather": {"source": "demo_fallback", "temperature_c": 8}}, "demo_fallback"),
    ]:
        result = (await client.post(PREDICT, json=THERMAL | selection)).json()
        context = result.pop("temperature_context")
        assert context["source"] == source and context["weather"] is None
        assert context["resolved_at"].endswith("Z")
        assert bool(context["warnings"]) == (source == "demo_fallback")
        assert result == legacy
    assert not provider[0]


@pytest.mark.parametrize("selection", [
    {"ambient_temp_c": 5, "weather": LIVE},
    {"weather": {"source": "manual"}},
    {"weather": {"source": "demo_fallback"}},
    {"weather": {"source": "live", "latitude": 0}},
    {"weather": LIVE | {"longitude": "77"}},
    {"weather": LIVE | {"latitude": 91}},
    {"weather": LIVE | {"fallback_temp_c": -274}},
    {"weather": LIVE | {"url": "other"}},
    {"weather": {"source": "cached"}},
])
async def test_invalid_or_conflicting_selection_never_overrides_manual(client, provider, selection):
    response = await client.post(PREDICT, json=THERMAL | selection)
    assert response.status_code == 422
    assert not provider[0]


async def test_fallback_is_opt_in_and_never_cached(client, provider, payload):
    payload["current"].pop("temperature_2m")
    failed = await client.post(PREDICT, json=THERMAL | {"weather": LIVE})
    assert failed.status_code == 502
    selection = {"weather": LIVE | {"fallback_temp_c": 0}}
    result = (await client.post(PREDICT, json=THERMAL | selection)).json()
    assert result["ambient_temp_c"] == 0
    context = result["temperature_context"]
    assert context["source"] == "demo_fallback" and context["weather"] is None
    assert "demonstration" in context["warnings"][0]
    payload["current"]["temperature_2m"] = -3
    recovered = (await client.post(PREDICT, json=THERMAL | selection)).json()
    assert recovered["ambient_temp_c"] == -3
    assert recovered["temperature_context"]["source"] == "live"
    assert len(provider[0]) == 3


async def test_live_temperature_drives_newton_curve_and_deadline(client, provider):
    result = (await client.post(PREDICT, json=THERMAL | {"weather": LIVE})).json()
    assert result["temperature_context"]["source"] == "live"
    assert result["ambient_temp_c"] == -10
    assert result["predicted_temp_c"] == pytest.approx(-10 + 90 * math.exp(-0.007 * 30))
    assert result["max_delivery_minutes"] == pytest.approx(math.log(90 / 70) / 0.007)
    curve = (await client.post(CURVE, json={
        "initial_temp_c": 80, "target_temp_c": 60, "duration_minutes": 30, "weather": LIVE,
    })).json()
    assert curve["temperature_context"]["source"] == "cached"
    assert curve["temperature_context"]["weather"]["fetch_status"] == "cached"
    assert curve["points"][-1]["predicted_temp_c"] == result["predicted_temp_c"]
    manual = (await client.post(PREDICT, json=THERMAL | {"ambient_temp_c": 5})).json()
    assert manual["max_delivery_minutes"] > result["max_delivery_minutes"]
    assert len(provider[0]) == 1


def weather_plan(key="A"):
    plan = finance_example(key)
    routing = plan["routing"]
    del routing["ambient_temp_c"]
    routing["weather"] = LIVE
    return plan


@pytest.mark.parametrize("key", ["A", "C", "E"])
async def test_weather_routing_and_finance_preserve_all_constraints(client, provider, key):
    plan = weather_plan(key)
    routing = plan["routing"]
    direct = (await client.post(OPTIMIZE, json=routing)).json()
    assert direct["temperature_context"]["source"] == "live"
    report = (await client.post(FINANCE, json=plan)).json()
    assert report["temperature_context"]["source"] == "cached"
    assert len(provider[0]) == 1
    effective = float(report["budget_summary"]["effective_transport_budget_inr"])
    data = routing | {"ambient_temp_c": -10, "transport_budget_inr": effective}
    assert report["routing"]["assumptions"]["ambient_temp_c"] == -10
    for name in ("baseline", "optimized"):
        delivery = report["routing"][name]
        audit(data, delivery)
        assert delivery["delivered_meals"] <= plan["prepared_meals"]
        assert delivery["transport_cost_inr"] <= effective
    manual = deepcopy(plan)
    manual["routing"].pop("weather")
    manual["routing"]["ambient_temp_c"] = -10
    expected = (await client.post(FINANCE, json=manual)).json()
    report.pop("temperature_context")
    assert report == expected
    if key == "A":
        assert report["cost_metrics"]["delivered_meals"] == 330
        assert report["planned_expenses"]["transportation_inr"] == "654.43"
        assert report["planned_expenses"]["total_expenditure_inr"] == "11374.43"


async def test_disruptions_use_reference_once_and_compare_only_common_stops(client, provider, payload):
    payload["current"]["temperature_2m"] = 5
    body = {"plan": weather_plan(), "scenario_temperatures_c": [-10, 0, 5]}
    response = await client.post(PATH + "/compare", json=body)
    assert response.status_code == 200
    result = response.json()
    assert len(provider[0]) == 1
    assert result["temperature_context"]["source"] == "live"
    assert result["reference"]["delivered_meals"] == 365
    cold, custom, same = result["scenarios"]
    assert all(s["source"] == "hypothetical" for s in result["scenarios"])
    assert cold["plan"]["delivered_meals"] == 330
    assert cold["delta"]["delivered_meals"] == -35
    assert cold["delta"]["unserved_meals"] == 35
    assert cold["delta"]["no_longer_served"] == ["S06"]
    assert "S06" not in cold["delta"]["arrival_temp_c_by_shelter"]
    assert cold["delta"]["deadline_minutes_by_vehicle"]["V02"] == pytest.approx(-8.4057857)
    assert cold["delta"]["transport_cost_inr"] == "-14.78"
    assert cold["delta"]["cost_per_delivered_meal_inr"] == "3.27"
    assert custom["delta"]["transport_cost_inr"] == "70.65"
    assert same["plan"] == result["reference"]
    assert same["delta"]["transport_cost_inr"] == "0.00"


async def test_comparison_undefined_deltas_and_no_network(client, provider):
    body = {"plan": finance_example("F"), "scenario_temperatures_c": [65]}
    result = (await client.post(PATH + "/compare", json=body)).json()
    delta = result["scenarios"][0]["delta"]
    assert delta["cost_per_delivered_meal_inr"] is None
    assert delta["minimum_arrival_temp_c"] is None
    assert delta["arrival_temp_c_by_shelter"] == {}
    assert not provider[0]


async def test_expired_weather_replans_finances_and_explicit_fallback(client, provider, payload, monkeypatch):
    clock = [0]
    monkeypatch.setattr(weather, "monotonic", lambda: clock[0])
    plan = weather_plan()
    plan["routing"]["weather"] = LIVE | {"fallback_temp_c": 0}
    payload["current"]["temperature_2m"] = 5
    winter = (await client.post(FINANCE, json=plan)).json()
    assert winter["cost_metrics"]["delivered_meals"] == 365
    clock[0] = 301
    payload["current"]["temperature_2m"] = -10
    cold = (await client.post(FINANCE, json=plan)).json()
    assert cold["temperature_context"]["source"] == "live"
    assert cold["cost_metrics"]["delivered_meals"] == 330
    assert cold["routing"]["optimized"]["unserved_meals"] == 35
    assert cold["planned_expenses"]["total_expenditure_inr"] == "11374.43"
    clock[0] = 602
    provider[1].extend([httpx.ReadTimeout("timeout"), httpx.ReadTimeout("timeout")])
    demo = (await client.post(FINANCE, json=plan)).json()
    assert demo["temperature_context"]["source"] == "demo_fallback"
    assert demo["temperature_context"]["weather"] is None
    assert demo["routing"]["assumptions"]["ambient_temp_c"] == 0
    assert demo["planned_expenses"]["total_expenditure_inr"] == "11459.86"


async def test_published_weather_examples_and_comparison(client, provider):
    path = Path(__file__).resolve().parents[2] / "docs" / "API_CONTRACT.md"
    contract = path.read_text(encoding="utf-8")
    snapshot = contract.split("### Recorded weather example")[1].split("```json\n")[1].split("\n```")[0]
    WeatherResponse.model_validate_json(snapshot)
    for section, endpoint in [
        ("### Explicit offline demonstration request and response", PREDICT),
        ("### Complete disruption example", PATH + "/compare"),
    ]:
        example = contract.split(section)[1].split("\n## ")[0]
        body, expected = [
            json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", example, re.DOTALL)
        ]
        response = await client.post(endpoint, json=body)
        assert response.status_code == 200
        result = response.json()
        assert result["temperature_context"]["source"] == expected["temperature_context"]["source"]
        if endpoint == PREDICT:
            assert result["predicted_temp_c"] == pytest.approx(expected["predicted_temp_c"])
        else:
            for actual, recorded in zip(result["scenarios"], expected["scenarios"], strict=True):
                assert actual["plan"]["delivered_meals"] == recorded["plan"]["delivered_meals"]
                assert actual["delta"]["transport_cost_inr"] == recorded["delta"]["transport_cost_inr"]
    assert not provider[0]


@pytest.mark.parametrize("temps", [[], [1, 2, 3, 4], [-274], ["-10"]])
async def test_invalid_comparison(client, provider, temps):
    body = {"plan": weather_plan(), "scenario_temperatures_c": temps}
    assert (await client.post(PATH + "/compare", json=body)).status_code == 422
    assert not provider[0]


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173"])
@pytest.mark.parametrize(("method", "path"), [("GET", PATH), ("POST", PATH + "/compare")])
async def test_vite_origins_allow_json_preflight(client, origin, method, path):
    headers = {
        "Origin": origin, "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "content-type",
    }
    response = await client.options(path, headers=headers)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    if method == "GET":
        actual = await client.get(path, params=POINT, headers={"Origin": origin})
        assert actual.headers["access-control-allow-origin"] == origin
