export const model = "qwen2.5:1.5b";
const url = "http://127.0.0.1:11434/api/";
export async function ready() {
  try {
    const r = await fetch(url + "tags", { signal: AbortSignal.timeout(2200) });
    return (await r.json()).models.some((m) => m.name === model);
  } catch {
    return false;
  }
}
export function clean(s) {
  return s
    .toLowerCase()
    .replace(/[०-९]/g, (x) => String("०१२३४५६७८९".indexOf(x)))
    .replace(/(\d),(?=\d{3}\b)/g, "$1")
    .trim();
}
export function quick(raw) {
  const s = clean(raw);
  const read = (re) => Number(s.match(re)?.[1] || 0);
  const meals = read(
    /(\d+)\s*(?:meal|plate|tiffin|portion|thali|dabbe|khane|खाने|जेवण|डबे|थाळ|थाली|प्लेट|मील|भोजन)/,
  );
  const vans = read(
    /(\d+)\s*(?:van|vehicle|bike|auto|car|scooter|truck|gaadi|gadi|गाड|गाड़|वाहन|वैन|व्हॅन)/,
  );
  const money =
    read(/(?:₹|rs\.?|inr)\s*(\d+)/) ||
    read(/(\d+)\s*(?:rupee|rupay|rs\b|रुप|बजट|बजेट)/) ||
    read(/(?:budget|limit|बजट|बजेट)\s*(\d+)/);
  const total = /total|overall|कुल|एकूण/.test(s);
  const travel =
    /delivery|transport|fuel|petrol|पेट्रोल|वाहतूक|डिलीवरी|प्रवास|डिलिव्हरी/.test(s);
  return {
    meals,
    vans,
    transport: travel && !total ? money : 0,
    total: total && !travel ? money : 0,
    unknown: !travel && !total ? money : 0,
  };
}
const fields = ["meals", "vans", "transport", "total", "unknown"];
export async function interpret(raw, online, limit = 3) {
  const s = clean(raw),
    nums = s.match(/\d+/g)?.map(Number) || [];
  if (
    !nums.length ||
    nums.some((v) => !v || v > 10000000) ||
    /[-−]\s*\d|\d\.\d|\d\s*(?:k\b|lakh|हजार)|\b(?:no|not|without|remove|cancel|less|more|only if|nahi)\b|नहीं|नाही/.test(
      s,
    )
  )
    throw Error(
      "Use positive whole numbers for absolute amounts. Try an example below.",
    );
  let parsed = quick(s),
    source = "Offline rules";
  const known = Object.values(parsed).filter(Boolean);
  if (online && known.length < nums.length && nums.length <= 4) {
    try {
      const r = await fetch(url + "chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: AbortSignal.timeout(100000),
        body: JSON.stringify({
          model,
          stream: false,
          format: {
            type: "array",
            items: { type: "string", enum: fields },
            minItems: nums.length,
            maxItems: nums.length,
          },
          options: {
            temperature: 0,
            num_thread: 4,
            num_ctx: 512,
            num_predict: 32,
          },
          messages: [
            {
              role: "user",
              content:
                "Label each number in order: meals, vans, transport, total or unknown. JSON array only. " +
                s,
            },
          ],
        }),
      });
      if (!r.ok) throw Error();
      const labels = JSON.parse((await r.json()).message.content);
      if (
        !Array.isArray(labels) ||
        labels.length !== nums.length ||
        !labels.every((k) => fields.includes(k))
      )
        throw Error();
      for (const [i, n] of nums.entries()) {
        const key = labels[i];
        if (!known.includes(n) && key !== "unknown" && !parsed[key])
          parsed[key] = n;
      }
      source = "Qwen · local + rules";
    } catch {
      source = "Model unavailable · offline rules";
    }
  }
  const used = Object.values(parsed).filter(Boolean);
  if (used.sort().join() !== nums.sort().join())
    throw Error(
      "I could not match every number. Use one amount per field, or enter it in the form.",
    );
  if (parsed.vans > limit || parsed.meals > 10000)
    throw Error(
      "Choose up to " +
        limit +
        " vans and 10,000 meals. Add vehicles in Manage vehicles first.",
    );
  return { ...parsed, source };
}
