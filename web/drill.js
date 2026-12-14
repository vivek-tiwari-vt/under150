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
      box.innerHTML = `<section class="panel" aria-labelledby="drill-h"><h2 id="drill-h" style="font-size:1.4rem">Drill: before and after</h2>
        <p><b>First try:</b> ${x.before_ms == null ? "missed" : `${fmt(x.before_ms)}, ${secs(x.before_ms - cue)} after the cue`}.
        <b>This drill:</b> ${x.after_ms == null ? "not heard" : `${fmt(x.after_ms)}, ${secs(x.after_ms - cue)} after the cue`}.</p>
        <p><a class="btn" href="/drill.html?of=${encodeURIComponent(x.parent_id)}">Retry it again</a>
        <a href="/report.html?id=${encodeURIComponent(x.parent_id)}">Back to the full call</a></p></section>`;
      box.hidden = false;
      return;
    }
    const m = d.drill_moment;
    if (!m) { box.hidden = true; return; }
    box.innerHTML = `<section class="panel" aria-labelledby="drill-h"><h2 id="drill-h" style="font-size:1.4rem">Retry this moment</h2>
      <p>${m.cue_line ? `The caller said <q>${esc(m.cue_line)}</q> at <time>${fmt(m.cue_t_ms)}</time>.` : "This one starts from the top of the call."}
      ${m.before_ms == null ? "You never got to the next step." : `You got there at <time>${fmt(m.before_ms)}</time>.`}</p>
      ${m.protocol_line_id ? `<p class="cite"><b>Protocol line ${esc(m.protocol_line_id)}</b> "${esc(m.quoted_line)}"</p>` : ""}
      <p><a class="btn" href="/drill.html?of=${encodeURIComponent(d.call_id)}">Retry this moment</a></p></section>`;
    box.hidden = false;
  }

  /** drill.html */
  async function console_() {
    const of = new URLSearchParams(location.search).get("of");
    const log = $("log"), form = $("say"), input = $("line"), status = $("status");
    const add = (who, text) => { const p = document.createElement("p"); p.innerHTML = `<b>${esc(who)}:</b> ${esc(text)}`; log.append(p); };
    if (!of) { status.textContent = "No call picked. Open a report and choose Retry this moment."; return; }
    let st;
    try { st = await post("/api/sim/start", { drill_of: of }); } catch (e) { status.textContent = `Can't start this drill: ${e.message}.`; return; }
    const m = st.drill, t0 = performance.now();
    add(st.caller.name, m.cue_line || "(The call starts over from the top.)");
    form.hidden = false; input.focus();
    form.onsubmit = async (e) => {
      e.preventDefault();
      const text = input.value.trim(); if (!text) return;
      input.value = ""; add("You", text);
      try {
        const r = await post("/api/sim/turn", { session_id: st.session_id, text, t_ms: Math.round(performance.now() - t0) });
        if (r.caller) add(st.caller.name, r.caller);
        if (r.ended) return finish();
        if (r.drill_done) status.textContent = "That was the step. End the drill to see your before and after.";
      } catch (err) { status.textContent = `That line didn't go through: ${err.message}.`; }
    };
    $("end").onclick = finish;
    async function finish() {
      form.hidden = true;
      // The step shows only now: naming it up front would make the decision for the trainee.
      $("target").textContent = m.step ? `${m.step}: ${m.quoted_line}` : m.target.replace(/_/g, " ");
      $("cite").textContent = m.protocol_line_id ? `Protocol line ${m.protocol_line_id}` : "";
      $("step").hidden = false;
      try {
        const r = await post("/api/sim/end", { session_id: st.session_id, t_ms: Math.round(performance.now() - t0) });
        status.innerHTML = r.report_id ? `${esc(r.debrief)} <a href="/report.html?id=${encodeURIComponent(r.report_id)}">See the drill report</a>.`
          : "The drill stopped.";
      } catch (err) { status.textContent = `Couldn't end the drill: ${err.message}.`; }
    }
  }

  if (document.body.dataset.page === "drill") console_();
  return { offer };
})();
