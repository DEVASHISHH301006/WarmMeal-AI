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
async function request(action, data = {}) {
  const token = sessionStorage.getItem("wm-token");
  const res = await fetch("/account/" + action, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    body: JSON.stringify(data),
  });
  const result = await res
    .json()
    .catch(() => ({ error: "Use Start-WarmMeal.cmd to enable sign in." }));
  if (res.status === 401 && token) {
    sessionStorage.removeItem("wm-token");
    location.reload();
  }
  if (!res.ok || result.error)
    throw new Error(result.error || "Start the local server again.");
  return result;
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
      sessionStorage.getItem("wm-token")
        ? "loading"
        : sessionStorage.getItem("wm-guest")
          ? "ready"
          : "login",
    ),
    [error, E] = useState(""),
    [busy, B] = useState(false);
  function enter(x) {
    profile = x;
    if (x) {
      sessionStorage.setItem("wm-token", x.token);
      sessionStorage.removeItem("wm-guest");
    } else sessionStorage.setItem("wm-guest", "yes");
    P("ready");
  }
  useEffect(() => {
    if (page === "loading")
      request("me")
        .then(enter)
        .catch(() => {
          sessionStorage.removeItem("wm-token");
          P("login");
        });
  }, []);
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
  if (page === "loading") return <main>Opening your kitchen…</main>;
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
        <p>Save addresses, vehicles and plans on this computer.</p>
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
          Guest plans are shared in this browser. Use a unique local password
          for your account.
        </small>
      </form>
    </div>
  );
}
export function Exit() {
  const [error, E] = useState("");
  return (
    <button
      type="button"
      className="exit"
      onClick={async () => {
        try {
          if (signed()) await request("logout");
        } catch {
          E("Server offline · session expires in 8h");
        } finally {
          sessionStorage.removeItem("wm-token");
          sessionStorage.removeItem("wm-guest");
          sessionStorage.removeItem("wm-places");
          profile = null;
          location.replace(location.pathname);
        }
      }}
    >
      {error || (signed() ? profile.name + " · Sign out" : "Guest · Sign in")}
    </button>
  );
}
