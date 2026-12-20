import { Welcome, Exit } from "./Account";
import { cityName, regionName, streets, preset } from "./India";
import Simple, { Receiver } from "./Planner";
import Help from "./Help";
import { Fleet, Stops, capacity, langs, tr } from "./Fleet";
import { delayed } from "./Simple";
import { defaults } from "./Locations";
import Gate from "./Gate";
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Soup,
  Sun,
  Moon,
  House,
  SlidersHorizontal,
  Truck,
  ChartSpline,
  Route,
  Wallet,
  Thermometer,
  ArrowRight,
  Download,
} from "lucide-react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./style.css";
import {
  startDashboard,
  manual,
  liveAt,
  demoCosts,
  buildPlan,
  analyze,
  errorMessage,
} from "./api";
const colors = [
  "#ff902d",
  "#f0ca92",
  "#abb5c2",
  "#52cbbf",
  "#ed787f",
  "#98afef",
  "#ed8bd9",
  "#91c47c",
  "#c3a2ff",
  "#eddb69",
];
const money = (x) =>
  x == null
    ? "—"
    : Number(x).toLocaleString("en-IN", { style: "currency", currency: "INR" });
const name = (s) => s.name.replace(/^Demo /, "");
import paths from "./paths.json";
const spectrum = [
  "#9baec5",
  "#d0b594",
  "#e88d52",
  "#ff811f",
  "#ffae33",
  "#ffe499",
];
const van =
  '<svg width="38" height="32" viewBox="0 0 38 32"><ellipse cx="19" cy="23" rx="17" ry="6" fill="#000" opacity=".55"/><path fill="#888" d="M2 10l17 8v10L2 19z"/><path fill="#eee" d="M2 10l12-6 17 8-12 6z"/><path fill="#bbb" d="M19 18l12-6v10l-12 6z"/><path fill="#f78a24" d="M19 18l12-6 6 6v6l-11 6-7-3z"/><path fill="#ffcc83" d="M19 18l12-6 3 2-11 6z"/><path fill="#272729" d="M24 20l10-5 2 4-10 5z"/><path stroke="#fff" stroke-width="2" d="M27 27l2-1m5-3l2-1"/><g fill="#161616" stroke="#777"><circle cx="7" cy="22" r="3"/><circle cx="21" cy="28" r="3"/></g></svg>';
