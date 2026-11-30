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

// Share
const SITE = "https://thekeyschurch.site/", MSG = "Kies. Kies. Kies. We know what happened on Europa. #Odyssey9";
const u = encodeURIComponent(SITE), m = encodeURIComponent(MSG);
const links = { x: `https://x.com/intent/post?text=${m}&url=${u}`, fb: `https://www.facebook.com/sharer/sharer.php?u=${u}`,
  wa: `https://wa.me/?text=${m}%20${u}`, rd: `https://www.reddit.com/submit?url=${u}&title=${m}` };
document.querySelectorAll("[data-s]").forEach((a) => (a.href = links[a.dataset.s]));
$("#copyBtn").onclick = async () => { await navigator.clipboard.writeText(SITE); $("#copyBtn").textContent = "Copied!"; };
$("#shareBtn").onclick = async () => {
  try {
    const f = new File([await (await fetch("/media/promo.mp4")).blob()], "thekeyschurch-promo.mp4", { type: "video/mp4" });
    if (navigator.canShare?.({ files: [f] })) return await navigator.share({ files: [f], title: "The Keys Church", text: `${MSG} ${SITE}` });
    if (navigator.share) return await navigator.share({ title: "The Keys Church", text: MSG, url: SITE });
  } catch (e) { if (e.name === "AbortError") return; }
  $("#copyBtn").click();
};
