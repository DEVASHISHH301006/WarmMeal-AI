# WarmMeal AI backend

**The Last Algorithm** · AWS Winter Hacks 2026  
Deliver warmth. Optimise resources. Maximise impact.

Phase 4 runs locally on Python 3.12. It combines FastAPI, optional Open-Meteo conditions, Newton's law of cooling, Google OR-Tools route optimisation and INR budget analysis.

## Run on Windows

Open PowerShell in the repository root (`WarmMeal-AI`). The existing `backend\venv` contains the dependencies. Calling its Python executable directly avoids a separate activation step.

```powershell
.\backend\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open [the health check](http://127.0.0.1:8000/health) and [interactive API docs](http://127.0.0.1:8000/docs). Press **Ctrl+C** in the server terminal to stop it. To restart automatically when Python files change, append `--reload --reload-dir backend/app` to the command.

On a fresh checkout with a Python 3.12 virtual environment already created at `backend\venv`, install the backend requirements once.

```powershell
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

No AWS credentials are needed. Only live weather requires internet access. By default, the browser can call the API from both local Vite origins on port 5173. To use a different frontend origin, copy `backend\.env.example` to `backend\.env`, change `WARMMEAL_CORS_ORIGINS` and restart the server. Keep `.env` and `venv` out of Git.

## Weather and disruption analysis

