// Draws figures from the character files under node, over a small stand-in for the DOM, and prints what each drew.
// argv: the frontend directory, then a JSON file of [{key, seed, style, mode, size, prefs}]; `full` in a job returns the markup, else its hash.
// With a script after the two, that is run with the character files loaded instead, and prints for itself (test_name_mood.py).
const crypto = require("crypto");
const fs = require("fs");
const vm = require("vm");
const [, , front, jobsFile, script] = process.argv;

class Node {
  constructor(tag) {
    this.tag = tag; this.attrs = {}; this.kids = []; this.dataset = {}; this.parentNode = null; this.textContent = "";
    const css = (this.css = {});
    this.style = { setProperty: (k, v) => { css[k] = v; } };
    this.classList = { add: (...c) => this.setAttribute("class", [this.attrs.class, ...c].filter(Boolean).join(" ")) };
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] ?? null; }
  appendChild(kid) {
    if (kid.parentNode) kid.parentNode.kids.splice(kid.parentNode.kids.indexOf(kid), 1);
    kid.parentNode = this; this.kids.push(kid); return kid;
  }
  append(...kids) { kids.forEach((k) => this.appendChild(k)); }
  insertBefore(kid, ref) { this.appendChild(kid); if (ref) { this.kids.pop(); this.kids.splice(this.kids.indexOf(ref), 0, kid); } return kid; }
  addEventListener() {}
  removeEventListener() {}
  removeAttribute(k) { delete this.attrs[k]; }
  querySelectorAll() { return []; }
  querySelector() { return null; }
  closest() { return null; }
  get children() { return this.kids; }
  get firstChild() { return this.kids[0] || null; }
  get lastChild() { return this.kids[this.kids.length - 1] || null; }
  get previousSibling() { return this.parentNode?.kids[this.parentNode.kids.indexOf(this) - 1] || null; }
  html() {
    const list = (o) => Object.keys(o).sort().map((k) => ` ${k}="${o[k]}"`).join("");
    return `<${this.tag}${list(this.attrs)}${list(this.dataset)}${list(this.css)}>${this.textContent}${this.kids.map((k) => k.html()).join("")}</${this.tag}>`;
  }
}

const noop = () => {};
const box = {
  console, setTimeout, clearTimeout,
  document: { createElementNS: (_, t) => new Node(t), createElement: (t) => new Node(t), addEventListener: noop, getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], documentElement: new Node("html"), body: new Node("body") },
  matchMedia: () => ({ matches: false, addEventListener: noop }),
  addEventListener: noop, navigator: {}, localStorage: { getItem: () => null },
  prefsNow: {}, me: "",
};
box.window = box;
vm.createContext(box);
const read = (f) => fs.readFileSync(`${front}${f}`, "utf8");
const prefs = read("/js/prefs.js");
const at = prefs.indexOf("function hexRgb(");
const hex = prefs.slice(at, prefs.indexOf("\n}\n", at) + 3);
vm.runInContext(`${hex}; hexRgb.six ??= (v) => /^#[0-9a-f]{6}$/i.test(v || ""); var keysOr = () => () => {}, onViewportResize = () => {}, onDomReady = () => {};
  var appearancePref = (k, d) => prefsNow[k] ?? d; var userMarkSeed = () => me;`, box);
const files = read("/js/lazy-entries.js").match(/ characters: \[([^\]]+)\]/)[1].match(/\/js\/avatars[\w-]*\.js/g);
for (const f of files.slice(0, files.indexOf("/js/avatars-lines.js") + 1)) vm.runInContext(read(f), box, { filename: f });
const K = box.AvatarKit;
if (script) {
  vm.runInContext(fs.readFileSync(script, "utf8"), box, { filename: script });
}
const out = {};
for (const job of script ? [] : JSON.parse(fs.readFileSync(jobsFile, "utf8"))) {
  box.prefsNow = job.prefs || {};
  box.me = job.style ? job.seed : "";
  box.setOwnNameMarkStyle(job.style || {});
  K.st.nameMarkSerial = 0;
  //: The crown of the hair now overlaps the rest by half a unit, which closed a pale line across every head of hair: the one change to the
  //: saved figures, so it is read here as it was and everything else is held to the letter.
  const markup = K.drawCharacter(job.seed, job.size || 64, job.mode || "figure").html().replace(' transform="translate(0 0.5)"', "");
  out[job.key] = job.full ? markup : crypto.createHash("sha256").update(markup).digest("hex").slice(0, 16);
}
if (!script) console.log(JSON.stringify(out));
