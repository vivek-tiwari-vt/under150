// Builds docs/presentation/deck.pptx from docs/presentation/deck.json, in the site's "quiet console" look
// (docs/DESIGN.md): grey is normal, amber only marks the 1:30 line, red only the 2:30 line, green only "done before its line".
// Usage: node build_deck.js deck.json deck.pptx            the whole deck
//        node build_deck.js deck.json one.pptx --only 3    slide 3 alone (render.sh uses this for per-slide images)
//        node build_deck.js deck.json --md SLIDES.md       the slides and notes as Markdown
// deck.json: { "title", "footer", "slides": [ { "kind": "title|clock|bullets|two-col|table|screen|closing", "title", "subtitle",
//   "images": [ { "src": "screens/x.jpg", "w": inches, "caption" } ]  (screen: real captures in a row, alt text in "notes"),
//   "bullets": [], "leftTitle", "left": [], "rightTitle", "right": [], "table": [["head", ...], [...]], "caption",
//   "bar": { "at": 150 }, "notes" } ] }.  A table cell "TBD" is drawn muted: nothing live is filled in by hand.
const fs = require("fs");
const path = require("path");

const args = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(args[0], "utf8"));
const slides = spec.slides || [];

if (args[1] === "--md") {
  const md = [`# ${spec.title}: slides`, "", "Generated from `deck.json` by `node build_deck.js deck.json --md SLIDES.md`. Edit `deck.json`, not this file.", ""];
  slides.forEach((s, i) => {
    md.push(`## ${i + 1}. ${s.title} (${s.kind})`, "");
    if (s.subtitle) md.push(s.subtitle, "");
    if (s.bar) md.push("[0:00 to 3:00 bar: 1:30 recognition line, 2:30 instructions line]", "");
    if (s.leftTitle) md.push(`**${s.leftTitle}**`, ...s.left.map((b) => `- ${b}`), "", `**${s.rightTitle}**`, ...s.right.map((b) => `- ${b}`), "");
    if (s.table) md.push(`| ${s.table[0].join(" | ")} |`, `|${s.table[0].map(() => "---").join("|")}|`, ...s.table.slice(1).map((r) => `| ${r.join(" | ")} |`), "");
    if (s.bullets) md.push(...s.bullets.map((b) => `- ${b}`), "");
    if (s.images) md.push(...s.images.map((im) => `![${im.caption}](${im.src})`), "");
    if (s.caption) md.push(`_${s.caption}_`, "");
    if (s.notes) md.push(`> Speaker notes: ${s.notes}`, "");
  });
  fs.writeFileSync(args[2], md.join("\n"));
  console.log("wrote " + args[2]);
  process.exit(0);
}

let pptxgen;
try { pptxgen = require("pptxgenjs"); } catch (e) {
  try { pptxgen = require(path.join(process.cwd(), "node_modules", "pptxgenjs")); }
  catch (e2) { console.error("pptxgenjs missing: run `npm install` in docs/presentation first"); process.exit(1); }
}

// Same values as web/styles.css :root.
const C = { bg: "0F1114", surface: "16191D", raised: "1D2126", line: "2B3038", text: "E6E8EB", muted: "A0A7B1",
  amber: "E8A33C", red: "F0635B", green: "46C688" };
const FONT = "Helvetica Neue";   // the site uses system-ui; PowerPoint on Windows substitutes Arial
const W = 13.333, H = 7.5, X = 0.75, CW = W - 2 * X;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.title = spec.title || "Deck";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };

const txt = (slide, text, o) => slide.addText(text, { fontFace: FONT, color: C.text, margin: 0, isTextBox: true, valign: "top", ...o });
const rect = (slide, x, y, w, h, fill, line) => slide.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: fill }, line: line ? { color: line, width: 0.75 } : { type: "none" } });

