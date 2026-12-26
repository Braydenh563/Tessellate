// Contact sheets of the drawn figures: every part, whole figures and Atlas's moods, light and dark, 24 to 200 px.
// `node scratchpad/ui-sweeps/figuresheet.js [ref]` draws the files as they are at `ref` ("now", else the working tree)
// with no server: the character files run in a blank page over small stubs. Invented names only. PNGs go to $OUT.
const cp = require("child_process");
const fs = require("fs");
const path = require("path");
const { chromium } = require("/opt/node22/lib/node_modules/playwright");
const ROOT = path.resolve(__dirname, "../..");
const REF = process.argv[2] || "";
const OUT = process.env.OUT || path.join(require("os").tmpdir(), "figuresheet");
const ONLY = (process.env.ONLY || "").split(",").filter(Boolean);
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
    const values = K.NM_NEW_PARTS ? K.NM_NEW_PARTS[part]() : [];
    for (const [w, mode] of [[118, "figure"], [40, "mark"], [24, "mini"]]) {
      const row = add("div", w > 100 ? "r wide" : "r", root);
      values.forEach((value, i) => cell(row, styled({ [part]: value }, w, mode, people[i % 12]), w > 100 ? value : ""));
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
    await page.addStyleTag({ content: `body{margin:0;padding:12px;background:${paper}!important;color:${ink};font:11px system-ui}.r{display:flex;flex-wrap:wrap;gap:10px;margin:8px 0;align-items:end}.r.wide{gap:34px 26px;margin-top:30px}.c{display:flex;flex-direction:column;align-items:center;gap:2px}h3{margin:8px 0 0}*,*::before,*::after{animation:none!important;transition:none!important}.nmp,.nmb-hold{display:none}` });
    await page.addScriptTag({ content: STUBS });
    for (const code of js) await page.addScriptTag({ content: code });
    for (const sheet of ["people", "faces", "parts", "shuffle", "costumes", "kinds", "atlas"].filter((s) => !ONLY.length || ONLY.includes(s))) {
      await page.evaluate(paint, { sheet, people: PEOPLE });
      const file = path.join(OUT, `${sheet}-${REF ? "now" : "proposed"}-${theme}.png`);
      await page.screenshot({ path: file, fullPage: true });
      console.log(file);
    }
  }));
  await browser.close();
})();
