// Phase 4 (US9): wire the simulator to POST /api/sim/turn and render caller replies and events.
// Phase 3 (US2): wire the ring form to POST /api/ring-me {to, access_code}.
// The clock starts on the first simulator turn and marks 90 s and 150 s.
const sessionId = crypto.randomUUID();
let t0 = null;
document.getElementById("sim-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (t0 === null) t0 = performance.now();
  // TODO(Phase 4): send {session_id: sessionId, scenario_id, text, t_ms: performance.now() - t0}
});
document.getElementById("ring-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  // TODO(Phase 3): POST /api/ring-me and show "Calling you now" or the refusal reason
});
