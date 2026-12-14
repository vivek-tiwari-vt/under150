// Landing page: hero dial, practice library, pipeline, ring-me form.

/* ---- Hero dial: one revolution = 180 s. Sweeps at 12x to 150 s, holds, repeats. ---- */
(function dial() {
  const C = 200, R = 160, FULL = 180;
  const ang = (s) => (s / FULL) * 2 * Math.PI - Math.PI / 2;
  const pt = (s, r) => [C + r * Math.cos(ang(s)), C + r * Math.sin(ang(s))];
  const arc = (a, b, r) => {
    const [x1, y1] = pt(a, r), [x2, y2] = pt(b, r);
    return `M${x1} ${y1} A${r} ${r} 0 ${b - a > FULL / 2 ? 1 : 0} 1 ${x2} ${y2}`;
  };
  const ns = "http://www.w3.org/2000/svg";
  const g = document.getElementById("ticks");
  for (let s = 0; s < FULL; s += 5) {
    const major = s % 30 === 0;
    const [x1, y1] = pt(s, major ? 140 : 148), [x2, y2] = pt(s, 158);
    const l = document.createElementNS(ns, "line");
    Object.entries({ x1, y1, x2, y2, class: major ? "tick major" : "tick", "stroke-width": major ? 2 : 1 }).forEach(([k, v]) => l.setAttribute(k, v));
    g.append(l);
    if (major && s !== 90 && s !== 150) {
      const [tx, ty] = pt(s, 122), t = document.createElementNS(ns, "text");
      Object.entries({ x: tx, y: ty + 4, class: "num", "text-anchor": "middle" }).forEach(([k, v]) => t.setAttribute(k, v));
      t.textContent = U150.fmt(s * 1000);
      g.append(t);
    }
  }
  for (const [s, cls, txt] of [[90, "90", "1:30 recognize"], [150, "150", "2:30 compress"]]) {
    const [x1, y1] = pt(s, 132), [x2, y2] = pt(s, 172);
    const l = document.createElementNS(ns, "line");
    Object.entries({ x1, y1, x2, y2, class: `mark${cls}` }).forEach(([k, v]) => l.setAttribute(k, v));
    g.append(l);
    const [tx, ty] = pt(s, s === 90 ? 108 : 104), t = document.createElementNS(ns, "text");
    Object.entries({ x: tx, y: ty + 4, class: `lbl${cls}`, "text-anchor": "middle" }).forEach(([k, v]) => t.setAttribute(k, v));
    t.textContent = txt;
    g.append(t);
  }
  document.getElementById("arc90").setAttribute("d", arc(90, 150, 168));
  document.getElementById("arc150").setAttribute("d", arc(150, 179.5, 168));

  const hand = document.getElementById("hand"), out = document.getElementById("readout"), sub = document.getElementById("readsub");
  const set = (s) => {
    hand.style.transform = `rotate(${(s / FULL) * 360}deg)`;
    out.textContent = U150.fmt(s * 1000);
    out.style.fill = s >= 150 ? "var(--red)" : s >= 90 ? "var(--amber)" : "var(--ink)";
  };
  if (U150.reducedMotion()) { set(150); sub.textContent = "The first compression target, 2:30 after you answer."; return; }
  sub.textContent = "From the moment you answer. Shown at 12x speed.";
  const SPEED = 12, HOLD = 2600, END = 150;
  let start = null;
  const tick = (now) => {
    if (start === null) start = now;
    const s = Math.min(END, ((now - start) / 1000) * SPEED);
    set(s);
    if (s >= END && now - start > (END / SPEED) * 1000 + HOLD) start = now;
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})();

(async function library() {
  const list = document.getElementById("lib"), filters = document.getElementById("filters");
  let items;
  try { items = await U150.getJSON("/api/scenarios"); } catch (e) {
    list.innerHTML = '<li class="empty">The scenario list did not load. Check that the server is running, then reload this page.</li>';
    return;
  }
  const order = Object.keys(U150.TYPES);
  items.sort((a, b) => order.indexOf(a.call_type) - order.indexOf(b.call_type) || a.id.localeCompare(b.id));
  const card = (s) => {
    const t = U150.TYPES[s.call_type] || { label: s.call_type, color: "#97a3bb", kind: "" };
    return `<li><article class="panel scard${s.call_type === "cardiac_arrest" ? " scored" : ""}" style="--type:${t.color}">
      <span class="type">${U150.esc(t.label)}. ${U150.esc(t.kind)}</span>
      <h3>${U150.esc(s.title)}</h3>
      <p class="who">Caller: ${U150.esc(s.caller.name)}, ${U150.esc(s.caller.relation)}</p>
      <p class="tease">${U150.lockIcon}<span>${U150.esc(s.teaser)}</span></p>
      <a href="/practice.html?scenario=${encodeURIComponent(s.id)}">Practice this call<span class="visually-hidden">: ${U150.esc(s.title)}</span></a>
    </article></li>`;
  };
  const types = [...new Set(items.map((s) => s.call_type))];
  const render = (type) => {
    const shown = type ? items.filter((s) => s.call_type === type) : items;
    list.innerHTML = shown.map(card).join("");
    reveal();
  };
  filters.innerHTML = [`<button class="chip-btn" aria-pressed="true" data-t="">All ${items.length}</button>`]
    .concat(types.map((t) => `<button class="chip-btn" aria-pressed="false" data-t="${t}">${U150.esc((U150.TYPES[t] || { label: t }).label)} ${items.filter((s) => s.call_type === t).length}</button>`)).join("");
  filters.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    filters.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    render(b.dataset.t);
  });
  // Scroll-in: cards rise as the list enters view. Off under reduced motion (CSS also guards it).
  const reveal = () => {
    if (U150.reducedMotion() || !("IntersectionObserver" in window)) return;
    list.classList.add("anim");
    const io = new IntersectionObserver((es) => es.forEach((en) => {
      if (!en.isIntersecting) return;
      en.target.style.transitionDelay = `${(+en.target.dataset.i % 4) * 70}ms`;
      en.target.classList.add("in"); io.unobserve(en.target);
    }), { threshold: 0.15 });
    list.querySelectorAll("li").forEach((li, i) => { li.dataset.i = i; io.observe(li); });
  };
  render("");
})();