function heat(t, a) {
  const f = Math.max(
    0,
    Math.min(
      5,
      (5 * (t - a.target_temp_c)) /
        Math.max(1, a.initial_temp_c - a.target_temp_c),
    ),
  );
  return spectrum[Math.round(f)];
}
function MapPanel({ plan, kitchen, a, light }) {
  const local = [
    kitchen,
    ...plan.routes.flatMap((r) => r.stops),
    ...plan.unserved_shelters,
  ].every(preset);
  const [tilt, angle] = useState(true);
  const ref = useRef(),
    [focus, set] = useState(""),
    [pause, stop] = useState(
      () => matchMedia("(prefers-reduced-motion: reduce)").matches,
    );
  useEffect(() => {
    set("");
  }, [plan]);
  useEffect(() => {
    const map = L.map(ref.current, {
      zoomSnap: 0.1,
      zoomAnimation: false,
      fadeAnimation: false,
      markerZoomAnimation: false,
      trackResize: false,
      scrollWheelZoom: false,
      maxZoom: local ? 15 : 19,
      minZoom: 3,
    });
    map.attributionControl.setPrefix(false);
    const bounds = L.latLngBounds(
      map.unproject([2875 * 256, 1829 * 256], 12),
      map.unproject([2878 * 256, 1826 * 256], 12),
    );
    if (local) {
      L.imageOverlay("/mumbai.svg", bounds, {
        attribution:
          'OpenFreeMap · OpenMapTiles · © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      }).addTo(map);
      map.setMaxBounds(bounds);
    } else streets(map);
    const xy = (s) => [s.latitude, s.longitude],
      pts = [xy(kitchen)];
    function pin(s, c, n, info) {
      pts.push(xy(s));
      const m = L.marker(xy(s), {
        icon: L.divIcon({
          className: "pin",
          html: '<b style="--c:' + c + '">' + n + "</b>",
          iconSize: [24, 24],
        }),
      }).addTo(map);
      const el = document.createElement("span");
      el.textContent = name(s) + " · " + info;
      m.bindPopup(el);
      if (ref.current.clientWidth > 390)
        m.bindTooltip(
          Object.assign(document.createElement("span"), {
            textContent:
              s.predicted_temp_c == null
                ? name(s)
                : (ref.current.clientWidth > 610 ? name(s) + " · " : "") +
                  s.predicted_temp_c.toFixed(1) +
                  "°C",
          }),
          {
            permanent: true,
            direction: s.longitude < kitchen.longitude ? "left" : "right",
            offset: [s.longitude < kitchen.longitude ? -11 : 11, 0],
          },
        );
    }
    const fleet = [];
    plan.routes.forEach((r, i) => {
      if (focus && focus !== r.vehicle_id) return;
      let prev = kitchen;
      const segments = [];
      for (const s of r.stops) {
        if (prev === s) continue;
        let pts = [
          xy(prev),
          ...((local && paths[prev.name + "-" + s.name]) || []),
          xy(s),
        ];
        const line = (q, color, weight, opacity, className = "") =>
          L.polyline(q, {
            color,
            weight,
            opacity,
            className,
            interactive: false,
            smoothFactor: 0,
          }).addTo(map);
        line(pts, "#281b11", 8, 0.48);
        const cum = [0];
        for (let k = 1; k < pts.length; k++)
          cum.push(cum[k - 1] + map.distance(pts[k - 1], pts[k]));
        const start = prev.predicted_temp_c ?? a.initial_temp_c;
        for (let k = 1; k < pts.length; k++) {
          const t =
            start + ((s.predicted_temp_c - start) * cum[k]) / (cum.at(-1) || 1);
          line(pts.slice(k - 1, k + 1), heat(t, a), 5, 1, "hotline");
        }
        line(pts, "white", 2, 0.9, "pulse");
        segments.push({
          pts,
          cum,
          from: prev === kitchen ? 0 : prev.estimated_arrival_minutes,
          to: s.estimated_arrival_minutes,
        });
        prev = s;
      }
      if (segments.length) {
        const marker = L.marker(xy(kitchen), {
          icon: L.divIcon({
            html: van.replace("#f78a24", colors[i]),
            className: "truck",
            iconSize: [38, 32],
          }),
          interactive: false,
          keyboard: false,
          zIndexOffset: 300,
        }).addTo(map);
        fleet.push({ marker, segments });
      }
      r.stops.forEach((s, j) =>
        pin(
          s,
          heat(s.predicted_temp_c, a),
          j + 1,
          r.vehicle_id +
            " · " +
            s.delivered_meals +
            " meals · " +
            s.estimated_arrival_minutes.toFixed(1) +
            " min · " +
            s.predicted_temp_c.toFixed(1) +
            "°C",
        ),
      );
    });
    if (!focus)
      plan.unserved_shelters.forEach((s) =>
        pin(s, "#aaa", "!", s.demand_meals + " unassigned"),
      );
    pin(kitchen, spectrum[5], "K", "Dispatch");
    const fit = () =>
      map.invalidateSize().fitBounds(pts, {
        padding: [ref.current.clientWidth > 390 ? 105 : 34, 52],
        maxZoom: 14,
        animate: false,
      });
    fit();
    const duration = Math.max(1, ...fleet.map((f) => f.segments.at(-1).to));
    let elapsed = duration * 0.24;
    function move() {
      for (const { segments, marker } of fleet) {
        const seg = segments.find((g) => g.to >= elapsed);
        if (!seg) {
          marker.setOpacity(0);
          continue;
        }
        const { pts, cum, from, to } = seg;
        const t = (elapsed - from) / Math.max(0.001, to - from),
          d = t * cum.at(-1);
        const k = Math.max(
            1,
            cum.findIndex((v) => v >= d),
          ),
          ratio = (d - cum[k - 1]) / Math.max(0.0001, cum[k] - cum[k - 1]);
        marker.setLatLng(pts[k - 1].map((v, n) => v + (pts[k][n] - v) * ratio));
        marker.setOpacity(Math.min(1, t * 9, (1 - t) * 9));
      }
    }
    move();
    const timer = setInterval(() => {
      if (document.hidden || ref.current?.classList.contains("paused")) return;
      elapsed = (elapsed + duration / 750) % duration;
      move();
    }, 50);
    const obs = new ResizeObserver(fit);
    obs.observe(ref.current);
    return () => {
      clearInterval(timer);
      obs.disconnect();
      map.remove();
    };
  }, [plan, kitchen, focus, light, tilt]);
  return (
    <>
      <div className="geo">
        <div className="bar filters">
          <div>
            <button aria-pressed={!focus} onClick={() => set("")}>
              All routes
            </button>
            {plan.routes.map((r, i) => (
              <button
                key={i}
                aria-pressed={focus === r.vehicle_id}
                onClick={() => set(focus === r.vehicle_id ? "" : r.vehicle_id)}
              >
                <i style={{ background: colors[i] }} />
                {r.vehicle_id}
              </button>
            ))}
          </div>
          <div>
            <button aria-pressed={tilt} onClick={() => angle(!tilt)}>
              3D
            </button>
            <button onClick={() => stop(!pause)}>
              {pause ? "Animate" : "Pause"}
            </button>
          </div>
        </div>
        <div className={tilt ? "stage angled" : "stage"}>
          <div className={pause ? "map paused" : "map"} ref={ref} />
        </div>
        <div className="scale">
          {spectrum.map((c, i) => (
            <span key={c} style={{ borderColor: c }}>
              {i === 0 ? "≤ " : ""}
              {
                +(
                  a.target_temp_c +
                  (i * Math.max(1, a.initial_temp_c - a.target_temp_c)) / 5
                ).toFixed(1)
              }
              °
            </span>
          ))}
        </div>
        <p>
          K = kitchen · 15 km per vehicle before return ·{" "}
          {local
            ? "Mumbai street illustration"
            : "Straight connections between pins"}{" "}
          · Estimated meal temperatures. Routes and van positions are simulated.
        </p>
      </div>
      <Graphs plan={plan} a={a} focus={focus} />
    </>
  );
}
function Graphs({ plan, a, focus }) {
  const [hover, H] = useState(null);
  const rs = plan.routes
    .map((r, i) => ({ ...r, c: colors[i] }))
    .filter((r) => r.stops.length && (!focus || r.vehicle_id === focus));
  if (!rs.length) return null;
  const end = (r) => r.stops.at(-1).estimated_arrival_minutes;
  const T = Math.max(10, Math.ceil(Math.max(...rs.map(end)) / 10) * 10);
  const target = a.target_temp_c,
    hi = Math.max(a.initial_temp_c, target) + 2,
    lo =
      Math.min(
        target,
        ...rs.flatMap((r) => r.stops.map((s) => s.predicted_temp_c)),
      ) - 3;
  const x = (t) => 40 + (380 * t) / T,
    y = (v) => 14 + (138 * (hi - v)) / (hi - lo),
    temp = (r, t) =>
      +a.ambient_temp_c +
      (a.initial_temp_c - a.ambient_temp_c) *
        Math.exp(-r.cooling_coefficient_per_minute * t);
  const total = rs.reduce((v, r) => v + r.capacity_meals, 0),
    used = rs.reduce((v, r) => v + r.delivered_meals, 0);
  let offset = 0;
  return (
    <div className="graphs">
      <div>
        <h2>
          Meal temperature <span>°C</span>
        </h2>
        <svg
          preserveAspectRatio="none"
          viewBox="0 0 440 186"
          onPointerLeave={() => H(null)}
          onPointerMove={(e) => {
            let b = e.currentTarget.getBoundingClientRect();
            H(
              Math.max(
                0,
                Math.min(
                  T,
                  Math.round(
                    ((((e.clientX - b.left) * 440) / b.width - 40) * T) / 380,
                  ),
                ),
              ),
            );
          }}
        >
          {[0, 1, 2, 3, 4].map((i) => (
            <g key={i}>
              <path
                stroke="#304059"
                strokeDasharray="3 4"
                d={"M40 " + (14 + i * 34.5) + "h380"}
              />
              <text x="4" y={18 + i * 34.5}>
                {Math.round(hi - ((hi - lo) * i) / 4)}°
              </text>
              <text x={x((i * T) / 4)} y="176" textAnchor="middle">
                {(i * T) / 4}m
              </text>
            </g>
          ))}
          <path
            d={"M40 " + y(target) + "h380"}
            stroke="#ff7796"
            strokeDasharray="6 4"
          />
          <defs>
            <linearGradient
              id="thermal"
              gradientUnits="userSpaceOnUse"
              x1="0"
              x2="0"
              y1={y(target)}
              y2={y(target + Math.max(1, a.initial_temp_c - target))}
            >
              {spectrum.map((c, i) => (
                <stop key={c} offset={i / 5} stopColor={c} />
              ))}
            </linearGradient>
          </defs>
          {rs.map((r) => (
            <g key={r.vehicle_id}>
              <polyline
                fill="none"
                stroke="url(#thermal)"
                strokeWidth="3"
                points={Array.from({ length: 81 }, (_, i) => {
                  const t = (i * end(r)) / 80;
                  return x(t) + "," + y(temp(r, t));
                }).join(" ")}
              />
              {r.stops.map((s) => (
                <circle
                  key={s.id}
                  cx={x(s.estimated_arrival_minutes)}
                  cy={y(s.predicted_temp_c)}
                  r="4.5"
                  fill={heat(s.predicted_temp_c, a)}
                  stroke="#07121e"
                >
                  <title>
                    {name(s)} · {s.predicted_temp_c}°C
                  </title>
                </circle>
              ))}
            </g>
          ))}
          {hover != null && (
            <g>
              <path
                d={"M" + x(hover) + " 12v140"}
                stroke="currentColor"
                strokeDasharray="3 3"
              />
              {rs
                .filter((r) => hover <= end(r))
                .map((r) => (
                  <circle
                    key={r.vehicle_id}
                    cx={x(hover)}
                    cy={y(temp(r, hover))}
                    r="5"
                    fill={r.c}
                    stroke="#222"
                  />
                ))}
            </g>
          )}
        </svg>
        <div className="tooltipInfo">
          {hover == null ? (
            <p>Hover for estimates · Target {target}°C</p>
          ) : (
            <div role="tooltip">
              <b>{hover} min</b>
              {rs.map((r) => (
                <span key={r.vehicle_id}>
                  {r.vehicle_id}{" "}
                  {hover > end(r) ? "–" : temp(r, hover).toFixed(1) + "°"}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
      <div>
        <h2>Vehicle capacity</h2>
        <div className="fleet">
          <div
            className="ring"
            style={{
              background:
                "conic-gradient(" +
                rs
                  .map((r) => {
                    let start = offset;
                    offset += (360 * r.delivered_meals) / total;
                    return r.c + " " + start + "deg " + offset + "deg";
                  })
                  .join(",") +
                ",#27394e 0)",
            }}
          >
            <strong>{Math.round((100 * used) / total)}%</strong>
          </div>
          <div>
            {rs.map((r) => (
              <p key={r.vehicle_id}>
                <b style={{ color: r.c }}>{r.vehicle_id}</b>　
                {r.delivered_meals} / {r.capacity_meals}
              </p>
            ))}
          </div>
        </div>
        <p>{total - used} spare meal slots on active routes</p>
      </div>
    </div>
  );
}
function App() {
  const [l, setL] = useState(
      () => Number(localStorage.getItem("wm-lang")) || 0,
    ),
    t = tr(l);
  const [simple, mode] = useState(true),
    [delay, change] = useState(0);
  function switchMode(v) {
    mode(v);
    window.scrollTo(0, 0);
  }
  const [light, setLight] = useState(
    () => localStorage.getItem("warm-theme") === "day",
  );
  useEffect(() => {
    document.body.classList.toggle("day", light);
    localStorage.setItem("warm-theme", light ? "day" : "night");
  }, [light]);
  const [draft, set] = useState(null),
    [report, show] = useState(null),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [base, toggle] = useState(false),
    [dirty, mark] = useState(false);
  async function run(d) {
    wait(true);
    fail("");
    try {
      if (!d) {
        const { demo } = await startDashboard();
        d = {
          ...demo,
          ...demoCosts,
          ...defaults(demo),
          ambient_temp_c: 18,
          live: false,
        };
        set(d);
      }
      if (!d.shelters.length) {
        fail("Add a delivery stop in Destinations.");
        return false;
      }
      const input = buildPlan(
        d,
        d.live
          ? liveAt(d.kitchen, d.ambient_temp_c === "" ? 18 : d.ambient_temp_c)
          : manual(d.ambient_temp_c),
        Object.fromEntries(Object.keys(demoCosts).map((k) => [k, d[k]])),
      );
      let result;
      try {
        result = await analyze(input);
      } catch (err) {
        if (!d.live || (err.response && err.response.status < 500)) throw err;
        result = await analyze({
          ...input,
          routing: {
            ...input.routing,
            ...manual(d.ambient_temp_c === "" ? 18 : d.ambient_temp_c),
          },
        });
        result.temperature_context = {
          ...result.temperature_context,
          source: "manual fallback",
        };
      }
      show(result);
      mark(false);
      toggle(false);
      return true;
    } catch (e) {
      fail(
        String(errorMessage(e)) +
          (e.response?.status === 422
            ? ""
            : " • Please retry or use manual temperature."),
      );
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    run(null);
  }, []);
  function edit(o) {
    fail("");
    set({ ...draft, ...o });
    mark(true);
  }
  const routing = report?.routing,
    p = base ? routing?.baseline : routing?.optimized,
    b = report?.budget_summary,
    c = report?.baseline_comparison;
  return (
    <>
      {!simple && (
        <nav>
          {[
            [House, "Overview", "top"],
            [SlidersHorizontal, "Settings", "settings"],
            [Truck, "Delivery stops", "stops"],
            [ChartSpline, "Comparison", "comparison"],
          ].map(([Icon, title, id]) => (
            <a key={id} href={"#" + id} title={title} aria-label={title}>
              <Icon size={20} />
            </a>
          ))}
        </nav>
      )}
      <header id="top">
        <Soup color="#ff8747" size={31} />
        <strong>
          WarmMeal <em>AI</em>
        </strong>
        <span>
          {cityName(draft)} · {regionName(draft)}, India
        </span>
        <select
          aria-label="Language"
          value={l}
          onChange={(e) => {
            setL(+e.target.value);
            localStorage.setItem("wm-lang", e.target.value);
          }}
        >
          {langs.map((s, i) => (
            <option value={i} key={i}>
              {s}
            </option>
          ))}
        </select>
        <button
          className="theme"
          aria-label="Switch theme"
          onClick={() => setLight(!light)}
        >
          {light ? <Moon size={17} /> : <Sun size={17} />}
          {light ? "Dark" : "Light"}
        </button>
        <Exit />
      </header>
      <main>
        <div className="modes">
          <button aria-pressed={simple} onClick={() => switchMode(true)}>
            {t("Kitchen planner", "रसोई योजना", "स्वयंपाकघर नियोजन")}
          </button>
          <button aria-pressed={!simple} onClick={() => switchMode(false)}>
            {t("Advanced", "विस्तृत", "तपशील")}
          </button>
        </div>
        {simple ? (
          <>
            {error && (
              <aside role="alert">
                {error}
                {!draft && <button onClick={() => run(null)}>Retry</button>}
              </aside>
            )}
            {draft ? (
              <Simple
                l={l}
                d={draft}
                edit={edit}
                run={run}
                busy={busy}
                report={report}
                dirty={dirty}
                error={error}
                delay={delay}
                change={change}
                advanced={() => switchMode(false)}
              />
            ) : (
              busy && <p>Connecting to kitchen…</p>
            )}
          </>
        ) : (
          <>
            <div className="bar">
              <div>
                <h1>Delivery dashboard</h1>
              </div>
              {report && !dirty && !busy && !error && (
                <a
                  download="warmmeal-comparison.json"
                  href={
                    "data:application/json;charset=utf-8," +
                    encodeURIComponent(JSON.stringify(report, null, 2))
                  }
                >
                  <Download size={16} /> Export both plans
                </a>
              )}
            </div>
            {error && (
              <aside role="alert">
                {error} <button onClick={() => run(draft)}>Retry</button>
              </aside>
            )}
            {!draft ? (
              <p>{busy ? "Connecting to FastAPI…" : "Waiting for backend"}</p>
            ) : (
              <div className="layout">
                <form
                  id="settings"
                  onSubmit={(e) => {
                    e.preventDefault();
                    run(draft);
                  }}
                >
                  <fieldset disabled={busy}>
                    <h2>Dispatch settings</h2>
                    <p>
                      Kitchen · {draft.kitchen.name} · {draft.prepared_meals}{" "}
                      meals
                    </p>
                    <details>
                      <summary>Change locations</summary>
                      <Stops d={draft} edit={edit} l={l} />
                    </details>
                    <label>
                      <input
                        type="checkbox"
                        checked={draft.live}
                        onChange={(e) => edit({ live: e.target.checked })}
                      />{" "}
                      Use Open-Meteo weather
                    </label>
                    {[
                      ["ambient_temp_c", "Ambient °C"],
                      ["initial_temp_c", "Dispatch °C"],
                      ["target_temp_c", "Arrival target °C"],
                      ["operational_budget_inr", "Total budget ₹"],
                      ["transport_budget_inr", "Transport cap ₹"],
                      ["food_cost_per_meal_inr", "Food per meal ₹"],
                    ].map(([key, title]) =>
                      draft.live && key === "ambient_temp_c" ? null : (
                        <label key={key}>
                          {title}
                          <input
                            required
                            type="number"
                            step="0.01"
                            min={key.includes("inr") ? 0 : undefined}
                            value={draft[key]}
                            onChange={(e) =>
                              edit({
                                [key]:
                                  e.target.value === ""
                                    ? ""
                                    : Number(e.target.value),
                              })
                            }
                          />
                        </label>
                      ),
                    )}
                    <h2>Available vehicles</h2>
                    <Fleet d={draft} edit={edit} l={l} />
                    <button
                      disabled={
                        !draft.shelters.length || !capacity(draft) || busy
                      }
                      className="primary"
                    >
                      {busy ? "Calculating…" : "Optimise routes"}{" "}
                      <ArrowRight size={17} />
                    </button>
                  </fieldset>
                </form>
                <div>
                  {dirty && (
                    <aside>
                      Settings changed. Optimise again to see updated routes.
                    </aside>
                  )}
                  {report && !dirty && (
                    <>
                      <div className="bar">
                        <div>
                          {["Optimised", "Baseline"].map((s, i) => (
                            <button
                              key={s}
                              aria-pressed={i === Number(base)}
                              onClick={() => toggle(!!i)}
                            >
                              {s}
                            </button>
                          ))}
                        </div>
                        <p>
                          {routing.assumptions.ambient_temp_c}°C ·{" "}
                          {report.temperature_context?.source}{" "}
                          {report.temperature_context?.weather?.fetch_status}
                        </p>
                      </div>
                      {delay > 0 && (
                        <aside>
                          Charts and comparison show original routes. Cedar and
                          the dispatch sheet include the {delay} min delay.{" "}
                          <button onClick={() => change(0)}>Reset delay</button>
                        </aside>
                      )}
                      <Gate
                        delay={delay}
                        plan={delayed(p, routing.assumptions, delay)}
                        a={routing.assumptions}
                        cap={b.effective_transport_budget_inr}
                        current={
                          !dirty &&
                          !busy &&
                          !error &&
                          Number(b.balance_after_reserve_inr) >= 0
                        }
                        base={base}
                      />
                      <div className="cards">
                        {[
                          [
                            Route,
                            "Meals assigned",
                            p.delivered_meals +
                              " / " +
                              report.cost_metrics.prepared_meals,
                          ],
                          [
                            Thermometer,
                            "Lowest arrival",
                            p.minimum_arrival_temp_c == null
                              ? "—"
                              : p.minimum_arrival_temp_c.toFixed(1) + "°C",
                          ],
                          [Wallet, "Transport", money(p.transport_cost_inr)],
                        ].map(([Icon, k, v]) => (
                          <article key={k}>
                            <Icon color="#ff8747" size={18} />
                            {k}
                            <strong>{v}</strong>
                          </article>
                        ))}
                      </div>
                      <section className="network">
                        <div className="bar">
                          <h2>Delivery map</h2>
                          <p>
                            {p.estimated_distance_km} km across vehicles
                            including returns
                          </p>
                        </div>
                        <MapPanel
                          light={light}
                          plan={p}
                          kitchen={routing.kitchen}
                          a={routing.assumptions}
                        />
                      </section>
                      <section id="stops">
                        <h2>Delivery stops</h2>
                        {p.unserved_shelters.map((s) => (
                          <aside key={s.id}>
                            {name(s)} · {s.demand_meals} unassigned ·{" "}
                            {s.reasons.join(", ").replaceAll("_", " ")}
                          </aside>
                        ))}
                        {p.routes.map((r, i) => (
                          <details open key={r.vehicle_id}>
                            <summary style={{ color: colors[i] }}>
                              {r.vehicle_id} · {r.delivered_meals}/
                              {r.capacity_meals} meals ·{" "}
                              {money(r.transport_cost_inr)}
                            </summary>
                            {r.stops.map((s, j) => (
                              <div className="stop" key={s.id}>
                                <span>
                                  {j + 1}. {name(s)}
                                </span>
                                <span>{s.delivered_meals} meals</span>
                                <span>
                                  {s.estimated_arrival_minutes.toFixed(1)} min
                                </span>
                                <b>{s.predicted_temp_c.toFixed(2)}°C</b>
                              </div>
                            ))}
                          </details>
                        ))}
                        <p>
                          Arrival target {routing.assumptions.target_temp_c}°C.
                          Temperatures are estimates using illustrative
                          insulation values. They cannot establish food safety.
                        </p>
                      </section>
                      <section id="comparison">
                        <h2>Cost & coverage</h2>
                        <p>
                          Both plans use the same prepared stock. All amounts
                          are planned.
                        </p>
                        {report.chart_data.plans.map((q) => (
                          <div key={q.plan}>
                            <div className="bar">
                              <b>{q.plan}</b>
                              {q.delivered_meals} meals ·{" "}
                              {money(q.expenditure_paise / 100)}
                            </div>
                            <progress
                              value={q.delivered_meals}
                              max={report.cost_metrics.prepared_meals || 1}
                            />
                          </div>
                        ))}
                        <aside>
                          Optimised vs baseline · Meal change{" "}
                          {c.delivered_meals_delta} · Spending change{" "}
                          {money(c.expenditure_delta_inr)}
                        </aside>
                        <h2>Optimised budget</h2>
                        {Object.entries(report.planned_expenses).map(
                          ([k, v]) => (
                            <div className="bar" key={k}>
                              {k.replace("_inr", "").replaceAll("_", " ")}
                              <b>{money(v)}</b>
                            </div>
                          ),
                        )}
                        <div className="bar">
                          Balance after reserve{" "}
                          <b>{money(b.balance_after_reserve_inr)}</b>
                        </div>
                        <div className="bar">
                          Cost per delivered meal{" "}
                          <b>
                            {money(
                              report.cost_metrics.cost_per_delivered_meal_inr,
                            )}
                          </b>
                        </div>
                        {report.warnings.map((w) => (
                          <p key={w}>{w}</p>
                        ))}
                      </section>
                    </>
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </main>
      {
        <Help
          l={l}
          d={draft}
          p={
            p && !dirty && !error
              ? delayed(p, routing.assumptions, delay)
              : null
          }
          delay={delay}
        />
      }
    </>
  );
}
createRoot(document.getElementById("root")).render(
  new URLSearchParams(location.search).has("stop") ? (
    <Receiver />
  ) : (
    <Welcome>
      <App />
    </Welcome>
  ),
);
