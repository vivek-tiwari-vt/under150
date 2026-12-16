// Card upload: POST /api/cards (CSV body) -> {card_id, lines, suggestions:[{event, line_id|null, score}]},
// then POST /api/cards/{id}/confirm {mapping: {line_id: event}}. Only confirmed lines are ever cited.
(() => {
  const $ = (id) => document.getElementById(id), esc = U150.esc;
  const CHECKS = {
    asked_address: "Asks the address",
    asked_callback: "Confirms a callback number",
    asked_conscious: "Asks if the patient is awake",
    asked_breathing_normally: "Asks if the patient is breathing normally",
    recognized_arrest: "Recognizes the arrest",
    instructed_floor: "Gets the patient flat on the floor",
    instructed_hands: "Hand position",
    instructed_push: "Push hard and fast",
    instructed_count: "Count out loud",
    instructed_continue: "Don't stop until help takes over",
    clock: "The time targets",
  };
  const say = (id, msg, cls = "") => { $(id).textContent = msg; $(id).className = `status ${cls}`; };
  let cardId = null;

  // Enough CSV for card rows: quoted fields, doubled quotes, commas and newlines inside quotes.
  function parseCsv(text) {
    const rows = [[]]; let f = "", q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) { if (c === '"' && text[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
      else if (c === '"') q = true;
      else if (c === ",") { rows.at(-1).push(f); f = ""; }
      else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; rows.at(-1).push(f); f = ""; rows.push([]); }
      else f += c;
    }
    rows.at(-1).push(f);
    const [head, ...body] = rows.filter((r) => r.some((x) => x.trim()));
    const col = (name) => (head || []).findIndex((h) => h.trim().replace(/^﻿/, "") === name);
    const id = col("line_id"), tx = col("text");
    return body.map((r) => ({ line_id: (r[id] || "").trim(), text: (r[tx] || "").trim() })).filter((l) => l.line_id);
  }

  $("use-example").addEventListener("click", async () => {
    try { $("card-csv").value = await (await fetch("/example-card.csv")).text(); } catch { return; }
    if (!$("card-name").value) $("card-name").value = "Example card (fictional)";
    $("card-csv").focus();
  });
  $("card-file").addEventListener("change", async (e) => {
    const f = e.target.files[0]; if (!f) return;
    $("card-csv").value = await f.text();
    if (!$("card-name").value) $("card-name").value = f.name.replace(/\.csv$/i, "").slice(0, 80);
  });

  $("up-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const csv = $("card-csv").value, name = $("card-name").value.trim() || "Uploaded card", btn = e.submitter || e.target.querySelector("button:not([type=button])");
    if (!csv.trim()) return say("up-status", "Choose a CSV file or paste your card first.", "err");
    btn.disabled = true; say("up-status", "Reading your card…");
    let body = {}, r;
    try {
      r = await fetch(`/api/cards?name=${encodeURIComponent(name)}`, { method: "POST", headers: { "Content-Type": "text/csv" }, body: csv });
      try { body = await r.json(); } catch { /* non-JSON error page */ }
    } catch { btn.disabled = false; return say("up-status", "The server didn't answer. Check your connection and try again.", "err"); }
    btn.disabled = false;
    // The server's parse error names model internals; a trainer needs the columns instead.
    if (r.status === 400 && /^not a protocol card/.test(body.error || "")) return say("up-status",
      "We couldn't read that as a card. The first row must be the headings line_id,step,text,event,source, and each line_id looks like L1 or CH2.", "err");
    if (!r.ok) return say("up-status", body.error ? `${body.error[0].toUpperCase()}${body.error.slice(1)}.` :
      r.status === 413 ? "That card is too big. The limit is 64 KB." : "Card upload isn't switched on for this server yet.", "err");
    cardId = body.card_id;
    say("up-status", `Read ${body.lines} line${body.lines === 1 ? "" : "s"}.`, "ok");
    const lines = parseCsv(csv);
    const opts = (pick) => `<option value="">No line</option>` + lines.map((l) =>
      `<option value="${esc(l.line_id)}"${l.line_id === pick ? " selected" : ""}>${esc(l.line_id)}: ${esc(l.text.slice(0, 90))}${l.text.length > 90 ? "…" : ""}</option>`).join("");
    // A line covers one check: the strongest match keeps a shared suggestion, the others start at "No line".
    const owner = {};
    [...body.suggestions].sort((a, b) => b.score - a.score).forEach((s) => { if (s.line_id && !(s.line_id in owner)) owner[s.line_id] = s.event; });
    $("map-rows").innerHTML = body.suggestions.map((s, i) => {
      const mine = s.line_id && owner[s.line_id] === s.event;
      return `<tr>
      <td><label for="m-${i}" style="color:var(--text);margin:0">${esc(CHECKS[s.event] || s.event.replace(/_/g, " "))}</label>
        <span class="sug">${!s.line_id ? "No match found" : mine ? `Suggested: ${esc(s.line_id)}` : `Closest: ${esc(s.line_id)}, already used for another check`}</span></td>
      <td><select id="m-${i}" data-event="${esc(s.event)}" aria-describedby="mt-${i}">${opts(mine ? s.line_id : "")}</select>
        <span class="sug full" id="mt-${i}"></span></td></tr>`;
    }).join("");
    // A dropdown cuts a long line off on a phone: the picked line's full wording sits under it.
    const full = (sel) => { $(`mt-${sel.id.slice(2)}`).textContent = lines.find((l) => l.line_id === sel.value)?.text || ""; };
    $("map-rows").querySelectorAll("select").forEach((sel) => { full(sel); sel.addEventListener("change", () => full(sel)); });
    $("map-step").hidden = false; $("done-step").hidden = true; say("map-status", "");
    $("map-h").focus();
  });

  $("map-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const mapping = {};
    for (const sel of $("map-rows").querySelectorAll("select")) {
      if (!sel.value) continue;
      if (mapping[sel.value]) { sel.focus(); return say("map-status", `Line ${sel.value} is picked for two checks. A line can cover one check.`, "err"); }
      mapping[sel.value] = sel.dataset.event;
    }
    if (!Object.keys(mapping).length) return say("map-status", "Pick at least one line, or your card won't be cited at all.", "err");
    const btn = e.submitter || e.target.querySelector("button:not([type=button])"); btn.disabled = true; say("map-status", "Saving…");
    let body = {}, r;
    try {
      r = await fetch(`/api/cards/${encodeURIComponent(cardId)}/confirm`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mapping }) });
      try { body = await r.json(); } catch { /* non-JSON error page */ }
    } catch { btn.disabled = false; return say("map-status", "The server didn't answer. Your choices are still here: try again.", "err"); }
    btn.disabled = false;
    if (!r.ok) return say("map-status", body.error || "Couldn't save the lines. Try again.", "err");
    say("map-status", "Saved.", "ok");
    const link = `${location.origin}/practice.html?card=${encodeURIComponent(cardId)}`;
    $("card-link").value = link; $("open-link").href = link;
    $("done-msg").textContent = `${body.confirmed} line${body.confirmed === 1 ? "" : "s"} confirmed. Practice calls opened with this link are scored against them.`;
    $("done-step").hidden = false; $("done-h").focus();
  });

  $("copy-link").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("card-link").value); say("copy-status", "Copied.", "ok"); }
    catch { $("card-link").select(); say("copy-status", "Press Cmd+C or Ctrl+C to copy the selected link."); }
  });
})();
