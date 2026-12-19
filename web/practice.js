/*
 * Browser call console (layout shell). sim.js drives it with the engine (issue #17).
 * Nothing here invents engine results: without those hooks the console shows empty states.
 *
 * Hooks (all t_ms are milliseconds since the trainee pressed Answer):
 *   Console.onAnswer(fn)         fn() runs when the trainee answers the ringing line.
 *   Console.onSay(fn)            fn({text, t_ms}) runs when the trainee sends a line (typed or spoken).
 *                                Without a handler the line is shown and marked "not scored".
 *   Console.say(text, t_ms)      Sends a trainee line as if typed (speech input uses it).
 *   Console.onEnd(fn)            fn({reason, t_ms}) runs when the call ends (button, "*" or end()). It may
 *                                return (a promise of) {report_id, message} to fill in the ended screen.
 *   Console.onMic(fn)            fn(true|false) when hold-to-talk starts and stops.
 *   Console.addLine({speaker, text, t_ms, heard_text, replace, hidden}) -> the line element. `replace`: an earlier
 *                                draft of this line to swap out in place; `hidden`: a draft screen readers skip.
 *                                Either way the node enters the transcript log once, already marked.
 *                                speaker: "caller" | "trainee" | "system". For an interrupted caller
 *                                line pass heard_text: the unheard rest of text shows struck through.
 *   Console.addEvent({type, t_ms, rule_id, answered?})   Pins a chip on the clock track: green before the line, amber after,
 *                                            grey "not given yet" when answered is false.
 *   Console.updatePins([{type, t_ms}])      Flips those "not given yet" pins to done (the turn frame's pin_updates).
 *                                Compression events are measured against 150 s, all others against 90 s.
 *   Console.setPanic(n)          0..3 (Scenario.caller.start_panic scale).
 *   Console.setSpeaking(bool)    Animates the caller waveform.
 *   Console.revealFact({id, label})   Opens the next locked tile with this label.
 *   Console.end({reason, report_id, message})   Stops the clock; with report_id links to /report.html?id=...
 *   Console.speak(text, panic)   Says a caller line with speechSynthesis; rate and pitch rise with panic (0..3).
 *                                Resolves {heard_text, interrupted, spoken}. Animates the waveform while talking.
 *                                Muted or no speechSynthesis: resolves at once with spoken:false.
 *   Console.hush()               Cuts the caller off mid-line (trainee talks over them); speak() resolves interrupted.
 *   Console.now()                Current t_ms, or null before Answer.
 *   Console.scenario             The picked scenario card from GET /api/scenarios.
 */
/* Line audio, all synthesized with Web Audio (no files). Started from clicks, so autoplay rules allow it. */
const Line = (() => {
  let ctx = null, out = null, ringIv = 0, bed = null, muted = false;
  const init = () => {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return false;
      ctx = new AC(); out = ctx.createGain(); out.gain.value = muted ? 0 : 1; out.connect(ctx.destination);
    }
    ctx.resume();
    return true;
  };
  // Phone ringer: 440 + 480 Hz chopped at 20 Hz into a trill, 2 s on and 4 s off (North American cadence).
  function burst() {
    const t = ctx.currentTime, env = ctx.createGain(), am = ctx.createGain(), lfo = ctx.createOscillator(), depth = ctx.createGain();
    env.gain.setValueAtTime(0, t); env.gain.linearRampToValueAtTime(0.09, t + 0.02);
    env.gain.setValueAtTime(0.09, t + 1.96); env.gain.linearRampToValueAtTime(0, t + 2);
    am.gain.value = 0.5; lfo.type = "square"; lfo.frequency.value = 20; depth.gain.value = 0.5;
    lfo.connect(depth).connect(am.gain); am.connect(env).connect(out);
    for (const f of [440, 480]) { const o = ctx.createOscillator(); o.frequency.value = f; o.connect(am); o.start(t); o.stop(t + 2.05); }
    lfo.start(t); lfo.stop(t + 2.05);
  }
  function ring() { stopRing(); if (!init()) return; burst(); ringIv = setInterval(burst, 6000); }
  function stopRing() { clearInterval(ringIv); ringIv = 0; }
  // Line noise: looped white noise band-limited to the 300-3400 Hz phone band, very quiet.
  function startBed() {
    if (!init() || bed) return;
    const buf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate), d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const src = ctx.createBufferSource(), hp = ctx.createBiquadFilter(), lp = ctx.createBiquadFilter(), g = ctx.createGain();
    src.buffer = buf; src.loop = true; hp.type = "highpass"; hp.frequency.value = 300; lp.type = "lowpass"; lp.frequency.value = 3400;
    g.gain.value = 0.012;
    src.connect(hp).connect(lp).connect(g).connect(out); src.start();
    bed = src;
  }
  function stop() { stopRing(); if (bed) { bed.stop(); bed = null; } if ("speechSynthesis" in window) speechSynthesis.cancel(); }
  function setMuted(m) {
    muted = m;
    if (out) out.gain.setTargetAtTime(m ? 0 : 1, ctx.currentTime, 0.02);
    if (m && "speechSynthesis" in window) speechSynthesis.cancel();
  }
  return { ring, stopRing, startBed, stop, setMuted, get muted() { return muted; } };
})();

