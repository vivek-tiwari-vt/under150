// Landing page: the clock sweep, the practice library, the ring-me form.

/* ---- The clock: one sweep from 0:00 to 2:30 over 6 s, then it holds. Drawn at 2:30 under reduced motion. ---- */
(function clock() {
  const out = document.getElementById("readout"), fill = document.getElementById("fill"), dot = document.getElementById("dot");
  const FULL = 180, END = 150, SWEEP_MS = 6000;
  const set = (s) => {
    fill.style.setProperty("--k", s / FULL); dot.style.setProperty("--k", s / FULL);
    out.textContent = U150.fmt(s * 1000);
    out.classList.toggle("past90", s >= 90 && s < 150);
    out.classList.toggle("past150", s >= 150);
  };
  if (U150.reducedMotion()) return set(END);
  let start = null;
  const tick = (now) => {
    start ??= now;
    const k = Math.min(1, (now - start) / SWEEP_MS);
    set(Math.floor(k * END));
    if (k < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})();

/* ---- Library: grouped by call type, one row per scenario ---- */
(async function library() {
  const box = document.getElementById("lib");
  let items;
  try { items = await U150.scenarios(); } catch {
    box.innerHTML = '<p class="empty">The scenario list did not load. Check that the server is running, then reload this page.</p>';
    return;
  }
  const esc = U150.esc, types = [...new Set(items.map((s) => s.call_type))];
  // Ring me offers only what the phone line can run; the rest are named so nobody hunts for them.
  const phone = items.filter((s) => U150.phoneOk(s)), sim = items.filter((s) => !U150.phoneOk(s));
  document.getElementById("ring-scn").insertAdjacentHTML("beforeend", phone.map((s) => `<option value="${esc(s.id)}">${esc(s.title)}</option>`).join(""));
  const note = document.getElementById("ring-sim");
  note.textContent = sim.length ? `Simulator only, not on the phone: ${sim.map((s) => s.title).join("; ")}.` : "";
  note.hidden = !sim.length;
  box.innerHTML = types.map((type) => {
    const t = U150.TYPES[type] || { label: type, kind: "" }, rows = items.filter((s) => s.call_type === type);
    return `<div class="group"><h3 class="group-h">${esc(t.label)} <span>${esc(t.kind)}. ${rows.length} call${rows.length === 1 ? "" : "s"}</span></h3>
      <ul class="rows">${rows.map((s) => `<li><a href="/practice.html?scenario=${encodeURIComponent(s.id)}">
        <span class="t">${esc(s.title)}</span>
        <span class="who">Caller: ${esc(s.caller.name)}, ${esc(s.caller.relation)}. ${esc(s.teaser)}</span>
        <span class="go" aria-hidden="true">Practice</span></a></li>`).join("")}</ul></div>`;
  }).join("");
})();

/* ---- Ring me: POST /api/ring-me {to, access_code, scenario_id?}; show the server's message ---- */
document.getElementById("ring-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.currentTarget, status = document.getElementById("ring-status"), btn = form.querySelector("button");
  const to = form.to.value.trim(), access_code = form.access_code.value.trim(), scenario_id = form.scenario_id.value;
  const say = (msg, cls) => { status.textContent = msg; status.className = `status ${cls}`; };
  if (!to || !access_code) return say("Enter your number with country code and the access code.", "err");
  btn.disabled = true; say("Placing the call…", "");
  try {
    const r = await fetch("/api/ring-me", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ to, access_code, ...(scenario_id && { scenario_id }) }) });
    let body = {};
    try { body = await r.json(); } catch { /* non-JSON error page */ }
    if (r.ok && body.ok) say(body.message || "Calling you now. Answer and listen for the disclaimer.", "ok");
    else if (r.status === 403) say("That access code didn't work. Check it with the person running your session.", "err");
    else if (r.status === 429) say("Too many calls with this code. Wait ten minutes and try again.", "err");
    else if (body.error || typeof body.detail === "string") say(body.error || body.detail, "err");
    else say("Ring me isn't switched on for this server yet. Take a practice call in the browser instead.", "err");
  } catch {
    say("The server didn't answer. Check your connection, or take a practice call in the browser.", "err");
  } finally { btn.disabled = false; }
});
