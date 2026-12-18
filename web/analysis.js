/*
 * Call analysis on the report page: charts drawn from the same report JSON the debrief uses
 * (timeline, events, facts). Descriptive only: nothing here scores the call or adds a feedback note.
 * U150Analysis.stats(d) is the arithmetic, kept apart from the markup so it can be checked on its own.
 */
const U150Analysis = (() => {
  const fmt = U150.fmt, esc = U150.esc;
  const words = (s) => (String(s || "").match(/\S+/g) || []).length;
  const secs = (ms) => `${Math.round(ms / 1000)} s`;

  function stats(d) {
    const tl = d.timeline || [], ev = d.events || [], facts = d.facts || [];
    const mine = tl.filter((u) => u.speaker === "trainee"), theirs = tl.filter((u) => u.speaker === "caller");
    const last = Math.max(0, ...tl.map((u) => u.t_ms), ...ev.map((e) => e.t_ms));
    // gap i: from one trainee line to the next (the caller's answer sits inside it)
    const gaps = mine.slice(1).map((u, i) => ({ ms: u.t_ms - mine[i].t_ms, t_ms: u.t_ms, before: u.text }));
    const longest = gaps.reduce((a, g) => (!a || g.ms > a.ms ? g : a), null);
    return {
      last, turns: mine.length, steps: ev.length, gaps, longest,
      myWords: mine.reduce((n, u) => n + words(u.text), 0),
      callerWords: theirs.reduce((n, u) => n + words(u.heard_text ?? u.text), 0),
      cutIns: theirs.filter((u) => u.heard_text != null && u.heard_text.length < u.text.length).length,
      facts: facts.length, factsOut: facts.filter((f) => f.revealed_ms != null).length,
    };
  }

  function render(d, scenario, host) {
    const s = stats(d), ev = d.events || [];
    if (s.turns < 2) { host.hidden = true; return; }   // one line is not a call to chart
    const type = scenario?.call_type, timed = !type || type === "cardiac_arrest";
    const end = Math.max(30000, Math.ceil(s.last / 30000) * 30000);
    const at = (t) => `${Math.min(100, (t / end) * 100)}%`;
    const mark = (t, cls, label) => (timed && t <= end ? `<span class="an-mark ${cls}" style="--at:${at(t)}" title="${label}"></span>` : "");

    const tiles = [
      ["Call length", fmt(s.last)],
      ["Your lines", s.turns],
      ["Steps the rules heard", s.steps],
      s.facts ? ["Held-back facts you got", `${s.factsOut} of ${s.facts}`] : null,
      s.cutIns ? ["Times you cut in", s.cutIns] : null,
    ].filter(Boolean).map(([k, v]) => `<div><dt>${k}</dt><dd class="num">${v}</dd></div>`).join("");

    const steps = ev.map((e) => {
      const late = e.t_ms >= U150.limitFor(e.type, type);
      return `<li title="${esc(e.utterance)}"><span class="an-lab">${esc(e.type.replace(/_/g, " "))}</span>
        <span class="an-track">${mark(U150.T90, "m90", "1:30")}${mark(U150.T150, "m150", "2:30")}<i class="an-dot${late ? " late" : timed ? " ok" : ""}" style="--at:${at(e.t_ms)}"></i></span>
        <time class="num">${fmt(e.t_ms)}</time></li>`;
    }).join("");
    const offChart = timed && U150.T90 > end ? `The 1:30 and 2:30 practice lines are past the end of this chart: the call was over by ${fmt(s.last)}.` : "Amber: the 1:30 practice line. Red: the 2:30 line.";

    const top = Math.max(1, ...s.gaps.map((g) => g.ms));
    const bars = s.gaps.map((g) => `<span class="an-bar${g === s.longest ? " max" : ""}" style="--h:${Math.max(4, (g.ms / top) * 100)}%" title="${secs(g.ms)} before “${esc(g.before)}”">${g === s.longest ? `<b class="num">${secs(g.ms)}</b>` : ""}</span>`).join("");

    const total = s.myWords + s.callerWords || 1, share = Math.round((s.myWords / total) * 100);

    host.innerHTML = `
      <h2 id="an-h">Call analysis</h2>
      <p class="dim">Counted from this call's transcript and the steps the rules heard. Descriptive only: none of it changes your result.</p>
      <dl class="an-tiles">${tiles}</dl>
      <div class="an-grid">
        <figure class="panel an-fig an-wide">
          <figcaption><b>Each step, when you said it</b></figcaption>
          <ol class="an-steps" role="img" aria-label="${s.steps} steps on a clock from 0:00 to ${fmt(end)}. The list under What the rules heard has each time.">${steps || '<li class="dim">No steps heard on this call.</li>'}</ol>
          <p class="an-axis num" aria-hidden="true"><span>0:00</span><span>${fmt(end)}</span></p>
          <p class="dim small">${ev.length ? offChart : ""}</p>
        </figure>
        <figure class="panel an-fig">
          <figcaption><b>Time between your lines</b></figcaption>
          <div class="an-bars" role="img" aria-label="${s.gaps.length} gaps between your lines. The longest was ${s.longest ? secs(s.longest.ms) : "0 s"}.">${bars}</div>
          <p class="dim small">${s.longest ? `One bar per line you spoke, in order. Each gap includes the caller's answer. The longest, ${secs(s.longest.ms)}, came before <q>${esc(s.longest.before)}</q>` : ""}</p>
        </figure>
        <figure class="panel an-fig">
          <figcaption><b>Who said how much</b></figcaption>
          <div class="an-split" role="img" aria-label="You said ${s.myWords} words, the caller ${s.callerWords}." style="--v:${share}%"><span></span></div>
          <p class="an-split-labels"><span><b class="num">${s.myWords}</b> words, you</span><span><b class="num">${s.callerWords}</b> words, the caller</span></p>
          <p class="dim small">Words in the transcript. Where you cut in, only the part of the caller's line you heard is counted.</p>
        </figure>
      </div>`;
    host.hidden = false;
  }
  return { stats, render };
})();
