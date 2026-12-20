import React, { useState, useRef, useEffect } from "react";
import { Bot, Mic, Send, X } from "lucide-react";

import { tr, demand, capacity } from "./Fleet";
export function Voice({ l = 0, onText }) {
  const [state, S] = useState(""),
    ref = useRef();
  useEffect(() => () => ref.current?.abort(), []);
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Speech) return null;
  return (
    <>
      <button
        type="button"
        aria-label="Voice input"
        title="Voice input"
        onClick={() => {
          if (ref.current) {
            ref.current.stop();
            return;
          }
          try {
            const r = new Speech();
            ref.current = r;
            r.lang = ["en-IN", "hi-IN", "mr-IN"][l];
            r.onresult = (e) => onText(e.results[0][0].transcript);
            r.onerror = () => S("Microphone unavailable. Please type.");
            r.onend = () => {
              ref.current = null;
              S((s) => (s === "Listening…" ? "" : s));
            };
            r.start();
            S("Listening…");
          } catch {
            ref.current = null;
            S("Please type instead.");
          }
        }}
      >
        <Mic size={18} />
      </button>
      {state && <small>{state}</small>}
    </>
  );
}
export default function Help({ l = 0, d, p, delay }) {
  const t = tr(l),
    [open, O] = useState(false),
    [log, L] = useState([]),
    [q, Q] = useState(""),
    [busy, B] = useState(false),
    end = useRef(),
    ctrl = useRef();
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [log, busy, open]);
  const context = d
    ? {
        prepared: d.prepared_meals,
        requested: demand(d),
        capacity: capacity(d),
        deliveryBudget: d.transport_budget_inr,
        assigned: p?.delivered_meals,
        transport: p?.transport_cost_inr,
        target: d.target_temp_c,
        lowest: p?.minimum_arrival_temp_c,
        delay,
        unserved: p?.unserved_shelters.map((s) => s.name),
      }
    : {};
  const [ai, setAI] = useState(false);
  useEffect(() => {
    if (open && window.LanguageModel?.availability)
      window.LanguageModel.availability()
        .then((v) => setAI(v === "available"))
        .catch(() => setAI(false));
  }, [open]);
  useEffect(() => () => ctrl.current?.abort(), []);
  function guide(q) {
    const s = q.toLowerCase();
    if (/login|password|sign|guest|account|register|खात|पासवर्ड/.test(s))
      return t(
        "Choose Create account on first visit. Sign in using the same browser, or use Continue as guest. Accounts do not sync between devices.",
        "पहली बार Create account चुनें। उसी ब्राउज़र से लॉग इन करें या अतिथि बनें।",
        "पहिल्यांदा Create account निवडा. त्याच ब्राउझरमधून लॉग इन करा किंवा अतिथी म्हणून वापरा.",
      );
    if (/15|limit|range|distance|state|border|km|किमी|राज्य|दूरी|अंतर/.test(s))
      return t(
        "Each vehicle can travel up to 15 estimated km from the kitchen through its last delivery. The return is excluded. All stops must be in the kitchen’s state or UT.",
        "अंतिम डिलीवरी तक 15 किमी की सीमा है। वापसी अलग है। सभी पड़ाव एक ही राज्य में रखें।",
        "शेवटच्या वितरणापर्यंत 15 किमी मर्यादा आहे. परतीचा प्रवास वेगळा आहे. सर्व थांबे एकाच राज्यात ठेवा.",
      );
    if (/address|pin|map|city|location|search|पता|पत्ता|शहर/.test(s))
      return t(
        "Open Destinations, then Search address / edit pin. Enter a landmark and city, select a match and drag the orange pin. Confirm with Use location.",
        "मंज़िलें खोलें, पता खोजें और नारंगी पिन सही जगह रखें।",
        "ठिकाणे उघडा, पत्ता शोधा आणि नारिंगी पिन योग्य ठिकाणी ठेवा.",
      );
    if (/vehicle|capacity|van|bike|car|gaadi|गाडी|वाहन|गाड़ी/.test(s))
      return (
        (d
          ? t("Available meal slots", "उपलब्ध जगह", "उपलब्ध जागा") +
            " · " +
            context.capacity +
            "\n"
          : "") +
        t(
          "Open Manage vehicles. Add or select a vehicle and set meals per trip, cost per km and container.",
          "वाहन प्रबंधन में वाहन जोड़ें और क्षमता व खर्च भरें।",
          "वाहने व्यवस्थापनात वाहन जोडा आणि क्षमता व खर्च भरा.",
        )
      );
    if (/budget|cost|money|₹|बजट|बजेट|खर्च/.test(s))
      return d
        ? t("Delivery cap", "डिलीवरी बजट", "वितरण बजेट") +
            " ₹" +
            context.deliveryBudget +
            " · " +
            t("Total budget", "कुल बजट", "एकूण बजेट") +
            " ₹" +
            d.operational_budget_inr +
            (p
              ? " · " +
                t("Planned transport", "परिवहन खर्च", "वाहतूक खर्च") +
                " ₹" +
                context.transport
              : "")
        : "Set the delivery and total budgets in step 3.";
    if (/temperature|cold|heat|delay|traffic|weather|तापमान|देरी/.test(s))
      return (
        (d ? t("Target", "लक्ष्य", "लक्ष्य") + " " + context.target + "°C. " : "") +
        (context.lowest != null
          ? t("Lowest estimate", "न्यूनतम अनुमान", "किमान अंदाज") +
            " " +
            Number(context.lowest).toFixed(1) +
            "°C. "
          : "") +
        t(
          "Use Traffic delay to simulate a delay. Measure actual temperatures before serving.",
          "देरी का अनुमान देखें। परोसने से पहले तापमान मापें।",
          "विलंबाचा अंदाज पहा. वाढण्यापूर्वी तापमान मोजा.",
        )
      );
    if (/cedar|hold|blocked|dispatch|approval/.test(s))
      return t(
        "Recalculate after editing. Cedar checks that every stop is served, estimated arrivals meet the temperature target and transport stays within budget.",
        "फिर गणना करें। सभी पड़ाव, तापमान और बजट जाँचें।",
        "पुन्हा गणना करा. सर्व थांबे, तापमान आणि बजेट तपासा.",
      );
    if (/meal|plan|delivery|deliver|start|route|use|भोजन|योजना|डबे/.test(s))
      return (
        (p
          ? context.assigned +
            " / " +
            context.requested +
            " " +
            t("meals assigned", "भोजन आवंटित", "डब्यांचे वाटप") +
            ". "
          : "") +
        t(
          "Choose Plan a delivery. Check meals and stops, select vehicles, set your budget and tap Find my plan.",
          "डिलीवरी की योजना खोलें। भोजन, पड़ाव, वाहन और बजट भरें।",
          "वितरणाचे नियोजन उघडा. डबे, थांबे, वाहने आणि बजेट भरा.",
        )
      );
    return "";
  }
  const intro = t(
    "Ask me about signing in, planning deliveries, vehicle capacity, the 15 km limit, costs or temperature.",
    "लॉग इन, डिलीवरी, वाहन, 15 किमी सीमा, खर्च या तापमान के बारे में पूछें।",
    "लॉग इन, वितरण, वाहने, 15 किमी मर्यादा, खर्च किंवा तापमान विचारा.",
  );
  async function send(e) {
    e.preventDefault();
    if (busy || !q.trim()) return;
    const input = q.trim(),
      history = [...log.slice(-38), { role: "user", content: input }];
    L(history);
    Q("");
    let answer = guide(input);
    if (!answer && ai) {
      B(true);
      const c = new AbortController();
      ctrl.current = c;
      const timer = setTimeout(() => c.abort(), 30000);
      let session;
      try {
        session = await window.LanguageModel.create({ signal: c.signal });
        answer = await session.prompt(
          "You are AnnaMitra. Give a concise answer. You cannot modify plans or approve dispatch. Answer in the user's language. " +
            JSON.stringify(history.slice(-5)),
          { signal: c.signal },
        );
      } catch {
        if (!c.signal.aborted) setAI(false);
      } finally {
        clearTimeout(timer);
        session?.destroy();
        B(false);
      }
    }
    L([...history, { role: "assistant", content: answer || intro }]);
  }
  return (
    <div
      className="helpWrap"
      onKeyDown={(e) => {
        if (e.key === "Escape") O(false);
      }}
    >
      {open ? (
        <section className="chat">
          <div className="line">
            <b>AnnaMitra · {ai ? "Browser AI" : "Planner help"}</b>
            <button aria-label="Close chat" onClick={() => O(false)}>
              <X size={18} />
            </button>
          </div>
          <p>
            {ai
              ? "Check AI answers."
              : "Built-in replies · General chat requires an available on-device browser model."}{" "}
            Voice may use an online service.
          </p>
          <div className="messages" aria-live="polite">
            {!log.length && <div className="assistant">{intro}</div>}
            {log.map((m, i) => (
              <div className={m.role} key={i}>
                {m.content}
              </div>
            ))}
            {busy && <p>…</p>}
            <div ref={end} />
          </div>
          <form onSubmit={send}>
            <textarea
              autoFocus
              aria-label="Chat message"
              maxLength={650}
              placeholder={t(
                "Type your question…",
                "अपना सवाल लिखें…",
                "प्रश्न लिहा…",
              )}
              value={q}
              onChange={(e) => Q(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                )
                  send(e);
              }}
            />
            <div className="line">
              <Voice l={l} onText={Q} />
              {busy ? (
                <button type="button" onClick={() => ctrl.current?.abort()}>
                  Stop
                </button>
              ) : (
                <button type="button" onClick={() => L([])}>
                  {t("Clear", "हटाएँ", "पुसा")}
                </button>
              )}
              <button disabled={busy || !q.trim()} aria-label="Send">
                <Send size={17} />
              </button>
            </div>
          </form>
        </section>
      ) : (
        <button
          type="button"
          aria-label="Open AnnaMitra assistant"
          className="bubble"
          onClick={() => O(true)}
        >
          <Bot size={25} strokeWidth={2.2} />
          AnnaMitra
        </button>
      )}
    </div>
  );
}
