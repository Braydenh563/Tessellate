// Contact sheets of the drawn figures: every part, whole figures and Atlas's moods, light and dark, 24 to 200 px.
// `node scratchpad/ui-sweeps/figuresheet.js [ref]` draws the files as they are at `ref` ("now", else the working tree)
// with no server: the character files run in a blank page over small stubs. Invented names only. PNGs go to $OUT.
// `CHECK=kinds` measures silhouettes instead: every kind solid black, the whole figure 24 px wide and the head in a circle
// at 28, 32 and 40 px, the nearest pairs by overlap (IoU); `PAIRS=20` lists more. Its sheets (both themes) go to $OUT.
const cp = require("child_process");
const fs = require("fs");
const path = require("path");
const { chromium } = require("/opt/node22/lib/node_modules/playwright");
const ROOT = path.resolve(__dirname, "../..");
const REF = process.argv[2] || "";
const OUT = process.env.OUT || path.join(require("os").tmpdir(), "figuresheet");
const ONLY = (process.env.ONLY || "").split(",").filter(Boolean);
const CHECK = process.env.CHECK || "";
const read = (file) => (REF ? cp.execFileSync("git", ["show", `${REF}:frontend${file}`], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 26 }) : fs.readFileSync(`${ROOT}/frontend${file}`, "utf8"));

const bundle = read("/js/lazy-entries.js").match(/ characters: \[([^\]]+)\]/)[1].match(/\/(?:js|css)\/[\w-]+\.(?:js|css)/g);
const cut = (text, start) => text.slice(text.indexOf(start), text.indexOf("\n}\n", text.indexOf(start)) + 3);
const STUBS = `
  ${cut(read("/js/prefs.js"), "function hexRgb(")}
  hexRgb.six ??= (v) => /^#[0-9a-f]{6}$/i.test(v || "");
  const keysOr = () => () => {}, onViewportResize = () => {}, onDomReady = () => {};
  window.sheetPrefs = {};
  const appearancePref = (key, fallback) => window.sheetPrefs[key] ?? fallback;
  const reducedMotionWanted = () => false;
  const userMarkSeed = () => window.sheetMe || "";`;

const PEOPLE = ["Rosalind", "Teo", "Marisol", "Ifeoma", "Anders", "Priya", "Kwame", "Yuki", "Bram", "Noor", "Celeste", "Dov", "Wizard Ada", "Pirate Finn", "Sleepy panda", "Robot chef", "Dragon knight", "Fox reader", "Penguin", "Axolotl", "Ghost", "Bee", "Unicorn", "Octopus"];

function paint({ sheet, people }) {
  const root = document.body;
  root.replaceChildren();
  const K = window.AvatarKit;
  const add = (tag, cls, parent, text) => Object.assign(parent.appendChild(document.createElement(tag)), { className: cls, textContent: text || "" });
  const cell = (row, svg, label) => {
    const c = add("div", "c", row);
    c.append(svg);
    if (label) add("small", "", c, label);
  };
  const figure = (seed, w, mode) => {
    const svg = K.drawCharacter(seed, w, mode);
    if (mode === "figure") svg.classList.add("nm-figure");
    return svg;
  };
  const styled = (style, w, mode, name = "Sheet") => {
    window.sheetMe = name;
    window.setOwnNameMarkStyle(style);
    const svg = figure(name, w, mode);
    window.sheetMe = "";
    return svg;
  };
  if (sheet === "people") {
    for (const [w, mode] of [[24, "mini"], [32, "mark"], [48, "mark"], [96, "figure"]]) {
      const row = add("div", "r", root);
      for (const name of people) cell(row, figure(name, w, mode), mode === "figure" ? name : "");
    }
    const big = add("div", "r", root);
    for (const name of people.slice(0, 7)) cell(big, figure(name, 200, "figure"));
  } else if (sheet === "atlas") {
    for (const look of ["masculine", "feminine"]) {
      window.sheetPrefs["face-look"] = look;
      for (const w of [24, 40, 100, 200]) {
        const row = add("div", "r", root);
        for (const mood of Object.keys(ATLAS_MOODS)) cell(row, atlasDraw(w, mood), w >= 100 ? mood : "");
      }
    }
    window.sheetPrefs = {};
  } else if (sheet === "shuffle") {
    const make = window.nameMarkShuffled;
    for (let r = 0; r < 4; r += 1) {
      const row = add("div", "r", root);
      for (let i = 0; i < 14; i += 1) cell(row, styled(make ? make({}, r * 14 + i + 1) : { variant: r * 14 + i + 1 }, 100, "figure"));
    }
  } else if (sheet === "costumes" || sheet === "kinds") {
    const part = sheet === "costumes" ? "costume" : "kind";
    //: An older ref has no kind to pick: there an animal came from the name alone, so its name is what is drawn.
    const byName = !K.NM_NEW_PARTS && part === "kind";
    const values = K.NM_NEW_PARTS ? K.NM_NEW_PARTS[part]() : byName ? Object.keys(K.NAME_MARK_CREATURES) : [];
    const draw = (value, i, w, mode) => (byName ? figure(value, w, mode) : styled({ [part]: value }, w, mode, people[i % 12]));
    for (const [w, mode] of [[118, "figure"], [40, "mark"], [24, "mini"]]) {
      const row = add("div", w > 100 ? "r wide" : "r", root);
      values.forEach((value, i) => cell(row, draw(value, i, w, mode), w > 100 ? value : ""));
    }
  } else {
    const base = { look: "neutral", mood: "happy", hair: "none", hat: "none", eyewear: "none", hand: "none", outfit: "tee", skin: "peach", hairtone: "brown" };
    for (const [key, label, options] of PROFILE_LOOK_PARTS) {
      if (["kind", "costume"].includes(key)) continue;
      if (["look", "mood"].includes(key) !== (sheet === "faces")) continue;
      add("h3", "", root, label);
      const row = add("div", "r", root);
      for (const value of options()) cell(row, styled({ ...base, [key]: value, ...(({ hairtone: { hair: "crop" }, hattone: { hat: "bucket" }, bottomtone: { bottoms: "trousers" }, extratone: { neck: "scarf" }, eyetone: { eyes: "round" } })[key] || {}) }, 74, "figure"), value);
      const small = add("div", "r", root);
      for (const value of options()) cell(small, styled({ ...base, [key]: value, ...(({ hairtone: { hair: "crop" }, hattone: { hat: "bucket" }, bottomtone: { bottoms: "trousers" }, extratone: { neck: "scarf" }, eyetone: { eyes: "round" } })[key] || {}) }, 24, "mini"));
    }
  }
}

