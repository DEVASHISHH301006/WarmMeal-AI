# Connecting React to WarmMeal AI

Start [the local FastAPI backend](../backend/README.md#run-on-windows) on port 8000. Vite on `http://localhost:5173` and `http://127.0.0.1:5173` is allowed by default. For a different browser origin, set `WARMMEAL_CORS_ORIGINS` in the backend environment and restart. No credentials are required locally.

| Method and URL | Replace this mock |
| --- | --- |
| GET `http://127.0.0.1:8000/health` | API connection and version |
| GET `http://127.0.0.1:8000/api/v1/demo` | Synthetic kitchen, shelters, vehicles, temperatures and transport budget |
| POST `http://127.0.0.1:8000/api/v1/thermal/predict` | Single arrival prediction and deadline |
| POST `http://127.0.0.1:8000/api/v1/thermal/curve` | Temperature time series |
| POST `http://127.0.0.1:8000/api/v1/optimize` | Routing-only comparison and map |
| POST `http://127.0.0.1:8000/api/v1/finance/analyze` | Budget dashboard, ledger, funding gaps **and** corresponding routes |
| GET `http://127.0.0.1:8000/api/v1/weather?latitude=28.6304&longitude=77.2177` | Weather card and 24 hourly temperatures |
| POST `http://127.0.0.1:8000/api/v1/weather/compare` | Disruption comparison and affected shelters |

See [full JSON and validation rules](API_CONTRACT.md), [Swagger examples](http://127.0.0.1:8000/docs) and [OpenAPI](http://127.0.0.1:8000/openapi.json). All successful operations return HTTP 200. Use POST on form submission. Keep the previous result labelled with its original inputs until a new response arrives. Cancel superseded requests or ignore stale responses.

## From mock data to backend state

1. Start with `GET /health`, then fetch `/api/v1/demo` once. Populate editable inputs with the synthetic kitchen, shelters, vehicles and temperatures. Keep the original form data separate from computed results.
2. Use the kitchen coordinates for the weather widget or supply another explicit point. Keep manual mode usable if the weather lookup fails. Only offer a demo fallback after the user opts in. Never send both a manual temperature and a live selector.
3. On **Calculate**, send a single financial request. Store the returned `report`, use `report.routing` for the map and bind all charts and cards to this same response. Use the standalone optimiser only for a routing-only screen.
4. On **Recalculate**, resubmit the edited inputs. A lookup alone does not change an existing plan. Check `report.temperature_context` for the temperature and source actually used. A valid cache hit can reuse the same observation until expiration.
5. Use the thermal endpoints for standalone previews. For an existing delivery map, use its own stop temperatures. For a curve matching a saved plan, pass the plan's numeric `report.routing.assumptions.ambient_temp_c` as a manual preview and display the original plan's weather timestamp beside it.
6. On **Compare**, send the original financial input and the requested hypothetical temperatures. Display the returned reference alongside the scenarios. A later comparison can have a newer reference reading. Check the timestamps before relating it to a previous dashboard.

## Axios integration module

The example uses Axios 1.x and Vite. If needed, the frontend developer can add `axios` to the React project with `npm install axios`. Set `VITE_API_BASE_URL` to the backend origin without `/api/v1`. The default is local. Keep this module in the frontend's service layer. The costs in `demoCosts` are synthetic example A assumptions. Replace them with form values and use fictional donation records only.

```js
import axios from "axios"

const http = axios.create({
  baseURL: import.meta.env?.VITE_API_BASE_URL || "http://127.0.0.1:8000",
  timeout: 35000
})

export async function startDashboard(signal) {
  const [health, demo] = await Promise.all([
    http.get("/health", { signal }),
    http.get("/api/v1/demo", { signal })
  ])
  return { health: health.data, demo: demo.data }
}

export async function getWeather({ latitude, longitude }, signal) {
  const params = { latitude, longitude }
  return (await http.get("/api/v1/weather", { params, signal })).data
}

export const manual = ambient_temp_c => ({ ambient_temp_c, weather: { source: "manual" } })
export const demoFallback = temperature_c => ({ weather: { source: "demo_fallback", temperature_c } })
export const liveAt = ({ latitude, longitude }, fallback_temp_c) => ({
  weather: { source: "live", latitude, longitude, fallback_temp_c }
})

export const demoCosts = {
  operational_budget_inr: 12500, prepared_meals: 365,
  food_cost_per_meal_inr: 25, packaging_cost_per_meal_inr: 3,
  fixed_expenses_inr: 500, contingency_reserve_inr: 500, donations: []
}

export function buildPlan(form, ambient, costs) {
  const { kitchen, shelters, vehicles, transport_budget_inr, initial_temp_c,
          target_temp_c, speed_kmh = 20, road_distance_factor = 1.2,
          solver_time_limit_seconds = 3 } = form
  return {
    ...costs,
    routing: {
      kitchen, shelters, vehicles, transport_budget_inr, initial_temp_c,
      target_temp_c, speed_kmh, road_distance_factor, solver_time_limit_seconds,
      ...ambient
    }
  }
}

export async function preview(plan, vehicle, signal) {
  const { initial_temp_c, target_temp_c, ambient_temp_c, weather } = plan.routing
  const input = {
    initial_temp_c, target_temp_c, ambient_temp_c, weather,
    insulation_type: vehicle.insulation_type,
    cooling_coefficient_per_minute: vehicle.cooling_coefficient_per_minute
  }
  const [prediction, curve] = await Promise.all([
    http.post("/api/v1/thermal/predict", { ...input, elapsed_minutes: 30 }, { signal }),
    http.post("/api/v1/thermal/curve", { ...input, duration_minutes: 60, step_minutes: 5 }, { signal })
  ])
  return { prediction: prediction.data, curve: curve.data }
}

export async function routesOnly(plan, signal) {
  return (await http.post("/api/v1/optimize", plan.routing, { signal })).data
}

export async function analyze(plan, signal) {
  return (await http.post("/api/v1/finance/analyze", plan, { signal })).data
}

export async function compare(plan, scenario_temperatures_c, signal) {
  const input = { plan, scenario_temperatures_c }
  return (await http.post("/api/v1/weather/compare", input, { signal, timeout: 90000 })).data
}

export function errorMessage(error) {
  if (axios.isCancel(error)) return null
  const detail = error.response?.data?.detail
  if (Array.isArray(detail)) {
    return detail.map(issue =>
      [issue.loc.slice(1).join("."), issue.msg].filter(Boolean).join(" — ")
    ).join("\n")
  }
  return detail || error.message || "The backend could not be reached."
}
```

### Example calls

Use `startDashboard` in a mount effect. Create an `AbortController` for that effect and call `controller.abort()` in cleanup. Give each submitted calculation its own controller, cancel the previous request and ignore cancelled results. Keep a failed weather card independent of the main form. These example calls illustrate separate user actions.

```js
const { health, demo } = await startDashboard(signal)
const plan = buildPlan(demo, manual(demo.ambient_temp_c), demoCosts)
const report = await analyze(plan, signal)
const routes = report.routing
const { prediction, curve } = await preview(plan, demo.vehicles[0], signal)
const disruption = await compare(plan, [-10, 0], signal)

// On the weather tab or after the user chooses live conditions
const weather = await getWeather(demo.kitchen, signal)
const livePlan = buildPlan(demo, liveAt(demo.kitchen), demoCosts)
const liveReport = await analyze(livePlan, signal)
// For explicit fallback permission use liveAt(demo.kitchen, 5).
// For a fully offline demonstration use demoFallback(5).
```

**Inputs.** Convert nonempty numeric fields to finite JSON numbers. Reject fractional meal counts and rates with more than two decimal places. Do not coerce empty fields to zero. Send the original fleet cap in `routing.transport_budget_inr`. Send financial values including optional `target_meals`, `additional_capacity_cost_per_meal_inr`, `actual_expenditure_inr` and `donations` beside `routing`. Use either the insulation preset or the custom coefficient. Keep `synthetic`, `description`, `model_note` and the preset dictionary out of requests. Output ledger amounts are decimal strings. Convert them back to numbers before resubmitting edited records.

**Errors.** HTTP 422 returns `detail[].loc`, `msg` and `type`. Drop the initial `body` or `query` to identify a form field. An empty path describes the whole form. HTTP 502 (`invalid_weather`) and 503 (`weather_timeout` or `weather_unavailable`) return `{code, detail}`. Show the error with retry, manual and explicitly selected demo options. With an opted-in fallback a failed fetch can produce HTTP 200, so always inspect the resolved source. Preserve warnings for a valid plan with no deliveries or a budget deficit.

## Weather and comparison fields

| Widget | Field mapping |
| --- | --- |
| Weather card | `weather.current.temperature_c` (air °C), `apparent_temperature_c` (feels-like °C), `relative_humidity_pct`, `wind_speed_kmh` and `weather_code` (WMO). Show attribution to [Open-Meteo](https://open-meteo.com/). Only air temperature feeds cooling. |
| Location and time | `weather.latitude` and `weather.longitude` are the requested point. Render `weather.observed_at` and `weather.fetched_at` separately. Both are UTC. Use `new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: weather.timezone }).format(new Date(weather.observed_at))`. |
| Forecast plot | `weather.hourly[]` gives 24 ordered pairs of `time` (UTC) and `temperature_c` (°C). Use epoch milliseconds for x and Celsius for y. Keep this plot separate from the meal cooling curve. |
| Weather freshness | `weather.source`, `weather.fetch_status` (`fresh` or `cached`), `weather.warnings[]`. Fresh describes a provider fetch. A cached reading retains both original timestamps. Show age and label it cached. |
| Calculated plan | Read `temperature_context` at the top level of prediction, curve, optimisation, finance or comparison results. Show its `source` (`manual`, `live`, `cached`, `demo_fallback`), `ambient_temp_c`, `resolved_at`, `warnings[]` and `assumption`. Its `weather` is the matching snapshot or null. Old numeric-only calls omit the context and imply manual mode. |
| Comparison columns | `disruption.reference` and `disruption.scenarios[].plan` contain `ambient_temp_c`, `service_status`, `solution_source`, `optimality_proven`, `delivered_meals`, `unserved_meals`, `high_priority_meals_delivered`, `minimum_arrival_temp_c`, `transport_cost_inr`, `total_expenditure_inr` and `cost_per_delivered_meal_inr`. Label every scenario as hypothetical. Render `disruption.note`. |
| Map and deadlines | Join `planSummary.arrival_temp_c_by_shelter` to `demo.shelters[].id` and `deadline_minutes_by_vehicle` to vehicle IDs. For each `scenario.delta`, highlight `newly_served` and `no_longer_served` IDs. Only common shelter IDs have temperature deltas. Use a full finance response to draw a route. |
| Disruption charts | `scenario.delta` contains signed changes in all three meal counts, both temperature measures, deadlines and all three INR amounts. Direction is scenario minus reference. Null means unavailable. Pair changes in expenditure with coverage. |

For the weather map use `[weather.latitude, weather.longitude]` in Leaflet. For a stop sequence, use the `routes` mapping below. The [contract](API_CONTRACT.md#temperature-selection) includes exact mode payloads, full weather and comparison JSON and units.

## Health, demo and thermal fields

| Widget | Read from the response |
| --- | --- |
| Connection | `health.status === "ok"` and `health.version` |
| Scenario and disclaimer | `demo.synthetic`, `demo.description`, `demo.model_note` |
| Temperature inputs | `demo.initial_temp_c`, `demo.ambient_temp_c`, `demo.target_temp_c` in °C. Look up the selected preset in `demo.insulation_coefficients_per_minute`. |
| Map and demand | `demo.kitchen` and `demo.shelters[]` each have `id`, `name`, `latitude`, `longitude`. Sum shelter `demand_meals` for demand. Show `priority` and `service_minutes` per shelter. |
| Fleet inputs | `demo.vehicles[].id`, `capacity_meals`, `cost_per_km_inr` and `insulation_type`. Set `available: false` in a vehicle copy to disable it. The initial cap is `demo.transport_budget_inr`. |
| Single prediction | `prediction.predicted_temp_c` at `prediction.elapsed_minutes`. Use `below_target` for colour before rounding. |
| Deadline | `prediction.deadline_status` and `max_delivery_minutes` from packing. `finite` includes zero, `already_below_target` starts below target, `no_deadline` has null minutes. |
| Thermal chart | `curve.points[]` with x = `elapsed_minutes` and y = `predicted_temp_c`. Use `curve.target_temp_c` for the reference line and `points[].below_target` for markers. |
| Model information | Both thermal results include `insulation_type`, `cooling_coefficient_per_minute`, `coefficient_source`, `warnings[]` and `model_note`. Display the limitations with predictions. |

## Routing fields

`routes` denotes either `report.routing` or the standalone optimise response. Choose `plan = routes.optimized` or `routes.baseline`. Both share the same schema.

| Widget | Read from the selected result |
| --- | --- |
| Solver badge | `routes.solver_status`, `solver_stages`, `solution_source`, `optimality_proven`. Label `baseline_fallback` clearly. Show a proof claim only when `optimality_proven` is true. |
| Coverage | `plan.service_status`, `delivered_meals`, `high_priority_meals_delivered`, `unserved_meals`, `unserved_shelters[].id`, `.name`, `.demand_meals` and `.reasons[]`. The finance-specific `prepared_meals` reason indicates limited stock. |
| Map | For each `plan.routes[]` with stops, draw `[routes.kitchen, ...route.stops, routes.kitchen]` using `[latitude, longitude]`. Key each line by `vehicle_id`. These lines indicate visit order. |
| Stop tooltip | `route.stops[].id`, `name`, `priority`, `delivered_meals`, `service_minutes`, `estimated_leg_km`, `estimated_arrival_minutes`, `predicted_temp_c` |
| Fleet cards | `route.available`, `capacity_meals`, `delivered_meals`, `utilization_pct`, `estimated_distance_km`, `estimated_return_minutes`, `transport_cost_inr`, `insulation_type`, `cooling_coefficient_per_minute`, `deadline_status`, `max_delivery_minutes` |
| Plan totals | `plan.estimated_distance_km`, `transport_cost_inr`, `remaining_budget_inr` (transport only), `minimum_arrival_temp_c` (null if no arrivals) |
| Alerts and notes | `plan.thermal_warnings[]`, `budget_warnings[]`, `constraint_violations[]` and `routes.assumptions` including `target_temp_c` and `model_note` |
| Route comparison | `routes.comparison` has `delivered_meals_delta`, `high_priority_meals_delta`, `unserved_meals_delta`, `estimated_distance_km_delta`, `transport_cost_inr_delta`, `minimum_arrival_temp_c_delta`, `constraint_violations_delta` and `note`. Deltas are chosen minus baseline. |

## Financial fields

All paths below start at `report`. Keep decimal strings intact in state. Use `Intl.NumberFormat("en-IN", { style: "currency", currency: report.currency })` for display. Treat null as unavailable and zero as a real value. Chart amounts are integer paise. Format tooltips and axes by dividing by 100 once. Leave financial calculations to the API.

| Widget | Fields |
| --- | --- |
| Funding and limits | `budget_summary.operational_budget_inr`, `requested_transport_budget_inr`, `effective_transport_budget_inr` and `contingency_reserve_inr` |
| Remaining and spendable | `budget_summary.remaining_budget_inr` before reserve, `balance_after_reserve_inr` after it and `budget_utilization_pct`. Keep negative balances and values over 100% visible. |
| Planned spending | `planned_expenses.food_preparation_inr`, `packaging_inr`, `transportation_inr`, `fixed_expenses_inr` and `total_expenditure_inr`. Use `actual_expenditure_inr` only for the caller's actual spending. |
| Kitchen stock | `cost_metrics.prepared_meals`, `delivered_meals`, `undelivered_meals` and `undelivered_food_and_packaging_inr`. Unmet shelter demand is `routing.optimized.unserved_meals`. |
| Meal averages | `cost_metrics.cost_per_prepared_meal_inr`, `cost_per_delivered_meal_inr`, `transport_cost_per_delivered_meal_inr` |
| Spending comparison | `baseline_comparison.baseline_transport_cost_inr`, `optimized_transport_cost_inr`, `transport_savings_inr`, `transport_savings_pct`, `baseline_expenditure_inr`, `optimized_expenditure_inr`, `expenditure_delta_inr`, `baseline_cost_per_delivered_meal_inr` and `optimized_cost_per_delivered_meal_inr` |
| Service trade-off | Display `baseline_comparison.service_note`, `delivered_meals_delta`, `high_priority_meals_delta` and `unserved_meals_delta` beside the cost change. Savings use baseline minus chosen. When `coverage_changed` is true use a neutral “transport spending difference” label. |
| Funding gaps | `funding_shortfall.expenditure_shortfall_inr` and `current_plan_including_reserve_inr` are alternative views. Never sum them. |
| Target scenario | Hide if `funding_shortfall.target` is null. Otherwise show its `basis`, `target_meals`, `additional_meals_to_prepare`, `additional_meals_to_deliver`, `extra_preparation_and_packaging_inr`, `additional_capacity_cost_per_meal_inr`, `additional_capacity_cost_inr`, `funding_shortfall_inr` and `transport_cap_increase_inr`. Label `lower_bound` as excluding unpriced delivery. The cap increase is separate from new funds. |
| Demo ledger | `donation_ledger.synthetic`, `entries[]` with `donation_id`, `donor_display_name`, `amount_inr`, `date`, `funding_category`, `restricted_to` and `status`. Show `confirmed_inr`, `pending_inr`, `available_unrestricted_inr` and `restricted_by_category_inr` separately. Keep ledger totals independent of the budget. |
| Recharts | `chart_data.expenses[]` uses `category` and `amount_paise`. `chart_data.plans[]` uses `plan`, `transport_paise`, `expenditure_paise`, `delivered_meals` and `unserved_meals`. Use separate axes or panels for meals and money. |
| Guidance | Render `warnings[]`, `recommendations[]` and `assumptions[]` as text alongside the route notices. |

For manual checks select examples A–F under **Finance** in Swagger. Example E spends less on transport while delivering fewer meals overall. Example F should show unavailable per-delivery costs. The [recorded scenario results](../backend/README.md#financial-demonstration) include both plans.