Open [current weather for the demo kitchen](http://127.0.0.1:8000/api/v1/weather?latitude=28.6304&longitude=77.2177) or run this separate live smoke test in PowerShell.

```powershell
$weather = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/weather?latitude=28.6304&longitude=77.2177'
$weather | Select-Object source, fetch_status, observed_at, fetched_at, timezone
$weather.current
$weather.hourly.Count
```

Weather data comes from [Open-Meteo](https://open-meteo.com/). The provider's current model time is `observed_at`. The server records `fetched_at` separately. The cache holds up to 128 coordinate pairs per process. Set `WARMMEAL_WEATHER_CACHE_TTL_SECONDS` to change the default 300-second lifetime or to zero to disable it. Restart after changing the setting. Cache hits retain their original timestamps and carry a warning. Expired weather is discarded.

For live calculations replace `ambient_temp_c` with `"weather": {"source":"live","latitude":28.6304,"longitude":77.2177}`. In finance this goes inside `routing`. Inspect `temperature_context` on the response. Leave the original numeric field alone for manual, offline operation. See [source selection and explicit fallback](../docs/API_CONTRACT.md#temperature-selection) and the [React and Axios guide](../docs/FRONTEND_INTEGRATION.md).

In [Swagger UI](http://127.0.0.1:8000/docs), execute **Weather → POST /api/v1/weather/compare**. The example uses financial scenario A and two hypothetical temperature changes. The table records those calculations plus a separate live smoke test for the same fictional operation. All prices, shelters and vehicle assumptions are synthetic. All four runs proved optimality under the model.

| Source | Ambient °C | V02 deadline in minutes | Delivered | Unserved | Coldest arrival °C | Transport ₹ | Planned spend ₹ | ₹ per delivered meal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Synthetic winter reference | 5 | 44.31 | 365 | 0 | 60.91 | 669.21 | 11,389.21 | 31.20 |
| Hypothetical severe cold | −10 | 35.90 | 330 | 35 | 65.36 | 654.43 | 11,374.43 | 34.47 |
| Custom hypothetical | 0 | 41.10 | 365 | 0 | 61.12 | 739.86 | 11,459.86 | 31.40 |
| Open-Meteo sample, 19 Dec 2026 at 17:00 UTC | 13.6 | 51.20 | 365 | 0 | 63.10 | 669.21 | 11,389.21 | 31.20 |

The live lookup returned HTTP 200 and 24 hourly points. The subsequent calculation reused the sample with a `cached` label. The severe-cold plan omitted S06. It cost ₹14.78 less to transport 35 fewer meals, raising the cost per delivered meal by ₹3.27. The higher minimum arrival temperature reflects the changed routes and coverage.

## Try a prediction

1. Open [the demo](http://127.0.0.1:8000/api/v1/demo). The fictional Delhi scenario contains one kitchen, seven shelters requesting 365 meals, three vehicles and an INR 900 transport budget.
2. In [Swagger UI](http://127.0.0.1:8000/docs), expand **POST /api/v1/thermal/predict**, click **Try it out**, paste the example below and click **Execute**.
3. Inspect `predicted_temp_c`, `below_target`, `deadline_status` and `max_delivery_minutes`. Change the elapsed time to 60 minutes to see a warning.

```json
{
  "initial_temp_c": 80,
  "ambient_temp_c": 5,
  "target_temp_c": 60,
  "elapsed_minutes": 30
}
```

With the default illustrative insulated box, the model predicts about 65.79 °C after 30 minutes. It reaches the example 60 °C planning target about 44.31 minutes **from packing**. The [API contract](../docs/API_CONTRACT.md) includes a complete chart example, every response schema and error handling.

## How the model works

```text
T(t) = Ta + (T0 - Ta) * exp(-k * t)
```

`T0` is the initial temperature and `Ta` is the constant ambient temperature, both in °C. `t` is elapsed time in minutes. A larger cooling coefficient `k` means the temperature moves toward ambient faster.

When `T0 >= target > Ta`, the model reaches the target at `ln((T0 - Ta) / (target - Ta)) / k` minutes. A temperature already below the target gives a zero-minute window and a warning. If the initial and ambient temperatures are both at or above the target, the model gives no finite deadline.

**The presets are illustrative assumptions until experimentally calibrated.** Set `insulation_type` to `basic_box`, `insulated_box` or `thermal_carrier`, or supply a custom `cooling_coefficient_per_minute`. The example temperatures are synthetic. Predicted temperatures do not establish food safety.

## Try route optimisation

1. Start Uvicorn with the command above and open [Swagger UI](http://127.0.0.1:8000/docs).
2. Expand **Routing → POST /api/v1/optimize**. Select **Try it out** and choose **A - Normal winter delivery** from the examples.
3. Click **Execute**. Compare `optimized` with `baseline`. Expand `routes` and each vehicle's `stops` to see the order, estimated time from packing, predicted temperature and meals delivered.
4. Try B through E. Check `unserved_shelters`, `remaining_budget_inr` and `comparison`. A plan can be optimal under the assumptions and still leave some demand unserved.

The [routing API contract](../docs/API_CONTRACT.md#post-apiv1optimize) includes the complete request and response, input limits and map/chart fields. The examples reuse the Phase 1 demo and apply the changes in `data/routing_scenarios.json`. All five use an illustrative 20 km/h speed, a 1.2 distance factor and a three-second search limit. Scenario B is a hypothetical −10 °C stress test. Scenario E reduces capacity to 100, 90 and 70 meals.

### How the solver decides

Google OR-Tools CP-SAT selects one closed trip per used vehicle. A trip leaves the kitchen, visits each assigned shelter once and returns. A shelter must fit in one vehicle. The model can leave it unserved with an explicit penalty. The solver uses one worker and shares a time limit across three stages.

1. Minimise `(D + 1) × unserved high-priority meals + all unserved meals`, where `D` is total demand. One extra high-priority meal outweighs any change in the total-meal count. Medium and low demand have equal weight in the second part.
2. Fix the proven minimum penalty and minimise fleet transport expenditure in paise.
3. Fix the proven minimum cost and minimise travel in metres.

The request bounds keep the largest meal penalty below 901 trillion, within signed 64-bit integer range. No distance or cost savings can lower the priority of a meal. Budget, vehicle availability, capacity and deadlines are hard constraints throughout the search.

All vehicles leave at minute zero. Travel estimates use Haversine distance times a factor, rounded up to whole metres, then travel time rounded up to seconds. Earlier service counts toward the next arrival. Vehicle insulation determines the latest permitted arrival, rounded down to whole seconds. A return has no delivery deadline and counts toward both cost and distance. Each leg costs `ceil(metres × rate in paise per km / 1000)` paise. Rates cover transport only.

The deterministic baseline fills vehicles in input order, always choosing the nearest feasible remaining shelter with ties broken by ID. It reserves the return fare at every step. The API also uses this feasible baseline as a solver hint. If search yields no usable solution or a worse one, `solution_source` is `baseline_fallback`. Check `solver_stages` and `optimality_proven` before describing a solution as optimal.

### Recorded synthetic results

Each cell shows **baseline → chosen plan** for the seven fictional shelters requesting 365 meals. All five local runs proved all objective stages. The independent tests replay both plans and enumerate feasible trips for these small cases. Both planners returned zero constraint violations in all five runs.

| Scenario | Delivered | High priority | Unserved | Estimated km | Transport INR | Lowest arrival °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Normal winter | 315 → 365 | 195 → 195 | 50 → 0 | 31.681 → 34.432 | 630.83 → 669.21 | 68.62 → 60.91 |
| B · Cold stress test | 315 → 330 | 195 → 195 | 50 → 35 | 31.681 → 30.902 | 630.83 → 654.43 | 66.34 → 65.36 |
| C · ₹450 budget | 220 → 235 | 140 → 195 | 145 → 130 | 19.496 → 19.236 | 435.86 → 412.83 | 68.80 → 66.79 |
| D · V02 unavailable | 220 → 235 | 140 → 195 | 145 → 130 | 19.496 → 21.057 | 410.18 → 465.44 | 68.80 → 67.35 |
| E · Reduced capacity | 215 → 240 | 140 → 195 | 150 → 125 | 21.803 → 24.428 | 410.80 → 506.36 | 68.32 → 71.25 |

The normal run delivered 50 more meals for ₹38.38 more. The reduced-budget run delivered 15 more meals while spending ₹23.03 less. These are synthetic model outcomes. Real roads, varying traffic and calibrated heat loss could change them.

## Financial demonstration

In [Swagger UI](http://127.0.0.1:8000/docs), open **Finance → POST /api/v1/finance/analyze**. Select **Try it out**, choose A–F, and execute. The [finance contract](../docs/API_CONTRACT.md#post-apiv1financeanalyze) covers formulas, the complete JSON example and validation. The [React guide](../docs/FRONTEND_INTEGRATION.md) maps the fields to dashboard components.

These are **synthetic demonstration assumptions**. The six requests reuse the seven shelters and three vehicles above. [Finance scenarios](data/finance_scenarios.json) start with ₹12,500 total funding, a ₹900 transport cap, 365 prepared meals at ₹25 for food and ₹3 for packaging each, ₹500 fixed costs and a ₹500 reserve. Both planners respect the lower of the fleet cap and the funds left after covering the batch, fixed expenses and reserve. They also share the same prepared meal limit.

The table records local API results. Arrows run from baseline to chosen plan. The last four columns describe the chosen plan. The reserve stays out of spending. All six runs proved all objective stages and produced zero route constraint violations.

| Scenario and change | Effective cap ₹ | Delivered | Transport ₹ | Planned spend ₹ | After reserve ₹ | Gap incl. reserve ₹ | ₹ per delivery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Sufficient funds | 900.00 | 315 → 365 | 630.83 → 669.21 | 11,389.21 | 610.79 | 0.00 | 31.20 |
| B · ₹450 fleet cap | 450.00 | 220 → 235 | 435.86 → 412.83 | 11,132.83 | 867.17 | 0.00 | 47.37 |
| C · Food rises to ₹27.50 | 367.50 | 155 → 195 | 313.94 → 281.95 | 11,914.45 | 85.55 | 0.00 | 61.10 |
| D · ₹9,500 total funds | 0.00 | 0 → 0 | 0.00 → 0.00 | 10,720.00 | −1,720.00 | 1,720.00 | — |
| E · 155 prepared | 900.00 | 155 → 140 | 313.94 → 180.58 | 5,020.58 | 6,979.42 | 0.00 | 35.86 |
| F · 55 °C packing temperature | 900.00 | 0 → 0 | 0.00 → 0.00 | 10,720.00 | 1,280.00 | 0.00 | — |

- In A, spending rises by ₹38.38 for 50 more deliveries. Cost per delivered meal falls from ₹36.03 to ₹31.20.
- In B, the 130 undelivered meals are already prepared. A hypothetical ₹10 per extra delivery costs ₹1,300. After using ₹867.17 of available funds, the **estimated** gap for the 365-meal target is ₹432.83. The transport cap would also need to rise by ₹1,262.83. These figures overlap. The projection does not prove route feasibility.
- In C, food and packaging cost ₹11,132.50. Fixed expenses and the reserve leave ₹367.50 for routing.
- In D, spending exceeds the budget by ₹1,220 before the reserve. In F, thermal limits prevent dispatch despite available funds. Both return null for cost per delivery.
- In E, the optimiser delivers 15 fewer meals overall and 65 more high-priority meals. Transport spending falls ₹133.36 while cost per delivered meal **rises** from ₹33.25 to ₹35.86. The 15 surplus meals account for ₹420 already in the total. Pricing 210 more preparations at ₹5,880 gives only a lower bound on costs for the target because extra transport has no quoted rate.

Every Swagger example includes the same fictional donation ledger. Confirmed funds of ₹3,200.25 comprise ₹2,500.25 unrestricted and ₹700 restricted to transport. ₹1,250 is pending. No ledger amount changes the supplied operational budget. All figures above are plans or estimates. Actual expenditure is unknown unless explicitly supplied. The API persists nothing and processes no payments.

## Run the tests

From the repository root in another PowerShell terminal, run the following command. Tests use the in-memory API and mock outbound weather calls. The separate live smoke test above is optional.

```powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests -q
```

## Where to make changes

| Path under `backend/` | Purpose |
| --- | --- |
| `app/main.py` | FastAPI entry point, local CORS, validation errors and health check |
| `app/config.py` | Local settings and illustrative insulation presets |
| `app/schemas.py` | Pydantic request, response and demo types |
| `app/routing_schemas.py` | Optimisation request, response and comparison types |
| `app/finance_schemas.py` | Finance, funding projection, ledger and chart types |
| `app/weather_schemas.py` | Weather inputs, temperature provenance and scenario deltas |
| `app/routers/` | Demo, thermal, optimisation, financial and weather endpoints |
| `app/services/weather.py` | Provider validation, cache, retry and source selection |
| `app/services/disruption.py` | Repeated financial plans at hypothetical ambient temperatures |
| `app/services/thermal.py` | Temperature, curve, warning and deadline calculations |
| `app/services/routing.py` | Travel matrices, costs and per-vehicle thermal deadlines |
| `app/services/optimizer.py` | CP-SAT model, staged search and plan selection |
| `app/services/planning.py` | Nearest-neighbour baseline, route replay and comparison |
| `app/services/finance.py` | Decimal cost calculations, budget limits, funding projections and ledger totals |
| `data/` | Fictional shelters, kitchen, vehicles, routing and finance scenarios |
| `tests/` | Calculation and API tests |

Each calculation assumes one constant ambient air temperature for the entire operation. Apparent temperature, wind, humidity and hourly data are for display. Distances and timings are geographic estimates with no road network or live traffic. Split deliveries, repeat trips and staggered departures are outside this model. AI assistance, persistence and deployment remain future work.
