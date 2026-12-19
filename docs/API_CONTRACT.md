# WarmMeal AI API contract

Phase 2 · API version `0.2.0` · The Last Algorithm

Run the [backend](../backend/README.md) locally. Use `http://127.0.0.1:8000` as the base URL. [Swagger UI](http://127.0.0.1:8000/docs) lets you send requests. [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) contains the machine-readable schemas.

| Method | Path | Request | Success body |
| --- | --- | --- | --- |
| GET | `/health` | None | `HealthResponse` |
| GET | `/api/v1/demo` | None | `DemoResponse` |
| POST | `/api/v1/thermal/predict` | `PredictionRequest` | `PredictionResponse` |
| POST | `/api/v1/thermal/curve` | `CurveRequest` | `CurveResponse` |
| POST | `/api/v1/optimize` | `OptimizeRequest` | `OptimizeResponse` |

All five endpoints return HTTP 200 on success. Send JSON bodies with `Content-Type: application/json`. The GET endpoints take no query parameters or body. Local development requires no API key. The default browser origins are `http://localhost:5173` and `http://127.0.0.1:5173`.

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
  "version": "0.2.0"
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

Both thermal POST requests require the first three fields. Send finite JSON numbers. Numeric strings, booleans and extra fields are rejected.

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
| `initial_temp_c`, `ambient_temp_c`, `target_temp_c` | Required, same °C fields as the thermal endpoints. Shared across the fleet. |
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

Only the five listed routes are implemented. Full financial analytics, live weather and Copilot are planned for later phases. No AWS services, external weather feed or payments are connected.
