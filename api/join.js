import { push, incr, get, clean } from "../lib/store.js";
export default async function handler(req, res) {
  try {
    if (req.method === "GET") return res.status(200).json({ believers: await get("believers") });
    if (req.method === "POST") {
      const name = clean(req.body?.name, 60), email = clean(req.body?.email, 120);
      if (!name || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return res.status(400).json({ error: "Name and valid email required" });
      await push("members", { name, email, at: new Date().toISOString() }, 100000);
      return res.status(201).json({ believers: await incr("believers") });
    }
    res.setHeader("Allow", "GET, POST"); res.status(405).end();
  } catch { res.status(500).json({ error: "Server error" }); }
}
