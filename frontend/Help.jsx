import React, { useState, useRef, useEffect } from "react";
import { MessageCircle, Mic, Send, X } from "lucide-react";
import { model } from "./assistant";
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
export default function Help({ l, d, p, delay }) {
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
  async function send(e) {
    e.preventDefault();
    if (busy || !q.trim()) return;
    const msg = { role: "user", content: q.trim() },
      history = [...log, msg];
    L(history);
    Q("");
    B(true);
    const c = new AbortController();
    ctrl.current = c;
    const timer = setTimeout(() => c.abort(), 120000);
    try {
      const r = await fetch("http://127.0.0.1:11434/api/chat", {
        method: "POST",
        signal: c.signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          model,
          stream: true,
          options: { num_predict: 280, num_ctx: 2048, temperature: 0.25 },
          messages: [
            {
              role: "system",
              content:
                "You are AnnaMitra. Answer general questions and help with WarmMeal. Reply briefly in " +
                ["English", "Hindi", "Marathi"][l] +
                " or user language. Cannot perform actions, approve plans or see GPS. Home > Manage vehicles edits type, capacity and cost. Destinations edits orders. Plan a delivery > Continue > Find my plan. Cedar checks all stops, arrival target and delivery budget. Simulated data. Missing results require recalculation. Current inputs and results: " +
                JSON.stringify(context),
            },
            ...history
              .filter((m) => !m.failed)
              .slice(-6)
              .map(({ role, content }) => ({
                role,
                content: content.slice(0, 650),
              })),
          ],
        }),
      });
      if (!r.ok) throw Error();
      const reader = r.body.getReader(),
        dec = new TextDecoder();
      let rest = "",
        answer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        rest += dec.decode(value, { stream: true });
        const rows = rest.split("\n");
        rest = rows.pop();
        for (const row of rows) {
          if (!row.trim()) continue;
          const chunk = JSON.parse(row);
          if (chunk.error) throw Error();
          answer += chunk.message?.content || "";
        }
        if (answer) L([...history, { role: "assistant", content: answer }]);
      }
      if (!answer.trim()) throw Error();
    } catch {
      L([
        ...history,
        {
          role: "assistant",
          failed: true,
          content: t(
            "No response from Qwen. Open Ollama, check qwen2.5:1.5b and try again. The planner still works.",
            "Qwen से उत्तर नहीं मिला। Ollama जाँचें। प्लानर चालू है।",
            "Qwen कडून उत्तर आले नाही. Ollama तपासा. नियोजन सुरू आहे.",
          ),
        },
      ]);
    } finally {
      clearTimeout(timer);
      B(false);
    }
  }
  return (
    <div className="helpWrap">
      {open ? (
        <section className="chat">
          <div className="line">
            <b>AnnaMitra · Qwen</b>
            <button aria-label="Close chat" onClick={() => O(false)}>
              <X size={18} />
            </button>
          </div>
          <p>
            {t(
              "Ask anything. Check AI answers. Voice may use your browser’s online service.",
              "कुछ भी पूछें। उत्तर जाँचें। आवाज़ के लिए इंटरनेट लग सकता है।",
              "काहीही विचारा. उत्तर तपासा. आवाजासाठी इंटरनेट लागू शकते.",
            )}
          </p>
          <div className="messages" aria-live="polite">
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
        <button className="bubble" onClick={() => O(true)}>
          <MessageCircle size={20} />
          AnnaMitra
        </button>
      )}
    </div>
  );
}