//: One kind's mask: the drawing as an image on a canvas, a pixel in when it is more than half opaque. A figure is drawn
//: in one fixed box for all (so they align); a head is its own mark, cut to the circle a list shows it in.
async function masks(size) {
  const K = window.AvatarKit;
  const figure = size === "figure";
  const out = {};
  for (const kind of K.NM_NEW_PARTS.kind()) {
    window.sheetMe = "Sheet";
    window.setOwnNameMarkStyle({ kind, look: "neutral", mood: "happy", hair: "none", hat: "none", eyewear: "none", hand: "none", outfit: "tee" });
    const svg = K.drawCharacter("Sheet", figure ? 24 : size, figure ? "figure" : size <= 28 ? "mini" : "mark");
    window.sheetMe = "";
    for (const el of svg.querySelectorAll(".nmc-shadow, .nmp, .nmb-hold, .nmc-hair-crown, title")) el.remove();
    //: 24 px of the body's 64 units, with room round it for wings, ears and tails.
    if (figure) svg.setAttribute("viewBox", "-16 -28 96 124");
    const [w, h] = figure ? [36, 46.5] : [size, size];
    //: Four canvas pixels a screen pixel, so an edge counts for the share of it that is covered.
    const k = 4;
    svg.setAttribute("width", w * k);
    svg.setAttribute("height", h * k);
    svg.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    const img = new Image();
    img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(svg))}`;
    await img.decode();
    const c = Object.assign(document.createElement("canvas"), { width: Math.round(w * k), height: Math.round(h * k) });
    const g = c.getContext("2d");
    if (!figure) g.arc(c.width / 2, c.height / 2, c.width / 2, 0, Math.PI * 2), g.clip();
    g.drawImage(img, 0, 0, c.width, c.height);
    const data = g.getImageData(0, 0, c.width, c.height).data;
    out[kind] = Array.from({ length: c.width * c.height }, (_, i) => (data[i * 4 + 3] > 127 ? 1 : 0));
  }
  return out;
}

function nearest(all) {
  const kinds = Object.keys(all);
  const pairs = [];
  for (let i = 0; i < kinds.length; i += 1) {
    for (let j = i + 1; j < kinds.length; j += 1) {
      const a = all[kinds[i]];
      const b = all[kinds[j]];
      let both = 0;
      let either = 0;
      for (let p = 0; p < a.length; p += 1) (both += a[p] & b[p]), (either += a[p] | b[p]);
      pairs.push([both / either, kinds[i], kinds[j]]);
    }
  }
  return pairs.sort((x, y) => y[0] - x[0]);
}

function silhouettes() {
  const K = window.AvatarKit;
  document.body.replaceChildren();
  const add = (cls, parent) => Object.assign(parent.appendChild(document.createElement("div")), { className: cls });
  for (const size of [24, 28, 32, 40]) {
    const row = add(size === 24 ? "r sil" : "r sil round-row", document.body);
    for (const kind of K.NM_NEW_PARTS.kind()) {
      window.sheetMe = "Sheet";
      window.setOwnNameMarkStyle({ kind, look: "neutral", mood: "happy", hair: "none", hat: "none", eyewear: "none", hand: "none", outfit: "tee" });
      const box = add(size === 24 ? "" : "round", row);
      box.append(K.drawCharacter("Sheet", size, size === 24 ? "figure" : size <= 28 ? "mini" : "mark"));
      box.querySelector(".nmc-shadow")?.remove();
      if (size === 24) box.firstChild.classList.add("nm-figure"), (box.title = kind);
      window.sheetMe = "";
    }
  }
}

async function check(page, theme) {
  await page.evaluate(silhouettes);
  const file = path.join(OUT, `silhouettes-${REF ? "now" : "proposed"}-${theme}.png`);
  await page.screenshot({ path: file, fullPage: true });
  console.log(file);
  if (theme !== "light") return;
  for (const size of ["figure", 28, 32, 40]) {
    const all = await page.evaluate(masks, size);
    const pairs = nearest(all);
    const top = pairs.slice(0, Number(process.env.PAIRS || 12)).map(([v, a, b]) => `${a}/${b} ${v.toFixed(3)}`);
    const worst = Object.fromEntries(Object.keys(all).map((kind) => [kind, pairs.find((p) => p[1] === kind || p[2] === kind)[0]]));
    const median = Object.values(worst).sort()[Math.floor(Object.keys(worst).length / 2)];
    console.log(`${size === "figure" ? "figure 24px" : `head ${size}px`}: ${Object.keys(all).length} kinds, max ${pairs[0][0].toFixed(3)}, median nearest ${median.toFixed(3)}\n  ${top.join("\n  ")}`);
    if (process.env.NAMES) console.log(process.env.NAMES.split(",").map((kind) => { const p = pairs.find((q) => q[1] === kind || q[2] === kind); return `${kind}: ${p[1] === kind ? p[2] : p[1]} ${p[0].toFixed(3)}`; }).join(", "));
  }
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  // Atlas's colours are tokens in the theme sheet, and his held props' shapes are in his own.
  const css = ["/css/00-tokens-shell.css", "/css/05-sidebars-themes.css", ...bundle.filter((f) => f.endsWith(".css")), "/css/atlas-lazy.css"].map(read).join("\n");
  const js = bundle.filter((f) => f.endsWith(".js") && !f.includes("characters-ready")).map(read);
  const browser = await chromium.launch();
  await Promise.all([["light", "#fbfaf7", "#33302b"], ["dark", "#15151b", "#d9d6cf"]].map(async ([theme, paper, ink]) => {
    const page = await browser.newPage({ viewport: { width: 1640, height: 900 }, deviceScaleFactor: Number(process.env.SCALE || 1) });
    page.on("pageerror", (e) => console.error(e.message));
    await page.setContent(`<!doctype html><html data-theme="${theme}" data-mode="${theme}"><head></head><body></body></html>`);
    await page.addStyleTag({ content: css });
    await page.addStyleTag({ content: `html{background:${paper}!important}body{margin:0;padding:12px;background:${paper}!important;color:${ink};font:11px system-ui}.r{display:flex;flex-wrap:wrap;gap:10px;margin:8px 0;align-items:end}.r.wide{gap:44px 26px;margin-top:44px}.c small{position:relative;z-index:1;margin-top:2px;padding:0 3px;border-radius:4px;background:${paper}}.sil svg *{fill:${ink}!important;stroke:${ink}!important}.sil svg [fill=none]{fill:none!important}.round{border-radius:50%;overflow:hidden;box-shadow:0 0 0 1px ${ink}33;line-height:0}.c{display:flex;flex-direction:column;align-items:center;gap:2px}h3{margin:8px 0 0}*,*::before,*::after{animation:none!important;transition:none!important}.nmp,.nmb-hold{display:none}` });
    await page.addScriptTag({ content: STUBS });
    for (const code of js) await page.addScriptTag({ content: code });
    if (CHECK === "kinds") return check(page, theme);
    for (const sheet of ["people", "faces", "parts", "shuffle", "costumes", "kinds", "atlas"].filter((s) => !ONLY.length || ONLY.includes(s))) {
      if (sheet === "costumes" && (await page.evaluate(() => !window.AvatarKit.NM_NEW_PARTS))) continue; // none at an older ref
      await page.evaluate(paint, { sheet, people: PEOPLE });
      const file = path.join(OUT, `${sheet}-${REF ? "now" : "proposed"}-${theme}.png`);
      await page.screenshot({ path: file, fullPage: true });
      console.log(file);
    }
  }));
  await browser.close();
})();
