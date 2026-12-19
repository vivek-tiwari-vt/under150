// Only count the live site. Query strings can contain private report and drill IDs.
if (location.origin === "https://under150.vercel.app") {
  window.va = window.va || function (...args) { (window.vaq ||= []).push(args); };
  window.va("beforeSend", (event) => {
    if (event.type !== "pageview") return null;
    return { ...event, url: location.origin + location.pathname };
  });
  const script = document.createElement("script");
  script.src = "/_vercel/insights/script.js";
  document.head.appendChild(script);
}
