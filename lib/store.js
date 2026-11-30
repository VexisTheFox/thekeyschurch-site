// Upstash Redis via REST (Vercel Marketplace). Falls back to in-memory for local dev.
const URL_ = process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL;
const TOKEN = process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN;
const mem = new Map();
async function cmd(...args) {
  const r = await fetch(URL_, { method: "POST", headers: { Authorization: `Bearer ${TOKEN}` }, body: JSON.stringify(args) });
  if (!r.ok) throw new Error("store error");
  return (await r.json()).result;
}
export async function push(key, value, max = 500) {
  if (!URL_) { const a = mem.get(key) || []; a.unshift(value); mem.set(key, a.slice(0, max)); return; }
  await cmd("LPUSH", key, JSON.stringify(value)); await cmd("LTRIM", key, 0, max - 1);
}
export async function list(key, n = 50) {
  if (!URL_) return (mem.get(key) || []).slice(0, n);
  return (await cmd("LRANGE", key, 0, n - 1)).map((s) => JSON.parse(s));
}
export async function incr(key) {
  if (!URL_) { const v = (mem.get(key) || 0) + 1; mem.set(key, v); return v; }
  return cmd("INCR", key);
}
export async function get(key) { return URL_ ? Number(await cmd("GET", key)) || 0 : mem.get(key) || 0; }
export const clean = (s, n) => String(s ?? "").replace(/[<>]/g, "").trim().slice(0, n);
