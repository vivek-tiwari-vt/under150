/* Trainer view: POST /api/trainer {access_code}. Each section shows its rows and the query behind them. */
(() => {
  const $ = (id) => document.getElementById(id);
  const fmt = U150.fmt, esc = U150.esc;
  const KIND = { dial_in: "Phone, dialed in", ring_me: "Phone, Ring me", browser: "Browser call", harness: "Harness bot",
    simulator: "Simulator", drill: "Drill" };
  const how = (q) => `<details style="margin-top:.6rem"><summary>How this is counted</summary><pre class="tv-sql">${esc(q.sql || q.source)}${
    q.params && q.params.length ? `\n\nparams: ${esc(JSON.stringify(q.params))}` : ""}</pre></details>`;
  const table = (head, rows) => rows.length ? `<table class="tv-table"><thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>` : "";
  const share = (n, of) => `${n} of ${of}${of ? ` (${Math.round((100 * n) / of)}%)` : ""}`;
  const who = (t) => (t ? `<span class="mono">${esc(t.slice(0, 10))}…</span>` : '<span class="dim">no trainee id</span>');

  function render(d) {
    $("rates").innerHTML = (table(["Calls", "Recognized by 1:30", "Instructions by 2:30"],
      d.rates.rows.map((r) => [esc(KIND[r.kind] || r.kind) + ` <span class="dim">(${r.calls})</span>`,
        share(r.recognized_by_90s, r.calls), share(r.compressions_by_150s, r.calls)]))
      || '<p class="empty">No scored cardiac calls yet.</p>') + how(d.rates);
    $("missed").innerHTML = (table(["Card line", "Missed"], d.missed_lines.rows.map((r) =>
      [`<b>Protocol line ${esc(r.protocol_line_id)}</b> "${esc(r.quoted_line)}"`, String(r.times)]))
      || '<p class="empty">No missed lines yet.</p>') + how(d.missed_lines);
    $("weak").innerHTML = (table(["Trainee", "Weakest trap"], d.weakest.rows.map((r) =>
      [who(r.trainee_id), r.weakest_trap ? esc(r.weakest_trap.replace(/_/g, " ")) : '<span class="dim">none missed</span>']))
      || '<p class="empty">No trainee ids yet. Only phone calls carry one (a salted hash of the number); simulator calls never do.</p>')
      + how(d.weakest);
    $("recent").innerHTML = (table(["When (UTC)", "Trainee", "Scenario", "Kind", "Recognition", "Instructions", "Report"],
      d.recent.rows.map((r) => [esc(r.started_at), who(r.trainee_id), esc(r.scenario_id), esc(KIND[r.kind] || r.kind),
        fmt(r.recognition_ms), fmt(r.first_compression_ms),
        ["failed", "no_speech"].includes(r.end_reason) ? `<span class="dim">${esc(r.end_reason.replace("_", " "))}</span>`
          : `<a href="/report.html?id=${encodeURIComponent(r.id)}">Open</a>`]))
      || '<p class="empty">No calls yet.</p>') + how(d.recent);
    $("view").hidden = false;
  }

  $("gate").onsubmit = async (e) => {
    e.preventDefault();
    const st = $("gate-status");
    st.textContent = "Loading…";
    try {
      const r = await fetch("/api/trainer", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_code: $("code").value }) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || r.status);
      st.textContent = ""; $("gate").hidden = true; render(d);
    } catch (err) { st.textContent = `Can't open the trainer view: ${err.message}.`; }
  };
})();