const Console = (() => {
  const $ = (id) => document.getElementById(id);
  const screens = ["pick", "disclaimer", "ring", "console", "ended"];
  const show = (name) => {
    screens.forEach((s) => ($(`scr-${s}`).hidden = s !== name));
    const h = $(`scr-${name}`).querySelector("h1");
    if (h) { h.tabIndex = -1; h.focus({ preventScroll: false }); }
  };
  const handlers = { say: null, end: null, mic: null, answer: null };
  let t0 = null, ended = false, raf = 0, speaking = false;
  const PANIC = ["calm", "worried", "panicking", "frantic"];

  const now = () => (t0 === null ? null : Math.round(performance.now() - t0));
  const tick = () => {
    const t = now();
    $("bigclock").textContent = U150.fmt(t);
    $("bigclock").style.color = U150.limitFor("", Console.scenario?.call_type) === Infinity ? "" :   // checklist calls are not timed
      t >= U150.T150 ? "var(--red)" : t >= U150.T90 ? "var(--amber)" : "";
    $("now").style.top = `${Math.min(100, (t / 180000) * 100)}%`;
    drawWave(t);
    if (!ended) raf = requestAnimationFrame(tick);
  };

  /* ---- waveform: flat when quiet, moving bars while the caller speaks ---- */
  const cv = $("wave"), cx = cv.getContext("2d");
  function drawWave(t) {
    const w = cv.width, h = cv.height, bars = 48, bw = w / bars;
    cx.clearRect(0, 0, w, h);
    cx.fillStyle = getComputedStyle(cv).color; cx.globalAlpha = speaking ? 1 : 0.2;   // speech is normal, so neutral (docs/DESIGN.md)
    for (let i = 0; i < bars; i++) {
      const still = U150.reducedMotion();
      const a = speaking ? (still ? 0.5 + 0.4 * Math.sin(i * 0.9) : 0.15 + 0.85 * Math.abs(Math.sin(i * 0.55 + t / 140) * Math.cos(i * 0.21 - t / 330))) : 0.04;
      const bh = Math.max(3, a * h * 0.9);
      cx.fillRect(i * bw + 2, (h - bh) / 2, bw - 4, bh);
    }
  }

  function addLine({ speaker, text, t_ms = now(), heard_text = null, replace = null, hidden = false }) {
    $("tx-empty")?.remove();
    const p = document.createElement("p");
    p.className = `line ${speaker}`;
    const who = speaker === "caller" ? (Console.scenario?.caller.name || "Caller") : speaker === "trainee" ? "You" : "";
    let body = U150.esc(text);
    if (speaker === "caller" && heard_text != null && heard_text.length < text.length) {
      const rest = text.slice(heard_text.length);
      body = `<span class="heard">${U150.esc(heard_text)}</span><del aria-label="interrupted, not heard">${U150.esc(rest)}</del>`;
    }
    p.innerHTML = `${who ? `<span class="who">${U150.esc(who)} <time>${U150.fmt(t_ms)}</time></span>` : ""}${body}`;
    if (hidden) p.setAttribute("aria-hidden", "true");
    if (replace?.isConnected) replace.replaceWith(p); else $("transcript").append(p);
    $("transcript").scrollTop = $("transcript").scrollHeight;
    return p;
  }

  // Chips stack down, each at its time or just under the one before. A busy clock grows taller rather than
  // push a chip past a mark it has not reached (a 1:04 chip below the 1:30 line would read as late).
  function layoutChips() {
    const track = $("track"), chips = [...track.querySelectorAll(".evt")];
    for (let H = 300; ; H += 60) {
      track.style.height = `${H}px`;
      let last = -Infinity, ok = true;
      for (const c of chips) {
        const t = +c.dataset.t, h = c.offsetHeight, at = Math.min(1, t / 180000) * H - h / 2;
        const top = Math.max(at, last + 2, -h / 2), mark = [90000, 150000, 180000].find((m) => t < m);
        c.style.top = `${top}px`;
        last = top + h;
        if (mark && top + h / 2 > (mark / 180000) * H) ok = false;
      }
      track.style.marginBottom = `${Math.max(16, last - H + 16)}px`;   // chips past 3:00 stay off the panel below
      if (ok || H >= 3000) return;
    }
  }
  // answered === false: the caller dodged what was asked (s1's first address ask). Not green, and the words say it.
  // Built once. A flip only removes the "not given yet" span and swaps the class: a removal, which the clock
  // log (additions only) keeps quiet, so the status line below announces it once.
  function paint(chip, pending) {
    const { t, type, rule } = chip.dataset, late = +t >= U150.limitFor(type, Console.scenario?.call_type);
    const label = `${U150.fmt(+t)} ${type.replace(/_/g, " ")}`;
    chip.className = `evt ${pending ? "pending" : late ? "late" : "ok"}`;
    chip.title = label + (rule ? ` (rule ${rule})` : "");
    if (!chip.firstChild) {
      chip.textContent = label;
      chip.insertAdjacentHTML("beforeend", pending ? '<span class="pend">, not given yet</span>'
        : `<span class="visually-hidden">, ${late ? "late" : "in time"}</span>`);   // the ✓ ! marks are CSS only; pending says it in words
    } else chip.querySelector(".pend")?.remove();
  }
  function addEvent({ type, t_ms, rule_id, answered }) {
    $("ev-empty")?.remove();
    const chip = document.createElement("span");
    Object.assign(chip.dataset, { t: t_ms, type, rule: rule_id || "" });
    paint(chip, answered === false);
    $("track").append(chip);
    layoutChips(); mini();
  }

  // The engine's pin_updates: dodged pins whose fact came out this turn, whatever brought it out.
  // The chip changes quietly (the clock log announces additions only); one status line says what came out.
  function updatePins(list) {
    const done = [];
    for (const u of list) {
      const chip = [...$("track").querySelectorAll(".evt.pending")].find((c) => c.dataset.type === u.type && +c.dataset.t === u.t_ms);
      if (chip) { paint(chip, false); done.push(u.type.replace(/^asked_/, "").replace(/_/g, " ")); }
    }
    if (!done.length) return;
    $("pin-say").textContent = `Now given: ${[...new Set(done)].join(", ")}. Pinned as done on the clock.`;
    mini();
  }
  function setPanic(n) {
    const lvl = Math.max(0, Math.min(3, n | 0));
    $("panic").dataset.level = String(lvl);
    $("panic").setAttribute("aria-valuenow", lvl);
    $("panic-label").textContent = `Panic: ${PANIC[lvl]}`;
    mini();
  }
  // The phone strip above the transcript: caller state, the newest clock pin, facts left.
  function mini() {
    const pin = $("track").querySelector(".evt:last-of-type"), left = $("locked").querySelectorAll("li:not(.open):not(.none)").length;
    const name = Console.scenario?.caller.name || "Caller";
    $("mini-caller").textContent = `${speaking ? `${name} is talking` : $("wait") ? `${name} is answering` : "Caller is quiet"}, ${$("panic-label").textContent.toLowerCase()}.`;
    $("mini-pin").textContent = pin ? `Last pin: ${pin.firstChild.textContent}${pin.classList.contains("late") ? " (late)" : pin.classList.contains("pending") ? ", not given yet" : ""}.` : "No pins yet.";
    const open = [...new Set([...$("track").querySelectorAll(".evt.pending")].map((c) => c.dataset.type.replace(/^asked_/, "").replace(/_/g, " ")))];
    $("mini-facts").textContent = `${open.length ? `Asked, not given yet: ${open.join(", ")}. ` : ""}Facts hidden: ${left}.`;
    // A longer strip can push the input partly off the bottom; bring it back, but not if the trainee scrolled away.
    const r = $("talk").getBoundingClientRect();
    if (getComputedStyle($("mini")).display !== "none" && r.top < innerHeight && r.bottom > innerHeight) $("talk").scrollIntoView({ block: "end" });
  }
  function setSpeaking(on) {
    speaking = !!on;
    $("speaking").textContent = speaking ? `${Console.scenario?.caller.name || "Caller"} is talking.` : "Caller is quiet.";
    mini();
  }
  // Between the trainee's line and the caller's first words: a muted "…" bubble, so the gap reads as the caller
  // answering, not as a stuck page. Never announced; the caller's real line is.
  function thinking(on) {
    $("wait")?.remove();
    if (!on || ended) return setSpeaking(speaking);
    const name = Console.scenario?.caller.name || "Caller";
    const p = Object.assign(document.createElement("p"), { id: "wait", className: "line caller wait" });
    p.setAttribute("aria-hidden", "true");
    p.innerHTML = `<span class="who">${U150.esc(name)}</span><span class="dots"><i></i><i></i><i></i></span>`;
    $("transcript").append(p);
    $("transcript").scrollTop = $("transcript").scrollHeight;
    $("speaking").textContent = `${name} is answering.`;
    mini();
  }
  let utter = null, heard = 0, callerVoice;
  function speak(text, panic = 0) {
    if (Line.muted || !("speechSynthesis" in window) || ended) return Promise.resolve({ heard_text: text, interrupted: false, spoken: false });
    hush();
    const p = Math.max(0, Math.min(3, panic));
    const u = new SpeechSynthesisUtterance(text);
    // Keep one voice for the call. Signal panic mostly with tempo, not a change of register.
    if (callerVoice === undefined) {
      const voices = speechSynthesis.getVoices().filter(v => /^en[-_]US$/i.test(v.lang));
      callerVoice = voices.find(v => v.default) || voices[0] || null;
    }
    if (callerVoice) u.voice = callerVoice;
    u.lang = "en-US"; u.rate = 1.12 + 0.12 * p; u.pitch = 1 + 0.025 * p;
    heard = 0; utter = u;
    u.onboundary = (e) => { heard = e.charIndex; };
    setSpeaking(true);
    return new Promise((done) => {
      const finish = (interrupted) => {
        if (utter === u) { utter = null; setSpeaking(false); }   // a newer line may already be talking
        done({ heard_text: interrupted ? text.slice(0, heard).trimEnd() : text, interrupted, spoken: true });
      };
      u.onend = () => finish(u.cut === true);   // Chrome reports cancel() as end, Safari as error
      u.onerror = () => finish(u.cut === true);   // speech refused (no voices, no user gesture) is not the trainee cutting in
      speechSynthesis.speak(u);
    });
  }
  function hush() { if (utter) { utter.cut = true; speechSynthesis.cancel(); } }
  function setHiddenFacts(n) {
    $("locked").innerHTML = Array.from({ length: n }, () => `<li>${U150.lockIcon}Hidden</li>`).join("") ||
      '<li class="none" style="grid-column:1/-1">No hidden facts in this call.</li>';
    mini();
  }
  function revealFact({ id, label }) {
    const li = $("locked").querySelector("li:not(.open)");
    if (!li) return;
    li.className = "open"; li.dataset.id = id; li.textContent = label;
    mini();
  }
  function end({ reason = "trainee_ended", report_id = null, message = null } = {}) {
    if (ended) return;
    ended = true; cancelAnimationFrame(raf); hush(); setSpeaking(false); Line.stop();
    const t = now();
    const link = (id) => { $("report-link").href = `/report.html?id=${encodeURIComponent(id)}`; $("report-link").hidden = false; };
    const after = handlers.end?.({ reason, t_ms: t });
    $("end-msg").textContent = message || `You hung up at ${U150.fmt(t)}.`;
    if (report_id) link(report_id);
    show("ended");
    Promise.resolve(after).then((r) => {
      if (r?.message) $("end-msg").textContent = r.message;
      if (r?.report_id) { link(r.report_id); $("report-link").focus(); }
    }, () => {});
  }

  function say(text, t_ms = now()) {
    text = text.trim();
    if (!text || ended || t0 === null) return;
    addLine({ speaker: "trainee", text, t_ms });
    if (handlers.say) handlers.say({ text, t_ms });
    else if (!say.warned) { say.warned = true; addLine({ speaker: "system", text: "No caller engine on this build yet. Your words show here but nobody is scoring them." }); }
  }
  $("talk").addEventListener("submit", (e) => {
    e.preventDefault(); say($("say").value); $("say").value = "";
    $("say").placeholder = "Your next line";
  });
  const mic = (on) => {
    if ($("mic").getAttribute("aria-pressed") === String(on)) return;
    $("mic").setAttribute("aria-pressed", on);
    if (handlers.mic) handlers.mic(on);
    else if (on && !mic.warned) { mic.warned = true; addLine({ speaker: "system", text: "Voice input arrives with the engine. Type for now." }); }
  };
  $("mic").addEventListener("pointerdown", () => mic(true));
  ["pointerup", "pointerleave", "pointercancel"].forEach((ev) => $("mic").addEventListener(ev, () => mic(false)));
  $("mic").addEventListener("keydown", (e) => { if (e.key === "Enter") mic($("mic").getAttribute("aria-pressed") !== "true"); });
  const typing = (e) => e.target.matches("input, textarea, select");
  document.addEventListener("keydown", (e) => {
    if ($("scr-console").hidden || ended) return;
    if (e.key === "*") { e.preventDefault(); end(); }   // star ends the scenario from anywhere, as on the phone line
    if (e.code === "Space" && !typing(e) && !e.target.matches("button")) { e.preventDefault(); if (!e.repeat) mic(true); }
  });
  document.addEventListener("keyup", (e) => { if (e.code === "Space" && !$("scr-console").hidden) mic(false); });
  // Backgrounding the tab or switching apps mid-hold swallows the release: let go of the mic then.
  document.addEventListener("visibilitychange", () => { if (document.hidden) mic(false); });
  window.addEventListener("blur", () => mic(false));
  // Rotating mid-call leaves a phone scrolled to the header: bring the line you type on back into view.
  matchMedia("(orientation: landscape)").addEventListener("change", () => {
    if (!$("scr-console").hidden && !ended) requestAnimationFrame(() => $("talk").scrollIntoView({ block: "end" }));
  });
  $("end-btn").addEventListener("click", () => end());
  document.querySelectorAll(".mute").forEach((b) => b.addEventListener("click", () => {
    Line.setMuted(!Line.muted);
    document.querySelectorAll(".mute").forEach((x) => { x.setAttribute("aria-pressed", Line.muted); x.querySelector("span").textContent = Line.muted ? "Sound off" : "Sound on"; });
  }));

  /* ---- flow: pick -> disclaimer -> ring -> console ---- */
  async function boot() {
    const list = $("pick-list"), wanted = new URLSearchParams(location.search).get("scenario");
    let items;
    try { items = await U150.scenarios(); } catch {
      list.removeAttribute("role");   // a message, not a choice
      list.innerHTML = '<li class="empty">The scenario list did not load. Check that the server is running, then reload this page.</li>';
      return;
    }
    const card = new URLSearchParams(location.search).get("card");
    // An uploaded card maps the cardiac checks only (TOPIC_QUERIES), so its link offers cardiac calls only.
    if (card) items = items.filter((s) => s.call_type === "cardiac_arrest");
    const esc = U150.esc, types = [...new Set(items.map((s) => s.call_type))];
    list.innerHTML = types.map((type) => {
      const t = U150.TYPES[type] || { label: type, kind: "" };
      return `<li class="group-h" role="none"><h2 id="grp-${esc(type)}">${esc(t.label)} <span>${esc(t.kind)}</span></h2></li>` + items.filter((s) => s.call_type === type).map((s) =>
        `<li role="none"><button type="button" class="pick" role="radio" aria-checked="false" tabindex="-1" aria-describedby="grp-${esc(type)}" data-id="${esc(s.id)}"><span class="pick-t">${esc(s.title)}</span>
        <span class="who">Caller: ${esc(s.caller.name)}, ${esc(s.caller.relation)}</span></button></li>`).join("");
    }).join("");
    // One tab stop (roving tabindex): arrows and Home/End move focus, Space or Enter picks, Tab goes on to Continue.
    const radios = [...list.querySelectorAll(".pick")];
    const rove = (b) => radios.forEach((r) => (r.tabIndex = r === b ? 0 : -1));
    const pick = (id) => {
      Console.scenario = items.find((s) => s.id === id) || null;
      radios.forEach((b) => b.setAttribute("aria-checked", b.dataset.id === id));
      rove(radios.find((b) => b.dataset.id === id) || radios[0]);
      $("pick-go").disabled = !Console.scenario;
      $("pick-go").textContent = Console.scenario ? "Continue" : "Pick a call to continue";
      const s = Console.scenario;   // the voice call below plays the same scenario when the phone line can run it
      $("browser-scn").textContent = !s ? "Pick a scenario in the list, or the line picks one."
        : s.phone ? `The voice call plays “${s.title}”.`
        : `“${s.title}” runs in this simulator only, so a voice call plays one the line picks.`;
    };
    list.addEventListener("click", (e) => { const b = e.target.closest(".pick"); if (b) pick(b.dataset.id); });
    list.addEventListener("keydown", (e) => {
      const i = radios.indexOf(e.target), last = radios.length - 1;
      const to = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowLeft: i - 1, Home: 0, End: last }[e.key];
      if (i < 0 || to === undefined) return;
      e.preventDefault();
      const b = radios[(to + radios.length) % radios.length];
      rove(b); b.focus();
    });
    rove(radios[0]);
    if (wanted) pick(wanted);
    if (wanted && !Console.scenario) {   // a stale or mistyped link: say so instead of silently selecting nothing
      const note = Object.assign(document.createElement("p"), { className: "dim", textContent: `This link asks for a scenario called “${wanted}”, which isn't in the library. Pick one below.` });
      note.setAttribute("role", "status"); list.before(note);
    }
    $("card-note").hidden = !card;
    $("pick-go").addEventListener("click", disclaimer);
  }

  function disclaimer() {
    const s = Console.scenario, t = U150.TYPES[s.call_type];
    $("disc-note").textContent = `a ${t ? t.label.toLowerCase() : "emergency"} call with a frightened caller`;
    show("disclaimer");
    let left = 5;   // unskippable: the button unlocks after the disclaimer has had time to be read
    const btn = $("disc-ok"), c = $("disc-count");
    c.textContent = `(${left})`;
    const iv = setInterval(() => {
      left -= 1; c.textContent = left ? `(${left})` : "";
      if (!left) { clearInterval(iv); btn.disabled = false; btn.focus(); }
    }, 1000);
    btn.onclick = ring;
  }

  function ring() {
    const s = Console.scenario;
    $("ring-sub").textContent = `${U150.TYPES[s.call_type]?.label || "Emergency"} practice call`;
    show("ring");
    Line.ring();
    $("answer").focus();
    $("answer").onclick = answer;
  }

  function answer() {
    const s = Console.scenario;
    $("console-title").textContent = s.title;
    $("console-sub").textContent = `${U150.TYPES[s.call_type]?.label || ""}. ${U150.TYPES[s.call_type]?.kind || ""}`;
    document.querySelector(".track").classList.toggle("untimed", U150.limitFor("", s.call_type) === Infinity);
    $("caller-name").textContent = s.caller.name;
    $("caller-rel").textContent = `Relation: ${s.caller.relation}`;
    setHiddenFacts(s.hidden_facts ?? 0);
    Line.stopRing();
    Line.startBed();
    show("console");
    $("say").focus();
    t0 = performance.now();
    raf = requestAnimationFrame(tick);
    handlers.answer?.();
  }

  const api = {
    onSay: (fn) => (handlers.say = fn), onEnd: (fn) => (handlers.end = fn), onMic: (fn) => (handlers.mic = fn),
    onAnswer: (fn) => (handlers.answer = fn), say, addLine, addEvent, updatePins, setPanic, setSpeaking, thinking, revealFact, speak, hush, end, now, scenario: null,
  };
  boot();   // script sits at the end of <body>, so the DOM is ready
  drawWave(0);
  return api;
})();
