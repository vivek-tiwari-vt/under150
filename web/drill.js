/*
 * Drill the miss. Two uses, no framework:
 *  - On the report page, U150Drill.offer(report) shows "Retry this moment" (or, on a drill's own report,
 *    the before and after times). Hooked from report.js with one line.
 *  - On drill.html, a text practice console that restarts the call at the cue, on the real engine:
 *    POST /api/sim/start {drill_of}, /api/sim/turn per line, /api/sim/end. The clock starts when the cue shows;
 *    the server adds the cue time so before and after share one clock.
 */
const U150Drill = (() => {
  const $ = (id) => document.getElementById(id);
  const fmt = U150.fmt, esc = U150.esc;
  const secs = (ms) => `${Math.floor(ms / 1000)} s`;   // floor, like the debrief text
  const post = async (url, body) => {
    const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || r.status);
    return d;
  };

  /** Report page hook: the first slip of this call, or a drill's before and after. */
  function offer(d) {
    const box = $("drill-offer");
    if (!box) return;
    if (d.drill) {
      const times = $("t-rec")?.closest("section");
      if (times) times.hidden = true;   // a drill scores one step; the full-call timers would read "not completed"
      const x = d.drill, cue = x.cue_t_ms ?? 0;
      box.innerHTML = `<section class="panel" aria-labelledby="drill-h"><h2 id="drill-h">Drill: before and after</h2>
        <p><b>First try:</b> ${x.before_ms == null ? "missed" : `${fmt(x.before_ms)}, ${secs(x.before_ms - cue)} after the cue`}.
        <b>This drill:</b> ${x.after_ms == null ? "not heard" : `${fmt(x.after_ms)}, ${secs(x.after_ms - cue)} after the cue`}.</p>
        <p class="actions"><a class="btn" href="/drill.html?of=${encodeURIComponent(x.parent_id)}">Try it again</a>
        <a class="btn" href="/report.html?id=${encodeURIComponent(x.parent_id)}">Back to the full call</a></p></section>`;
      box.hidden = false;
      return;
    }
    const m = d.drill_moment;
    if (!m) { box.hidden = true; return; }
    box.innerHTML = `<section class="panel" aria-labelledby="drill-h"><h2 id="drill-h">Retry this moment</h2>
      <p>${m.cue_line ? `The caller said <q>${esc(m.cue_line)}</q> at <time>${fmt(m.cue_t_ms)}</time>.` : "This one starts from the top of the call."}
      ${m.before_ms == null ? (m.protocol_line_id ? "You never got to this card line:" : "You never got to the next step.")
        : `You got to ${m.protocol_line_id ? "this card line" : "it"} at <time>${fmt(m.before_ms)}</time>${m.protocol_line_id ? ":" : "."}`}</p>
      ${m.protocol_line_id ? `<p class="cite"><b>Protocol line ${esc(m.protocol_line_id)}</b> \u201c${esc(m.quoted_line)}\u201d</p>` : ""}
      <p><a class="btn" href="/drill.html?of=${encodeURIComponent(d.call_id)}">Retry this moment</a></p></section>`;
    box.hidden = false;
  }

  /** drill.html */
  async function console_() {
    const of = new URLSearchParams(location.search).get("of");
    const log = $("log"), form = $("say"), input = $("line"), status = $("status");
    const add = (who, text, cls = "") => {
      const p = document.createElement("p");
      p.className = `line ${cls}`;
      p.innerHTML = `<span class="who">${esc(who)}</span>${esc(text)}`;
      log.append(p); log.scrollTop = log.scrollHeight;
    };
    // No drill to run: drop the empty clock and transcript so the message and "Take a full call" are all that's left.
    const fail = (msg) => { document.querySelector(".drill-clock").hidden = true; log.closest("section").hidden = true; status.textContent = msg; };
    if (!of) return fail("No call picked. Open a report and choose Retry this moment.");
    let st;
    try { st = await post("/api/sim/start", { drill_of: of }); }
    catch (e) { return fail(`Can't start this drill: ${e.message}. Open a report and choose Retry this moment.`); }
    const m = st.drill, t0 = performance.now(), cue = m.cue_t_ms ?? 0;
    // Only the cardiac steps have a 1:30 or 2:30 line; other drills keep a grey clock.
    const timed = m.target === "recognized_arrest" || U150.COMPRESSION.has(m.target);
    document.querySelector(".drill-clock").classList.toggle("untimed", !timed);
    const at = (ms) => `${(Math.min(ms, 180000) / 1800).toFixed(3)}%`;
    const tick = () => {
      const ms = cue + performance.now() - t0;
      $("dclock").textContent = fmt(ms);
      $("dclock").classList.toggle("past90", timed && ms >= U150.T90 && ms < U150.T150);
      $("dclock").classList.toggle("past150", timed && ms >= U150.T150);
      const k = Math.min(ms, 180000) / 180000;
      $("dfill").style.setProperty("--k", k); $("ddot").style.setProperty("--k", k);
    };
    if (m.before_ms != null) { $("dfirst").style.setProperty("--at", at(m.before_ms)); $("dfirst").hidden = false; }
    $("dsub").textContent = m.before_ms == null ? "First try: never got there." : `First try: ${fmt(m.before_ms)} (the light mark).`;
    tick(); const timer = setInterval(tick, 250);
    add(st.caller.name, m.cue_line || "(The call starts over from the top.)");
    form.hidden = false; input.focus();
    form.onsubmit = async (e) => {
      e.preventDefault();
      const text = input.value.trim(); if (!text) return;
      input.value = ""; add("You", text, "trainee");
      try {
        const r = await post("/api/sim/turn", { session_id: st.session_id, text, t_ms: Math.round(performance.now() - t0) });
        const line = r.replaced && r.stored ? r.stored : r.caller;   // a replaced turn shows the stored fallback, as the report does
        if (line) add(st.caller.name, line);
        if (r.ended) return finish();
        if (r.drill_done) {
          clearInterval(timer);   // the clock stops where the step was heard
          status.textContent = "That was the step. End the drill to see your before and after.";
        }
      } catch (err) { status.textContent = `That line didn't go through: ${err.message}.`; }
    };
    $("end").onclick = finish;
    async function finish() {
      clearInterval(timer);
      form.hidden = true;
      // The step shows only now: naming it up front would make the decision for the trainee.
      $("target").textContent = m.step ? `${m.step}: \u201c${m.quoted_line}\u201d` : m.target.replace(/_/g, " ");
      $("cite").textContent = m.protocol_line_id ? `Protocol line ${m.protocol_line_id}` : "";
      $("step").hidden = false;
      try {
        const r = await post("/api/sim/end", { session_id: st.session_id, t_ms: Math.round(performance.now() - t0) });
        status.innerHTML = r.report_id ? `${esc(r.debrief)} <a href="/report.html?id=${encodeURIComponent(r.report_id)}">See the drill report</a>.`
          : "The drill stopped.";
        (status.querySelector("a") || $("step")).focus();   // keyboard users land on the result, not the top of the page
      } catch (err) { status.textContent = `Couldn't end the drill: ${err.message}.`; }
    }
  }

  if (document.body.dataset.page === "drill") console_();
  return { offer };
})();