/* ---- Pipeline: the packet runs only while the diagram is on screen ---- */
(function pipeline() {
  const pipe = document.getElementById("pipe");
  if (!("IntersectionObserver" in window)) return pipe.classList.add("run");
  new IntersectionObserver(([en]) => pipe.classList.toggle("run", en.isIntersecting)).observe(pipe);
})();

/* ---- Ring me: POST /api/ring-me {to, access_code}; show the server's message ---- */
document.getElementById("ring-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.currentTarget, status = document.getElementById("ring-status"), btn = form.querySelector("button");
  const to = form.to.value.trim(), access_code = form.access_code.value.trim();
  const say = (msg, cls) => { status.textContent = msg; status.className = `status ${cls}`; };
  if (!to || !access_code) return say("Enter your number with country code and the access code.", "err");
  btn.disabled = true; say("Placing the call…", "");
  try {
    const r = await fetch("/api/ring-me", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ to, access_code }) });
    let body = {};
    try { body = await r.json(); } catch { /* non-JSON error page */ }
    if (r.ok && body.ok) say(body.message || "Calling you now. Answer and listen for the disclaimer.", "ok");
    else if (body.error || typeof body.detail === "string") say(body.error || body.detail, "err");
    else if (r.status === 403) say("That access code didn't work. Check it with the person running your session.", "err");
    else if (r.status === 429) say("Too many calls with this code. Wait ten minutes and try again.", "err");
    else say("Ring me isn't switched on for this server yet. Take a practice call in the browser instead.", "err");
  } catch {
    say("The server didn't answer. Check your connection, or take a practice call in the browser.", "err");
  } finally { btn.disabled = false; }
});
