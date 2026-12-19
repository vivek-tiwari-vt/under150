/*
 * Browser practice call (issue #17). Drives the Console hooks in practice.js with the real engine:
 * POST /api/sim/start on Answer, /api/sim/turn per trainee line (NDJSON: turn, say..., done), /api/sim/end.
 * The trainee opens the call; the caller only answers. Talking over the caller cuts them off, and what
 * the trainee heard goes to the server with the next line so the report strikes out the rest.
 */
(() => {
  const C = Console, $ = (id) => document.getElementById(id);
  const MAX_MS = 6 * 60000;   // the engine ends a call at 6 minutes (CallSession.max_duration_ms)
  let sid = null, starting = null, maxTimer = 0;
  let reply = null;           // the caller's reply in flight: {cut(), done}
  let heard = null;           // what the trainee heard of the last caller line before cutting in

  const sys = (text) => C.addLine({ speaker: "system", text });
  const post = (url, body, accept = "application/json", signal) => fetch(url, {
    method: "POST", signal, headers: { "Content-Type": "application/json", Accept: accept }, body: JSON.stringify(body) });
  const why = async (r) => (await r.json().catch(() => ({}))).error || `error ${r.status}`;

  function countHidden() {
    const left = $("locked").querySelectorAll("li:not(.open)").length;
    $("facts-h").textContent = left ? `Facts still hidden: ${left}` : "Every fact is out";
  }

  C.onAnswer(() => {
    countHidden();
    starting = post("/api/sim/start", { scenario_id: C.scenario.id, card_id: new URLSearchParams(location.search).get("card") || undefined }).then(async (r) => {
      if (!r.ok) throw new Error(await why(r));
      const d = await r.json();
      sid = d.session_id;
      C.setPanic(d.panic);
    }).catch((e) => sys(`The practice line didn't connect (${e.message}). Reload the page to try again.`));
    maxTimer = setTimeout(() => C.end({ reason: "max_duration" }), MAX_MS);
  });

  /* NDJSON frames from a fetch body, one object per line. */
  async function* frames(r) {
    const rd = r.body.getReader(), dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await rd.read();
      buf += dec.decode(value || new Uint8Array(), { stream: !done });
      const lines = buf.split("\n");
      buf = lines.pop();
      for (const l of lines) if (l.trim()) yield JSON.parse(l);
      if (done) return;
    }
  }

  function onTurn(f) {
    f.events.forEach((e) => C.addEvent(e));
    C.updatePins(f.pin_updates || []);
    if (f.caller_name && C.scenario && f.caller_name !== C.scenario.caller.name) {   // curveball: someone else took the phone
      const was = C.scenario.caller.name;
      C.scenario.caller.name = f.caller_name;
      $("caller-name").textContent = f.caller_name;
      $("caller-rel").textContent = `Took the phone from ${was}`;   // the frame carries the name only
    }
    C.setPanic(f.panic);
    f.released.forEach((x) => C.revealFact(x));
    countHidden();
  }

  /* Stop the caller mid-line: the trainee started talking. */
  const cutIn = () => reply?.cut();

  async function turn({ text, t_ms }) {
    if (reply) { reply.cut(); await reply.done; }
    await starting;
    if (!sid) return;
    const ac = new AbortController();
    const body = { session_id: sid, text, t_ms };
    if (heard != null) body.heard_text = heard;
    let cut = false;
    const me = { cut: () => { cut = true; C.hush(); ac.abort(); } };
    reply = me;
    me.done = (async () => {
      const chunks = [], voiced = [];
      let panic = 0, at = null, el = null, voice = Promise.resolve(), who = "caller", finished = false, stored = null;
      // The caller's line shows as it arrives and is redrawn in place (struck out where cut off).
      // Only the final draw reaches the screen reader: once, and after the caller's voice has stopped.
      const draw = (heard_text = null, final = false, text = chunks.join(" ")) => {
        el = C.addLine({ speaker: who, text, t_ms: at, heard_text, replace: el, hidden: !final });
      };
      C.thinking(true);
      try {
        const r = await post("/api/sim/turn", body, "application/x-ndjson", ac.signal);
        if (r.status === 429) return sys("Too fast. Give the caller a moment, then say it again.");
        if (!r.ok) return sys(`That line didn't reach the caller (${await why(r)}). Say it again.`);
        heard = null;   // the server has it now; a failed POST keeps it for the retry
        for await (const f of frames(r)) {
          if (f.type === "turn") {
            onTurn(f);
            panic = f.urgent_voice ? 3 : f.panic;
            if (f.system_line) who = "system";   // curveball: the line dropped
            if (f.ended) return finish(f.end);
          } else if (f.type === "done") {
            finished = true;
            if (f.replaced && f.stored) stored = f.stored;   // the final check saved a fixed fallback: show what the report will
          }
          else if (f.type === "say") {
            chunks.push(f.text);
            C.thinking(false);
            at ??= C.now();
            draw();
            // Voice each chunk as it arrives: the filler covers the time the rest of the line takes.
            voice = voice.then(async () => {
              if (cut) return;
              const v = await C.speak(f.text, panic);
              voiced.push(v.interrupted ? v.heard_text : f.text);
              if (v.interrupted) cut = true;
            });
          }
        }
      } catch (e) {
        if (e.name !== "AbortError") sys("The line dropped that turn. Say it again.");
      } finally { C.thinking(false); }
      await voice;
      // Replaced: the page shows the stored line, uncut, in the one announced draw, even when the guard held back
      // every streamed piece. What was voiced came from the streamed text, so no heard_text for this line.
      if (stored != null) { at ??= C.now(); return draw(null, true, stored); }
      if (!chunks.length) return;
      // heard_text: a prefix of the line the server stored (its pieces joined by one space, as here), like
      // ConversationRelay's. Cut before "done", the server may hold pieces that never arrived: send what did,
      // even when it was all voiced (speech off or refused), so the report strikes the rest.
      const text = chunks.join(" "), got = voiced.join(" ").trim();
      const cutAt = got.length < text.length || !finished ? got : null;
      if (cutAt != null && who === "caller") heard = cutAt;   // a dropped-line system message is not the caller's line
      draw(cutAt, true);
    })();
    await me.done;
    if (reply === me) reply = null;
  }

  /* The engine ended the call (break character or the 6-minute cap). Fixed copy, said flat. */
  async function finish(end) {
    if (end.say) { sys(end.say); await C.speak(end.say, 0); }
    C.end({ reason: end.reason, message: end.say || null });
  }

  let queue = Promise.resolve();   // one turn at a time, in the order they were said
  C.onSay((x) => { cutIn(); queue = queue.then(() => turn(x)); });

  C.onEnd(async ({ reason, t_ms }) => {
    clearTimeout(maxTimer);
    stopMic();
    if (reply) { reply.cut(); await reply.done; }
    await starting;
    const id = sid;
    sid = null;   // a turn still queued behind this one is dropped, not sent to a finished call
    if (!id) return null;
    const body = { session_id: id, t_ms };
    if (heard != null) body.heard_text = heard;
    try {
      const r = await post("/api/sim/end", body);
      if (!r.ok) throw new Error(await why(r));
      const d = await r.json();
      if (!d.report_id) return null;   // break character: no scorecard
      const lead = reason === "max_duration" ? "Six minutes are up, so the call ended." : `You hung up at ${U150.fmt(t_ms)}.`;
      return { report_id: d.report_id, message: `${lead} ${d.debrief}` };
    } catch (e) {
      return { message: `The call ended, but the report didn't save (${e.message}).` };
    }
  });

  /* Speech in: hold to talk (mic button or Space). Always-on listening would pick up the caller's own voice. */
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null, micDead = !SR, saidAt = null;
  const typeInstead = (why) => { micDead = true; sys(`${why} Type what you'd say instead.`); $("say").focus(); };
  function stopMic() { try { rec?.stop(); } catch { /* already stopped */ } }

  C.onMic((on) => {
    if (on) cutIn();   // talking over the caller cuts them off, as on a real line
    if (micDead) {
      if (on && !SR && !C.onMic.warned) { C.onMic.warned = true; typeInstead("This browser can't take voice input."); }
      return;
    }
    if (!on) return stopMic();
    saidAt = C.now();
    let final = "";
    rec = new SR();
    rec.lang = "en-US"; rec.interimResults = true; rec.continuous = true;
    rec.onresult = (e) => {
      let interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) final += e.results[i][0].transcript; else interim += e.results[i][0].transcript;
      }
      $("say").value = (final + interim).trim();
    };
    rec.onerror = (e) => {
      if (["not-allowed", "service-not-allowed", "audio-capture", "network"].includes(e.error)) {
        typeInstead(e.error === "not-allowed" ? "The microphone is blocked." : "Voice input isn't working here.");
      }
    };
    rec.onend = () => {
      const text = $("say").value.trim();
      $("say").value = "";
      rec = null;
      if (text) C.say(text, saidAt);   // timed from when you started talking, not when the browser finished hearing it
    };
    try { rec.start(); } catch { typeInstead("Voice input didn't start."); }
  });
})();
