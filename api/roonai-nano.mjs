import prepared from "../tools/roonai/prepared.json" with { type: "json" };

// The client can request one fixed case only. Never accept user text or provider overrides.
const model = "mistral/mistral-5-nano";
const origin = "https://ai-gateway.vercel.sh/v1";
const memo = new Map();
let checked,
  active = 0;
async function allowance(headers) {
  if (checked && Date.now() < checked.until) return checked.state;
  const result = await fetch(origin + "/credits", {
    headers,
    signal: AbortSignal.timeout(6000),
  });
  let state = "unavailable";
  if (result.ok) {
    const info = await result.json();
    const balance = Number(info.balance),
      used = Number(info.total_used);
    // Demo guard, not a replacement for Vercel billing controls. Do not use after a paid upgrade.
    if (
      info.balance != null &&
      info.total_used != null &&
      balance >= 0.005 &&
      balance <= 5 &&
      used >= 0 &&
      used < 0.05 &&
      balance + used <= 5.00001 &&
      !info.token_pass
    )
      state = "available";
  } else await result.body?.cancel();
  checked = { state, until: Date.now() + 30000 };
  return state;
}
async function generate(key, headers) {
  const start = Date.now();
  const response = await fetch(origin + "/chat/completions", {
    method: "POST",
    headers: { ...headers, "Content-Type": "application/json" },
    signal: AbortSignal.timeout(30000),
    body: JSON.stringify({
      model,
      messages: [{ role: "user", content: prepared.prompts[key] }],
      max_tokens: 1024,
      reasoning_effort: "low",
      stream: false,
    }),
  });
  if (!response.ok) {
    await response.body?.cancel();
    if ([402, 403, 429].includes(response.status))
      checked = { state: "unavailable", until: Date.now() + 120000 };
    return {
      status: response.status === 429 ? 429 : 503,
      body: { error: "gateway_unavailable" },
    };
  }
  const result = await response.json(),
    choice = result.choices?.[0],
    text = choice?.message?.content;
  if (
    ![
      "mistral-5-nano",
      "mistral-5-0-nano",
      model,
      "mistral/mistral-5-0-nano",
    ].includes(result.model) ||
    choice?.finish_reason !== "stop" ||
    typeof text !== "string" ||
    !text.trim()
  )
    return { status: 502, body: { error: "invalid_completion" } };
  const u = result.usage;
  const estimated =
    Number.isFinite(u?.prompt_tokens) && Number.isFinite(u?.completion_tokens)
      ? (u.prompt_tokens * 0.105 + u.completion_tokens * 0.3) / 1e6
      : undefined;
  return {
    status: 200,
    body: {
      model,
      reportedModel: result.model,
      text: text.trim(),
      ms: Date.now() - start,
      tokens: u?.total_tokens,
      estimated,
      at: new Date().toISOString(),
    },
  };
}
export default async function handler(req, res) {
  const send = (status, obj) => {
    res.statusCode = status;
    res.setHeader("Content-Type", "application/json");
    res.setHeader("Cache-Control", "no-store");
    res.end(JSON.stringify(obj));
  };
  if (!["GET", "POST"].includes(req.method))
    return send(405, { error: "method" });
  const probe = req.method === "GET";
  let key;
  if (!probe) {
    if (
      !req.headers["content-type"]?.startsWith("application/json") ||
      Number(req.headers["content-length"]) > 160
    )
      return send(400, { error: "invalid_request" });
    if (
      req.headers.origin &&
      req.headers.origin !== "https://" + req.headers.host
    )
      return send(403, { error: "origin" });
    let body = req.body;
    try {
      if (typeof body === "string") body = JSON.parse(body);
    } catch {
      return send(400, { error: "json" });
    }
    key = body?.scenario;
    if (
      typeof key !== "string" ||
      !Object.hasOwn(prepared.prompts, key) ||
      Object.keys(body).length !== 1
    )
      return send(400, { error: "unknown_scenario" });
  }
  const token =
    process.env.VERCEL_OIDC_TOKEN ||
    (process.env.VERCEL === "1" && req.headers["x-vercel-oidc-token"]);
  const unavailable = () => send(probe ? 200 : 503, { available: false });
  if (!token || process.env.ROONAI_NANO_DISABLED === "1") return unavailable();
  try {
    const headers = { Authorization: "Bearer " + token };
    if ((await allowance(headers)) !== "available") return unavailable();
    if (probe) return send(200, { available: true });
    let job = memo.get(key);
    if (!job) {
      if (active >= 2) return send(429, { error: "busy" });
      active++;
      job = generate(key, headers).finally(() => {
        active--;
        checked = undefined;
      });
      memo.set(key, job);
    }
    const result = await job;
    if (result.status !== 200) memo.delete(key);
    send(result.status, result.body);
  } catch {
    if (key) memo.delete(key);
    return unavailable();
  }
}
