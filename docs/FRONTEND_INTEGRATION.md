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

See [full JSON and validation rules](API_CONTRACT.md), [Swagger examples](http://127.0.0.1:8000/docs) and [OpenAPI](http://127.0.0.1:8000/openapi.json). All successful operations return HTTP 200. Use POST on form submission. Keep the previous result labelled with its original inputs until a new response arrives. Cancel superseded requests or ignore stale responses.

## Request code

The following functions can live in a React API module. Set `VITE_API_BASE_URL` to the origin without `/api/v1` if the backend runs elsewhere. The finance defaults reproduce synthetic example A without donations. Use fictional donor records only.

```js
const base = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "")

export async function api(path, body, signal) {
  const options = body === undefined
    ? { method: "GET", signal }
    : {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal
      }
  const response = await fetch(base + path, options)
  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    const message = Array.isArray(error.detail)
      ? error.detail.map(issue => [issue.loc.slice(1).join("."), issue.msg].filter(Boolean).join(" — ")).join("\n")
      : error.detail || "HTTP " + response.status
    throw new Error(message)
  }
  return response.json()
}

export function routingInput(demo) {
  const { kitchen, shelters, vehicles, transport_budget_inr,
          initial_temp_c, ambient_temp_c, target_temp_c } = demo
  return {
    kitchen, shelters, vehicles, transport_budget_inr,
    initial_temp_c, ambient_temp_c, target_temp_c,
    speed_kmh: 20, road_distance_factor: 1.2, solver_time_limit_seconds: 3
  }
}

export async function loadDashboard(signal) {
  const [health, demo] = await Promise.all([
    api("/health", undefined, signal),
    api("/api/v1/demo", undefined, signal)
  ])
  const routing = routingInput(demo)
  const report = await api("/api/v1/finance/analyze", {
    routing,
    operational_budget_inr: 12500,
    prepared_meals: 365,
    food_cost_per_meal_inr: 25,
    packaging_cost_per_meal_inr: 3,
    fixed_expenses_inr: 500,
    contingency_reserve_inr: 500,
    donations: []
  }, signal)
  return { health, demo, report, routes: report.routing }
}

export async function thermalPreview(demo, vehicle, signal) {
  const { initial_temp_c, ambient_temp_c, target_temp_c } = demo
  const input = {
    initial_temp_c, ambient_temp_c, target_temp_c,
    insulation_type: vehicle.insulation_type,
    cooling_coefficient_per_minute: vehicle.cooling_coefficient_per_minute
  }
  const [prediction, curve] = await Promise.all([
    api("/api/v1/thermal/predict", { ...input, elapsed_minutes: 30 }, signal),
    api("/api/v1/thermal/curve", { ...input, duration_minutes: 60, step_minutes: 5 }, signal)
  ])
  return { prediction, curve }
}

export function routesOnly(demo, signal) {
  return api("/api/v1/optimize", routingInput(demo), signal)
}
```

In a React effect, pass an `AbortController` signal to `loadDashboard`, store its resolved object in state and abort in cleanup. Ignore `AbortError`. Use `routesOnly` for a standalone routing screen. For the combined dashboard always use `report.routing`. A second optimisation can have a different budget or meal supply.

**Inputs.** Convert nonempty numeric form fields to finite JSON numbers before posting. Reject fractional counts and rates with more than two decimal places. Empty optional amounts can be omitted. The request uses `routing.transport_budget_inr` for the original fleet cap. The operational budget, preparation count, prices and optional `target_meals`, `additional_capacity_cost_per_meal_inr`, `actual_expenditure_inr` and `donations` are siblings of `routing`. Send the selected temperature preset or the custom coefficient, with at most one non-null. Keep `synthetic`, `description`, `model_note` and the preset dictionary out of routing requests.

**Errors.** HTTP 422 returns `detail[].loc`, `msg` and `type`. Drop the initial `body` path element to identify a field such as `routing.vehicles.0.cost_per_km_inr`. An empty path describes the whole form. Display request failures separately from valid HTTP 200 plans with warnings, no deliveries or a budget gap.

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
