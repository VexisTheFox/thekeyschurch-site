import { push, list, clean } from "../lib/store.js";
export default async function handler(req, res) {
  try {
    if (req.method === "GET") return res.status(200).json(await list("testimonies", 50));
    if (req.method === "POST") {
      const name = clean(req.body?.name, 40) || "Anonymous Believer";
      const text = clean(req.body?.text, 600);
      if (text.length < 3) return res.status(400).json({ error: "Testimony too short" });
      const item = { name, text, at: new Date().toISOString() };
      await push("testimonies", item);
      return res.status(201).json(item);
    }
    res.setHeader("Allow", "GET, POST"); res.status(405).end();
  } catch { res.status(500).json({ error: "Server error" }); }
}
