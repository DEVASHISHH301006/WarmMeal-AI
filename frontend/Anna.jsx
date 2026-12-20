import { Voice } from "./Help";
import React, { useState, useEffect } from "react";
import { ready, interpret } from "./assistant";
import { Languages } from "lucide-react";
const examples = [
  "300 meals, 2 vans, ₹800 transport",
  "300 meals, 2 gaadiyan, ₹800 delivery budget",
  "३०० थाली, २ गाड़ियाँ, डिलीवरी ₹८००",
  "३०० डबे, २ गाड्या, वाहतूक ₹८००",
];
const labels = ["English", "Hinglish", "हिन्दी", "मराठी"];
export function Anna({ d, edit, busy, lang, setLang }) {
  const [text, T] = useState(""),
    [data, D] = useState(null),
    [pending, P] = useState(false),
    [msg, M] = useState(""),
    [online, O] = useState(false),
    [choice, C] = useState("");
  useEffect(() => {
    ready().then(O);
  }, []);
  function reset(x) {
    T(x);
    D(null);
    M("");
    C("");
  }
  async function ask() {
    P(true);
    D(null);
    M("");
    C("");
    try {
      D(await interpret(text, online, d.vehicles.length));
    } catch (e) {
      M(e.message);
    } finally {
      P(false);
    }
  }
  const x = data || {},
    transport = x.transport || (choice === "transport" ? x.unknown : 0),
    total = x.total || (choice === "total" ? x.unknown : 0);
  const fleet = x.vans
    ? d.vehicles.map((v, i) => ({ ...v, available: i < x.vans }))
    : d.vehicles;
  const selected = fleet.filter((v) => v.available !== false),
    capacity = selected.reduce((n, v) => n + Number(v.capacity_meals), 0);
  const demand = d.shelters.reduce((n, s) => n + Number(s.demand_meals), 0);
  return (
    <section className="anna">
      <div className="annaHead">
        <Languages size={21} />
        <b>AnnaMitra</b>
        <span>{online ? "Local AI · Qwen" : "Offline rules"}</span>
      </div>
      <p>Describe your meals, vans and budget. Review before applying.</p>
      <div className="langs">
        {labels.map((l, i) => (
          <button
            disabled={pending}
            key={l}
            aria-pressed={i === lang}
            onClick={() => {
              setLang(i);
              reset(examples[i]);
            }}
          >
            {l}
          </button>
        ))}
      </div>
      <Voice l={lang === 2 ? 1 : lang === 3 ? 2 : 0} onText={reset} />
      <textarea
        maxLength={300}
        aria-label="Request"
        value={text}
        disabled={pending}
        placeholder={examples[lang]}
        onChange={(e) => reset(e.target.value)}
      />
      <button
        className="read"
        disabled={pending || busy || !text.trim()}
        onClick={ask}
      >
        {pending
          ? "Reading…"
          : ["Review request", "Details dekho", "विवरण देखें", "तपशील पाहा"][lang]}
      </button>
      {msg && <p role="status">{msg}</p>}
      {data && (
        <div className="proposal">
          <p>{x.source} · Other fields stay unchanged.</p>
          {x.unknown > 0 && (
            <label>
              ₹{x.unknown} is for
              <select
                aria-label="Budget type"
                value={choice}
                onChange={(e) => C(e.target.value)}
              >
                <option value="">Choose…</option>
                <option value="transport">Transport</option>
                <option value="total">Total budget</option>
              </select>
            </label>
          )}
          <div>
            {x.meals || d.prepared_meals} meals ·{" "}
            {selected.map((v) => v.id).join(", ") || "No vans"}
          </div>
          <div>
            Transport ₹{transport || d.transport_budget_inr} · Total ₹
            {total || d.operational_budget_inr}
          </div>
          <p>
            {capacity} slots · {demand} meals requested
          </p>
          {Math.min(capacity, x.meals || d.prepared_meals) < demand && (
            <aside>
              At least{" "}
              {demand - Math.min(capacity, x.meals || d.prepared_meals)} meals
              cannot be covered. Review orders or capacity.
            </aside>
          )}
          <button
            className="primary"
            disabled={busy || !!(x.unknown && !choice)}
            onClick={() => {
              edit({
                prepared_meals: x.meals || d.prepared_meals,
                vehicles: fleet,
                transport_budget_inr: transport || d.transport_budget_inr,
                operational_budget_inr: total || d.operational_budget_inr,
              });
              D(null);
              M(
                [
                  "Applied. Review stops below, then press Plan my deliveries.",
                  "Details bhar di. Stops check karke Plan my deliveries dabao.",
                  "विवरण भर दिए हैं। नीचे जाँच कर Plan my deliveries दबाएँ।",
                  "तपशील भरले आहेत. खाली तपासा आणि Plan my deliveries दाबा.",
                ][lang],
              );
            }}
          >
            Apply to form
          </button>
        </div>
      )}
    </section>
  );
}
export function Explain({ p, a, demand, lang, setLang }) {
  const n = demand - p.delivered_meals,
    r = p.routes
      .flatMap((x) => x.stops)
      .filter((s) => s.predicted_temp_c < a.target_temp_c)
      .map((s) => s.name)
      .join(", "),
    v = p.transport_cost_inr;
  return (
    <details className="brief" open={lang > 0}>
      <summary>
        AnnaMitra ·{" "}
        {
          ["Explain my plan", "Plan samjhao", "योजना समझें", "योजना समजून घ्या"][
            lang
          ]
        }
      </summary>
      <div className="langs">
        {labels.map((l, i) => (
          <button key={l} aria-pressed={i === lang} onClick={() => setLang(i)}>
            {l}
          </button>
        ))}
      </div>
      <p>
        {
          [
            "Unassigned meals: " + n + ". Estimated transport: ₹" + v + ".",
            "Abhi " + n + " meals baaki hain. Transport ka andaaza ₹" + v + ".",
            n + " भोजन अभी बाँटे जाने बाकी हैं। अनुमानित परिवहन खर्च ₹" + v + "।",
            n + " जेवणांचे वाटप बाकी आहे. अंदाजे वाहतूक खर्च ₹" + v + ".",
          ][lang]
        }
      </p>
      {n > 0 && (
        <p>
          {
            [
              "Check van capacity, stock and budget.",
              "Gaadi, khana aur budget check karo.",
              "गाड़ियों की क्षमता, भोजन और बजट जाँचें।",
              "गाड्यांची क्षमता, जेवण आणि बजेट तपासा.",
            ][lang]
          }
        </p>
      )}
      {r && (
        <p>
          {
            [
              "Below target",
              "Target se kam",
              "तापमान लक्ष्य से कम",
              "तापमान लक्ष्यापेक्षा कमी",
            ][lang]
          }{" "}
          · {r}
        </p>
      )}
    </details>
  );
}