// The banner every page of the site carries.
function chrome(slide, n) {
  rect(slide, 0, 0, W, 0.42, C.surface);
  rect(slide, 0, 0.42, W, 0.01, C.line);
  slide.addText([{ text: "Training line. Not 911. ", options: { bold: true, color: C.text } },
    { text: "If you have a real emergency, hang up and dial 911.", options: { color: C.muted } }],
  { x: 0, y: 0.06, w: W, h: 0.3, fontFace: FONT, fontSize: 11, align: "center", margin: 0 });
  txt(slide, spec.footer || "", { x: X, y: H - 0.5, w: 9, h: 0.25, fontSize: 10, color: C.muted });
  txt(slide, String(n), { x: W - X - 0.6, y: H - 0.5, w: 0.6, h: 0.25, fontSize: 10, color: C.muted, align: "right" });
}

// The 0:00 to 3:00 call clock: grey track, amber mark at 1:30, red at 2:30, optional fill and dot up to `at` seconds.
function bar(slide, y, { at = null, w = CW, captions = false } = {}) {
  const k = (s) => X + (w * s) / 180;
  rect(slide, X, y, w, 0.07, C.line);
  if (at != null) {
    rect(slide, X, y, k(at) - X, 0.07, C.muted);
    slide.addShape(pres.shapes.OVAL, { x: k(at) - 0.09, y: y - 0.055, w: 0.18, h: 0.18, fill: { color: C.text }, line: { type: "none" } });
  }
  [[90, C.amber], [150, C.red]].forEach(([s, c]) => rect(slide, k(s) - 0.015, y - 0.16, 0.03, 0.39, c));
  const lab = (s, label, color, align) => txt(slide, label, { x: align === "left" ? k(s) : align === "right" ? k(s) - 1 : k(s) - 0.5, y: y + 0.3,
    w: 1, h: 0.3, fontSize: 13, color, align, bold: color !== C.muted });
  lab(0, "0:00", C.muted, "left"); lab(90, "1:30", C.amber, "center"); lab(150, "2:30", C.red, "center"); lab(180, "3:00", C.muted, "right");
  if (captions) {
    txt(slide, "Recognition, stated or inferred", { x: k(90) - 1.6, y: y + 0.65, w: 3.2, h: 0.3, fontSize: 13, color: C.muted, align: "center" });
    txt(slide, "Required instructions complete", { x: k(150) - 1.6, y: y + 0.65, w: 3.2, h: 0.3, fontSize: 13, color: C.muted, align: "center" });
  }
}

// Pixel size of a PNG (bytes 16 and 20) or a JPEG (its start-of-frame marker), for the image's aspect ratio.
function pixels(buf) {
  if (buf.readUInt32BE(0) === 0x89504e47) return [buf.readUInt32BE(16), buf.readUInt32BE(20)];
  for (let i = 2; i < buf.length; i += 2 + buf.readUInt16BE(i + 2)) {
    const m = buf[i + 1];
    if (m >= 0xc0 && m <= 0xcf && m !== 0xc4 && m !== 0xc8 && m !== 0xcc) return [buf.readUInt16BE(i + 7), buf.readUInt16BE(i + 5)];
  }
  throw new Error("not a PNG or JPEG");
}

const heading = (slide, t) => txt(slide, t, { x: X, y: 0.95, w: CW, h: 0.8, fontSize: 32, bold: true, valign: "bottom" });
// Plain paragraphs, no bullet glyphs: pptxgenjs can't colour a bullet, and some renderers draw it black on the dark page.
const list = (items, size, color = C.text) => items.map((b, i) => ({ text: b, options: { color, breakLine: i < items.length - 1,
  paraSpaceAfter: size * 0.8 } }));

