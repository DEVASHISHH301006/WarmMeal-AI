# WarmMeal AI API contract

Phase 4 · API version `0.4.0` · The Last Algorithm

Run the [backend](../backend/README.md) locally. Use `http://127.0.0.1:8000` as the base URL. [Swagger UI](http://127.0.0.1:8000/docs) lets you send requests. [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) contains the machine-readable schemas.

| Method | Local URL | Request (OpenAPI) | Success body (OpenAPI) |
| --- | --- | --- | --- |
| GET | `http://127.0.0.1:8000/health` | None | `HealthResponse` |
| GET | `http://127.0.0.1:8000/api/v1/demo` | None | `DemoResponse` |
| GET | `http://127.0.0.1:8000/api/v1/weather?latitude=28.6304&longitude=77.2177` | Two query coordinates | `WeatherResponse` |
| POST | `http://127.0.0.1:8000/api/v1/thermal/predict` | `PredictionInput` | `PredictionResult` |
| POST | `http://127.0.0.1:8000/api/v1/thermal/curve` | `CurveInput` | `CurveResult` |
| POST | `http://127.0.0.1:8000/api/v1/optimize` | `OptimizeInput` | `OptimizeResult` |
| POST | `http://127.0.0.1:8000/api/v1/finance/analyze` | `FinanceInput` | `FinanceResult` |
| POST | `http://127.0.0.1:8000/api/v1/weather/compare` | `DisruptionRequest` | `DisruptionResponse` |

All eight operations return HTTP 200 on success. Send POST bodies with `Content-Type: application/json`. GET requests have no body. Only the weather lookup takes query parameters. No local API key is required. Vite origins `http://localhost:5173` and `http://127.0.0.1:5173` are allowed by default. See the [React and Axios handoff](FRONTEND_INTEGRATION.md).

The prediction, curve, optimisation and finance schemas below retain their original fields for manual clients. Their OpenAPI `Input` and `Result` types add optional weather selection and provenance. Requests without a weather selector preserve the original JSON response shape.

**Data and model limits**

The demo uses fictional locations and vehicles, synthetic temperatures and example INR values. Only the weather lookup and explicit live mode may contact Open-Meteo. Display the model note with predictions. Insulation coefficients are illustrative assumptions until experimentally calibrated. Predicted temperatures do not establish food safety.

## GET /health

Use this to confirm the API process is responding. It does not check AWS or any external service.

```http
GET /health HTTP/1.1
Host: 127.0.0.1:8000
```

`HealthResponse` contains the literal status `"ok"` and a version string.

```json
{
  "status": "ok",
  "version": "0.4.0"
}
```

## GET /api/v1/demo

```http
GET /api/v1/demo HTTP/1.1
Host: 127.0.0.1:8000
```

`DemoResponse` contains the following fields.

| Field | Type and meaning |
| --- | --- |
| `synthetic`, `description` | Boolean `true` and a human-readable scenario description |
| `initial_temp_c`, `ambient_temp_c`, `target_temp_c` | Three numbers in °C that can be copied into thermal requests |
| `kitchen` | Location with string `id` and `name`, numeric `latitude` (−90 to 90) and `longitude` (−180 to 180) in decimal degrees |
| `shelters` | Array of locations, each with positive integer `demand_meals`, `priority` of `high`, `medium` or `low`, and nonnegative integer `service_minutes` |
| `vehicles` | Array of vehicles, each with string `id`, positive integer `capacity_meals`, nonnegative number `cost_per_km_inr` (INR/km) and string `insulation_type` |
| `transport_budget_inr` | Nonnegative number in Indian rupees for the scenario |
| `insulation_coefficients_per_minute` | Object mapping preset names to illustrative cooling coefficients in min⁻¹ |
| `model_note` | String explaining the limitations of the estimates |

Use `[latitude, longitude]` for each Leaflet marker. Pass the selected vehicle's `insulation_type` to either thermal endpoint.

```json
{
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "synthetic": true,
  "description": "Fictional winter evening in central Delhi, India. All sites and weather values are synthetic.",
  "kitchen": {
    "id": "K01",
    "name": "Demo Hearth Kitchen",
    "latitude": 28.6304,
    "longitude": 77.2177
  },
  "shelters": [
    {"id": "S01", "name": "Demo Marigold House", "latitude": 28.6462, "longitude": 77.2118, "demand_meals": 75, "priority": "high", "service_minutes": 6},
    {"id": "S02", "name": "Demo Lantern Hall", "latitude": 28.6634, "longitude": 77.2281, "demand_meals": 55, "priority": "high", "service_minutes": 5},
    {"id": "S03", "name": "Demo Sparrow Lodge", "latitude": 28.6518, "longitude": 77.1902, "demand_meals": 45, "priority": "medium", "service_minutes": 4},
    {"id": "S04", "name": "Demo Amber Courtyard", "latitude": 28.6221, "longitude": 77.2434, "demand_meals": 65, "priority": "high", "service_minutes": 6},
    {"id": "S05", "name": "Demo Jasmine Rest", "latitude": 28.6058, "longitude": 77.2356, "demand_meals": 40, "priority": "medium", "service_minutes": 4},
    {"id": "S06", "name": "Demo Cedar Room", "latitude": 28.6135, "longitude": 77.2016, "demand_meals": 35, "priority": "low", "service_minutes": 3},
    {"id": "S07", "name": "Demo Winter Garden", "latitude": 28.6391, "longitude": 77.1743, "demand_meals": 50, "priority": "medium", "service_minutes": 5}
  ],
  "vehicles": [
    {"id": "V01", "capacity_meals": 160, "cost_per_km_inr": 24, "insulation_type": "thermal_carrier"},
    {"id": "V02", "capacity_meals": 130, "cost_per_km_inr": 19, "insulation_type": "insulated_box"},
    {"id": "V03", "capacity_meals": 100, "cost_per_km_inr": 15, "insulation_type": "basic_box"}
  ],
  "transport_budget_inr": 900,
  "insulation_coefficients_per_minute": {
    "basic_box": 0.012,
    "insulated_box": 0.007,
    "thermal_carrier": 0.004
  },
  "model_note": "Insulation presets are illustrative assumptions until experimentally calibrated. Predicted temperatures do not establish food safety."
}
```

## GET /api/v1/weather

```http
GET /api/v1/weather?latitude=28.6304&longitude=77.2177 HTTP/1.1
Host: 127.0.0.1:8000
```

Both query parameters are required finite numbers in decimal degrees. `latitude` is in [−90, 90] and `longitude` in [−180, 180]. Pass the kitchen coordinates to use one representative point for a trip. Only coordinates and public weather options go to [Open-Meteo's Forecast API](https://open-meteo.com/en/docs). Display attribution to [Open-Meteo](https://open-meteo.com/) with weather data.

| `WeatherResponse` field | JSON type, units and meaning |
| --- | --- |
| `latitude`, `longitude` | Requested coordinates as numbers in decimal degrees. The provider samples a weather model grid near this location. |
| `source`, `fetch_status` | `"Open-Meteo"` and either `"fresh"` for a successful provider fetch or `"cached"` for a local cache hit |
| `timezone` | IANA timezone string for local display. Actual timestamps are ISO 8601 UTC with `Z`. |
| `observed_at` | Provider's current model time. This is a model estimate and carries no claim of a direct sensor measurement. |
| `fetched_at` | Backend fetch timestamp, unchanged on cache hits |
| `current.temperature_c`, `current.apparent_temperature_c` | Air temperature at 2 m and perceived temperature in °C, both numbers |
| `current.relative_humidity_pct` | Relative humidity at 2 m, number from 0 to 100 |
| `current.wind_speed_kmh` | Wind speed at 10 m, nonnegative number in km/h |
| `current.weather_code` | Integer WMO condition code. See the [provider table](https://open-meteo.com/en/docs#weathervariables). |
| `hourly` | 24 ordered objects with `time` (UTC timestamp) and `temperature_c` (number, °C). In fractional-offset zones the first forecast label can precede `observed_at` by more than an hour. Use `observed_at` to assess current conditions. |
| `warnings` | Array of strings. Cache hits carry a warning. The lookup never generates synthetic readings. |

The adapter requests `current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code`, `hourly=temperature_2m`, `forecast_hours=24`, `timezone=auto`, `timeformat=unixtime`, `temperature_unit=celsius` and `wind_speed_unit=kmh`. It validates required fields, units, finite numbers, timestamp alignment and forecast length. Provider air temperatures outside −100 to 70 °C fail a plausibility check. This check applies only to fetched air temperatures.

There are at most two attempts, with a 2 s connection timeout, a 4 s read timeout per operation and a 200 ms pause before retrying network errors or HTTP 408, 500, 502, 503 or 504. Rate limits and malformed payloads are not retried. Cache entries use exact coordinate pairs, expire after `WARMMEAL_WEATHER_CACHE_TTL_SECONDS` (default 300, zero disables caching) and are limited to 128 per process. A model timestamp at least one hour old or more than five minutes in the future is rejected. Expired entries are never served on error.

Open-Meteo [aligns the hourly range](https://github.com/open-meteo/open-meteo/blob/main/Sources/App/Helper/ForecastapiQuery.swift) using the whole-hour part of the offset, then applies the full offset for display. For example, at 00:15 IST the first point can be 23:00 IST the previous day. For gaps over an hour, the backend requires the precise expected starting time and checks the offset against the named timezone. It preserves the original Unix timestamps and requires exactly 3,600 seconds between consecutive points.

### Recorded weather example

This is a historical HTTP 200 capture at the demo coordinates from [Open-Meteo](https://open-meteo.com/). The `fresh` status describes the fetch at the recorded time. Use a new response for current conditions.

```json
{
  "latitude": 28.6304,
  "longitude": 77.2177,
  "source": "Open-Meteo",
  "fetch_status": "fresh",
  "timezone": "Asia/Kolkata",
  "observed_at": "2026-12-19T17:00:00Z",
  "fetched_at": "2026-12-19T17:07:46.344074Z",
  "current": {
    "temperature_c": 13.6,
    "apparent_temperature_c": 13.3,
    "relative_humidity_pct": 82,
    "wind_speed_kmh": 3.2,
    "weather_code": 2
  },
  "hourly": [
    {"time": "2026-12-19T16:30:00Z", "temperature_c": 13.6},
    {"time": "2026-12-19T17:30:00Z", "temperature_c": 13.1},
    {"time": "2026-12-19T18:30:00Z", "temperature_c": 12.6},
    {"time": "2026-12-19T19:30:00Z", "temperature_c": 12.1},
    {"time": "2026-12-19T20:30:00Z", "temperature_c": 11.5},
    {"time": "2026-12-19T21:30:00Z", "temperature_c": 11.3},
    {"time": "2026-12-19T22:30:00Z", "temperature_c": 11},
    {"time": "2026-12-19T23:30:00Z", "temperature_c": 10.7},
    {"time": "2026-12-20T00:30:00Z", "temperature_c": 10.4},
    {"time": "2026-12-20T01:30:00Z", "temperature_c": 10.5},
    {"time": "2026-12-20T02:30:00Z", "temperature_c": 11.8},
    {"time": "2026-12-20T03:30:00Z", "temperature_c": 13.7},
    {"time": "2026-12-20T04:30:00Z", "temperature_c": 15.9},
    {"time": "2026-12-20T05:30:00Z", "temperature_c": 17.9},
    {"time": "2026-12-20T06:30:00Z", "temperature_c": 19.3},
    {"time": "2026-12-20T07:30:00Z", "temperature_c": 20.3},
    {"time": "2026-12-20T08:30:00Z", "temperature_c": 20.7},
    {"time": "2026-12-20T09:30:00Z", "temperature_c": 20.8},
    {"time": "2026-12-20T10:30:00Z", "temperature_c": 20.2},
    {"time": "2026-12-20T11:30:00Z", "temperature_c": 18.1},
    {"time": "2026-12-20T12:30:00Z", "temperature_c": 17},
    {"time": "2026-12-20T13:30:00Z", "temperature_c": 16.2},
    {"time": "2026-12-20T14:30:00Z", "temperature_c": 15.5},
    {"time": "2026-12-20T15:30:00Z", "temperature_c": 14.9}
  ],
  "warnings": []
}
```

### Weather errors

Bad coordinates or conflicting input modes give HTTP 422 with `detail[]` as described under [Errors](#errors). A provider failure returns `WeatherError` with strings `code` and `detail`. This applies to the lookup and all live calculations without an explicit fallback.

| HTTP | Code | Behaviour |
| --- | --- | --- |
| 502 | `invalid_weather` | Missing, malformed, stale or inconsistent provider data |
| 503 | `weather_timeout` | Provider timeout after retry |
| 503 | `weather_unavailable` | Network or upstream HTTP error, including rate limiting |

```json
{"code":"weather_timeout","detail":"Open-Meteo timed out. Retry or use manual mode."}
```

## Temperature selection

Add `weather` alongside `initial_temp_c` on either thermal endpoint or `/api/v1/optimize`. For finance use `routing.weather`. For comparisons use `plan.routing.weather`. The same rules apply at each location.

| Mode | Input object fields at that location | Network |
| --- | --- | --- |
| Existing manual | `"ambient_temp_c": 5` and omitted or null `weather` | None. No new response fields. |
| Explicit manual | `"ambient_temp_c": 5, "weather": {"source":"manual"}` | None. Includes provenance. |
| Live | `"weather": {"source":"live","latitude":28.6304,"longitude":77.2177}` | Lookup or valid cache hit. Returns an explicit error if unavailable. |
| Live with permission to fall back | Same live object plus numeric `fallback_temp_c` inside `weather` | On failure uses exactly that demo value, including zero, with a warning. Omitted or null disables fallback. |
| Direct demonstration | `"weather": {"source":"demo_fallback","temperature_c":5}` | None. Always labelled as a demonstration. |

Only manual mode accepts a non-null `ambient_temp_c`. Temperatures supplied by the caller must be finite numbers ≥ −273.15 °C. The live object requires both coordinates, using the same limits as the lookup. Supply numeric JSON values. Extra fields and conflicting selections give HTTP 422.

With an explicit selector every successful calculation includes a top-level `temperature_context`. The comparison always includes it for its reference. All other response fields retain the units and shape documented below.

| Context field | Type and meaning |
| --- | --- |
| `source` | `manual`, `live`, `cached` or `demo_fallback`. Use this resolved value for the label even if the requested source was live. |
| `resolved_at` | UTC time of selection. Manual and demo values have no provider observation. |
| `ambient_temp_c` | Actual number in °C passed to the model |
| `weather` | Full `WeatherResponse` including `observed_at` and `fetched_at` for live and cached sources, otherwise null |
| `warnings` | Strings describing cache use or fallback. These are separate from thermal and financial warnings. |
| `assumption` | Explanation of constant air temperature. Wind, humidity, apparent temperature and the hourly series are display-only. |

### Live prediction request

```json
{
  "initial_temp_c": 80,
  "target_temp_c": 60,
  "elapsed_minutes": 30,
  "weather": {"source":"live", "latitude":28.6304, "longitude":77.2177}
}
```

### Explicit offline demonstration request and response

```json
{
  "initial_temp_c": 80,
  "target_temp_c": 60,
  "weather": {
    "source": "demo_fallback",
    "temperature_c": 5
  },
  "elapsed_minutes": 30
}
```

```json
{
  "temperature_context": {
    "source": "demo_fallback",
    "resolved_at": "2026-12-19T17:12:00.341823Z",
    "ambient_temp_c": 5,
    "weather": null,
    "warnings": [
      "Demonstration temperature selected. No weather was requested."
    ],
    "assumption": "The model holds air temperature constant throughout the trip. Apparent temperature, wind, humidity and hourly forecasts do not affect cooling."
  },
  "elapsed_minutes": 30,
  "predicted_temp_c": 65.79381844776404,
  "below_target": false,
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "insulation_type": "insulated_box",
  "cooling_coefficient_per_minute": 0.007,
  "coefficient_source": "illustrative_preset",
  "deadline_status": "finite",
  "max_delivery_minutes": 44.307846900548505,
  "warnings": [],
  "model_note": "Insulation presets are illustrative assumptions until experimentally calibrated. Predicted temperatures do not establish food safety."
}
```

## Shared thermal fields

### Inputs

Both thermal requests require initial and target temperatures plus an ambient source. Supply `ambient_temp_c` for manual mode or use the [weather selector](#temperature-selection). Send finite JSON numbers. Numeric strings, booleans and extra fields are rejected.

| Field | Type | Meaning |
| --- | --- | --- |
| `initial_temp_c` | number ≥ −273.15 | Temperature in °C when packed at minute zero |
| `ambient_temp_c` | number ≥ −273.15 | Manual ambient °C, omitted in live and demonstration modes |
| `weather` | optional object or null | [Temperature selection](#temperature-selection) |
| `target_temp_c` | number ≥ −273.15 | Minimum planning target in °C chosen by the caller |
| `insulation_type` | optional string or null | `basic_box`, `insulated_box` or `thermal_carrier` |
| `cooling_coefficient_per_minute` | optional number ≥ 0.000000001 or null | Custom positive k in min⁻¹. The lower bound keeps time calculations numerically stable. |

Choose at most one non-null insulation option. Omitting both uses `insulated_box` (0.007 min⁻¹). A custom k replaces the preset. The demo returns the available presets and coefficients.

### Outputs

Both responses repeat the three input temperatures and include these fields.

| Field | Type | Meaning |
| --- | --- | --- |
| `insulation_type` | string or null | Resolved preset or null for a custom k |
| `cooling_coefficient_per_minute` | number | Actual k used, in min⁻¹ |
| `coefficient_source` | string | `illustrative_preset` or `user_supplied` |
| `deadline_status` | string | One of the three states below |
| `max_delivery_minutes` | number or null | Time from packing to the minimum target, independent of the requested sample time |
| `warnings` | array of strings | Human-readable warnings. An empty array means none were triggered. |
| `model_note` | string | Model limitations for display |

| Deadline status | Minutes | Interpretation |
| --- | --- | --- |
| `finite` | ≥ 0 | The food starts at or above the target and ambient is colder than the target. Starting exactly at the target leaves zero minutes. |
| `already_below_target` | 0 | The initial temperature is below the target. A later rise in temperature does not clear the initial warning. |
| `no_deadline` | null | Both initial and ambient temperatures are at or above the target. The model never drops below it. This includes approaching the target asymptotically. |

A `TemperaturePoint` contains numeric `elapsed_minutes`, numeric `predicted_temp_c` and boolean `below_target`. Only a temperature strictly below the target triggers this flag. Use it before rounding values for display. Use `deadline_status` for logic and keep `null` distinct from zero.

## POST /api/v1/thermal/predict

`PredictionRequest` adds required `elapsed_minutes` to the shared inputs. This is a nonnegative number that may include fractional minutes. Supply the estimated time between packing and arrival.

```json
{
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "elapsed_minutes": 30
}
```

`PredictionResponse` combines the shared outputs and a single `TemperaturePoint` at the top level.

```json
{
  "elapsed_minutes": 30,
  "predicted_temp_c": 65.79381844776404,
  "below_target": false,
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "insulation_type": "insulated_box",
  "cooling_coefficient_per_minute": 0.007,
  "coefficient_source": "illustrative_preset",
  "deadline_status": "finite",
  "max_delivery_minutes": 44.307846900548505,
  "warnings": [],
  "model_note": "Insulation presets are illustrative assumptions until experimentally calibrated. Predicted temperatures do not establish food safety."
}
```

## POST /api/v1/thermal/curve

`CurveRequest` adds required integer `duration_minutes` from 0 through 1440 and optional positive integer `step_minutes`, default 5. The one-day bound limits a response to 1,441 samples.

```json
{
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "duration_minutes": 60,
  "step_minutes": 30
}
```

`CurveResponse` adds `points`, an array of `TemperaturePoint` objects ordered by elapsed time. Plot `elapsed_minutes` on the horizontal axis and `predicted_temp_c` on the vertical axis. The final sample always lands on the requested duration, even for a partial step. Duration zero gives a single point at minute zero.

```json
{
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "insulation_type": "insulated_box",
  "cooling_coefficient_per_minute": 0.007,
  "coefficient_source": "illustrative_preset",
  "deadline_status": "finite",
  "max_delivery_minutes": 44.307846900548505,
  "warnings": [
    "One or more curve points are below the target."
  ],
  "model_note": "Insulation presets are illustrative assumptions until experimentally calibrated. Predicted temperatures do not establish food safety.",
  "points": [
    {
      "elapsed_minutes": 0,
      "predicted_temp_c": 80,
      "below_target": false
    },
    {
      "elapsed_minutes": 30,
      "predicted_temp_c": 65.79381844776404,
      "below_target": false
    },
    {
      "elapsed_minutes": 60,
      "predicted_temp_c": 54.278511486129254,
      "below_target": true
    }
  ]
}
```

## POST /api/v1/optimize

Submit one kitchen, whole-shelter meal demands and a fleet. HTTP 200 includes both the chosen plan and a deterministic nearest-neighbour baseline, even if some or all demand is unserved. Every trip starts at packing time zero and returns to the same kitchen. All distances and times are estimates.

### Request schema

To build an `OptimizeRequest` from `GET /api/v1/demo`, copy the kitchen, shelters, vehicles, budget and three temperatures. Leave out `synthetic`, `description`, `model_note` and `insulation_coefficients_per_minute`. As with thermal requests, extra fields and numeric strings are rejected.

| Field | Type, units and rules |
| --- | --- |
| `kitchen` | Required Location with `id`, `name`, `latitude` and `longitude` using the demo schema |
| `shelters` | 1–30 demo shelters. Whole `demand_meals` from 1 to 1,000,000 and integer `service_minutes` from 0 to 1,440. Priority is `high`, `medium` or `low`. |
| `vehicles` | 1–10 objects with a string `id`, integer `capacity_meals` from 1 to 1,000,000, and `cost_per_km_inr` from 0 to 10,000. Optional boolean `available` defaults to true. |
| Vehicle insulation | Each vehicle accepts the thermal input options `insulation_type` or `cooling_coefficient_per_minute`. Omit both for `insulated_box`. Custom coefficients use min⁻¹. |
| `initial_temp_c`, `ambient_temp_c`, `target_temp_c`, `weather` | Same °C fields and optional [temperature selection](#temperature-selection) as thermal requests. One constant ambient temperature applies to all vehicles. |
| `transport_budget_inr` | Required fleet-wide transport budget from 0 to 1,000,000,000 INR. Budget and per-km rates allow at most two decimal places. |
| `speed_kmh` | Optional estimated speed in km/h from 1 to 150, default 20 |
| `road_distance_factor` | Optional dimensionless multiplier from 1 to 3, default 1. The examples use 1.2. |
| `solver_time_limit_seconds` | Optional shared CP-SAT search limit from 0.01 to 15 seconds, default 3. Building the model and returning JSON take additional time. |

All kitchen, shelter and vehicle IDs must be nonblank and unique in a request. Set `available` to false for a broken vehicle. Every shelter is either fully served once or completely unserved. Vehicles make at most one trip each.

### How plans are calculated

1. Haversine distance uses a 6,371 km spherical Earth. Multiply by the distance factor and round **up** to whole metres. Travel seconds are the ceiling of metres × 3.6 / speed in km/h. These estimates contain no roads, turn directions or traffic data.
2. Arrival equals driving time plus service at earlier stops. Each vehicle uses its Phase 1 cooling coefficient. A finite deadline rounds down to whole seconds and includes equality. A zero-minute deadline allows only immediate arrivals. An initial violation blocks all dispatches, including when ambient is warmer. An unlimited deadline has no thermal cutoff. Final service and return time affect the return estimate only.
3. Round each leg's charge **up** to whole paise using its vehicle rate, then sum all legs, including the return. Both planners enforce the shared budget, vehicle capacity, availability and arrival deadlines. A zero budget still permits zero-cost trips.
4. The baseline visits the closest feasible unserved shelter in input fleet order, breaking distance ties by shelter ID. The solver first minimises dropped high-priority meals, then all dropped meals, then total transport cost and finally distance. Medium and low have equal weight in the total-meal objective.

### Response schema

| `OptimizeResponse` field | Meaning |
| --- | --- |
| `solver_status` | Raw OR-Tools status of the last attempted stage. Examples include `OPTIMAL`, `FEASIBLE` and `UNKNOWN`. |
| `solver_stages` | Map of attempted stages to their status in order. Stages are `unserved_penalty`, `transport_cost` and `distance`. |
| `optimality_proven` | Boolean. True only when the solver proved all three stages for this integer model and its plan was selected. |
| `solution_source` | `ortools` or `baseline_fallback`. The latter means there was no usable incumbent or the greedy plan ranked higher. |
| `kitchen` | Location shared by all outbound and return trips |
| `optimized`, `baseline` | Two `DeliveryPlan` objects with identical field layouts |
| `comparison` | Signed numeric differences, **chosen plan minus baseline**, and a human-readable `note`. A lower cost alone does not indicate better service. |
| `assumptions` | Temperatures, speed, distance factor, starting budget, time limit and display notes about the model |

An `OPTIMAL` stage can coexist with unserved demand because the solver can pay an objective penalty to leave a shelter out. Check `service_status` for delivery coverage and `optimality_proven` for proof of the complete objective. Time-limited results may vary between machines.

| `DeliveryPlan` field | Meaning |
| --- | --- |
| `service_status` | `full`, `partial` or `none` |
| `routes` | One route per input vehicle, including idle and unavailable vehicles with empty `stops` |
| `delivered_meals`, `high_priority_meals_delivered`, `unserved_meals` | Integer counts. High-priority meals are included in the delivered total. |
| `unserved_shelters` | Original shelter records plus an array of reason codes |
| `estimated_distance_km`, `transport_cost_inr`, `remaining_budget_inr` | Fleet round-trip kilometres, transport expenditure and unspent transport budget |
| `minimum_arrival_temp_c` | Coldest predicted arrival in °C, or null with no deliveries |
| `thermal_warnings`, `budget_warnings` | Arrays of strings describing limits and blocked extensions |
| `constraint_violations` | Array of detected breaches when replaying the selected stops. A valid partial plan can have no violations. |

Reason codes `capacity`, `thermal_deadline` and `transport_budget` identify limits that block appending a missed stop to at least one available vehicle's current route. They can occur together. They describe the returned routes and do not prove that every other ordering would fail. Other codes are `no_available_vehicle`, `initial_below_target` and `not_selected` (an append was possible but the stop was omitted).

**Maps and charts**

- Each route includes `vehicle_id`, `available`, capacity, load, `utilization_pct` (0–100), applied insulation and deadline, total estimated km, return time from packing and round-trip cost in INR.
- For a used vehicle, construct the Leaflet line as `[kitchen, ...route.stops, kitchen]` and map each location to `[latitude, longitude]`. Lines between markers illustrate order only. Stop arrays are already ordered. `estimated_leg_km` is the inbound leg.
- For Recharts, plot `estimated_arrival_minutes` against `predicted_temp_c`, with `target_temp_c` as a reference. Each stop also carries its ID, name, priority, service minutes and delivered meals. Compare `transport_cost_inr` per vehicle, and pair fleet spending with `remaining_budget_inr`.
- The comparison reports meal, high-priority meal, unserved meal, distance, cost, minimum arrival temperature and violation-count deltas. The temperature delta is null if either plan has no arrivals.

### Complete example request

This is Swagger example A. The five examples share the fictional Delhi dataset. Example B uses a hypothetical −10 °C stress test, C lowers the budget to ₹450, D disables V02 and E changes vehicle capacities to 100, 90 and 70 meals.

```json
{
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "kitchen": {
    "id": "K01",
    "name": "Demo Hearth Kitchen",
    "latitude": 28.6304,
    "longitude": 77.2177
  },
  "shelters": [
    {
      "id": "S01",
      "name": "Demo Marigold House",
      "latitude": 28.6462,
      "longitude": 77.2118,
      "demand_meals": 75,
      "priority": "high",
      "service_minutes": 6
    },
    {
      "id": "S02",
      "name": "Demo Lantern Hall",
      "latitude": 28.6634,
      "longitude": 77.2281,
      "demand_meals": 55,
      "priority": "high",
      "service_minutes": 5
    },
    {
      "id": "S03",
      "name": "Demo Sparrow Lodge",
      "latitude": 28.6518,
      "longitude": 77.1902,
      "demand_meals": 45,
      "priority": "medium",
      "service_minutes": 4
    },
    {
      "id": "S04",
      "name": "Demo Amber Courtyard",
      "latitude": 28.6221,
      "longitude": 77.2434,
      "demand_meals": 65,
      "priority": "high",
      "service_minutes": 6
    },
    {
      "id": "S05",
      "name": "Demo Jasmine Rest",
      "latitude": 28.6058,
      "longitude": 77.2356,
      "demand_meals": 40,
      "priority": "medium",
      "service_minutes": 4
    },
    {
      "id": "S06",
      "name": "Demo Cedar Room",
      "latitude": 28.6135,
      "longitude": 77.2016,
      "demand_meals": 35,
      "priority": "low",
      "service_minutes": 3
    },
    {
      "id": "S07",
      "name": "Demo Winter Garden",
      "latitude": 28.6391,
      "longitude": 77.1743,
      "demand_meals": 50,
      "priority": "medium",
      "service_minutes": 5
    }
  ],
  "vehicles": [
    {
      "id": "V01",
      "capacity_meals": 160,
      "cost_per_km_inr": 24,
      "insulation_type": "thermal_carrier"
    },
    {
      "id": "V02",
      "capacity_meals": 130,
      "cost_per_km_inr": 19,
      "insulation_type": "insulated_box"
    },
    {
      "id": "V03",
      "capacity_meals": 100,
      "cost_per_km_inr": 15,
      "insulation_type": "basic_box"
    }
  ],
  "transport_budget_inr": 900,
  "speed_kmh": 20,
  "road_distance_factor": 1.2,
  "solver_time_limit_seconds": 3
}
```

### Complete example response

Captured from the local API with OR-Tools 9.15.6755. A different ordering with an equal objective is possible. In this run the chosen plan delivered 50 additional meals and spent ₹38.38 more.

<details>
<summary>Expand the complete HTTP 200 body with both plans</summary>

```json
{
  "solver_status": "OPTIMAL",
  "solver_stages": {
    "unserved_penalty": "OPTIMAL",
    "transport_cost": "OPTIMAL",
    "distance": "OPTIMAL"
  },
  "optimality_proven": true,
  "solution_source": "ortools",
  "kitchen": {
    "id": "K01",
    "name": "Demo Hearth Kitchen",
    "latitude": 28.6304,
    "longitude": 77.2177
  },
  "optimized": {
    "service_status": "full",
    "routes": [
      {
        "vehicle_id": "V01",
        "available": true,
        "capacity_meals": 160,
        "delivered_meals": 140,
        "utilization_pct": 87.5,
        "insulation_type": "thermal_carrier",
        "cooling_coefficient_per_minute": 0.004,
        "deadline_status": "finite",
        "max_delivery_minutes": 77.53873207595989,
        "stops": [
          {
            "id": "S04",
            "name": "Demo Amber Courtyard",
            "latitude": 28.6221,
            "longitude": 77.2434,
            "priority": "high",
            "delivered_meals": 65,
            "service_minutes": 6,
            "estimated_leg_km": 3.208,
            "estimated_arrival_minutes": 9.633333333333333,
            "predicted_temp_c": 77.164972316317
          },
          {
            "id": "S05",
            "name": "Demo Jasmine Rest",
            "latitude": 28.6058,
            "longitude": 77.2356,
            "priority": "medium",
            "delivered_meals": 40,
            "service_minutes": 4,
            "estimated_leg_km": 2.36,
            "estimated_arrival_minutes": 22.716666666666665,
            "predicted_temp_c": 73.48545910325946
          },
          {
            "id": "S06",
            "name": "Demo Cedar Room",
            "latitude": 28.6135,
            "longitude": 77.2016,
            "priority": "low",
            "delivered_meals": 35,
            "service_minutes": 3,
            "estimated_leg_km": 4.114,
            "estimated_arrival_minutes": 39.06666666666667,
            "predicted_temp_c": 69.14983037530736
          }
        ],
        "estimated_distance_km": 12.622,
        "estimated_return_minutes": 50.9,
        "transport_cost_inr": 302.94
      },
      {
        "vehicle_id": "V02",
        "available": true,
        "capacity_meals": 130,
        "delivered_meals": 130,
        "utilization_pct": 100,
        "insulation_type": "insulated_box",
        "cooling_coefficient_per_minute": 0.007,
        "deadline_status": "finite",
        "max_delivery_minutes": 44.307846900548505,
        "stops": [
          {
            "id": "S01",
            "name": "Demo Marigold House",
            "latitude": 28.6462,
            "longitude": 77.2118,
            "priority": "high",
            "delivered_meals": 75,
            "service_minutes": 6,
            "estimated_leg_km": 2.219,
            "estimated_arrival_minutes": 6.666666666666667,
            "predicted_temp_c": 76.5804109800235
          },
          {
            "id": "S02",
            "name": "Demo Lantern Hall",
            "latitude": 28.6634,
            "longitude": 77.2281,
            "priority": "high",
            "delivered_meals": 55,
            "service_minutes": 5,
            "estimated_leg_km": 2.985,
            "estimated_arrival_minutes": 21.633333333333333,
            "predicted_temp_c": 69.46063840312038
          }
        ],
        "estimated_distance_km": 9.773,
        "estimated_return_minutes": 40.35,
        "transport_cost_inr": 185.71
      },
      {
        "vehicle_id": "V03",
        "available": true,
        "capacity_meals": 100,
        "delivered_meals": 95,
        "utilization_pct": 95,
        "insulation_type": "basic_box",
        "cooling_coefficient_per_minute": 0.012,
        "deadline_status": "finite",
        "max_delivery_minutes": 25.84624402531996,
        "stops": [
          {
            "id": "S03",
            "name": "Demo Sparrow Lodge",
            "latitude": 28.6518,
            "longitude": 77.1902,
            "priority": "medium",
            "delivered_meals": 45,
            "service_minutes": 4,
            "estimated_leg_km": 4.305,
            "estimated_arrival_minutes": 12.916666666666666,
            "predicted_temp_c": 69.23113831127101
          },
          {
            "id": "S07",
            "name": "Demo Winter Garden",
            "latitude": 28.6391,
            "longitude": 77.1743,
            "priority": "medium",
            "delivered_meals": 50,
            "service_minutes": 5,
            "estimated_leg_km": 2.518,
            "estimated_arrival_minutes": 24.483333333333334,
            "predicted_temp_c": 60.90691712360756
          }
        ],
        "estimated_distance_km": 12.037,
        "estimated_return_minutes": 45.13333333333333,
        "transport_cost_inr": 180.56
      }
    ],
    "delivered_meals": 365,
    "high_priority_meals_delivered": 195,
    "unserved_meals": 0,
    "unserved_shelters": [],
    "estimated_distance_km": 34.432,
    "transport_cost_inr": 669.21,
    "remaining_budget_inr": 230.79,
    "minimum_arrival_temp_c": 60.90691712360756,
    "thermal_warnings": [],
    "budget_warnings": [],
    "constraint_violations": []
  },
  "baseline": {
    "service_status": "partial",
    "routes": [
      {
        "vehicle_id": "V01",
        "available": true,
        "capacity_meals": 160,
        "delivered_meals": 155,
        "utilization_pct": 96.88,
        "insulation_type": "thermal_carrier",
        "cooling_coefficient_per_minute": 0.004,
        "deadline_status": "finite",
        "max_delivery_minutes": 77.53873207595989,
        "stops": [
          {
            "id": "S01",
            "name": "Demo Marigold House",
            "latitude": 28.6462,
            "longitude": 77.2118,
            "priority": "high",
            "delivered_meals": 75,
            "service_minutes": 6,
            "estimated_leg_km": 2.219,
            "estimated_arrival_minutes": 6.666666666666667,
            "predicted_temp_c": 78.02643120148588
          },
          {
            "id": "S03",
            "name": "Demo Sparrow Lodge",
            "latitude": 28.6518,
            "longitude": 77.1902,
            "priority": "medium",
            "delivered_meals": 45,
            "service_minutes": 4,
            "estimated_leg_km": 2.638,
            "estimated_arrival_minutes": 20.583333333333332,
            "predicted_temp_c": 74.07236894146541
          },
          {
            "id": "S06",
            "name": "Demo Cedar Room",
            "latitude": 28.6135,
            "longitude": 77.2016,
            "priority": "low",
            "delivered_meals": 35,
            "service_minutes": 3,
            "estimated_leg_km": 5.283,
            "estimated_arrival_minutes": 40.43333333333333,
            "predicted_temp_c": 68.8001014326531
          }
        ],
        "estimated_distance_km": 13.08,
        "estimated_return_minutes": 52.266666666666666,
        "transport_cost_inr": 313.94
      },
      {
        "vehicle_id": "V02",
        "available": true,
        "capacity_meals": 130,
        "delivered_meals": 105,
        "utilization_pct": 80.77,
        "insulation_type": "insulated_box",
        "cooling_coefficient_per_minute": 0.007,
        "deadline_status": "finite",
        "max_delivery_minutes": 44.307846900548505,
        "stops": [
          {
            "id": "S04",
            "name": "Demo Amber Courtyard",
            "latitude": 28.6221,
            "longitude": 77.2434,
            "priority": "high",
            "delivered_meals": 65,
            "service_minutes": 6,
            "estimated_leg_km": 3.208,
            "estimated_arrival_minutes": 9.633333333333333,
            "predicted_temp_c": 75.10925284059655
          },
          {
            "id": "S05",
            "name": "Demo Jasmine Rest",
            "latitude": 28.6058,
            "longitude": 77.2356,
            "priority": "medium",
            "delivered_meals": 40,
            "service_minutes": 4,
            "estimated_leg_km": 2.36,
            "estimated_arrival_minutes": 22.716666666666665,
            "predicted_temp_c": 68.97366068612149
          }
        ],
        "estimated_distance_km": 9.463,
        "estimated_return_minutes": 38.416666666666664,
        "transport_cost_inr": 179.81
      },
      {
        "vehicle_id": "V03",
        "available": true,
        "capacity_meals": 100,
        "delivered_meals": 55,
        "utilization_pct": 55,
        "insulation_type": "basic_box",
        "cooling_coefficient_per_minute": 0.012,
        "deadline_status": "finite",
        "max_delivery_minutes": 25.84624402531996,
        "stops": [
          {
            "id": "S02",
            "name": "Demo Lantern Hall",
            "latitude": 28.6634,
            "longitude": 77.2281,
            "priority": "high",
            "delivered_meals": 55,
            "service_minutes": 5,
            "estimated_leg_km": 4.569,
            "estimated_arrival_minutes": 13.716666666666667,
            "predicted_temp_c": 68.61746970575693
          }
        ],
        "estimated_distance_km": 9.138,
        "estimated_return_minutes": 32.43333333333333,
        "transport_cost_inr": 137.08
      }
    ],
    "delivered_meals": 315,
    "high_priority_meals_delivered": 195,
    "unserved_meals": 50,
    "unserved_shelters": [
      {
        "id": "S07",
        "name": "Demo Winter Garden",
        "latitude": 28.6391,
        "longitude": 77.1743,
        "demand_meals": 50,
        "priority": "medium",
        "service_minutes": 5,
        "reasons": [
          "capacity",
          "thermal_deadline"
        ]
      }
    ],
    "estimated_distance_km": 31.681,
    "transport_cost_inr": 630.83,
    "remaining_budget_inr": 269.17,
    "minimum_arrival_temp_c": 68.61746970575693,
    "thermal_warnings": [
      "A thermal deadline blocks at least one route extension to S07."
    ],
    "budget_warnings": [],
    "constraint_violations": []
  },
  "comparison": {
    "delivered_meals_delta": 50,
    "high_priority_meals_delta": 0,
    "unserved_meals_delta": -50,
    "estimated_distance_km_delta": 2.751,
    "transport_cost_inr_delta": 38.38,
    "minimum_arrival_temp_c_delta": -7.710552582149369,
    "constraint_violations_delta": 0,
    "note": "Service differs between plans. The cost difference includes changed coverage."
  },
  "assumptions": {
    "initial_temp_c": 80,
    "ambient_temp_c": 5,
    "target_temp_c": 60,
    "speed_kmh": 20,
    "road_distance_factor": 1.2,
    "transport_budget_inr": 900,
    "solver_time_limit_seconds": 3,
    "distance_note": "Estimated Haversine distance times a factor. No road or traffic data.",
    "timing_note": "Simultaneous departures. Earlier service counts toward each arrival.",
    "cost_note": "Travel only, including the kitchen return. Each leg rounds up to one paisa.",
    "delivery_note": "One trip per available vehicle. Whole shelters only.",
    "model_note": "Insulation presets are illustrative assumptions until experimentally calibrated. Predicted temperatures do not establish food safety."
  }
}
```

</details>

### Invalid optimisation input

Setting `speed_kmh` to zero in the example request gives HTTP 422.

```json
{
  "detail": [
    {
      "loc": [
        "body",
        "speed_kmh"
      ],
      "msg": "Input should be greater than or equal to 1",
      "type": "greater_than_equal"
    }
  ]
}
```

## POST /api/v1/weather/compare

Send `DisruptionRequest` to `http://127.0.0.1:8000/api/v1/weather/compare`. The required `plan` is a complete [financial request](#post-apiv1financeanalyze). Its resolved temperature is the reference. Required `scenario_temperatures_c` is an array of 1–3 finite numeric °C values ≥ −273.15. These are always hypothetical. The reference can use any [temperature selection](#temperature-selection). For the synthetic winter demo, use 5 °C as the reference and −10 °C for severe cold.

Each distinct temperature runs the same budget-constrained model with the same meal stock, fleet, priorities and route parameters. The calculation resolves live weather once. Each solve has its own `solver_time_limit_seconds`. The comparison looks at the selected plan for each temperature. For a map of a hypothetical plan, submit the same `plan` to finance with manual `routing.ambient_temp_c` set to that temperature and omit `routing.weather`.

| `DisruptionResponse` field | Shape |
| --- | --- |
| `temperature_context` | Reference provenance as described above |
| `reference` | `PlanSummary` at the resolved reference temperature |
| `scenarios[]` | In request order, each object contains `source: "hypothetical"`, `plan` (`PlanSummary`) and `delta` (`DisruptionDelta`) |
| `note` | String explaining the direction of the comparison and service trade-off |

| `PlanSummary` fields | Types and units |
| --- | --- |
| `ambient_temp_c` | Number in °C |
| `service_status`, `solution_source`, `optimality_proven` | `full`, `partial` or `none`. Source is `ortools` or `baseline_fallback`. Proof is boolean. |
| `delivered_meals`, `unserved_meals`, `high_priority_meals_delivered` | Integer meal counts |
| `deadline_minutes_by_vehicle` | Object keyed by vehicle ID with numeric minutes from packing or null for no finite deadline |
| `arrival_temp_c_by_shelter` | Object keyed by served shelter ID with numeric predicted °C |
| `minimum_arrival_temp_c` | Number in °C, null with no deliveries |
| `transport_cost_inr`, `total_expenditure_inr`, `cost_per_delivered_meal_inr` | Decimal strings in INR with two places. The per-meal field is null at zero deliveries. |

`DisruptionDelta` contains the three meal counts, both keyed objects, minimum arrival and all three INR fields above, each computed as **scenario minus reference**. It also returns `newly_served` and `no_longer_served` as arrays of shelter IDs. Arrival deltas include only common shelters. An undefined operand gives a null delta. Cost per delivered meal compares the reported two-decimal figures. Changed routes can raise the minimum arrival temperature while reducing coverage. Show meal changes alongside expenditure changes.

### Complete disruption example

Both the input temperatures and financial assumptions below are synthetic. The response is a calculated run. Time-limited solutions can vary.

<details>
<summary>Expand the complete request and HTTP 200 response</summary>

```json
{
  "plan": {
    "operational_budget_inr": 12500,
    "prepared_meals": 365,
    "food_cost_per_meal_inr": 25,
    "packaging_cost_per_meal_inr": 3,
    "fixed_expenses_inr": 500,
    "contingency_reserve_inr": 500,
    "donations": [
      {
        "donation_id": "DEMO-01",
        "donor_display_name": "Demo Snowdrop Group",
        "amount_inr": 2500.25,
        "date": "2026-12-12",
        "funding_category": "general",
        "status": "confirmed"
      },
      {
        "donation_id": "DEMO-02",
        "donor_display_name": "Demo Pine Club",
        "amount_inr": 700,
        "date": "2026-12-13",
        "funding_category": "transport",
        "restricted_to": "Winter delivery mileage",
        "status": "confirmed"
      },
      {
        "donation_id": "DEMO-03",
        "donor_display_name": "Demo Cedar Fund",
        "amount_inr": 1250,
        "date": "2026-12-14",
        "funding_category": "food",
        "restricted_to": "Meal ingredients",
        "status": "pending"
      }
    ],
    "routing": {
      "initial_temp_c": 80,
      "ambient_temp_c": 5,
      "target_temp_c": 60,
      "kitchen": {
        "id": "K01",
        "name": "Demo Hearth Kitchen",
        "latitude": 28.6304,
        "longitude": 77.2177
      },
      "shelters": [
        {
          "id": "S01",
          "name": "Demo Marigold House",
          "latitude": 28.6462,
          "longitude": 77.2118,
          "demand_meals": 75,
          "priority": "high",
          "service_minutes": 6
        },
        {
          "id": "S02",
          "name": "Demo Lantern Hall",
          "latitude": 28.6634,
          "longitude": 77.2281,
          "demand_meals": 55,
          "priority": "high",
          "service_minutes": 5
        },
        {
          "id": "S03",
          "name": "Demo Sparrow Lodge",
          "latitude": 28.6518,
          "longitude": 77.1902,
          "demand_meals": 45,
          "priority": "medium",
          "service_minutes": 4
        },
        {
          "id": "S04",
          "name": "Demo Amber Courtyard",
          "latitude": 28.6221,
          "longitude": 77.2434,
          "demand_meals": 65,
          "priority": "high",
          "service_minutes": 6
        },
        {
          "id": "S05",
          "name": "Demo Jasmine Rest",
          "latitude": 28.6058,
          "longitude": 77.2356,
          "demand_meals": 40,
          "priority": "medium",
          "service_minutes": 4
        },
        {
          "id": "S06",
          "name": "Demo Cedar Room",
          "latitude": 28.6135,
          "longitude": 77.2016,
          "demand_meals": 35,
          "priority": "low",
          "service_minutes": 3
        },
        {
          "id": "S07",
          "name": "Demo Winter Garden",
          "latitude": 28.6391,
          "longitude": 77.1743,
          "demand_meals": 50,
          "priority": "medium",
          "service_minutes": 5
        }
      ],
      "vehicles": [
        {
          "id": "V01",
          "capacity_meals": 160,
          "cost_per_km_inr": 24,
          "insulation_type": "thermal_carrier"
        },
        {
          "id": "V02",
          "capacity_meals": 130,
          "cost_per_km_inr": 19,
          "insulation_type": "insulated_box"
        },
        {
          "id": "V03",
          "capacity_meals": 100,
          "cost_per_km_inr": 15,
          "insulation_type": "basic_box"
        }
      ],
      "transport_budget_inr": 900,
      "speed_kmh": 20,
      "road_distance_factor": 1.2,
      "solver_time_limit_seconds": 3
    }
  },
  "scenario_temperatures_c": [
    -10,
    0
  ]
}
```

```json
{
  "temperature_context": {
    "source": "manual",
    "resolved_at": "2026-12-19T17:11:59.664810Z",
    "ambient_temp_c": 5,
    "weather": null,
    "warnings": [],
    "assumption": "The model holds air temperature constant throughout the trip. Apparent temperature, wind, humidity and hourly forecasts do not affect cooling."
  },
  "reference": {
    "ambient_temp_c": 5,
    "service_status": "full",
    "solution_source": "ortools",
    "optimality_proven": true,
    "delivered_meals": 365,
    "unserved_meals": 0,
    "high_priority_meals_delivered": 195,
    "deadline_minutes_by_vehicle": {
      "V01": 77.53873207595989,
      "V02": 44.307846900548505,
      "V03": 25.84624402531996
    },
    "arrival_temp_c_by_shelter": {
      "S04": 77.164972316317,
      "S05": 73.48545910325946,
      "S06": 69.14983037530736,
      "S01": 76.5804109800235,
      "S02": 69.46063840312038,
      "S03": 69.23113831127101,
      "S07": 60.90691712360756
    },
    "minimum_arrival_temp_c": 60.90691712360756,
    "transport_cost_inr": "669.21",
    "total_expenditure_inr": "11389.21",
    "cost_per_delivered_meal_inr": "31.20"
  },
  "scenarios": [
    {
      "source": "hypothetical",
      "plan": {
        "ambient_temp_c": -10,
        "service_status": "partial",
        "solution_source": "ortools",
        "optimality_proven": true,
        "delivered_meals": 330,
        "unserved_meals": 35,
        "high_priority_meals_delivered": 195,
        "deadline_minutes_by_vehicle": {
          "V01": 62.828607070226525,
          "V02": 35.902061182986586,
          "V03": 20.942869023408843
        },
        "arrival_temp_c_by_shelter": {
          "S02": 75.19502189481076,
          "S03": 68.92854927545591,
          "S07": 65.35997789908743,
          "S04": 74.13110340871587,
          "S05": 66.76839282334578,
          "S01": 73.08047117479722
        },
        "minimum_arrival_temp_c": 65.35997789908743,
        "transport_cost_inr": "654.43",
        "total_expenditure_inr": "11374.43",
        "cost_per_delivered_meal_inr": "34.47"
      },
      "delta": {
        "delivered_meals": -35,
        "unserved_meals": 35,
        "high_priority_meals_delivered": 0,
        "newly_served": [],
        "no_longer_served": [
          "S06"
        ],
        "deadline_minutes_by_vehicle": {
          "V01": -14.71012500573336,
          "V02": -8.405785717561919,
          "V03": -4.903375001911119
        },
        "arrival_temp_c_by_shelter": {
          "S02": 5.73438349169038,
          "S03": -0.3025890358151031,
          "S07": 4.453060775479862,
          "S04": -3.033868907601132,
          "S05": -6.717066279913681,
          "S01": -3.4999398052262762
        },
        "minimum_arrival_temp_c": 4.453060775479862,
        "transport_cost_inr": "-14.78",
        "total_expenditure_inr": "-14.78",
        "cost_per_delivered_meal_inr": "3.27"
      }
    },
    {
      "source": "hypothetical",
      "plan": {
        "ambient_temp_c": 0,
        "service_status": "full",
        "solution_source": "ortools",
        "optimality_proven": true,
        "delivered_meals": 365,
        "unserved_meals": 0,
        "high_priority_meals_delivered": 195,
        "deadline_minutes_by_vehicle": {
          "V01": 71.92051811294522,
          "V02": 41.097438921682986,
          "V03": 23.97350603764841
        },
        "arrival_temp_c_by_shelter": {
          "S02": 75.7289083509429,
          "S04": 69.23870091048005,
          "S05": 65.70839102913824,
          "S06": 75.20316375948333,
          "S07": 66.74259143218572,
          "S03": 61.12229142048268,
          "S01": 73.84930771093086
        },
        "minimum_arrival_temp_c": 61.12229142048268,
        "transport_cost_inr": "739.86",
        "total_expenditure_inr": "11459.86",
        "cost_per_delivered_meal_inr": "31.40"
      },
      "delta": {
        "delivered_meals": 0,
        "unserved_meals": 0,
        "high_priority_meals_delivered": 0,
        "newly_served": [],
        "no_longer_served": [],
        "deadline_minutes_by_vehicle": {
          "V01": -5.618213963014668,
          "V02": -3.2104079788655184,
          "V03": -1.8727379876715524
        },
        "arrival_temp_c_by_shelter": {
          "S02": 6.2682699478225175,
          "S04": -7.926271405836957,
          "S05": -7.7770680741212175,
          "S06": 6.053333384175971,
          "S07": 5.835674308578156,
          "S03": -8.108846890788328,
          "S01": -2.7311032690926424
        },
        "minimum_arrival_temp_c": 0.2153742968751189,
        "transport_cost_inr": "70.65",
        "total_expenditure_inr": "70.65",
        "cost_per_delivered_meal_inr": "0.20"
      }
    }
  ],
  "note": "Deltas are scenario minus reference. Arrival changes include any route changes. Compare cost differences alongside coverage and priority."
}
```

</details>

## POST /api/v1/finance/analyze

Send JSON to [http://127.0.0.1:8000/api/v1/finance/analyze](http://127.0.0.1:8000/api/v1/finance/analyze). The endpoint runs the baseline and optimiser once with the same available funds and prepared stock. Use the returned `routing` object for both map and comparison. The standalone [optimisation API](#post-apiv1optimize) retains its Phase 2 fields and behaviour.

### FinanceRequest

The currency is INR. Supply monetary inputs as finite JSON numbers in rupees with at most two fractional digits. The range is 0 to 1,000,000,000 inclusive, with a lower maximum of 1,000,000 for per-meal rates. Routing retains its own limits. Counts are integers from 0 to 30,000,000. Numeric strings, booleans in numeric fields and unknown properties give HTTP 422.

| Field | Required | Meaning or default |
| --- | --- | --- |
| `routing` | Yes | Complete `OptimizeRequest` [above](#post-apiv1optimize), including the original `transport_budget_inr` cap and vehicle `cost_per_km_inr` rates |
| `operational_budget_inr` | Yes | Total funds for this operation, including any money to hold in reserve |
| `prepared_meals` | Yes | All prepared and packaged meals. May differ from shelter demand. Delivery counts come from routing. |
| `food_cost_per_meal_inr`, `packaging_cost_per_meal_inr` | Yes | Separate unit prices for every prepared meal |
| `fixed_expenses_inr` | No | Default 0. Exclude food, packaging and vehicle costs already priced per kilometre. |
| `contingency_reserve_inr` | No | Default 0. Retained funds excluded from planned expenditure |
| `actual_expenditure_inr` | No | Caller-reported total spend or null (default). Separate from all planning calculations. |
| `target_meals` | No | Desired **total** deliveries or null (default). May exceed today's demand for a hypothetical expansion. |
| `additional_capacity_cost_per_meal_inr` | No | Assumed incremental transport price per extra delivery or null (default). A price alone uses total shelter demand as the target. |
| `donations` | No | Array of up to 500 synthetic `Donation` records, default `[]`. Each request supplies its own ledger. |

Each `Donation` requires a unique `donation_id`, `donor_display_name`, positive `amount_inr`, valid calendar `date` string (`YYYY-MM-DD`), `funding_category` (`general`, `food`, `packaging`, `transport` or `operations`) and `status` (`confirmed` or `pending`). Optional `restricted_to` is a purpose string or null (default). IDs, display names and purposes are trimmed strings of 1–100 characters. A non-null purpose restricts funds to their category. Use fictional donors only.

### Budget rules and formulas

1. Multiply each unit price by prepared meals. Add food, packaging and fixed expenses to get the cost before transport.
2. Subtract that cost and the reserve from the operational budget. Both planners use `min(requested transport cap, max(0, result))`. A deficit returns warnings and a funding gap. Free trips remain possible at a zero cap. The prepared count also caps deliveries across all vehicles. Capacity, deadlines, shared spending and whole-shelter constraints still apply.
3. For each plan add the actual route calculation `transport_cost_inr` once to the common cost before transport. Round-trip vehicle charges already include returns. The budget cap, reserve, undelivered share, donations, reported actual spend and target estimates never enter this sum.
4. Remaining budget equals operational budget minus planned expenditure. Balance after reserve equals remaining budget minus reserve. Utilisation is `100 × planned expenditure / operational budget`. Negative balances and utilisation above 100% are meaningful.
5. Divide total planned expenditure by the relevant meal count for each average. Transport per delivered meal uses only route charges. Undelivered cost is `(prepared − delivered) × (food rate + packaging rate)`.
6. Savings use `baseline transport − optimised transport` and `100 × savings / baseline transport`. A negative value means more spending. All fields called deltas use `optimised − baseline`. Always show the service note and delivery counts alongside monetary changes.

### FinanceResponse

All response properties below are present. Outside `routing`, INR and percentage values are **decimal strings with two places**, including amounts in ledger entries. Zero denominators return `null`. Decimal calculations round ratios half up at the end. Chart amounts are integer paise (100 paise = ₹1). Nested `routing` keeps the original numeric JSON types.

| Top-level field | Shape and meaning |
| --- | --- |
| `currency` | Literal `"INR"` |
| `budget_summary` | `operational_budget_inr`, `requested_transport_budget_inr`, `effective_transport_budget_inr`, `contingency_reserve_inr`, signed `remaining_budget_inr` and `balance_after_reserve_inr`, nullable `budget_utilization_pct` |
| `planned_expenses` | `food_preparation_inr`, `packaging_inr`, `transportation_inr`, `fixed_expenses_inr`, `total_expenditure_inr` for the selected plan |
| `actual_expenditure_inr` | Caller-reported amount or null if unknown. The API never infers actual spending from routes. |
| `cost_metrics` | Integer `prepared_meals`, `delivered_meals`, `undelivered_meals`, amount `undelivered_food_and_packaging_inr` and nullable `cost_per_prepared_meal_inr`, `cost_per_delivered_meal_inr`, `transport_cost_per_delivered_meal_inr` |
| `baseline_comparison` | Amounts `baseline_transport_cost_inr`, `optimized_transport_cost_inr`, signed `transport_savings_inr`, nullable `transport_savings_pct`, nullable `baseline_cost_per_delivered_meal_inr` and `optimized_cost_per_delivered_meal_inr`, `baseline_expenditure_inr`, `optimized_expenditure_inr` and signed `expenditure_delta_inr`. Signed integers `delivered_meals_delta`, `unserved_meals_delta`, `high_priority_meals_delta`. Boolean `coverage_changed` indicates a different set of served shelters. String `service_note` explains the comparison. |
| `funding_shortfall` | `expenditure_shortfall_inr` = max(0, −remaining budget). `current_plan_including_reserve_inr` = max(0, −balance after reserve). `target` is null without a target or capacity price, otherwise the projection below. |
| `donation_ledger` | `synthetic` is true. `entries` is the supplied array with canonical amounts and explicit nullable purposes. `confirmed_inr` = `available_unrestricted_inr` + sum of `restricted_by_category_inr` (object keyed by category). `pending_inr` is separate. No donation changes either budget. |
| `warnings`, `recommendations`, `assumptions` | Arrays of strings for display. Rules use budget limits, stock, route blockers, service changes and target inputs. A transport unit cost warning compares it with the positive food plus packaging unit cost before rounding. |
| `chart_data.expenses` | Array of `{category, amount_paise}`. Category is `food`, `packaging`, `transport` or `fixed`. |
| `chart_data.plans` | Array of `{plan, transport_paise, expenditure_paise, delivered_meals, unserved_meals}`. Plan is `baseline` or `optimized`. All four measures are integers. |
| `routing` | Full `OptimizeResponse` as above. `assumptions.transport_budget_inr` is the effective cap. In this endpoint only, `unserved_shelters[].reasons` may also include `prepared_meals` when remaining stock cannot supply the full shelter. |

#### Target projection

Current gaps are exact for the selected plan and supplied prices. A target is a separate scenario. It neither solves new routes nor establishes that the target can be reached. Extra preparation uses any existing surplus first. Extra capacity prices cover deliveries above the chosen plan.

| `funding_shortfall.target` field | Type and rule |
| --- | --- |
| `basis` | `already_met` if deliveries cover the target, `estimated` if extra deliveries have a price, `lower_bound` if their price is unknown |
| `target_meals` | Integer total requested or the implied demand |
| `additional_meals_to_prepare`, `additional_meals_to_deliver` | Integers `max(0, target − prepared)` and `max(0, target − delivered)` |
| `extra_preparation_and_packaging_inr` | Additional preparations × combined food and packaging rate |
| `additional_capacity_cost_per_meal_inr` | Explicit price or null |
| `additional_capacity_cost_inr` | Additional deliveries × price, zero if target met, null for unpriced extra deliveries |
| `funding_shortfall_inr` | `max(0, extra preparation and packaging + priced extra capacity − balance after reserve)`. Includes any current gap. A lower bound omits unknown capacity costs. |
| `transport_cap_increase_inr` | `max(0, chosen transport + extra capacity − requested transport cap)`, or null if unpriced. This is a change to the spending limit. Adding it to the funding gap would double-count resources. |

### Complete finance example

All costs and donations here are synthetic. This small example uses one demo vehicle and shelter. Both plans deliver 75 of 80 prepared meals, with zero unmet shelter demand. The five surplus meals cost ₹140 and are included in the ₹2,496.52 expenditure. The 100-meal target is hypothetical. It requires 20 additional preparations and 25 additional deliveries.

```json
{
  "operational_budget_inr": 3000,
  "prepared_meals": 80,
  "food_cost_per_meal_inr": 25,
  "packaging_cost_per_meal_inr": 3,
  "fixed_expenses_inr": 150,
  "contingency_reserve_inr": 250,
  "donations": [
    {
      "donation_id": "DEMO-01",
      "donor_display_name": "Demo Snowdrop Group",
      "amount_inr": 2500.25,
      "date": "2026-12-12",
      "funding_category": "general",
      "status": "confirmed"
    },
    {
      "donation_id": "DEMO-02",
      "donor_display_name": "Demo Pine Club",
      "amount_inr": 700,
      "date": "2026-12-13",
      "funding_category": "transport",
      "restricted_to": "Winter delivery mileage",
      "status": "confirmed"
    },
    {
      "donation_id": "DEMO-03",
      "donor_display_name": "Demo Cedar Fund",
      "amount_inr": 1250,
      "date": "2026-12-14",
      "funding_category": "food",
      "restricted_to": "Meal ingredients",
      "status": "pending"
    }
  ],
  "routing": {
    "initial_temp_c": 80,
    "ambient_temp_c": 5,
    "target_temp_c": 60,
    "kitchen": {
      "id": "K01",
      "name": "Demo Hearth Kitchen",
      "latitude": 28.6304,
      "longitude": 77.2177
    },
    "shelters": [
      {
        "id": "S01",
        "name": "Demo Marigold House",
        "latitude": 28.6462,
        "longitude": 77.2118,
        "demand_meals": 75,
        "priority": "high",
        "service_minutes": 6
      }
    ],
    "vehicles": [
      {
        "id": "V01",
        "capacity_meals": 160,
        "cost_per_km_inr": 24,
        "insulation_type": "thermal_carrier"
      }
    ],
    "transport_budget_inr": 900,
    "speed_kmh": 20,
    "road_distance_factor": 1.2,
    "solver_time_limit_seconds": 3
  },
  "target_meals": 100,
  "additional_capacity_cost_per_meal_inr": 2
}
```

<details>
<summary>Expand the complete HTTP 200 response, including chart data, ledger and routes</summary>

```json
{
  "currency": "INR",
  "budget_summary": {
    "operational_budget_inr": "3000.00",
    "requested_transport_budget_inr": "900.00",
    "effective_transport_budget_inr": "360.00",
    "contingency_reserve_inr": "250.00",
    "remaining_budget_inr": "503.48",
    "balance_after_reserve_inr": "253.48",
    "budget_utilization_pct": "83.22"
  },
  "planned_expenses": {
    "food_preparation_inr": "2000.00",
    "packaging_inr": "240.00",
    "transportation_inr": "106.52",
    "fixed_expenses_inr": "150.00",
    "total_expenditure_inr": "2496.52"
  },
  "actual_expenditure_inr": null,
  "cost_metrics": {
    "prepared_meals": 80,
    "delivered_meals": 75,
    "undelivered_meals": 5,
    "undelivered_food_and_packaging_inr": "140.00",
    "cost_per_prepared_meal_inr": "31.21",
    "cost_per_delivered_meal_inr": "33.29",
    "transport_cost_per_delivered_meal_inr": "1.42"
  },
  "baseline_comparison": {
    "baseline_transport_cost_inr": "106.52",
    "optimized_transport_cost_inr": "106.52",
    "transport_savings_inr": "0.00",
    "transport_savings_pct": "0.00",
    "baseline_cost_per_delivered_meal_inr": "33.29",
    "optimized_cost_per_delivered_meal_inr": "33.29",
    "baseline_expenditure_inr": "2496.52",
    "optimized_expenditure_inr": "2496.52",
    "expenditure_delta_inr": "0.00",
    "delivered_meals_delta": 0,
    "unserved_meals_delta": 0,
    "high_priority_meals_delta": 0,
    "coverage_changed": false,
    "service_note": "Equal total and high-priority meal counts. The shelters served may differ."
  },
  "funding_shortfall": {
    "expenditure_shortfall_inr": "0.00",
    "current_plan_including_reserve_inr": "0.00",
    "target": {
      "basis": "estimated",
      "target_meals": 100,
      "additional_meals_to_prepare": 20,
      "additional_meals_to_deliver": 25,
      "extra_preparation_and_packaging_inr": "560.00",
      "additional_capacity_cost_per_meal_inr": "2.00",
      "additional_capacity_cost_inr": "50.00",
      "funding_shortfall_inr": "356.52",
      "transport_cap_increase_inr": "0.00"
    }
  },
  "donation_ledger": {
    "synthetic": true,
    "entries": [
      {
        "donation_id": "DEMO-01",
        "donor_display_name": "Demo Snowdrop Group",
        "amount_inr": "2500.25",
        "date": "2026-12-12",
        "funding_category": "general",
        "restricted_to": null,
        "status": "confirmed"
      },
      {
        "donation_id": "DEMO-02",
        "donor_display_name": "Demo Pine Club",
        "amount_inr": "700.00",
        "date": "2026-12-13",
        "funding_category": "transport",
        "restricted_to": "Winter delivery mileage",
        "status": "confirmed"
      },
      {
        "donation_id": "DEMO-03",
        "donor_display_name": "Demo Cedar Fund",
        "amount_inr": "1250.00",
        "date": "2026-12-14",
        "funding_category": "food",
        "restricted_to": "Meal ingredients",
        "status": "pending"
      }
    ],
    "confirmed_inr": "3200.25",
    "pending_inr": "1250.00",
    "available_unrestricted_inr": "2500.25",
    "restricted_by_category_inr": {
      "transport": "700.00"
    }
  },
  "warnings": [
    "The operational budget limits transport to INR 360.00.",
    "5 prepared meals remain undelivered."
  ],
  "recommendations": [
    "Review unserved shelters and match the batch size to feasible deliveries.",
    "Budget an estimated INR 356.52 more for the target, including the current gap.",
    "Verify target demand and route feasibility before committing extra funds."
  ],
  "chart_data": {
    "expenses": [
      {
        "category": "food",
        "amount_paise": 200000
      },
      {
        "category": "packaging",
        "amount_paise": 24000
      },
      {
        "category": "transport",
        "amount_paise": 10652
      },
      {
        "category": "fixed",
        "amount_paise": 15000
      }
    ],
    "plans": [
      {
        "plan": "baseline",
        "transport_paise": 10652,
        "expenditure_paise": 249652,
        "delivered_meals": 75,
        "unserved_meals": 0
      },
      {
        "plan": "optimized",
        "transport_paise": 10652,
        "expenditure_paise": 249652,
        "delivered_meals": 75,
        "unserved_meals": 0
      }
    ]
  },
  "assumptions": [
    "Both plans prepare and package the same stock. Undelivered costs are already included.",
    "Transport includes vehicle rates and returns once. Fixed costs must exclude these charges.",
    "Reserves reduce spending capacity. Actual expenditure is separately reported by the caller.",
    "Synthetic donations are informational and never change the operational budget.",
    "Current gaps use the selected routes. Targets extrapolate extra costs without routing them.",
    "Ratios round half up to two decimals. A zero denominator gives null."
  ],
  "routing": {
    "solver_status": "OPTIMAL",
    "solver_stages": {
      "unserved_penalty": "OPTIMAL",
      "transport_cost": "OPTIMAL",
      "distance": "OPTIMAL"
    },
    "optimality_proven": true,
    "solution_source": "ortools",
    "kitchen": {
      "id": "K01",
      "name": "Demo Hearth Kitchen",
      "latitude": 28.6304,
      "longitude": 77.2177
    },
    "optimized": {
      "service_status": "full",
      "routes": [
        {
          "vehicle_id": "V01",
          "available": true,
          "capacity_meals": 160,
          "delivered_meals": 75,
          "utilization_pct": 46.88,
          "insulation_type": "thermal_carrier",
          "cooling_coefficient_per_minute": 0.004,
          "deadline_status": "finite",
          "max_delivery_minutes": 77.53873207595989,
          "stops": [
            {
              "id": "S01",
              "name": "Demo Marigold House",
              "latitude": 28.6462,
              "longitude": 77.2118,
              "priority": "high",
              "delivered_meals": 75,
              "service_minutes": 6,
              "estimated_leg_km": 2.219,
              "estimated_arrival_minutes": 6.666666666666667,
              "predicted_temp_c": 78.02643120148588
            }
          ],
          "estimated_distance_km": 4.438,
          "estimated_return_minutes": 19.333333333333332,
          "transport_cost_inr": 106.52
        }
      ],
      "delivered_meals": 75,
      "high_priority_meals_delivered": 75,
      "unserved_meals": 0,
      "unserved_shelters": [],
      "estimated_distance_km": 4.438,
      "transport_cost_inr": 106.52,
      "remaining_budget_inr": 253.48,
      "minimum_arrival_temp_c": 78.02643120148588,
      "thermal_warnings": [],
      "budget_warnings": [],
      "constraint_violations": []
    },
    "baseline": {
      "service_status": "full",
      "routes": [
        {
          "vehicle_id": "V01",
          "available": true,
          "capacity_meals": 160,
          "delivered_meals": 75,
          "utilization_pct": 46.88,
          "insulation_type": "thermal_carrier",
          "cooling_coefficient_per_minute": 0.004,
          "deadline_status": "finite",
          "max_delivery_minutes": 77.53873207595989,
          "stops": [
            {
              "id": "S01",
              "name": "Demo Marigold House",
              "latitude": 28.6462,
              "longitude": 77.2118,
              "priority": "high",
              "delivered_meals": 75,
              "service_minutes": 6,
              "estimated_leg_km": 2.219,
              "estimated_arrival_minutes": 6.666666666666667,
              "predicted_temp_c": 78.02643120148588
            }
          ],
          "estimated_distance_km": 4.438,
          "estimated_return_minutes": 19.333333333333332,
          "transport_cost_inr": 106.52
        }
      ],
      "delivered_meals": 75,
      "high_priority_meals_delivered": 75,
      "unserved_meals": 0,
      "unserved_shelters": [],
      "estimated_distance_km": 4.438,
      "transport_cost_inr": 106.52,
      "remaining_budget_inr": 253.48,
      "minimum_arrival_temp_c": 78.02643120148588,
      "thermal_warnings": [],
      "budget_warnings": [],
      "constraint_violations": []
    },
    "comparison": {
      "delivered_meals_delta": 0,
      "high_priority_meals_delta": 0,
      "unserved_meals_delta": 0,
      "estimated_distance_km_delta": 0,
      "transport_cost_inr_delta": 0,
      "minimum_arrival_temp_c_delta": 0,
      "constraint_violations_delta": 0,
      "note": "Equal total and high-priority meal counts. The shelters served may differ."
    },
    "assumptions": {
      "initial_temp_c": 80,
      "ambient_temp_c": 5,
      "target_temp_c": 60,
      "speed_kmh": 20,
      "road_distance_factor": 1.2,
      "transport_budget_inr": 360,
      "solver_time_limit_seconds": 3,
      "distance_note": "Estimated Haversine distance times a factor. No road or traffic data.",
      "timing_note": "Simultaneous departures. Earlier service counts toward each arrival.",
      "cost_note": "Travel only, including the kitchen return. Each leg rounds up to one paisa.",
      "delivery_note": "One trip per available vehicle. Whole shelters only.",
      "model_note": "Insulation presets are illustrative assumptions until experimentally calibrated. Predicted temperatures do not establish food safety."
    }
  }
}
```

</details>

### Invalid finance input

In the example above change `food_cost_per_meal_inr` to `25.001`. The API returns HTTP 422.

```json
{
  "detail": [
    {
      "loc": ["body", "food_cost_per_meal_inr"],
      "msg": "Value error, Supply INR amounts in whole paise.",
      "type": "value_error"
    }
  ]
}
```

A valid request with a funding deficit or zero deliveries returns HTTP 200. Show `warnings`, `funding_shortfall` and route reasons. See the [six calculated demo scenarios](../backend/README.md#financial-demonstration) and [React field mappings](FRONTEND_INTEGRATION.md).

## Errors

A POST request with invalid fields or malformed JSON returns HTTP 422. For example, sending this body to `POST /api/v1/thermal/predict` requests a negative time.

```json
{
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "elapsed_minutes": -1
}
```

`ValidationErrorResponse.detail` is an array of issues. Each issue contains a path `loc` (array of strings or integer indices), display message `msg` (string) and error code `type` (string). A path of `["body"]` applies to the entire form. For example, this occurs if both insulation options are supplied.

```json
{
  "detail": [
    {
      "loc": [
        "body",
        "elapsed_minutes"
      ],
      "msg": "Input should be greater than or equal to 0",
      "type": "greater_than_equal"
    }
  ]
}
```

An unknown path returns HTTP 404 with `{"detail":"Not Found"}`. An unsupported method on an existing path returns HTTP 405 with `{"detail":"Method Not Allowed"}`. A temperature below target is a valid prediction, returned with HTTP 200 and warnings.

## Availability

All eight operations run locally. Live conditions require outbound HTTPS to Open-Meteo. Manual temperatures and explicit demonstration mode work offline. There is no cloud storage, payment processing or banking integration.
