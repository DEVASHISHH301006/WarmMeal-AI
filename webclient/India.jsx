import { Address } from "./Address";
import { placesList, persist, signed } from "./Account";
import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import L from "leaflet";
import places from "./india.json";
import areas from "./areas.json";
export const cityName = (d) => d?.city || "Mumbai";
export const regionName = (d) => places[d?.region || "MH"]?.[0] || "India";
export const preset = (s) =>
  areas.some(
    ([n, x, y]) => s.name === n && s.latitude === x && s.longitude === y,
  );
export function streets(map) {
  const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution:
      '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>',
  });
  tiles.on("tileerror", () => map.getContainer().classList.add("noTiles"));
  tiles.on("tileload", () => map.getContainer().classList.remove("noTiles"));
  tiles.addTo(map);
}
const valid = (x, y) =>
  x !== "" && y !== "" && +x >= 6 && +x <= 38 && +y >= 68 && +y <= 98;
export function LocationEditor({ d, index, close, edit, t }) {
  const existing = [d.kitchen, ...d.shelters][index],
    adding = !existing,
    kitchen = index === 0;
  const initial = existing || d.kitchen;
  const [region, R] = useState(existing?.region || d.region || "MH"),
    [query, Q] = useState(""),
    [city, C] = useState(existing?.city || cityName(d)),
    [label, N] = useState(existing?.name || ""),
    [lat, X] = useState(adding ? "" : initial.latitude),
    [lon, Y] = useState(adding ? "" : initial.longitude),
    [count, F] = useState(""),
    [err, E] = useState(""),
    [clear, A] = useState(false);
  const [address, D] = useState(existing?.address || ""),
    [remember, W] = useState(false),
    [saving, Z] = useState(false);
  const latest = useRef({ label, address });
  latest.current = { label, address };
  function apply(v) {
    R(v.region);
    C(v.city);
    N(v.name);
    D(v.address);
    Q("");
    A(false);
    locate(v.latitude, v.longitude);
    map.current.setView([v.latitude, v.longitude], 17, { animate: false });
    if (v.city)
      requestAnimationFrame(() =>
        holder.current?.scrollIntoView({ block: "center" }),
      );
  }
  const holder = useRef(),
    map = useRef(),
    marker = useRef(),
    dialog = useRef();
  const rows = places[region][1].filter(([name]) =>
    name.toLowerCase().includes(query.trim().toLowerCase()),
  );
  function locate(x, y) {
    X(+x.toFixed(6));
    Y(+y.toFixed(6));
    E("");
  }
  useEffect(() => {
    const el = dialog.current;
    el.showModal();
    const m = (map.current = L.map(holder.current, {
      scrollWheelZoom: false,
      attributionControl: false,
      minZoom: 3,
      maxZoom: 19,
    }).setView([initial.latitude, initial.longitude], 13));
    L.control.attribution({ prefix: false }).addTo(m);
    streets(m);
    if (adding)
      L.circleMarker([initial.latitude, initial.longitude], {
        radius: 6,
        color: "#9c3600",
        fillOpacity: 1,
      })
        .addTo(m)
        .bindTooltip("Kitchen");
    m.on("click", (e) => locate(e.latlng.lat, e.latlng.lng));
    marker.current = L.marker([initial.latitude, initial.longitude], {
      draggable: true,
      autoPan: true,
      icon: L.divIcon({
        className: "dropPin",
        html: "<i></i>",
        iconSize: [34, 42],
        iconAnchor: [17, 41],
      }),
    });
    marker.current.on("dragend", () => {
      const pos = marker.current.getLatLng();
      locate(pos.lat, pos.lng);
    });
    const res = new ResizeObserver(() => m.invalidateSize());
    res.observe(holder.current);
    return () => {
      res.disconnect();
      m.remove();
      el.close();
    };
  }, []);
  useEffect(() => {
    if (valid(lat, lon))
      marker.current.setLatLng([+lat, +lon]).addTo(map.current);
    else marker.current.remove();
  }, [lat, lon]);
  function pick(i) {
    if (i === "") return;
    const [n, x, y] = rows[+i];
    C(n);
    N(n);
    D("");
    locate(x, y);
    map.current.setView([x, y], 13);
  }
  const moving =
    kitchen && (city !== cityName(d) || region !== (d.region || "MH"));
  async function save(e) {
    e.preventDefault();
    e.stopPropagation();
    const name = label.trim();
    if (!city.trim() || !name || !valid(lat, lon))
      return E(
        t(
          "Enter a name and valid coordinates in India.",
          "सही नाम और निर्देशांक भरें।",
          "नाव आणि निर्देशांक भरा.",
        ),
      );
    if (moving && d.shelters.length && !clear)
      return E("Confirm removal of the previous stops first.");
    const other = moving
      ? []
      : [d.kitchen, ...d.shelters].filter((_, j) => j !== index);
    if (
      other.some(
        (v) =>
          v.name.toLowerCase() === name.toLowerCase() ||
          (Math.abs(v.latitude - lat) < 0.000001 &&
            Math.abs(v.longitude - lon) < 0.000001),
      )
    )
      return E(
        t(
          "This name or pin is already used. Choose another.",
          "दूसरा नाम और स्थान चुनें।",
          "दुसरे नाव आणि ठिकाण निवडा.",
        ),
      );
    const point = {
      name,
      latitude: +lat,
      longitude: +lon,
      address: address.trim(),
    };
    const state = d.region || "MH";
    if (!kitchen && region !== state)
      return E(
        t(
          "Choose a stop in the kitchen’s state or UT.",
          "रसोई के राज्य में ही पड़ाव चुनें।",
          "स्वयंपाकघराच्या राज्यातच थांबा निवडा.",
        ),
      );
    const pin = (v, r) => ({
      latitude: v.latitude,
      longitude: v.longitude,
      region: r || state,
    });
    const candidate = pin(point, region);
    const stops = d.shelters.map((v, i) =>
      !kitchen && i === index - 1 ? candidate : pin(v, v.region),
    );
    if (adding) stops.push(candidate);
    Z(true);
    try {
      const response = await fetch("/api/v1/coverage", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kitchen: kitchen ? candidate : pin(d.kitchen),
          shelters: moving ? [] : stops,
          road_distance_factor: d.road_distance_factor || 1.2,
        }),
        signal: AbortSignal.timeout(18000),
      });
      const check = await response.json();
      if (!response.ok) {
        Z(false);
        return E(check.detail || "Location could not be verified.");
      }
    } catch {
      Z(false);
      return E("Could not verify the delivery area. Try again.");
    }
    if (remember) {
      Z(true);
      try {
        await persist(
          "places",
          [
            { ...point, city, region },
            ...placesList().filter(
              (v) => v.latitude !== +lat || v.longitude !== +lon,
            ),
          ].slice(0, 40),
        );
      } catch {
        Z(false);
        return E("Could not save address. Untick Save address to continue.");
      }
    }
    if (kitchen)
      edit({
        region,
        city,
        kitchen: { ...existing, ...point },
        live: true,
        ...(moving ? { shelters: [] } : {}),
      });
    else {
      const shelters = d.shelters.slice();
      const id = Array.from(
        { length: 30 },
        (_, j) => "S" + String(j + 1).padStart(2, "0"),
      ).find((id) => !other.some((s) => s.id === id));
      shelters[index - 1] = adding
        ? {
            id,
            ...point,
            city,
            region,
            priority: "medium",
            service_minutes: 5,
            demand_meals: +count,
          }
        : { ...existing, ...point, city, region };
      edit({ shelters });
    }
    close();
  }
  return createPortal(
    <dialog
      ref={dialog}
      className="picker"
      aria-label="Location editor"
      onCancel={close}
    >
      <form onSubmit={save}>
        <div className="line">
          <h2>
            {kitchen
              ? t("Kitchen location", "रसोई का स्थान", "स्वयंपाकघराचे ठिकाण")
              : t("Delivery stop", "डिलीवरी स्थान", "वितरणाचे ठिकाण")}
          </h2>
          <button
            type="button"
            onClick={close}
            aria-label="Close location editor"
          >
            ✕
          </button>
        </div>
        <Address
          apply={apply}
          clearPin={(v) => {
            X("");
            Y("");
            D(v);
            N(v.slice(0, 90));
            E("");
          }}
          city={city}
          region={region}
          t={t}
        />
        <label>
          {t("State / UT", "राज्य / केंद्र शासित प्रदेश", "राज्य / केंद्रशासित प्रदेश")}
          <select
            aria-label="State"
            value={region}
            onChange={(e) => {
              R(e.target.value);
              if (label === "Current location") return;
              D("");
              C("");
              Q("");
              N("");
              X("");
              Y("");
              A(false);
            }}
          >
            {Object.entries(places).map(([k, [n]]) => (
              <option key={k} value={k}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <div className="pair">
          <input
            aria-label="Filter cities"
            placeholder={t("Filter cities", "शहर खोजें", "शहर शोधा")}
            value={query}
            onChange={(e) => Q(e.target.value)}
          />
          <select
            aria-label="City"
            value=""
            onChange={(e) => pick(e.target.value)}
          >
            <option value="">
              {t("Select city", "शहर चुनें", "शहर निवडा")} ({rows.length})
            </option>
            {rows.map(([n], i) => (
              <option value={i} key={i}>
                {n}
              </option>
            ))}
          </select>
        </div>
        <label>
          {t("City or village", "शहर या गाँव", "शहर किंवा गाव")}
          <input
            aria-label="City or village"
            required
            maxLength={65}
            value={city}
            onChange={(e) => {
              if (!city || label === "Current location") {
                C(e.target.value);
                return;
              }
              C(e.target.value);
              X("");
              Y("");
              A(false);
            }}
          />
        </label>
        <p>
          {t(
            "Tap the map or drag the orange pin. Confirm the exact entrance before saving.",
            "नक्शे पर टैप करें या निर्देशांक डालें। पिन जाँचें।",
            "नकाशावर टॅप करा किंवा निर्देशांक भरा. पिन तपासा.",
          )}
        </p>
        {!kitchen && (
          <strong style={{ fontSize: 14 }}>
            Same state / UT · 15 km maximum estimated delivery distance
          </strong>
        )}
        <div ref={holder} className="pickMap" />
        <div className="pair">
          {[
            [lat, X, "Latitude", 6, 38],
            [lon, Y, "Longitude", 68, 98],
          ].map(([v, set, n, min, max]) => (
            <label key={n}>
              {n}
              <input
                type="number"
                required
                aria-label={n}
                value={v}
                min={min}
                max={max}
                step="any"
                onChange={(e) => set(e.target.value)}
                onBlur={() => {
                  if (valid(lat, lon)) map.current.panTo([+lat, +lon]);
                }}
              />
            </label>
          ))}
        </div>
        <label>
          {t("Place name", "स्थान का नाम", "ठिकाणाचे नाव")}
          <input
            required
            aria-label="Place name"
            value={label}
            maxLength={90}
            onChange={(e) => N(e.target.value)}
          />
        </label>
        <label>
          Address / driver note
          <input
            aria-label="Address note"
            maxLength={240}
            value={address}
            onChange={(e) => D(e.target.value)}
          />
        </label>
        <label>
          <input
            type="checkbox"
            aria-label="Save address"
            checked={remember}
            onChange={(e) => W(e.target.checked)}
          />{" "}
          Save address {signed() ? "to my account" : "for this tab"}
        </label>
        {adding && (
          <label>
            {t("Meals", "भोजन", "डबे")}
            <input
              aria-label="New meals"
              type="number"
              required
              min={1}
              max={1000000}
              value={count}
              onChange={(e) => F(e.target.value)}
            />
          </label>
        )}
        {moving && !!d.shelters.length && (
          <label>
            <input
              type="checkbox"
              checked={clear}
              required
              onChange={(e) => A(e.target.checked)}
            />
            {t(
              "Clear previous stops for this new kitchen city",
              "नए शहर के लिए पुराने पड़ाव हटाएँ",
              "नवीन शहरासाठी जुने थांबे काढा",
            )}
          </label>
        )}
        {err && <aside role="alert">{err}</aside>}
        <button disabled={saving} className="primary">
          {saving ? "Checking…" : t("Use location", "स्थान चुनें", "ठिकाण वापरा")}
        </button>
      </form>
    </dialog>,
    document.body,
  );
}