function add(s, n) {
  const slide = pres.addSlide();
  slide.background = { color: C.bg };
  chrome(slide, n);
  if (s.kind === "title" || s.kind === "closing") {
    txt(slide, s.title, { x: X, y: 1.45, w: CW, h: 1.2, fontSize: 60, bold: true, valign: "bottom" });
    if (s.subtitle) txt(slide, s.subtitle, { x: X, y: 2.8, w: CW * 0.8, h: 1.1, fontSize: 24, color: C.muted });
    if (s.bar) bar(slide, 4.45, { at: s.bar.at });
    if (s.bullets) txt(slide, list(s.bullets, 18), { x: X, y: 5.4, w: CW, h: 1.4, fontSize: 18, color: C.text });
  } else if (s.kind === "clock") {
    heading(slide, s.title);
    if (s.subtitle) txt(slide, s.subtitle, { x: X, y: 1.85, w: CW, h: 0.5, fontSize: 18, color: C.muted });
    bar(slide, 3.0, { at: s.bar && s.bar.at, captions: true });
    if (s.bullets) txt(slide, list(s.bullets, 18), { x: X, y: 4.45, w: CW, h: 2.4, fontSize: 18 });
  } else if (s.kind === "two-col") {
    heading(slide, s.title);
    const cw = (CW - 0.3) / 2;
    [[s.leftTitle, s.left, X], [s.rightTitle, s.right, X + cw + 0.3]].forEach(([t, items, x]) => {
      slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.0, w: cw, h: 4.7, fill: { color: C.surface }, line: { color: C.line, width: 0.75 }, rectRadius: 0.08 });
      txt(slide, t, { x: x + 0.35, y: 2.25, w: cw - 0.7, h: 0.45, fontSize: 15, bold: true, color: C.muted });
      txt(slide, list(items, 18), { x: x + 0.35, y: 2.85, w: cw - 0.7, h: 3.7, fontSize: 18 });
    });
  } else if (s.kind === "table") {
    heading(slide, s.title);
    const rows = s.table.map((r, ri) => r.map((c, ci) => ({ text: String(c), options: {
      bold: ri === 0 || (ci === 0 && s.boldFirstCol), color: ri === 0 || c === "TBD" ? C.muted : C.text,
      fontSize: ri === 0 ? 13 : ci === 0 && s.monoFirstCol ? 12.5 : 15, fontFace: ci === 0 && s.monoFirstCol && ri ? "Menlo" : FONT,
      border: [{ type: "none" }, { type: "none" }, { type: "solid", pt: 0.75, color: C.line }, { type: "none" }],
      fill: { color: C.bg }, margin: [0.09, 0.12, 0.09, 0.12], valign: "middle" } })));
    slide.addTable(rows, { x: X, y: 2.0, w: CW, colW: s.colW, autoPage: false });
    if (s.caption) txt(slide, s.caption, { x: X, y: H - 1.25, w: CW, h: 0.6, fontSize: 13, color: C.muted, valign: "bottom" });
  } else if (s.kind === "screen") {
    // Images sit in one row under the heading, scaled to their given widths, each with a caption under it.
    heading(slide, s.title);
    const gap = 0.35, total = s.images.reduce((a, im) => a + im.w, 0) + gap * (s.images.length - 1);
    let x = X + (CW - total) / 2;
    s.images.forEach((im) => {
      const file = path.join(__dirname, im.src), [pw, ph] = pixels(fs.readFileSync(file));
      const h = (im.w * ph) / pw;
      slide.addImage({ path: file, x, y: 2.05, w: im.w, h });
      slide.addShape(pres.shapes.RECTANGLE, { x, y: 2.05, w: im.w, h, fill: { type: "none" }, line: { color: C.line, width: 0.75 } });
      if (im.caption) txt(slide, im.caption, { x, y: 2.05 + h + 0.18, w: im.w, h: 0.9, fontSize: 15, color: C.muted });
      x += im.w + gap;
    });
  } else {
    heading(slide, s.title);
    txt(slide, list(s.bullets || [], 22), { x: X, y: 2.05, w: CW, h: 4.7, fontSize: 22 });
  }
  if (s.notes) slide.addNotes(s.notes);
}

const only = args.indexOf("--only");
if (only > -1) { const n = +args[only + 1]; add(slides[n - 1], n); }
else slides.forEach((s, i) => add(s, i + 1));
// pptxgenjs 3.12 stores every part uncompressed whatever its compression flag says: deflate the zip once more.
const JSZip = require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs", { paths: [process.cwd(), __dirname] })] }));
pres.write({ outputType: "nodebuffer" })
  .then((buf) => JSZip.loadAsync(buf))
  .then((zip) => zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE", compressionOptions: { level: 9 } }))
  .then((buf) => { fs.writeFileSync(args[1], buf); console.log("wrote " + args[1]); });
