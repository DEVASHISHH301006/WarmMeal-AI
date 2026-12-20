export function delayed(p, a, delay) {
  if (!delay) return p;
  const routes = p.routes.map((r) => ({
    ...r,
    stops: r.stops.map((s) => ({
      ...s,
      estimated_arrival_minutes: +s.estimated_arrival_minutes + delay,
      predicted_temp_c:
        +a.ambient_temp_c +
        (s.predicted_temp_c - a.ambient_temp_c) *
          Math.exp(-r.cooling_coefficient_per_minute * delay),
    })),
  }));
  const temps = routes.flatMap((r) => r.stops.map((s) => s.predicted_temp_c));
  return {
    ...p,
    routes,
    minimum_arrival_temp_c: temps.length ? Math.min(...temps) : null,
  };
}
