# WarmMeal AI • dispatch planner
This directory is included in the full project. Follow the root README for setup.
From the repo root in Windows PowerShell run:
    .\backend\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend
In a second terminal:
    cd frontend
    py -3 serve.py
Visit http://127.0.0.1:5173. Use current Node LTS. For source edits run npm ci and npm run build first. Use serve.py for local accounts and search.
Default API http://127.0.0.1:8000. Override VITE_API_BASE_URL in .env.local if needed and configure backend CORS.
Uses the team backend branch Phase 4 docs/FRONTEND_INTEGRATION.md Axios sample in api.js.
See START-HERE.txt for sample data, sharing limits and setup.

Alternatively, stop the previous frontend only and double-click Start-WarmMeal.cmd with Python installed. Open http://127.0.0.1:5173 and keep the server running.

Map data © OpenStreetMap contributors https://www.openstreetmap.org/copyright via OpenFreeMap and OpenMapTiles. Derived data (public/mumbai.svg and paths.json) included under ODbL 1.0 https://opendatacommons.org/licenses/odbl/1-0/. Street lines from zoom 12 tiles are simplified. Paths connect fictional sites using a generalised undirected street graph without turn, bridge or one-way checks. For illustration only. The API uses its own distances and cooling model. Pulses indicate direction, not GPS positions.

## AWS open source integration
Cedar runs locally in the browser via @cedar-policy/cedar-wasm (Apache 2.0, https://github.com/cedar-policy/cedar). Gate.jsx checks dispatch.cedar before offering the selected dispatch sheet. Vite bundles the policy and the WebAssembly engine into dist. No cloud deployment or credentials. To rerun policy tests after npm ci use node test-policy.cjs. Rebuild after editing policies with npm run build.
Demo: compare transport costs, switch to Optimised and download the approved JSON. Disable V03 and recalculate to demonstrate a hold. The full comparison report remains downloadable. A fixed demo role and browser checks demonstrate workflow decisions only. Production would require authenticated server-side enforcement. This policy assumes every site must be served, transport within cap, and all predicted arrivals at or above target. No deliveries are actually sent.

## AnnaMitra
Read ANNAMITRA.txt for chat and optional speech setup. Some advanced text remains English.

Run node test-anna.mjs for offline parser tests and node test-policy.cjs for Cedar tests. Keep the app local. The model is accessed via the loopback address from your browser. Use the local URL in the guide, not a hosted site.

## India location picker
india.json is an India-only subset of country-state-city 3.2.1 (GPL-3.0,
see City-data-LICENSE.txt), derived from the Countries States Cities
Database by dr5hn https://github.com/dr5hn/countries-states-cities-database .
Names and decimal coordinates are approximate. The offline list does not
cover every place. Street tiles © OpenStreetMap contributors
https://www.openstreetmap.org/copyright . Review the tile usage policy
before deployment https://operations.osmfoundation.org/policies/tiles/ .
The Mumbai illustration applies only to original preset points. Other
locations use straight line overlays. Moving pins changes the coordinates
sent to FastAPI. Failed weather requests can fall back to manual input.

Local account and search server: serve.py uses Python standard library and loopback only. Search via Photon (https://photon.komoot.io, OpenStreetMap). For larger deployments run your own search service. See START-HERE.txt for storage and privacy details.
