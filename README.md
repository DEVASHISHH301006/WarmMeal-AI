# WarmMeal AI | Winter Hacks 2026

[Try the application](https://warmmeal-ai-tla.vercel.app/) · [Watch the demo](https://youtu.be/73TAAYOoW48)

**The Last Algorithm** built this planner for community kitchens. Choose Continue as guest and Plan a delivery. In the Mumbai sample, disable V03 to see 75 unassigned meals. Try with V03 restores capacity for all 365 meals. Cedar checks the current plan in the browser before releasing the dispatch sheet.

The video uses the hosted edition. React source is in webclient. Run npm ci and npm run build there, then copy the contents of dist into hosted/public. The hosted folder contains the prebuilt Vercel app and FastAPI entry point. The planner limits outbound routes to 15 estimated km and checks that destinations and kitchen share a state or UT. Boundary data and temperatures are approximate. Traffic delays are simulated. Browser accounts stay on the device.

## Original local edition

# WarmMeal AI

**Winter Hacks 2026 · The Last Algorithm**

A community kitchen has 365 hot meals ready. A vehicle drops out just before dispatch. Which destinations can the remaining vehicles cover, how much will the trip cost, and which meals could arrive below the kitchen’s temperature target?

WarmMeal helps a coordinator answer these questions before loading the vehicles. It compares routes, estimates how meals cool in transit and flags unserved destinations.

![Mumbai example showing three routes, predicted meal temperatures, vehicle capacity and the Cedar decision](docs/dispatch.png)

## Try the capacity challenge

1. Choose **Continue as guest** and open **Plan a delivery**. Keep the Mumbai sample orders.
2. Disable V03 and continue with the default budget. Select **Find my plan**. The two vehicles can carry 290 meals, leaving 75 unassigned. The dispatch download stays locked.
3. Select **Try with V03**. In the tested scenario, the revised plan assigns 365 of 365 meals. Open **Map & analysis** to inspect the route sequence, cost and temperature estimates.
4. Try a long delay in the planner and check whether the lowest estimated temperature still meets the target.

To use another location, choose **Change city or kitchen**. Search for a landmark and city, select a result and drag the pin. Confirm before clearing the old stops. Add destinations and meal counts. The app includes a local directory covering 36 Indian states and union territories.

## Where AWS fits

The browser runs the AWS open-source [Cedar](https://github.com/cedar-policy/cedar) policy engine through WebAssembly. [Gate.jsx](frontend/Gate.jsx) evaluates [dispatch.cedar](frontend/dispatch.cedar) before enabling the dispatch JSON download. For the prototype dispatcher role, the plan must be current, assign meals, cover all sites, meet the estimated temperature target and fit the transport cap. The UI also checks the reserve balance. Review reports remain available on a hold.

The check demonstrates policy-based decisions in a local application. It runs in the browser with a fixed role. A production service would need authenticated server-side enforcement. The demo requires no AWS cloud account or cloud deployment.

## Run locally on Windows

Use Python 3.12 and two terminals opened at the repository root. The compiled frontend is included.

**Terminal 1** starts the planning API.

~~~powershell
py -3.12 -m venv backend\venv
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\backend\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
~~~

**Terminal 2** starts the website, local accounts and address search.

~~~powershell
.\frontend\Start-WarmMeal.cmd
~~~

Open [WarmMeal](http://127.0.0.1:5173) or the [API reference](http://127.0.0.1:8000/docs). Keep both terminals open. For macOS or Linux, install the same requirements in a Python 3.12 virtual environment, run the same Uvicorn module and run `python frontend/serve.py` in a second terminal.

## How it works

- React and Leaflet collect the kitchen, orders, vehicle capacities, insulation, weather and budget.
- FastAPI and Google OR-Tools compare a baseline with an optimised delivery plan. Newton’s law of cooling estimates arrival temperatures. The finance module accounts for preparation, packaging, fixed costs, reserve and transport.
- Open-Meteo supplies optional weather. When unavailable, check the labelled fallback or choose manual input. Photon handles occasional address searches. Enter coordinates when offline.
- AnnaMitra supports structured input and optional local chat. With Ollama running, use `ollama pull qwen2.5:1.5b`. Planning and Cedar checks work without the model.
- SQLite keeps local accounts and saved plans on the host computer. Guest history is shared within the browser profile. Use sample data. Address searches, map tiles, optional speech recognition and external navigation may send information to third parties.

## Limits

Demand is illustrative. Distances, travel times, delays, vehicle positions and temperatures are estimates. The Mumbai sample uses a street illustration. Other routes connect pins directly. Verify addresses, roads and food temperatures independently. There is no continuous GPS tracking, live traffic feed or automatic dispatch.

## Tests and source

Run the backend tests from the repository root after setup.

~~~powershell
Set-Location backend
.\venv\Scripts\python.exe -m pytest -q
Set-Location ..\frontend
npm ci
node test-anna.mjs
node test-policy.cjs
npm run build
~~~

Node.js is needed for frontend development and rebuilding. See the [API contract](docs/API_CONTRACT.md), [user guide](frontend/START-HERE.txt) and [map and data credits](frontend/README.md). Development included AI-assisted coding, debugging and documentation.
