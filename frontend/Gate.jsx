import { tr } from "./Fleet";
import React, { useEffect, useState } from "react";
import policy from "./dispatch.cedar?raw";
import { ShieldCheck, ShieldAlert } from "lucide-react";
export default function Gate({
  plan,
  a,
  cap,
  current,
  base,
  delay = 0,
  friendly = false,
  l = 0,
}) {
  const t = tr(l);
  const [engine, load] = useState(null);
  useEffect(() => {
    import("@cedar-policy/cedar-wasm/web")
      .then(async (m) => {
        await m.default();
        load(m);
      })
      .catch((e) => {
        console.error(e);
        load(false);
      });
  }, []);
  const units = (x) => (x == null ? NaN : Math.round(Number(x) * 100));
  const context = {
    current,
    assigned: plan.delivered_meals,
    remainingSites: plan.unserved_shelters.length,
    minimumCentiC: units(plan.minimum_arrival_temp_c),
    targetCentiC: units(a.target_temp_c),
    transportPaise: units(plan.transport_cost_inr),
    capPaise: units(cap),
  };
  let answer;
  try {
    if (
      engine &&
      Object.values(context).every(
        (v) => typeof v === "boolean" || Number.isSafeInteger(v),
      )
    )
      answer = engine.isAuthorized({
        principal: { type: "Role", id: "Dispatcher" },
        action: { type: "Action", id: "IssueManifest" },
        resource: { type: "Plan", id: base ? "baseline" : "optimised" },
        context,
        policies: { staticPolicies: policy },
        entities: [],
      });
  } catch {}
  const ok =
    answer?.response?.decision === "allow" &&
    !answer.response.diagnostics.errors.length;
  const Icon = ok ? ShieldCheck : ShieldAlert;
  const reason = !current
    ? "Recalculate after changes"
    : !context.assigned
      ? "No meals assigned"
      : context.remainingSites
        ? context.remainingSites +
          (context.remainingSites === 1 ? " site unserved" : " sites unserved")
        : context.minimumCentiC < context.targetCentiC
          ? "Below arrival target"
          : context.transportPaise > context.capPaise
            ? "Above transport cap"
            : engine === null
              ? "Loading policy"
              : ok
                ? "All sites assigned · Temperature and transport checks passed"
                : "Policy unavailable";
  return (
    <div className="gate">
      <div role="status">
        <Icon size={18} />
        <b>
          {friendly
            ? ok
              ? t("Ready to dispatch", "भेजने के लिए तैयार", "पाठवण्यास तयार")
              : t("Check plan", "योजना जाँचें", "योजना तपासा")
            : "Cedar · " + (ok ? "Allowed" : "On hold")}
        </b>{" "}
        {(!friendly || !ok) && reason}
      </div>
      {ok && (
        <a
          download="warmmeal-dispatch.json"
          href={
            "data:application/json;charset=utf-8," +
            encodeURIComponent(
              JSON.stringify(
                {
                  scenario: "India · simulated dispatch",
                  plan: base ? "baseline" : "optimised",
                  decision: answer.response.decision,
                  delay_minutes: delay,
                  context,
                  routes: plan.routes,
                },
                null,
                2,
              ),
            )
          }
        >
          {t("Download dispatch sheet", "सूची डाउनलोड करें", "यादी डाउनलोड करा")}
        </a>
      )}
    </div>
  );
}
