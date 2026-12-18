/*
 * Report page. Renders GET /api/report/{id} (shape in docs/API_CONTRACT.md):
 *   {call_id, scenario_id, kind, intervals:{recognition_ms, first_compression_ms}, targets,
 *    timeline:[{speaker,t_ms,text,heard_text}], events:[{type,t_ms,utterance,detector,rule_id}],
 *    feedback:[{kind,message,protocol_line_id,quoted_line,evidence_t_ms,evidence_text}], recording_url, note}
 * Optional, not yet in the contract: facts:[{id, text, revealed_ms|null}] for the "holding back" list.
 * Report.render(data) is exposed so the page can be checked without the API.
 */
const Report = (() => {
  const $ = (id) => document.getElementById(id);
  const fmt = U150.fmt, esc = U150.esc;
  let callId = null, sample = false;

  function state(msg) { $("state").innerHTML = msg; $("state").hidden = false; $("report").hidden = true; }

  // "18 seconds" under a minute, "1:05" above: how a trainer says it out loud.
  const whole = (ms) => Math.floor(ms / 1000) * 1000;   // the second the clock showed, as the spoken debrief counts it
  const span = (ms) => { const s = Math.round(ms / 1000); return s < 60 ? `${s} second${s === 1 ? "" : "s"}` : fmt(ms); };
  function time(el, ms, target, what, never) {
    FX.odo(el.querySelector(".v"), fmt(ms));
    el.classList.toggle("met", ms != null && ms < target);
    el.classList.toggle("over", !(ms != null && ms < target));
    const k = Math.min(ms ?? 0, 180000) / 180000;
    el.querySelector(".dot").hidden = ms == null;   // never reached: an empty bar, not a full one
    el.querySelector(".dot").style.setProperty("--k", k); el.querySelector(".fill").style.setProperty("--k", k);
    el.querySelector(".verdict").textContent = ms == null ? never :
      ms < target ? `${what} at ${fmt(ms)}. ${span(target - whole(ms))} to spare.` : `${what} at ${fmt(ms)}. ${span(whole(ms) - target)} past the line.`;
  }

  function render(d, scenario = null) {
    const targets = d.targets || { recognition_ms: U150.T90, first_compression_ms: U150.T150 };
    $("title").textContent = scenario ? scenario.title : "Your practice call";
    document.title = `${sample ? "Sample report" : "Your report"}${scenario ? `: ${scenario.title}` : ""}, Under150 training line`;
    $("subtitle").textContent = `${sample ? "Sample debrief of a synthetic simulator call, saved with the site." : "Practice call debrief."} Not a real call.${scenario ? ` Caller: ${scenario.caller.name}, ${scenario.caller.relation}.` : ""}`;
    const pack = scenario && scenario.call_type !== "cardiac_arrest";
    // A phone call picked for the trainee's most missed trap says so (the line the spoken debrief opened with).
    $("picked").textContent = d.picked_trap?.line || "";
    $("picked").hidden = !d.picked_trap?.line;
    $("t-rec").parentElement.parentElement.hidden = !!pack;
    // One line on top that answers "how did I do?" before any detail.
    const line = (ms, target, what) => ms == null ? `${what} never reached` : ms < target ? `${what} at ${fmt(ms)}, inside ${fmt(target)}` : `${what} at ${fmt(ms)}, past ${fmt(target)}`;
    if (!pack) {
      const r = d.intervals?.recognition_ms ?? null, c = d.intervals?.first_compression_ms ?? null;
      const both = r != null && r < targets.recognition_ms && c != null && c < targets.first_compression_ms;
      const n = (k) => (d.feedback || []).filter((f) => f.kind === k).length, miss = n("missed"), late = n("late");
      const rest = miss || late ? `Still to tighten: ${[miss && `${miss} missed card line${miss > 1 ? "s" : ""}`, late && `${late} late`].filter(Boolean).join(" and ")}, below.` : "No missed card lines.";
      $("result").textContent = `${both ? "Both practice lines met." : "Not both practice lines yet."} ${line(r, targets.recognition_ms, "Recognition")}; ${line(c, targets.first_compression_ms, "all required instructions")}. ${rest}`;
      $("result").hidden = false;
    }
    if (!pack) {
      time($("t-rec"), d.intervals?.recognition_ms ?? null, targets.recognition_ms, "Recognition", "Recognition not reached.");
      time($("t-comp"), d.intervals?.first_compression_ms ?? null, targets.first_compression_ms, "Required instructions complete", "Required instructions not completed.");
    }

    const timeline = d.timeline || [], events = d.events || [];
    const end = Math.max(180000, ...timeline.map((u) => u.t_ms), ...events.map((e) => e.t_ms));
    const pct = (t) => `${(t / end) * 100}%`;
    $("bar").querySelector(".z90").style.left = pct(targets.recognition_ms);
    $("bar").querySelector(".z150").style.left = pct(targets.first_compression_ms);
    $("bar").querySelector(".z90").hidden = $("bar").querySelector(".z150").hidden = !!pack;   // packs are checklists, not timed
    $("bar").querySelectorAll(".tick").forEach((n) => n.remove());
    events.forEach((e, i) => {
      const s = document.createElement("span");
      s.style.animationDelay = `${i * 120}ms`;
      s.className = `tick${e.t_ms >= U150.limitFor(e.type, scenario?.call_type) ? " late" : ""}`;
      s.style.left = pct(e.t_ms);
      $("bar").append(s);
    });
    const scrub = $("scrub");
    scrub.max = end;
    const at = (t) => {
      $("head").style.left = pct(t);
      scrub.setAttribute("aria-valuetext", fmt(t));
      const said = timeline.filter((u) => u.t_ms <= t).slice(-3);
      $("at").innerHTML = `<p class="num" style="margin:0 0 6px;font-weight:600">${fmt(t)}</p>` + (said.length ? said.map((u) => {
        const who = u.speaker === "trainee" ? "You" : u.speaker === "caller" ? (scenario?.caller.name || "Caller") : "Line";
        const text = u.heard_text != null && u.heard_text.length < u.text.length
          ? `${esc(u.heard_text)}<del>${esc(u.text.slice(u.heard_text.length))}</del>` : esc(u.text);
        return `<p style="margin:0 0 .3rem"><span class="dim">${esc(who)} <time>${fmt(u.t_ms)}</time>:</span> ${text}</p>`;
      }).join("") : '<p class="dim" style="margin:0">Nobody has said anything yet.</p>');
    };
    scrub.oninput = () => { at(+scrub.value); const a = $("recording"); if (!a.hidden && a.readyState) a.currentTime = +scrub.value / 1000; };
    scrub.value = 0; at(0);
    if (d.recording_url) {
      $("recording").src = d.recording_url; $("recording").hidden = false;
      $("recording").ontimeupdate = () => { scrub.value = $("recording").currentTime * 1000; at(+scrub.value); };
    }

    const KIND = { met: "Good.", late: "Late.", missed: pack ? "Not heard." : "Missed.", note: "Note." };
    $("feedback").innerHTML = (d.feedback || []).map((f) => `<li class="panel fb ${esc(f.kind)}">
      <span class="kind">${KIND[f.kind] || esc(f.kind)}</span> ${esc(f.message)}
      <p class="cite"><b>Protocol line ${esc(f.protocol_line_id)}</b> “${esc(f.quoted_line)}”</p>
      ${f.evidence_text ? `<p class="said">At <time>${fmt(f.evidence_t_ms)}</time> you said <q>${esc(f.evidence_text)}</q></p>`
        : '<p class="said">I never heard you say this on the call.</p>'}
    </li>`).join("") || '<li class="empty">No notes on this call.</li>';

    /* hidden facts revealed (optional field) */
    if (Array.isArray(d.facts) && d.facts.length) {
      $("facts-sec").hidden = false;
      // What each fact answers, so "this phone" reads as the callback number. Unlisted ids show the words only.
      const WHAT = { street: "Address", apartment: "Apartment or floor", unit: "Apartment or floor", callback: "Callback number",
        complaint: "What happened", conscious: "Awake?", breathing: "How they're breathing", breathing_short: "First answer on breathing",
        position: "Where the patient is", lkw: "Last known well", inside: "Anyone still inside", others: "Anyone else there",
        weapon: "Weapons", suspect: "The other person", speech: "Speech", face: "Face", arm: "Arms",
        can_speak: "Can they speak?", quiet: "Gone quiet", coughing: "Coughing", worse: "Getting worse", doing_blows: "Back blows",
        doing_thrusts: "Abdominal thrusts", cleared: "Airway cleared", talk: "Safe to talk?", injury: "Injuries", injuries: "Injuries",
        knock: "Going over there", what: "What is burning", going_back: "Going back inside", room: "Which room", blocked: "Way out",
        substance: "What they took", kit: "Naloxone", spot: "Where the car is", took: "What they took", audio: "Can the caller hear you?",
        noticed: "When it was noticed" };
      const got = new Set(d.facts.filter((f) => f.revealed_ms != null).map((f) => f.id));
      const how = (f) => f.revealed_ms != null ? `You got this at ${fmt(f.revealed_ms)}`
        : f.id === "breathing_short" && got.has("breathing") ? "Skipped: you asked how, so you got the real answer"
        : f.asked ? "You asked, but the person on the line didn't give it" : "You never asked, so you never got it";
      $("facts").innerHTML = d.facts.map((f) => `<li>${WHAT[f.id] ? `<span class="dim small">${WHAT[f.id]}</span><br>` : ""}${esc(f.text)}<br><span class="dim small">${how(f)}</span></li>`).join("");
    }

    if (pack) {
      const items = (d.feedback || []).filter((f) => f.kind !== "note");
      const done = items.filter((f) => f.kind !== "missed").length;
      $("ck-sec").hidden = false;
      $("result").textContent = `Checklist call, not timed. You covered ${done} of ${items.length} lines on the card. The notes below say what you missed.`;
      $("result").hidden = false;
      $("ck-score").textContent = `Practice review, not scored. You covered ${done} of ${items.length} lines on the card. ` +
        "The rules listen for set phrasings: if you said a step another way, check it against the transcript.";
      $("checklist").innerHTML = items.map((f) => `<li><span class="${f.kind === "missed" ? "x" : "y"}" aria-hidden="true">${f.kind === "missed" ? "✗" : "✓"}</span>
        <span><b class="mono">${esc(f.protocol_line_id)}</b> ${esc(f.quoted_line)} <span class="visually-hidden">${f.kind === "missed" ? "not heard" : "covered"}</span></span></li>`).join("");
    }

    $("events").innerHTML = events.map((e, i) => `<li class="panel fb">
      <time class="${e.t_ms < U150.limitFor(e.type, scenario?.call_type) ? "on-time" : "late-time"}">${fmt(e.t_ms)}</time> <b>${esc(e.type.replace(/_/g, " "))}</b>
      <span class="dim" style="font-size:.85rem">(${esc(e.detector)}${e.rule_id ? `: ${esc(e.rule_id)}` : ""})</span>
      <p class="said">Heard in <q>${esc(e.utterance)}</q></p>
      ${sample ? "" : `<details style="margin-top:.6rem"><summary class="btn" style="display:inline-flex">I disagree</summary>
        <form class="contest" data-i="${i}" style="display:grid;gap:.5rem;margin-top:.6rem">
          <label for="why-${i}">What did the code get wrong?</label>
          <textarea id="why-${i}" rows="2" required></textarea>
          <button class="btn" type="submit">Send to the trainer</button>
          <p class="status" role="status"></p>
        </form></details>`}
    </li>`).join("") || '<li class="empty">The rules didn&#39;t pick up any protocol steps on this call.</li>';

    // The analysis is an extra: if it fails on a report shape it has not met, the debrief below still shows.
    try { if (typeof U150Analysis !== "undefined") U150Analysis.render(d, scenario, $("analysis")); }
    catch (e) { $("analysis").hidden = true; console.error(e); }
    if (!sample && typeof U150Drill !== "undefined") U150Drill.offer(d);   // Drill the miss (web/drill.js)
    if (sample) $("events-note").textContent = "Each step the rules picked up, the second it was said, and the rule that matched. On your own report, you can flag any of them as wrong.";
    $("state").hidden = true; $("report").hidden = false;
    $("print-url").textContent = `Report: ${location.href}`;
  }

  $("events").addEventListener("submit", async (e) => {
    const f = e.target.closest("form.contest"); if (!f) return;
    e.preventDefault();
    const st = f.querySelector(".status"), note = f.querySelector("textarea").value.trim();
    if (!note) { st.textContent = "Write what it got wrong first."; st.className = "status err"; return; }
    if (!callId) { st.textContent = "This report has no call id, so it can't be contested."; st.className = "status err"; return; }
    try {
      const r = await fetch(`/api/report/${encodeURIComponent(callId)}/contest`, { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ event_index: +f.dataset.i, note }) });
      if (!r.ok) throw new Error(r.status);
      st.textContent = "Sent to your trainer."; st.className = "status ok";
      f.querySelector("button").disabled = true;
    } catch {
      st.textContent = "Couldn't send it. This server doesn't take disagreements yet."; st.className = "status err";
    }
  });

  async function boot() {
    callId = new URLSearchParams(location.search).get("id");
    if (!callId) return state('No call picked. Your debrief shows up here after a <a href="/practice.html">practice call</a>, or read the <a href="/report.html?id=sample">sample report</a>.');
    state("Loading your report…");
    let d;
    sample = callId === "sample";   // shortcut: a saved copy of one /api/report response; regenerate it if the report shape changes
    try { d = await U150.getJSON(sample ? "/sample-report.json" : `/api/report/${encodeURIComponent(callId)}`); } catch (e) {
      return state(e.message === "404" ? 'No report with that link. Check the link, or take a <a href="/practice.html">new practice call</a>.'
        : 'Reports aren\'t available on this server yet. Take a <a href="/practice.html">practice call</a> in the meantime.');
    }
    let scenario = null;
    try { scenario = (await U150.getJSON("/api/scenarios")).find((s) => s.id === d.scenario_id) || null; } catch { /* title falls back */ }
    render(d, scenario);
  }
  // Copy link: the URL stays in this browser's clipboard; nothing is sent anywhere.
  $("copy-link").addEventListener("click", async () => {
    const st = $("copy-status");
    const bySelection = () => {   // for browsers that deny the async clipboard (some embedded views)
      const t = Object.assign(document.createElement("textarea"), { value: location.href, readOnly: true });
      t.style.cssText = "position:fixed;opacity:0";
      document.body.append(t); t.select();
      const ok = document.execCommand("copy");
      t.remove(); $("copy-link").focus();
      return ok;
    };
    let ok = false;
    try { await navigator.clipboard.writeText(location.href); ok = true; } catch { ok = bySelection(); }
    st.textContent = ok ? "Link copied." : `Couldn't copy here. The link is ${location.href}`;
  });
  boot();
  return { render };
})();
