import Help from "./Help";
import React, { useState, useEffect } from "react";
import { Soup, ArrowRight, MapPin } from "lucide-react";
let profile = null;
export const signed = () => !!profile?.name;
export const historyRows = () => profile?.plans;
export function placesList() {
  if (signed()) return profile.places;
  try {
    return JSON.parse(sessionStorage.getItem("wm-places")) || [];
  } catch {
    return [];
  }
}
const bytes = new TextEncoder();
const encode = (buf) => Array.from(new Uint8Array(buf));
let vault;
function saveVault(data, session) {
  return navigator.locks.request(session.slot, async () => {
    if (localStorage.getItem(session.slot) !== session.old)
      throw Error("Account changed in another tab. Sign in again.");
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const blob = await crypto.subtle.encrypt(
      { name: "AES-GCM", iv, additionalData: bytes.encode(session.slot) },
      session.key,
      bytes.encode(JSON.stringify(data)),
    );
    const value = JSON.stringify({
      salt: encode(session.salt),
      iv: encode(iv),
      blob: encode(blob),
    });
    localStorage.setItem(session.slot, value);
    session.old = value;
  });
}
async function request(action, { name, password, value } = {}) {
  if (action === "places" || action === "plans") {
    const next = { ...profile, [action]: value };
    await saveVault(next, vault);
    return;
  }
  if (!crypto.subtle || !navigator.locks)
    throw Error("Use a current browser with HTTPS or continue as guest.");
  name = name.trim().toLowerCase();
  const slot = "wm-vault1-" + name,
    old = localStorage.getItem(slot);
  if (action === "register" && old)
    throw Error("Username already exists here. Sign in instead.");
  if (action === "login" && !old)
    throw Error(
      "No account here. Choose Create account or use the browser where you registered.",
    );
  const record = old && JSON.parse(old);
  const salt = record
    ? new Uint8Array(record.salt)
    : crypto.getRandomValues(new Uint8Array(16));
  const material = await crypto.subtle.importKey(
    "raw",
    bytes.encode(password),
    "PBKDF2",
    false,
    ["deriveKey"],
  );
  const key = await crypto.subtle.deriveKey(
    { name: "PBKDF2", hash: "SHA-256", salt, iterations: 600000 },
    material,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"],
  );
  const session = { old, key, slot, salt };
  let data = { name, plans: [], places: [] };
  if (!record) await saveVault(data, session);
  else
    try {
      const raw = await crypto.subtle.decrypt(
        {
          name: "AES-GCM",
          iv: new Uint8Array(record.iv),
          additionalData: bytes.encode(slot),
        },
        key,
        new Uint8Array(record.blob),
      );
      data = JSON.parse(new TextDecoder().decode(raw));
    } catch {
      throw Error("Incorrect password or damaged browser data.");
    }
  vault = session;
  return data;
}
export async function persist(field, value) {
  if (signed()) {
    await request(field, { value });
    profile[field] = value;
  } else if (field === "places")
    sessionStorage.setItem("wm-places", JSON.stringify(value));
}
export function Welcome({ children }) {
  const [page, P] = useState(
      sessionStorage.getItem("wm-guest") ? "ready" : "login",
    ),
    [error, E] = useState(""),
    [busy, B] = useState(false);
  function enter(x) {
    profile = x;
    if (x) sessionStorage.removeItem("wm-guest");
    else sessionStorage.setItem("wm-guest", "yes");
    P("ready");
  }
  async function submit(e) {
    e.preventDefault();
    B(true);
    E("");
    try {
      enter(
        await request(page, Object.fromEntries(new FormData(e.currentTarget))),
      );
    } catch (err) {
      E(err.message);
    } finally {
      B(false);
    }
  }
  if (page === "ready") return children;

  const login = page === "login";
  return (
    <div className="entry">
      <div className="brandPitch">
        <strong>
          <Soup /> WarmMeal <em>AI</em>
        </strong>
        <h1>
          Plan the route.
          <br />
          Keep meals warm.
        </h1>
        <p>
          <MapPin size={17} /> India · Kitchen dispatch planner
        </p>
      </div>
      <form key={page} onSubmit={submit}>
        <h1>{login ? "Sign in" : "Create account"}</h1>
        <p>
          Accounts work only in this browser. First visit? Create an account
          here, even if you used the desktop app.
        </p>
        <label>
          Username
          <input
            required
            name="name"
            autoComplete="username"
            pattern="[a-zA-Z0-9_.\-]{3,32}"
            title="3–32 letters, digits, dots, underscores or hyphens"
            placeholder="Your username"
          />
        </label>
        <label>
          Password
          <input
            type="password"
            name="password"
            autoComplete={login ? "current-password" : "new-password"}
            minLength={10}
            maxLength={128}
            required
            placeholder="At least 10 characters"
          />
        </label>
        {error && <aside role="alert">{error}</aside>}
        <button disabled={busy} className="primary">
          {busy ? "Please wait…" : login ? "Sign in" : "Register"}
          <ArrowRight size={17} />
        </button>
        <button
          disabled={busy}
          type="button"
          onClick={() => {
            P(login ? "register" : "login");
            E("");
          }}
        >
          {login ? "Create account" : "Back to sign in"}
        </button>
        <button disabled={busy} type="button" onClick={() => enter(null)}>
          Continue as guest
        </button>
        <small>
          Use a unique password. No recovery or device sync. Clearing site data
          deletes local accounts. Guest plans are shared in this browser.
        </small>
      </form>
      <Help />
    </div>
  );
}
export function Exit() {
  return (
    <button
      className="exit"
      type="button"
      onClick={() => {
        sessionStorage.removeItem("wm-guest");
        sessionStorage.removeItem("wm-places");
        profile = null;
        vault = null;
        location.replace(location.pathname);
      }}
    >
      {signed() ? profile.name + " · Sign out" : "Guest · Sign in"}
    </button>
  );
}
