import React, { useEffect, useRef, useState } from "react";
import { placesList, persist, signed } from "./Account";
import places from "./india.json";
import { LocateFixed, Search, MapPin } from "lucide-react";
export function Address({ apply, city, region, t, clearPin }) {
  const [text, T] = useState(""),
    [hits, H] = useState([]),
    [busy, B] = useState(false),
    [msg, M] = useState(""),
    [saved, S] = useState(placesList);
  const id = useRef(0);
  useEffect(
    () => () => {
      id.current++;
    },
    [],
  );
  function choose(v) {
    id.current++;
    B(false);
    H([]);
    T(v.address || v.name);
    apply(v);
    M("Check the pin. Drag it to the exact entrance.");
  }
  async function search() {
    const q = text.trim();
    if (q.length < 3) return M("Enter at least 3 characters.");
    const run = ++id.current;
    B(true);
    M("Searching India…");
    H([]);
    try {
      const r = await fetch("/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ q }),
      });
      const data = await r.json();
      if (!r.ok || !Array.isArray(data.features)) throw Error();
      if (id.current !== run) return;
      const out = [];
      for (const f of data.features) {
        const p = f.properties,
          [y, x] = f.geometry.coordinates;
        if (
          p.countrycode !== "IN" ||
          !(x >= 6 && x <= 38 && y >= 68 && y <= 98)
        )
          continue;
        const state = Object.keys(places).find(
          (k) => places[k][0].toLowerCase() === p.state?.toLowerCase(),
        );
        const address = [
          ...new Set(
            [
              p.name,
              p.housenumber,
              p.street,
              p.district,
              p.city,
              p.state,
              p.postcode,
            ].filter(Boolean),
          ),
        ].join(", ");
        out.push({
          name: (p.name || p.street || q).slice(0, 90),
          address: address || q,
          latitude: x,
          longitude: y,
          region: state || region,
          city: p.city || p.district || p.county || city,
        });
      }
      H(out);
      M(
        out.length
          ? "Choose a match · © OpenStreetMap contributors"
          : "No match. Try a landmark with city or tap the map.",
      );
    } catch {
      if (run === id.current)
        M(
          "Search unavailable. Choose a city and tap the map, or enter coordinates.",
        );
    } finally {
      if (id.current === run) B(false);
    }
  }
  function current() {
    if (!navigator.geolocation)
      return M("Location unavailable. Tap the map instead.");
    const run = ++id.current;
    M("Waiting for location permission…");
    B(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords: c }) => {
        if (id.current !== run) return;
        B(false);
        if (!(
          c.latitude >= 6 &&
          c.latitude <= 38 &&
          c.longitude >= 68 &&
          c.longitude <= 98
        ))
          return M("Outside the supported coordinate range.");
        choose({
          latitude: c.latitude,
          longitude: c.longitude,
          name: "Current location",
          city: "",
          region,
          address: "",
        });
        M("Confirm your state, type your city and check the pin.");
      },
      () => {
        if (run === id.current) {
          B(false);
          M("Location unavailable. Search or tap the map instead.");
        }
      },
      { timeout: 10000, maximumAge: 30000, enableHighAccuracy: true },
    );
  }
  return (
    <div className="addr">
      <div className="finder">
        <input
          type="search"
          aria-label="Search address"
          value={text}
          maxLength={180}
          placeholder={t(
            "Address or landmark, city",
            "पता या जगह, शहर",
            "पत्ता किंवा ठिकाण, शहर",
          )}
          onChange={(e) => {
            id.current++;
            B(false);
            T(e.target.value);
            M("");
            H([]);
            clearPin(e.target.value);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              if (!busy) search();
            }
          }}
        />
        <button type="button" disabled={busy} onClick={search}>
          <Search size={16} />
          {t("Search", "खोजें", "शोधा")}
        </button>
      </div>
      <small>
        Search sends this text to Photon. Keep flat numbers in the driver note.
      </small>
      {msg && <p role="status">{msg}</p>}
      {hits.map((v, i) => (
        <button
          type="button"
          className="match"
          key={i}
          onClick={() => choose(v)}
        >
          <MapPin size={16} />
          {v.address}
        </button>
      ))}
      <button type="button" disabled={busy} onClick={current}>
        <LocateFixed size={16} />
        {t("Use current location", "मेरी जगह", "माझे स्थान")}
      </button>
      {saved.length > 0 && (
        <details>
          <summary>Saved addresses ({saved.length})</summary>
          {saved.map((v, i) => (
            <div className="finder" key={i}>
              <button type="button" className="match" onClick={() => choose(v)}>
                {v.name} · {v.city}
              </button>
              <button
                type="button"
                onClick={async () => {
                  const rows = saved.filter((_, j) => i !== j);
                  try {
                    await persist("places", rows);
                    S(rows);
                  } catch {
                    M("Could not delete address.");
                  }
                }}
              >
                Delete
              </button>
            </div>
          ))}
        </details>
      )}
    </div>
  );
}
