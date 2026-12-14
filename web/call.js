// Real call from the browser (US12): the Voice JavaScript SDK dials the TwiML App, which runs /twiml/voice?kind=browser.
// Same disclaimer, relay and report as a phone call. The page only ever holds a 10-minute access token.
// NEEDS A LIVE CHECK: tested offline only (tests/test_us12_browser_call.py); see docs/FIRST_CALL.md.
(() => {
  const form = document.getElementById("browser-call");
  if (!form) return;
  const status = document.getElementById("browser-status"), go = form.querySelector("button[type=submit]");
  const hang = document.getElementById("browser-hangup"), report = document.getElementById("browser-report");
  const say = (msg, cls = "") => { status.textContent = msg; status.className = `status ${cls}`; };
  const SDK = "https://cdn.jsdelivr.net/npm/@twilio/voice-sdk@2/dist/twilio.min.js";
  const loadSdk = () => window.Twilio?.Device ? Promise.resolve() : new Promise((ok, fail) => {
    const s = document.createElement("script");
    s.src = SDK; s.onload = ok; s.onerror = fail; document.head.append(s);
  });
  let call = null, device = null, starred = false;
  const reset = () => { hang.hidden = true; go.disabled = false; device?.destroy(); device = null; };

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const access_code = form.access_code.value.trim();
    if (!access_code) return say("Enter the access code.", "err");
    go.disabled = true; report.hidden = true; say("Getting the line ready…");
    try {
      const r = await fetch("/api/voice-token", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ access_code }) });
      let body = {};
      try { body = await r.json(); } catch { /* non-JSON error page */ }
      if (!r.ok) { go.disabled = false; return say(body.error || "The browser call isn't switched on for this server yet.", "err"); }
      await loadSdk();
      device = new Twilio.Device(body.token, { closeProtection: true });
      call = await device.connect();
      starred = false; hang.textContent = "End call *";
      say("Connecting. You'll hear the disclaimer first.", "ok");
      hang.hidden = false;
      call.on("accept", () => say("On the call. End call (or *) finishes the scenario and plays your debrief.", "ok"));
      call.on("disconnect", async () => {
        reset();
        const sid = call.parameters?.CallSid;
        say("Call ended.");
        if (!sid) return;
        const f = await fetch(`/api/calls/by-sid/${encodeURIComponent(sid)}`);
        const d = f.ok ? await f.json() : {};
        if (d.end_reason === "break_character") return say("Call ended. If you have a real emergency, hang up and dial 911.", "err");
        if (d.call_id) { report.href = `/report.html?id=${encodeURIComponent(d.call_id)}`; report.hidden = false; }
      });
      call.on("error", () => say("The call dropped. Check your microphone permission and try again.", "err"));
    } catch {
      reset();
      say("The call couldn't start. Allow the microphone, or take a practice call above instead.", "err");
    }
  });
  // First press: star, so the relay ends the scenario and plays the debrief. If no relay answers, the second press hangs up.
  hang.addEventListener("click", () => {
    if (!starred) { starred = true; call?.sendDigits("*"); hang.textContent = "Hang up now"; }
    else call?.disconnect();
  });
})();
