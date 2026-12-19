# WarmMeal AI backend

**The Last Algorithm** · AWS Winter Hacks 2026  
Deliver warmth. Optimise resources. Maximise impact.

Phase 1 runs locally on Python 3.12. It provides a FastAPI server, a fictional winter distribution scenario and temperature estimates based on Newton's law of cooling.

## Run on Windows

Open PowerShell in the repository root (`WarmMeal-AI`). The existing `backend\venv` contains the dependencies. Calling its Python executable directly avoids a separate activation step.

```powershell
.\backend\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open [the health check](http://127.0.0.1:8000/health) and [interactive API docs](http://127.0.0.1:8000/docs). Press **Ctrl+C** in the server terminal to stop it. To restart automatically when Python files change, append `--reload --reload-dir backend/app` to the command.

On a fresh checkout with a Python 3.12 virtual environment already created at `backend\venv`, install the Phase 1 requirements once.

```powershell
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

No AWS credentials or network services are needed. By default, the browser can call the API from both local Vite origins on port 5173. To use a different frontend origin, copy `backend\.env.example` to `backend\.env`, change `WARMMEAL_CORS_ORIGINS` and restart the server. Keep `.env` and `venv` out of Git.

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

## Run the tests

From the repository root in another PowerShell terminal, run the following command. The tests run in memory without a separate server.

```powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests -q
```

## Where to make changes

| Path under `backend/` | Purpose |
| --- | --- |
| `app/main.py` | FastAPI entry point, local CORS, validation errors and health check |
| `app/config.py` | Local settings and illustrative insulation presets |
| `app/schemas.py` | Pydantic request, response and demo types |
| `app/routers/` | Demo and thermal HTTP endpoints |
| `app/services/thermal.py` | Temperature, curve, warning and deadline calculations |
| `data/` | Fictional shelters, kitchen and vehicles |
| `tests/` | Calculation and API tests |

Phase 1 accepts elapsed time and ambient temperature from the caller. Routing, financial analysis, live weather, AI assistance, persistence and deployment remain future work.
