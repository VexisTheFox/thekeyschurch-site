const $ = (s) => document.querySelector(s);
const esc = (s) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
$("#yr").textContent = new Date().getFullYear();
$("#days").textContent = Math.floor((Date.now() - Date.UTC(2011, 6, 10)) / 864e5).toLocaleString();

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "Something went wrong");
  return j;
}

async function loadBelievers() { try { $("#believers").textContent = (await api("/api/join")).believers.toLocaleString(); } catch {} }
async function loadTestimonies() {
  try {
    const items = await api("/api/testimonies");
    $("#tList").innerHTML = items.length ? items.map((t) =>
      `<blockquote>${esc(t.text)}<cite>— ${esc(t.name)} · ${new Date(t.at).toLocaleDateString()}</cite></blockquote>`).join("")
      : "<p class='msg'>No testimonies yet. Be the first.</p>";
  } catch { $("#tList").innerHTML = ""; }
}

function bind(form, path, done) {
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = form.querySelector(".msg"), data = Object.fromEntries(new FormData(form));
    msg.textContent = "Transmitting…";
    try { const r = await api(path, data); form.reset(); msg.textContent = done(r); }
    catch (err) { msg.textContent = err.message; }
  });
}
bind($("#tForm"), "/api/testimonies", () => { loadTestimonies(); return "Received. Kies, Kies, Kies."; });
bind($("#jForm"), "/api/join", (r) => { $("#believers").textContent = r.believers.toLocaleString(); return "Welcome, believer."; });

loadBelievers(); loadTestimonies();
