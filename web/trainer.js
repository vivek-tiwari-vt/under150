/* Trainer view: POST /api/trainer {access_code}. Each section shows its rows and the query behind them. */
(() => {
  const $ = (id) => document.getElementById(id);
  const fmt = U150.fmt, esc = U150.esc;
  const KIND = { dial_in: "Phone, dialed in", ring_me: "Phone, Ring me", browser: "Browser call", harness: "Harness bot",
    simulator: "Simulator", drill: "Drill" };
  const how = (q) => `<details class="tv-how"><summary>How this is counted</summary><pre class="tv-sql">${esc(q.sql || q.source)}${
    q.params && q.params.length ? `\n\nparams: ${esc(JSON.stringify(q.params))}` : ""}</pre></details>`;
  const table = (head, rows) => rows.length ? `<div class="tv-scroll"><table class="tv-table"><thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td data-label="${head[i]}">${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : "";
  const share = (n, of) => `${n} of ${of}${of ? ` (${Math.round((100 * n) / of)}%)` : ""}`;
  // A time on the same 0:00 to 3:00 bar as the console and report; an unreached time is a dash, no bar.
  const t = (ms) => ms == null ? fmt(ms) : `<span class="num">${fmt(ms)}</span> <span class="range mini" aria-hidden="true"><span class="fill"
    style="--k:${Math.min(ms, 180000) / 180000}"></span><span class="mark m90" style="--at:50%"></span><span class="mark m150" style="--at:83.333%"></span></span>`;
  const who = (t) => (t ? `<span class="mono">${esc(t.slice(0, 10))}…</span>` : '<span class="dim">no trainee id</span>');

  function render(d, titles = {}) {
    // Only cardiac calls are timed: a choking or stroke call says so instead of a blank time that reads as a miss.
    const when = (r, ms) => { const type = titles[r.scenario_id]?.call_type;
      return ms != null ? t(ms) : !type ? fmt(ms) : `<span class="dim">${type === "cardiac_arrest" ? "not reached" : "not timed"}</span>`; };
    $("rates").innerHTML = (table(["Calls", "Recognized by 1:30", "Instructions by 2:30"],
      d.rates.rows.map((r) => [esc(KIND[r.kind] || r.kind) + ` <span class="dim">(${r.calls})</span>`,
        share(r.recognized_by_90s, r.calls), share(r.compressions_by_150s, r.calls)]))
      || '<p class="empty">No scored cardiac calls yet. Each cardiac practice call counts here once the trainee hangs up.</p>') + how(d.rates);
    $("missed").innerHTML = (table(["Card line", "Missed"], d.missed_lines.rows.map((r) =>
      [`<b>Protocol line ${esc(r.protocol_line_id)}</b> \u201c${esc(r.quoted_line)}\u201d`, String(r.times)]))
      || '<p class="empty">No missed lines yet.</p>') + how(d.missed_lines);
    $("weak").innerHTML = (table(["Trainee", "Weakest trap"], d.weakest.rows.map((r) =>
      [who(r.trainee_id), r.weakest_trap ? esc(r.weakest_trap.replace(/_/g, " ")) : '<span class="dim">none missed</span>']))
      || '<p class="empty">No trainee ids yet. Only phone calls carry one (a salted hash of the number); simulator calls never do.</p>')
      + how(d.weakest);
    $("recent").innerHTML = (table(["When (UTC)", "Trainee", "Scenario", "Kind", "Recognition", "Instructions", "Report"],
      d.recent.rows.map((r) => [esc(r.started_at), who(r.trainee_id), `<span class="sc">${esc(titles[r.scenario_id]?.title || r.scenario_id)}</span>`, esc(KIND[r.kind] || r.kind),
        when(r, r.recognition_ms), when(r, r.first_compression_ms),
        ["failed", "no_speech"].includes(r.end_reason) ? `<span class="dim">${esc(r.end_reason.replace("_", " "))}</span>`
          : `<a href="/report.html?id=${encodeURIComponent(r.id)}">Open</a>`]))
      || '<p class="empty">No calls yet. <a href="/practice.html">Take a practice call</a> and it shows here when you hang up.</p>') + how(d.recent);
    $("view").hidden = false;
    // a table still wider than the screen scrolls on its own: make that box reachable by keyboard
    document.querySelectorAll(".tv-scroll").forEach((s) => {
      if (s.scrollWidth > s.clientWidth) Object.assign(s, { tabIndex: 0 }).setAttribute("aria-label", "Table, scrolls sideways");
    });
  }

  $("gate").onsubmit = async (e) => {
    e.preventDefault();
    const st = $("gate-status");
    st.textContent = "Loading…"; st.className = "status";   // a retry after a wrong code is not red
    try {
      const r = await fetch("/api/trainer", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_code: $("code").value }) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || r.status);
      // titles, not ids: "Witnessed collapse…" reads better than s1_gasping_bed; the id stays if the list fails
      const titles = Object.fromEntries((await U150.scenarios().catch(() => [])).map((s) => [s.id, s]));
      st.textContent = ""; $("gate").hidden = true; $("gate-preview").hidden = true; render(d, titles);
      $("rates-h").focus();   // the button that had focus is gone; land keyboard users on the first table
    } catch (err) {
      const wait = /wait (\d+) s/.exec(err.message)?.[1];   // the gate slows down repeated wrong codes
      st.textContent = wait ? `Too many wrong codes. Wait ${wait} seconds, then try again.` : `Can't open the trainer view: ${err.message}.`;
      st.classList.add("err");
    }
  };
})();
