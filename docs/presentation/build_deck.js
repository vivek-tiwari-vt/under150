// Builds docs/presentation/deck.pptx from docs/presentation/deck.json.
// Usage: node build_deck.js path/to/deck.json path/to/out.pptx
// deck.json shape:
// { "title": "...", "subtitle": "...", "theme": { "dark": "1B1F3B", "light": "F7F4EE", "accent": "E4572E", "accent2": "2E86AB", "muted": "6B7280" },
//   "slides": [ { "kind": "title|section|bullets|stat|two-col|table|closing",
//                 "title": "...", "bullets": ["..."], "left": ["..."], "right": ["..."],
//                 "leftTitle": "...", "rightTitle": "...", "stats": [{"value":"95%","label":"..."}],
//                 "table": [["h1","h2"],["a","b"]], "notes": "speaker notes" } ] }
const fs = require("fs");
const path = require("path");
let pptxgen;
try { pptxgen = require("pptxgenjs"); } catch (e) {
  try { pptxgen = require(path.join(process.cwd(), "node_modules", "pptxgenjs")); }
  catch (e2) { console.error("pptxgenjs missing: run `npm install` in docs/presentation first"); process.exit(1); }
}

const [, , inPath, outPath] = process.argv;
const spec = JSON.parse(fs.readFileSync(inPath, "utf8"));
const T = Object.assign({ dark: "1B1F3B", light: "F7F4EE", accent: "E4572E", accent2: "2E86AB", muted: "6B7280", head: "Georgia", body: "Calibri" }, spec.theme || {});

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.title = spec.title || "Deck";
pres.theme = { headFontFace: T.head, bodyFontFace: T.body };
const W = 13.33, H = 7.5;

function footer(slide, dark) {
  slide.addText(spec.footer || spec.title || "", { x: 0.5, y: H - 0.45, w: 9, h: 0.3, fontSize: 10, color: dark ? "BBBBBB" : T.muted, isTextBox: true, margin: 0 });
}
function dot(slide, x, y, color) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: 0.22, h: 0.22, fill: { color }, line: { color } });
}
function titleText(slide, text, dark) {
  dot(slide, 0.5, 0.62, T.accent);
  slide.addText(text, { x: 0.85, y: 0.4, w: W - 1.4, h: 0.7, fontFace: T.head, fontSize: 30, bold: true, color: dark ? "FFFFFF" : T.dark, isTextBox: true, margin: 0 });
}
function bulletList(items, opts) {
  return items.map((b, i) => ({ text: b, options: { bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 12 } }));
}

(spec.slides || []).forEach((s, idx) => {
  const slide = pres.addSlide();
  const dark = ["title", "section", "closing"].includes(s.kind);
  slide.background = { color: dark ? T.dark : T.light };
  if (s.kind === "title" || s.kind === "closing") {
    dot(slide, 0.8, 2.1, T.accent); dot(slide, 1.15, 2.1, T.accent2);
    slide.addText(s.title || spec.title, { x: 0.8, y: 2.5, w: W - 1.6, h: 1.3, fontFace: T.head, fontSize: 48, bold: true, color: "FFFFFF", isTextBox: true, margin: 0 });
    if (s.subtitle || spec.subtitle) slide.addText(s.subtitle || spec.subtitle, { x: 0.8, y: 3.9, w: W - 1.6, h: 0.9, fontSize: 22, color: "DDDDDD", isTextBox: true, margin: 0 });
    if (s.bullets) slide.addText(bulletList(s.bullets), { x: 0.8, y: 4.9, w: W - 1.6, h: 1.8, fontSize: 18, color: "DDDDDD", isTextBox: true, margin: 0 });
  } else if (s.kind === "section") {
    slide.addText(s.title, { x: 0.8, y: 2.8, w: W - 1.6, h: 1.2, fontFace: T.head, fontSize: 40, bold: true, color: "FFFFFF", isTextBox: true, margin: 0 });
    if (s.subtitle) slide.addText(s.subtitle, { x: 0.8, y: 4.0, w: W - 1.6, h: 0.8, fontSize: 20, color: T.accent, isTextBox: true, margin: 0 });
  } else if (s.kind === "stat") {
    titleText(slide, s.title, false);
    const stats = s.stats || [];
    const n = Math.max(stats.length, 1), gap = 0.3, cw = (W - 1.0 - gap * (n - 1)) / n;
    stats.forEach((st, i) => {
      const x = 0.5 + i * (cw + gap);
      slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: cw, h: 3.2, fill: { color: "FFFFFF" }, line: { color: "E5E7EB" }, rectRadius: 0.15 });
      slide.addText(st.value, { x: x + 0.2, y: 1.9, w: cw - 0.4, h: 1.4, fontFace: T.head, fontSize: 54, bold: true, color: i % 2 ? T.accent2 : T.accent, align: "center", isTextBox: true, margin: 0 });
      slide.addText(st.label, { x: x + 0.2, y: 3.4, w: cw - 0.4, h: 1.2, fontSize: 16, color: T.dark, align: "center", isTextBox: true, margin: 0 });
    });
    if (s.bullets) slide.addText(bulletList(s.bullets), { x: 0.5, y: 5.1, w: W - 1, h: 1.7, fontSize: 16, color: T.dark, isTextBox: true, margin: 0 });
  } else if (s.kind === "two-col") {
    titleText(slide, s.title, false);
    [["leftTitle", "left", 0.5, T.accent], ["rightTitle", "right", W / 2 + 0.1, T.accent2]].forEach(([tk, lk, x, c]) => {
      slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.5, w: W / 2 - 0.6, h: 5.3, fill: { color: "FFFFFF" }, line: { color: c, width: 1.5 }, rectRadius: 0.12 });
      if (s[tk]) slide.addText(s[tk], { x: x + 0.3, y: 1.7, w: W / 2 - 1.2, h: 0.6, fontSize: 20, bold: true, color: c, isTextBox: true, margin: 0 });
      slide.addText(bulletList(s[lk] || []), { x: x + 0.3, y: 2.4, w: W / 2 - 1.2, h: 4.2, fontSize: 19, color: T.dark, valign: "top", isTextBox: true, margin: 0 });
    });
  } else if (s.kind === "table") {
    titleText(slide, s.title, false);
    const rows = (s.table || []).map((r, ri) => r.map(c => ({ text: String(c), options: ri === 0 ? { bold: true, color: "FFFFFF", fill: { color: T.dark } } : { color: T.dark, fill: { color: ri % 2 ? "FFFFFF" : "F1EFEA" } } })));
    if (rows.length) slide.addTable(rows, { x: 0.5, y: 1.5, w: W - 1, fontSize: 16, border: { type: "solid", color: "E5E7EB", pt: 0.5 }, autoPage: false });
  } else {
    titleText(slide, s.title, false);
    slide.addText(bulletList(s.bullets || []), { x: 0.85, y: 1.5, w: W - 1.7, h: 5.3, fontSize: 24, color: T.dark, valign: "top", isTextBox: true, margin: 0 });
  }
  footer(slide, dark);
  slide.addText(String(idx + 1), { x: W - 1.0, y: H - 0.45, w: 0.5, h: 0.3, fontSize: 10, color: dark ? "BBBBBB" : T.muted, align: "right", isTextBox: true, margin: 0 });
  if (s.notes) slide.addNotes(s.notes);
});

pres.writeFile({ fileName: outPath }).then(() => console.log("wrote " + outPath));
