# WarmMeal AI API contract

Phase 1 · API version `0.1.0` · The Last Algorithm

Run the [backend](../backend/README.md) locally. Use `http://127.0.0.1:8000` as the base URL. [Swagger UI](http://127.0.0.1:8000/docs) lets you send requests. [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) contains the machine-readable schemas.

| Method | Path | Request | Success body |
| --- | --- | --- | --- |
| GET | `/health` | None | `HealthResponse` |
| GET | `/api/v1/demo` | None | `DemoResponse` |
| POST | `/api/v1/thermal/predict` | `PredictionRequest` | `PredictionResponse` |
| POST | `/api/v1/thermal/curve` | `CurveRequest` | `CurveResponse` |

All four endpoints return HTTP 200 on success. Send JSON bodies with `Content-Type: application/json`. The GET endpoints take no query parameters or body. Local development requires no API key. The default browser origins are `http://localhost:5173` and `http://127.0.0.1:5173`.

**Data and model limits**  
The demo uses fictional locations and vehicles, synthetic temperatures and example INR values. The thermal endpoints calculate results from the supplied numbers. They make no external calls. Display the model note with predictions. Insulation coefficients are illustrative assumptions until experimentally calibrated. Predicted temperatures do not establish food safety.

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
  "version": "0.1.0"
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

## Shared thermal fields

### Inputs

Both POST requests require the first three fields. Send finite JSON numbers. Numeric strings, booleans and extra fields are rejected.

| Field | Type | Meaning |
| --- | --- | --- |
| `initial_temp_c` | number ≥ −273.15 | Temperature in °C when packed at minute zero |
| `ambient_temp_c` | number ≥ −273.15 | Constant surrounding temperature in °C |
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

## Errors

A thermal request with invalid fields or malformed JSON returns HTTP 422. For example, sending this body to `POST /api/v1/thermal/predict` requests a negative time.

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

Only the four listed routes are implemented. Route optimisation, finance, live weather and Copilot are planned for later phases. No AWS services, external weather feed or payments are connected.
