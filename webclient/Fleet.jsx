import { LocationEditor, cityName, regionName } from "./India";
import React from "react";
import areas from "./areas.json";
export const langs = ["English", "हिन्दी", "मराठी"];
export const tr = (l) => (en, hi, mr) => [en, hi, mr][l] || en;
export const capacity = (d) =>
  d.vehicles.reduce(
    (t, v) => t + (v.available !== false ? Number(v.capacity_meals) : 0),
    0,
  );
export const demand = (d) =>
  d.shelters.reduce((t, s) => t + Number(s.demand_meals), 0);
export const number = (e) =>
  e.target.value === "" ? "" : Number(e.target.value);
export const types = [
  "Bike",
  "Scooter",
  "Auto",
  "Car",
  "Van",
  "Truck",
  "Other",
];
export function Fleet({ d, edit, l = 0 }) {
  const t = tr(l),
    list = d.vehicles;
  const set = (vehicles) => edit({ vehicles });
  const patch = (i, obj) =>
    set(list.map((v, j) => (i === j ? { ...v, ...obj } : v)));
  function add() {
    const id = Array.from(
      { length: 10 },
      (_, i) => "V" + String(i + 1).padStart(2, "0"),
    ).find((id) => !list.some((v) => v.id === id));
    set([
      ...list,
      {
        id,
        kind: "Van",
        available: true,
        capacity_meals: 50,
        cost_per_km_inr: 12,
        insulation_type: "insulated_box",
      },
    ]);
  }
  return (
    <div className="fleetEdit">
      <p>
        {t(
          "Enter meals per trip. Vehicle type is a label. Adjust the cost and container separately.",
          "एक बार में कितने डिब्बे ले जा सकते हैं? लागत और डिब्बे का प्रकार अलग से चुनें।",
          "एका फेरीत किती डबे नेता येतात? खर्च आणि डब्याचा प्रकार स्वतंत्रपणे निवडा.",
        )}
      </p>
      {list.map((v, i) => (
        <div key={v.id} className="vehicle">
          <div className="line">
            <label>
              <input
                aria-label={v.id + " available"}
                type="checkbox"
                checked={v.available !== false}
                onChange={(e) => patch(i, { available: e.target.checked })}
              />
              <b>{v.id}</b>
            </label>
            <select
              aria-label={v.id + " type"}
              value={v.kind || "Van"}
              onChange={(e) => patch(i, { kind: e.target.value })}
            >
              {types.map((s, k) => (
                <option key={s} value={s}>
                  {t(
                    s,
                    ["बाइक", "स्कूटर", "ऑटो", "कार", "वैन", "ट्रक", "अन्य"][k],
                    ["बाईक", "स्कूटर", "रिक्षा", "कार", "व्हॅन", "ट्रक", "इतर"][k],
                  )}
                </option>
              ))}
            </select>
          </div>
          <label>
            {t("Meals per trip", "भोजन की क्षमता", "एका फेरीतील डबे")}
            <input
              aria-label={v.id + " capacity"}
              required
              type="number"
              min="1"
              max="1000000"
              step="1"
              value={v.capacity_meals}
              onChange={(e) => patch(i, { capacity_meals: number(e) })}
            />
          </label>
          <label>
            {t("Cost", "खर्च", "खर्च")} ₹/km
            <input
              aria-label={v.id + " rate"}
              required
              type="number"
              min="0"
              max="10000"
              step=".01"
              value={v.cost_per_km_inr}
              onChange={(e) => patch(i, { cost_per_km_inr: number(e) })}
            />
          </label>
          <label>
            {t("Container", "डिब्बा", "डबा")}
            <select
              aria-label={v.id + " container"}
              value={v.insulation_type}
              onChange={(e) => patch(i, { insulation_type: e.target.value })}
            >
              <option value="basic_box">{t("Basic", "साधारण", "साधा")}</option>
              <option value="insulated_box">
                {t("Insulated", "इन्सुलेटेड", "इन्सुलेटेड")}
              </option>
              <option value="thermal_carrier">
                {t("Thermal carrier", "थर्मल बैग", "थर्मल बॅग")}
              </option>
            </select>
          </label>
          {list.length > 1 && (
            <button
              type="button"
              className="minor"
              onClick={() => set(list.filter((w) => w !== v))}
            >
              {t("Remove", "हटाएँ", "काढा")} {v.id}
            </button>
          )}
        </div>
      ))}
      {list.length < 10 && (
        <button type="button" onClick={add}>
          ＋ {t("Add vehicle", "वाहन जोड़ें", "वाहन जोडा")}
        </button>
      )}
      <p role="status">
        <b>
          {capacity(d)} / {demand(d)}
        </b>{" "}
        {t("meal slots available / requested", "क्षमता / माँग", "क्षमता / मागणी")}
      </p>
      {!capacity(d) && (
        <aside>
          {t(
            "Select a vehicle with positive capacity.",
            "वाहन और क्षमता चुनें।",
            "वाहन आणि क्षमता निवडा.",
          )}
        </aside>
      )}
    </div>
  );
}
export function Stops({ d, edit, l = 0 }) {
  const t = tr(l),
    sites = [d.kitchen, ...d.shelters],
    [index, open] = React.useState(null);
  function patch(i, obj) {
    const [kitchen, ...shelters] = sites.map((s, j) =>
      i === j ? { ...s, ...obj } : s,
    );
    edit({ kitchen, shelters });
  }
  return (
    <div>
      {index !== null && (
        <LocationEditor
          d={d}
          index={index}
          edit={edit}
          close={() => open(null)}
          t={t}
        />
      )}
      <button type="button" className="changeCity" onClick={() => open(0)}>
        {t(
          "Change city or kitchen",
          "शहर या रसोई बदलें",
          "शहर किंवा स्वयंपाकघर बदला",
        )}{" "}
        →
      </button>
      <p>
        {cityName(d)} · {regionName(d)} · India
      </p>
      <p>
        {t(
          "Same state or UT only · Up to 15 km per vehicle through the last delivery. Return travel is excluded.",
          "एक ही राज्य या केंद्र शासित प्रदेश में अंतिम डिलीवरी तक 15 किमी। वापसी अलग है।",
          "एकाच राज्यात किंवा केंद्रशासित प्रदेशात शेवटच्या वितरणापर्यंत 15 किमी. परतीचा प्रवास वेगळा.",
        )}
      </p>
      <small>
        Approximate state boundaries · DataMeet India via geoBoundaries IND ADM1
        (simplified) ·{" "}
        <a
          href="https://creativecommons.org/licenses/by/2.5/in/"
          target="_blank"
          rel="noreferrer"
        >
          CC BY 2.5 IN
        </a>
      </small>
      {!d.shelters.length && (
        <aside>
          {t(
            "Add at least one delivery stop.",
            "एक डिलीवरी स्थान जोड़ें।",
            "एक वितरण ठिकाण जोडा.",
          )}
        </aside>
      )}
      {sites.map((s, i) => (
        <div key={s.id} className="dest">
          <label>
            {i
              ? t("Stop", "पड़ाव", "थांबा") + " " + i
              : t("Kitchen", "रसोई", "स्वयंपाकघर")}
            {cityName(d) === "Mumbai" && (d.region || "MH") === "MH" ? (
              <select
                aria-label={i ? "Stop " + i : "Kitchen"}
                value={s.name}
                onChange={(e) => {
                  const [name, latitude, longitude] = areas.find(
                    ([n]) => n === e.target.value,
                  );
                  patch(i, {
                    name,
                    latitude,
                    longitude,
                    ...(i ? { address: "", city: "Mumbai", region: "MH" } : {}),
                  });
                }}
              >
                {!areas.some(([n]) => n === s.name) && (
                  <option>{s.name}</option>
                )}
                {areas.map(([n]) => (
                  <option
                    key={n}
                    disabled={sites.some((v, j) => i !== j && v.name === n)}
                  >
                    {n}
                  </option>
                ))}
              </select>
            ) : (
              <b>{s.name}</b>
            )}
          </label>
          <small>
            {s.latitude.toFixed(5)}, {s.longitude.toFixed(5)}
          </small>
          <button type="button" className="minor" onClick={() => open(i)}>
            {t(
              "Search address / edit pin",
              "पता खोजें / पिन बदलें",
              "पत्ता शोधा / पिन बदला",
            )}
          </button>
          {!!i && (
            <>
              <label>
                {t("Meals", "भोजन", "डबे")}
                <input
                  type="number"
                  required
                  min="1"
                  max="1000000"
                  aria-label={"Meals at " + s.name}
                  value={s.demand_meals}
                  onChange={(e) => patch(i, { demand_meals: number(e) })}
                />
              </label>
              <input
                aria-label={s.name + " address"}
                className="address"
                placeholder={t(
                  "Driver note (does not move pin)",
                  "चालक के लिए पता",
                  "चालकासाठी पत्ता",
                )}
                maxLength={140}
                value={s.address || ""}
                onChange={(e) => patch(i, { address: e.target.value })}
              />
              {d.shelters.length > 0 && (
                <button
                  className="minor"
                  type="button"
                  onClick={() =>
                    edit({ shelters: d.shelters.filter((v) => v !== s) })
                  }
                >
                  {t("Remove", "हटाएँ", "काढा")} {s.name}
                </button>
              )}
            </>
          )}
        </div>
      ))}
      {d.shelters.length < 30 && (
        <button type="button" onClick={() => open(sites.length)}>
          ＋ {t("Add stop", "पड़ाव जोड़ें", "थांबा जोडा")}
        </button>
      )}
      <p>
        {t("Orders", "ऑर्डर", "ऑर्डर")} · {demand(d)}
      </p>
    </div>
  );
}
