// Theme and motion, shared by every page. Loaded in <head> so the saved theme applies before first paint.
// Motion here only answers an action or shows what changed (docs/DESIGN.md). All of it stands still under reduced motion.
(() => {
  const root = document.documentElement;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!still()) root.classList.add("fx");   // without this class every chart is already drawn: no JS, no blank figures
  let saved = null;
  try { saved = localStorage.getItem("u150-theme"); } catch { /* private mode: follow the system */ }
  if (saved === "light" || saved === "dark") root.dataset.theme = saved;
  const isDark = () => (root.dataset.theme || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark")) === "dark";

  const SUN = '<svg class="sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
  const MOON = '<svg class="moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>';
  const TICK = '<svg class="tick" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10" pathLength="1"/><path d="M7 12.5l3.5 3.5L17 9" pathLength="1"/></svg>';

  /** Flip the theme; the new one spreads from the toggle like ink where View Transitions exist. */
  function flip(btn) {
    const next = isDark() ? "light" : "dark";
    const apply = () => {
      root.dataset.theme = next;
      btn.setAttribute("aria-pressed", String(next === "dark"));
      try { localStorage.setItem("u150-theme", next); } catch { /* not saved; still applied */ }
    };
    if (!document.startViewTransition || still()) return apply();
    const r = btn.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    const far = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    document.startViewTransition(apply).ready.then(() => root.animate(
      { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${far}px at ${x}px ${y}px)`] },
      { duration: 520, easing: "cubic-bezier(.3,0,.1,1)", pseudoElement: "::view-transition-new(root)" }));
  }

  /** Roll each digit of a "m:ss" readout into place. Screen readers get the plain text. */
  function odo(el, text) {
    if (el._odo === text) return;
    const fresh = !el._odo || el._odo.length !== text.length || /\d/.test(el._odo) !== /\d/.test(text);
    el._odo = text;
    if (fresh) {
      el.innerHTML = `<span class="visually-hidden"></span><span class="odo" aria-hidden="true">${[...text].map((c) =>
        /\d/.test(c) ? `<span class="d"><span>${"0123456789".replace(/./g, "<i>$&</i>")}</span></span>` : `<span>${c}</span>`).join("")}</span>`;
      el.offsetWidth;   // lay the zeros out first, so the first value rolls in too
    }
    el.firstChild.textContent = text;
    [...el.lastChild.children].forEach((d, i) => { if (d.className === "d") d.firstChild.style.setProperty("--d", text[i]); });
  }

  /** Clock digits that resolve, left to right, into the headline. Runs once. */
  function scramble(el) {
    const text = el.textContent.trim();
    if (still() || !text) return;
    el.style.minHeight = `${el.offsetHeight}px`;   // the line breaks may shift while it resolves; the page must not
    el.setAttribute("aria-label", text);
    el.innerHTML = '<span aria-hidden="true"></span>';
    const out = el.firstChild, MS = 900, t0 = performance.now();
    let last = 0;
    const frame = (now) => {
      const k = Math.min(1, (now - t0) / MS);
      if (now - last > 45 || k === 1) {
        last = now;
        out.textContent = [...text].map((c, i) => (c === " " || i < k * text.length ? c : "0123456789"[Math.random() * 10 | 0])).join("");
      }
      if (k < 1) requestAnimationFrame(frame); else el.style.minHeight = "";
    };
    requestAnimationFrame(frame);
  }

  window.FX = { odo, scramble };

  document.addEventListener("DOMContentLoaded", () => {
    const bar = document.querySelector(".topbar");
    if (bar) {
      const btn = document.createElement("button");
      btn.type = "button"; btn.className = "theme";
      btn.setAttribute("aria-label", "Dark theme"); btn.setAttribute("aria-pressed", String(isDark()));
      btn.innerHTML = SUN + MOON;
      btn.addEventListener("click", () => flip(btn));
      bar.append(btn);
    }
    const h = document.querySelector("[data-scramble]");
    if (h) scramble(h);
    // Figures arrive when you reach them: [data-in] gets .in (CSS draws the chart), [data-odo] rolls its number once.
    const seen = new IntersectionObserver((es) => es.forEach((e) => {
      if (!e.isIntersecting) return;
      seen.unobserve(e.target);
      e.target.classList.add("in");
      if (e.target.dataset.odo !== undefined) odo(e.target, e.target.textContent.trim());
    }), { threshold: 0.35 });
    document.querySelectorAll("[data-in], [data-odo]").forEach((el) => seen.observe(el));
    // "Saved" should be felt: any status line that turns ok gets a tick that draws itself, and a pulse.
    new MutationObserver((muts) => muts.forEach(({ target: el }) => {
      if (!el.classList?.contains("status") || !el.classList.contains("ok") || !el.textContent.trim() || el.querySelector(".tick")) return;
      el.insertAdjacentHTML("afterbegin", TICK);
    })).observe(document.body, { subtree: true, attributes: true, attributeFilter: ["class"], childList: true });
  });
})();
