import axios from "axios";

const http = axios.create({
  baseURL: import.meta.env?.VITE_API_BASE_URL || "http://127.0.0.1:8000",
  timeout: 35000,
});

export async function startDashboard(signal) {
  const [health, demo] = await Promise.all([
    http.get("/health", { signal }),
    http.get("/api/v1/demo", { signal }),
  ]);
  return { health: health.data, demo: demo.data };
}

export async function getWeather({ latitude, longitude }, signal) {
  const params = { latitude, longitude };
  return (await http.get("/api/v1/weather", { params, signal })).data;
}

export const manual = (ambient_temp_c) => ({
  ambient_temp_c,
  weather: { source: "manual" },
});
export const demoFallback = (temperature_c) => ({
  weather: { source: "demo_fallback", temperature_c },
});
export const liveAt = ({ latitude, longitude }, fallback_temp_c) => ({
  weather: { source: "live", latitude, longitude, fallback_temp_c },
});

export const demoCosts = {
  operational_budget_inr: 12500,
  prepared_meals: 365,
  food_cost_per_meal_inr: 25,
  packaging_cost_per_meal_inr: 3,
  fixed_expenses_inr: 500,
  contingency_reserve_inr: 500,
  donations: [],
};

export function buildPlan(form, ambient, costs) {
  const {
    kitchen,
    shelters,
    vehicles,
    transport_budget_inr,
    initial_temp_c,
    target_temp_c,
    speed_kmh = 20,
    road_distance_factor = 1.2,
    solver_time_limit_seconds = 3,
  } = form;
  return {
    ...costs,
    routing: {
      kitchen: {
        id: kitchen.id,
        name: kitchen.name,
        latitude: kitchen.latitude,
        longitude: kitchen.longitude,
      },
      shelters: shelters.map(({ address, city, region, ...s }) => s),
      vehicles: vehicles.map(({ kind, ...v }) => v),
      transport_budget_inr,
      initial_temp_c,
      target_temp_c,
      speed_kmh,
      road_distance_factor,
      solver_time_limit_seconds,
      ...ambient,
    },
  };
}

export async function preview(plan, vehicle, signal) {
  const { initial_temp_c, target_temp_c, ambient_temp_c, weather } =
    plan.routing;
  const input = {
    initial_temp_c,
    target_temp_c,
    ambient_temp_c,
    weather,
    insulation_type: vehicle.insulation_type,
    cooling_coefficient_per_minute: vehicle.cooling_coefficient_per_minute,
  };
  const [prediction, curve] = await Promise.all([
    http.post(
      "/api/v1/thermal/predict",
      { ...input, elapsed_minutes: 30 },
      { signal },
    ),
    http.post(
      "/api/v1/thermal/curve",
      { ...input, duration_minutes: 60, step_minutes: 5 },
      { signal },
    ),
  ]);
  return { prediction: prediction.data, curve: curve.data };
}

export async function routesOnly(plan, signal) {
  return (await http.post("/api/v1/optimize", plan.routing, { signal })).data;
}

export async function analyze(plan, signal) {
  return (await http.post("/api/v1/finance/analyze", plan, { signal })).data;
}

export async function compare(plan, scenario_temperatures_c, signal) {
  const input = { plan, scenario_temperatures_c };
  return (
    await http.post("/api/v1/weather/compare", input, {
      signal,
      timeout: 90000,
    })
  ).data;
}

export function errorMessage(error) {
  if (axios.isCancel(error)) return null;
  const detail = error.response?.data?.detail;
  if (Array.isArray(detail)) {
    return detail
      .map((issue) =>
        [issue.loc.slice(1).join("."), issue.msg].filter(Boolean).join(" — "),
      )
      .join("\n");
  }
  return detail || error.message || "The backend could not be reached.";
}
