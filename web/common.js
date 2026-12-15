// Shared by index, practice and report. No framework, no build step.
const U150 = {
  TYPES: {
    cardiac_arrest: { label: "Cardiac arrest", kind: "Timed against 1:30 and 2:30" },
    choking: { label: "Choking", kind: "Checklist" },
    stroke: { label: "Stroke", kind: "Checklist" },
    overdose: { label: "Overdose", kind: "Checklist" },
    structure_fire: { label: "Structure fire", kind: "Checklist" },
    domestic_violence: { label: "Domestic violence", kind: "Checklist" },
  },
  T90: 90000,
  T150: 150000,
  COMPRESSION: new Set(["instructed_floor", "instructed_hands", "instructed_push", "instructed_count", "instructed_continue"]),
  /** Which line an event is measured against: compression steps vs 150 s, everything else vs 90 s.
   *  Only cardiac arrest is timed: on a checklist call nothing is ever "late". */
  limitFor(type, callType = "cardiac_arrest") {
    if (callType !== "cardiac_arrest") return Infinity;
    return this.COMPRESSION.has(type) ? this.T150 : this.T90;
  },
  reducedMotion: () => matchMedia("(prefers-reduced-motion: reduce)").matches,
  /** ms -> "m:ss"; null -> "--:--" */
  fmt(ms) {
    if (ms == null) return "--:--";
    const s = Math.max(0, Math.floor(ms / 1000));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  },
  esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  },
  async getJSON(url) {
    const r = await fetch(url, { headers: { Accept: "application/json" } });
    if (!r.ok) throw new Error(`${r.status}`);
    return r.json();
  },
  /** Scenario cards, cardiac arrest first, then call types in TYPES order. */
  async scenarios() {
    const order = Object.keys(this.TYPES);
    return (await this.getJSON("/api/scenarios"))
      .sort((a, b) => order.indexOf(a.call_type) - order.indexOf(b.call_type) || a.id.localeCompare(b.id));
  },
  // Curveball scenarios need a second voice or a real drop, so the phone line can't run them (D22).
  // shortcut: mirrors the server's PHONE_IDS until /api/scenarios says it per card (s.phone); drop the set then.
  SIM_ONLY: new Set(["s4_hard_to_calm", "s5_dropped_call", "s6_bystander"]),
  phoneOk(s) { return s.phone ?? !this.SIM_ONLY.has(s.id); },
  lockIcon: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="7" width="10" height="7" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>',
};
