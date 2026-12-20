import { signed, persist, historyRows } from "./Account";
import { cityName, regionName } from "./India";
import React, { useState, useEffect } from "react";
import {
  MapPin,
  Truck,
  History,
  ArrowRight,
  Soup,
  Printer,
  MessageCircle,
  Navigation,
} from "lucide-react";
import { Fleet, Stops, demand, capacity, tr, number } from "./Fleet";
import { Anna, Explain } from "./Anna";
import Gate from "./Gate";
import { delayed } from "./Simple";
export function saved(key, def) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? def;
  } catch {
    return def;
  }
}
function store(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}
const wa = (text) => "https://wa.me/?text=" + encodeURIComponent(text);
const key = "warm-history-v2";
function loadHistory() {
  const rows = signed() ? historyRows() : saved(key, []);
  return Array.isArray(rows)
    ? rows
        .filter(
          (x) =>
            Number.isFinite(x?.time) &&
            typeof x.d?.kitchen?.name === "string" &&
            [x.d.shelters, x.d.vehicles].every(
              (a) =>
                Array.isArray(a) &&
                a.length &&
                a.every((i) => typeof i?.id === "string"),
            ) &&
            x.d.shelters.every((i) => Number.isFinite(i.demand_meals)) &&
            x.d.vehicles.every((i) => Number.isFinite(i.capacity_meals)),
        )
        .slice(0, 12)
    : [];
}
export function Receiver() {
  const id = new URLSearchParams(location.search).get("stop");
  const [data, D] = useState(() => saved("warm-stop-" + id, null));
  useEffect(() => {
    const refresh = () => D(saved("warm-stop-" + id, null));
    window.addEventListener("storage", refresh);
    return () => window.removeEventListener("storage", refresh);
  }, [id]);
  return (
    <main className="easy">
      <section>
        <small>WARMMEAL · INDIA</small>
        <h1>{data?.name || "Status unavailable"}</h1>
        <h2>{data?.state}</h2>
        <p>{data?.note}</p>
        <p>
          Local preview · Updated manually on this browser. No GPS tracking.
        </p>
      </section>
    </main>
  );
}
export default function Planner({
  d,
  edit,
  run,
  busy,
  report,
  dirty,
  error,
  delay,
  change,
  advanced,
  l,
}) {
  const [page, set] = useState("home"),
    [history, H] = useState(loadHistory),
    [msg, M] = useState(""),
    [lang, L] = useState([0, 2, 3][l]),
    [checks, C] = useState({}),
    [stamp, S] = useState(Date.now),
    [vehicle, V] = useState(""),
    [intro, I] = useState(() => !saved("warm-guide", false));
  const t = tr(l),
    need = demand(d),
    slots = capacity(d);
  const minimum =
    Number(d.prepared_meals) *
      (Number(d.food_cost_per_meal_inr) +
        Number(d.packaging_cost_per_meal_inr)) +
    Number(d.fixed_expenses_inr) +
    Number(d.contingency_reserve_inr);
  const budgetNote = (
    <p>
      {t(
        "Food, packaging, fixed costs and reserve",
        "खाना, पैकिंग, तय खर्च और बचत",
        "जेवण, पॅकिंग, निश्चित खर्च आणि राखीव रक्कम",
      )}{" "}
      · ₹{minimum.toFixed(2)}
    </p>
  );
  const shortfall = minimum - Number(d.operational_budget_inr);
  const warning =
    shortfall > 0.004 ? (
      <aside role="alert">
        {t(
          "Budget short before delivery",
          "डिलीवरी से पहले बजट की कमी",
          "वितरणापूर्वी बजेट कमी",
        )}{" "}
        · ₹{shortfall.toFixed(2)}.{" "}
        {t(
          "Increase total budget or prepare fewer meals.",
          "कुल बजट बढ़ाएँ या कम भोजन बनाएँ।",
          "बजेट वाढवा किंवा कमी डबे बनवा.",
        )}
      </aside>
    ) : null;
  useEffect(() => {
    L([0, 2, 3][l]);
  }, [l]);
  function nav(x) {
    M("");
    set(x);
    window.scrollTo(0, 0);
  }
  const vehicles = t("Manage vehicles", "वाहन प्रबंधन", "वाहने व्यवस्थापन"),
    stops = t("Destinations", "मंज़िलें", "ठिकाणे"),
    plan = t("Plan a delivery", "डिलीवरी की योजना", "वितरणाचे नियोजन"),
    past = t("Previous plans", "पिछली योजनाएँ", "मागील योजना");
  const home = (
    <button disabled={busy} onClick={() => nav("home")}>
      ← {t("Home", "होम", "मुख्यपृष्ठ")}
    </button>
  );
  function restore(x) {
    edit({ city: "Mumbai", region: "MH", ...x.d });
    change(0);
    nav("orders");
  }
  async function save() {
    const v = [
      { d, time: Date.now(), assigned: p.delivered_meals, delay },
      ...history,
    ].slice(0, 12);
    if (signed()) {
      try {
        await persist("plans", v);
        H(v);
        M("Saved to your account");
      } catch (e) {
        M(e.message);
      }
      return;
    }
    if (store(key, v)) {
      H(v);
      M(t("Saved on this browser", "इस ब्राउज़र में सहेजा", "या ब्राउझरमध्ये जतन केले"));
    } else M("Storage unavailable");
  }
  async function calculate(x) {
    if (await run(x)) {
      C({});
      S(Date.now());
      nav("result");
    } else window.scrollTo(0, 0);
  }
  const button = (text, fn) => (
    <button type="button" className="primary" disabled={busy} onClick={fn}>
      {text}
      <ArrowRight size={16} />
    </button>
  );
  if (page === "home")
    return (
      <div className="easy welcome">
        <p>
          Public demo · Use sample locations. Saved plans stay in this browser.
        </p>
        <small>
          {cityName(d)} · {regionName(d)}　 /　 INDIA
        </small>
        <h1>
          {t(
            "What are you planning today?",
            "आज क्या करना है?",
            "आज काय करायचे आहे?",
          )}
        </h1>
        <p>
          {d.kitchen.name} · {need}{" "}
          {t("meals requested", "भोजन की माँग", "डब्यांची मागणी")} · {slots}{" "}
          {t("available slots", "उपलब्ध जगह", "उपलब्ध जागा")}
        </p>
        <div className="actions">
          {[
            [Soup, plan, "orders"],
            [Truck, vehicles, "vehicles"],
            [MapPin, stops, "dest"],
            [History, past, "history"],
          ].map(([Icon, title, id]) => (
            <button key={id} disabled={busy} onClick={() => nav(id)}>
              <Icon size={26} />
              {title}
              <ArrowRight size={17} />
            </button>
          ))}
        </div>
        {history.length > 0 &&
          button(
            t(
              "Repeat last plan",
              "पिछली योजना दोहराएँ",
              "मागील योजना पुन्हा वापरा",
            ),
            () => restore(history[0]),
          )}
        <details
          open={intro}
          onToggle={(e) => {
            I(e.currentTarget.open);
            store("warm-guide", !e.currentTarget.open);
          }}
        >
          <summary>{t("How it works", "कैसे काम करता है", "कसे वापरावे")}</summary>
          <p>
            {t(
              "Start with sample orders. Check the stops, select vehicles and enter your budget. Review the result before sharing.",
              "पहले ऑर्डर जाँचें, फिर वाहन चुनें और बजट डालें। साझा करने से पहले परिणाम जाँचें।",
              "ऑर्डर तपासा, वाहने निवडा आणि बजेट भरा. शेअर करण्यापूर्वी निकाल तपासा.",
            )}
          </p>
        </details>
        <details>
          <summary>
            {t(
              "Fill by voice or text with AnnaMitra",
              "बोलकर या लिखकर भरें",
              "बोलून किंवा लिहून भरा",
            )}
          </summary>
          <Anna d={d} edit={edit} busy={busy} lang={lang} setLang={L} />
        </details>
      </div>
    );
  if (page === "history")
    return (
      <div className="easy">
        {home}
        <h1>{past}</h1>
        <p>
          {signed()
            ? "Saved to your local account. Reuse a plan to restore its kitchen, fleet and stops."
            : t(
                "Saved on this browser only. Reuse inputs and recalculate for today.",
                "सिर्फ इस ब्राउज़र में। आज के लिए फिर गणना करें।",
                "फक्त या ब्राउझरमध्ये. आजसाठी पुन्हा गणना करा.",
              )}
        </p>
        {msg && <p>{msg}</p>}
        {!history.length && (
          <p>
            {t("No saved plans yet", "अभी कोई योजना नहीं", "अजून योजना नाहीत")}
          </p>
        )}
        {history.map((x, i) => (
          <section key={x.time}>
            <b>
              {new Date(x.time).toLocaleString("en-IN")} · {x.d.kitchen.name}
            </b>
            <p>
              {x.assigned} / {demand(x.d)} · {capacity(x.d)} slots · +{x.delay}{" "}
              min
            </p>
            <div className="line">
              <button onClick={() => restore(x)}>
                {t("Use again", "फिर उपयोग करें", "पुन्हा वापरा")}
              </button>
              <button
                onClick={async () => {
                  const v = history.filter((y) => x !== y);
                  if (signed()) {
                    try {
                      await persist("plans", v);
                      H(v);
                    } catch (e) {
                      M(e.message);
                    }
                  } else if (store(key, v)) H(v);
                }}
              >
                {t("Delete", "हटाएँ", "हटवा")}
              </button>
            </div>
          </section>
        ))}
      </div>
    );
  if (!["result", "driver"].includes(page)) {
    const orders = page === "orders" || page === "dest",
      fleet = page === "vehicles" || page === "fleet",
      step = orders ? 1 : fleet ? 2 : 3;
    function field(k, title, min = 0) {
      return (
        <label>
          {title}
          <input
            type="number"
            min={min}
            max={
              k === "prepared_meals"
                ? 30000000
                : k === "ambient_temp_c"
                  ? 100
                  : 1000000000
            }
            required
            step={k === "prepared_meals" ? 1 : 0.01}
            value={d[k]}
            onChange={(e) => edit({ [k]: number(e) })}
          />
        </label>
      );
    }
    return (
      <div className="easy">
        {home}
        <p>{step} / 3</p>
        <progress value={step} max={3} />
        <h1>
          {orders
            ? stops
            : fleet
              ? vehicles
              : t("Budget & weather", "बजट और मौसम", "बजेट आणि हवामान")}
        </h1>
        <form
          key={page}
          onSubmit={(e) => {
            e.preventDefault();
            if (!need) nav("orders");
            else if (orders) nav("fleet");
            else if (fleet) nav("budget");
            else calculate(d);
          }}
        >
          <fieldset disabled={busy}>
            {orders ? (
              <>
                {field(
                  "prepared_meals",
                  t("Meals prepared", "तैयार भोजन", "तयार डबे"),
                  1,
                )}
                <Stops d={d} edit={edit} l={l} />
              </>
            ) : fleet ? (
              <Fleet d={d} edit={edit} l={l} />
            ) : (
              <>
                <p>
                  {d.kitchen.name} · {d.prepared_meals} / {need}{" "}
                  {t("prepared / requested", "तैयार / माँग", "तयार / मागणी")} ·{" "}
                  {slots} {t("slots", "जगह", "जागा")}
                </p>
                {field(
                  "transport_budget_inr",
                  t("Delivery budget ₹", "डिलीवरी बजट ₹", "वितरण बजेट ₹"),
                )}
                {field(
                  "operational_budget_inr",
                  t("Total budget ₹", "कुल बजट ₹", "एकूण बजेट ₹"),
                )}
                {budgetNote}
                {warning}
                <label>
                  <input
                    type="checkbox"
                    checked={d.live}
                    onChange={(e) => edit({ live: e.target.checked })}
                  />
                  {t(
                    "Get kitchen weather automatically",
                    "रसोई का मौसम अपने आप लें",
                    "स्वयंपाकघराचे हवामान आपोआप मिळवा",
                  )}
                </label>
                {field(
                  "ambient_temp_c",
                  t(
                    d.live
                      ? "Fallback temperature °C"
                      : "Outside temperature °C",
                    d.live ? "वैकल्पिक तापमान °C" : "बाहर का तापमान °C",
                    d.live ? "पर्यायी तापमान °C" : "बाहेरचे तापमान °C",
                  ),
                  -100,
                )}
                <p>
                  {t(
                    "Starting food temperature",
                    "शुरुआती तापमान",
                    "सुरुवातीचे तापमान",
                  )}{" "}
                  {d.initial_temp_c}°C · {t("Target", "लक्ष्य", "लक्ष्य")}{" "}
                  {d.target_temp_c}°C
                </p>
              </>
            )}
            {Math.min(slots, d.prepared_meals) < need && (
              <aside>
                {t("Minimum shortfall", "कम से कम कमी", "किमान तूट")} ·{" "}
                {need - Math.min(slots, d.prepared_meals)}
              </aside>
            )}
            <button
              className="primary"
              disabled={
                (orders && !need) ||
                (fleet && !slots) ||
                (step === 3 && !!warning)
              }
            >
              {busy
                ? "…"
                : step === 3
                  ? t("Find my plan", "योजना बनाएँ", "योजना तयार करा")
                  : t("Continue", "आगे बढ़ें", "पुढे जा")}
              <ArrowRight size={16} />
            </button>
            {step > 1 && (
              <button
                type="button"
                className="minor"
                onClick={() => nav(step === 3 ? "fleet" : "orders")}
              >
                ← {t("Back", "पीछे", "मागे")}
              </button>
            )}
          </fieldset>
        </form>
      </div>
    );
  }
  if (!report || dirty || error)
    return (
      <div className="easy">
        {home}
        {button(plan, () => nav("orders"))}
      </div>
    );
  const a = report.routing.assumptions,
    p = delayed(report.routing.optimized, a, delay),
    risk = p.routes
      .flatMap((r) => r.stops)
      .filter((s) => s.predicted_temp_c < a.target_temp_c),
    gap = need - p.delivered_meals;
  const address = (s) => d.shelters.find((x) => x.id === s.id)?.address || "";
  const rid = (s) => stamp + "-" + s.id;
  function status(s, done) {
    return {
      name: s.name,
      state: done ? "Marked delivered" : "Planned",
      note:
        s.delivered_meals +
        " meals · Estimated " +
        Math.ceil(s.estimated_arrival_minutes) +
        " min from departure · " +
        new Date().toLocaleTimeString("en-IN"),
    };
  }
  const trip = (r) =>
    [
      r.vehicle_id + " · " + d.kitchen.name,
      ...r.stops.map(
        (s, i) =>
          i +
          1 +
          ". " +
          s.name +
          " " +
          address(s) +
          " · " +
          s.delivered_meals +
          " meals · " +
          Math.ceil(s.estimated_arrival_minutes) +
          " min",
      ),
    ].join("\n");
  if (page === "driver") {
    const r = p.routes.find((r) => r.vehicle_id === vehicle);
    return (
      <div className="easy">
        <button onClick={() => nav("result")}>
          ← {t("Plan", "योजना", "योजना")}
        </button>
        <h1>
          {vehicle} · {d.vehicles.find((v) => v.id === vehicle)?.kind || "Van"}
        </h1>
        <p>
          {t(
            "Preview only. Confirm addresses and plan approval first. Status links work only in this browser.",
            "पहले पता और मंज़ूरी जाँचें। लिंक इसी ब्राउज़र में चलता है।",
            "पत्ता व मंजुरी तपासा. लिंक फक्त या ब्राउझरमध्ये चालते.",
          )}
        </p>
        <a
          href={wa("Plan preview · " + trip(r))}
          target="_blank"
          rel="noreferrer"
        >
          WhatsApp · {t("Route draft", "मार्ग मसौदा", "मार्ग मसुदा")}
        </a>
        {r.stops.map((s, i) => (
          <section key={s.id}>
            <h2>
              {i + 1}. {s.name}
            </h2>
            <p>{address(s)}</p>
            <b>
              {s.delivered_meals} {t("meals", "भोजन", "डबे")} ·{" "}
              {Math.ceil(s.estimated_arrival_minutes)} min ·{" "}
              {s.predicted_temp_c.toFixed(1)}°C
            </b>
            <div className="links">
              <a
                target="_blank"
                rel="noreferrer"
                href={
                  "https://www.google.com/maps/dir/?api=1&destination=" +
                  encodeURIComponent(s.latitude + "," + s.longitude)
                }
              >
                <Navigation size={15} />
                Google Maps
              </a>
              <button
                onClick={() => {
                  const done = !checks[s.id];
                  C({ ...checks, [s.id]: done });
                  if (!signed()) store("warm-stop-" + rid(s), status(s, done));
                }}
              >
                {checks[s.id]
                  ? t("Undo", "वापस", "पूर्ववत")
                  : t("Mark done", "पूरा हुआ", "पूर्ण")}
              </button>
              {!signed() && (
                <a
                  target="_blank"
                  rel="noreferrer"
                  onClick={() =>
                    store("warm-stop-" + rid(s), status(s, checks[s.id]))
                  }
                  href={"?stop=" + rid(s)}
                >
                  {t("Local status", "स्थानीय स्थिति", "स्थानिक स्थिती")}
                </a>
              )}
              <a
                href={wa(Object.values(status(s, checks[s.id])).join(" · "))}
                target="_blank"
                rel="noreferrer"
              >
                WhatsApp · {t("Update", "स्थिति", "स्थिती")}
              </a>
            </div>
          </section>
        ))}
      </div>
    );
  }
  const spare = d.vehicles.find((v) => v.available === false);
  return (
    <div className="easy">
      {home}
      <section className="summaryPlan">
        <small>
          {d.kitchen.name} · {a.ambient_temp_c}°C ·{" "}
          {report.temperature_context?.source}{" "}
          {report.temperature_context?.weather?.fetch_status}{" "}
          {d.live &&
            !["live", "cached", "manual fallback"].includes(
              report.temperature_context?.source,
            ) &&
            " · Using fallback temperature"}
        </small>
        <p>Same state / UT · Maximum 15 km per outbound route</p>
        <h1>
          {p.delivered_meals} / {need}{" "}
          {t("meals assigned", "भोजन आवंटित", "डब्यांचे वाटप")}
        </h1>
        <p>
          {t("Delivery", "डिलीवरी", "वितरण")} ₹{p.transport_cost_inr} ·{" "}
          {t("Total", "कुल", "एकूण")} ₹
          {report.planned_expenses.total_expenditure_inr}
        </p>
        {warning}
        <Gate
          plan={p}
          a={a}
          cap={report.budget_summary.effective_transport_budget_inr}
          current={!busy && !warning}
          delay={delay}
          base={false}
          friendly={true}
          l={l}
        />
        {gap > 0 && (
          <aside>
            {p.unserved_shelters
              .map((s) => s.name + " (" + s.demand_meals + ")")
              .join(", ")}
            <p>
              {d.prepared_meals < need
                ? t(
                    "Prepare more meals.",
                    "और भोजन तैयार करें।",
                    "आणखी डबे तयार करा.",
                  )
                : slots < need
                  ? t(
                      "Arrange more capacity.",
                      "अधिक वाहन की व्यवस्था करें।",
                      "अधिक वाहनांची सोय करा.",
                    )
                  : t(
                      "Check the 15 km route limit, order size, budget and temperature.",
                      "बड़ा ऑर्डर, बजट और तापमान जाँचें।",
                      "मोठी ऑर्डर, बजेट आणि तापमान तपासा.",
                    )}
            </p>
            {spare &&
              button(
                t("Try with", "साथ में जोड़ें", "जोडून पाहा") + " " + spare.id,
                () => {
                  const vehicles = d.vehicles.map((v) =>
                    v === spare ? { ...v, available: true } : v,
                  );
                  edit({ vehicles });
                  calculate({ ...d, vehicles });
                },
              )}
          </aside>
        )}
        <Explain p={p} a={a} demand={need} lang={lang} setLang={L} />
        <h2>
          {t("Traffic delay", "ट्रैफिक में देरी", "वाहतूक विलंब")} · {delay} min
        </h2>
        <input
          aria-label="Delay"
          type="range"
          min="0"
          max="90"
          step="5"
          value={delay}
          onChange={(e) => change(+e.target.value)}
        />
        <p>
          {t(
            "Simulated delay per route. Cost and order stay fixed.",
            "हर मार्ग पर अनुमानित देरी। खर्च और क्रम समान।",
            "प्रत्येक मार्गावर अंदाजे विलंब. खर्च व क्रम कायम.",
          )}
        </p>
        {p.minimum_arrival_temp_c != null && (
          <b>
            {t("Lowest estimate", "न्यूनतम अनुमान", "किमान अंदाज")}{" "}
            {p.minimum_arrival_temp_c.toFixed(1)}°C ·{" "}
            {t("Target", "लक्ष्य", "लक्ष्य")} {a.target_temp_c}°C
          </b>
        )}
        {!!risk.length && (
          <aside>
            {risk.map((s) => s.name).join(", ")} ·{" "}
            {t(
              "Below target. Check insulation or split the route.",
              "लक्ष्य से नीचे। पैकिंग जाँचें।",
              "लक्ष्यापेक्षा कमी. पॅकिंग तपासा.",
            )}
          </aside>
        )}
        <div className="links">
          <button disabled={busy} onClick={() => nav("fleet")}>
            {t("Replan", "फिर बनाएँ", "पुन्हा ठरवा")}
          </button>
          <button onClick={save}>{t("Save plan", "सहेजें", "जतन करा")}</button>
          <button onClick={() => window.print()}>
            <Printer size={16} />
            PDF
          </button>
        </div>
        <p role="status">{msg}</p>
        <h2>{t("Driver previews", "चालक के मार्ग", "चालकाचे मार्ग")}</h2>
        {p.routes
          .filter((r) => r.stops.length)
          .map((r) => (
            <React.Fragment key={r.vehicle_id}>
              <button
                className="routeRow"
                onClick={() => {
                  V(r.vehicle_id);
                  nav("driver");
                }}
              >
                <b>{r.vehicle_id}</b> {r.stops.map((s) => s.name).join(" → ")}
                <ArrowRight size={16} />
              </button>
              <pre className="printTrip">{trip(r)}</pre>
            </React.Fragment>
          ))}
        <p>
          {t(
            "Simulation only. Verify temperatures before serving.",
            "केवल अनुमान। परोसने से पहले तापमान जाँचें।",
            "फक्त अंदाज. वाढण्याआधी तापमान तपासा.",
          )}
        </p>
        {button(
          t("Map & analysis", "नक्शा और विश्लेषण", "नकाशा आणि विश्लेषण"),
          advanced,
        )}
      </section>
    </div>
  );
}
